import asyncio
import hashlib
import json
from typing import AsyncIterator, Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime

from ai_coder.core.session import SessionStore, Message, MessageRole, MessagePart
from ai_coder.core.agent import AgentManager
from ai_coder.llm.router import LLMRouter
from ai_coder.llm.provider import StreamEvent, StreamEventType
from ai_coder.tools.base import ToolRegistry, ToolContext, ToolResult
from ai_coder.permission.rules import PermissionAction


@dataclass
class ProcessorResult:
    """处理结果"""
    success: bool
    message: Optional[Message] = None
    error: Optional[str] = None


@dataclass
class ToolCallRecord:
    """工具调用记录"""
    tool_name: str
    arguments_hash: str
    timestamp: datetime
    
    def to_key(self) -> Tuple[str, str]:
        """生成用于比较的唯一键"""
        return (self.tool_name, self.arguments_hash)


class DoomLoopDetector:
    """
    Doom Loop 检测器
    
    检测AI是否陷入重复调用相同工具的循环中。
    当同一工具在短时间窗口内被调用多次且参数相同时触发。
    """
    
    def __init__(
        self,
        max_repetitions: int = 15,
        window_size: int = 20,
        cooldown_seconds: float = 60.0
    ):
        """
        初始化检测器
        
        Args:
            max_repetitions: 触发循环检测的重复次数阈值
            window_size: 检查窗口内的调用数量
            cooldown_seconds: 同一循环检测的冷却时间
        """
        self.max_repetitions = max_repetitions
        self.window_size = window_size
        self.cooldown_seconds = cooldown_seconds
        self.history: List[ToolCallRecord] = []
        self.detected_loops: Dict[Tuple[str, str], datetime] = {}
    
    def _hash_arguments(self, arguments: Dict[str, Any]) -> str:
        """将参数转换为哈希值用于比较"""
        # 使用JSON序列化并排序键来确保一致性
        serialized = json.dumps(arguments, sort_keys=True, default=str)
        return hashlib.md5(serialized.encode()).hexdigest()
    
    def record_call(self, tool_name: str, arguments: Dict[str, Any]) -> None:
        """记录一次工具调用"""
        record = ToolCallRecord(
            tool_name=tool_name,
            arguments_hash=self._hash_arguments(arguments),
            timestamp=datetime.now()
        )
        self.history.append(record)
        
        # 只保留窗口内的记录
        if len(self.history) > self.window_size:
            self.history.pop(0)
    
    def check_loop(self, tool_name: str, arguments: Dict[str, Any]) -> Optional[str]:
        """
        检查是否进入循环
        
        Returns:
            如果检测到循环返回警告消息，否则返回 None
        """
        args_hash = self._hash_arguments(arguments)
        call_key = (tool_name, args_hash)
        
        # 检查冷却期
        now = datetime.now()
        if call_key in self.detected_loops:
            last_detection = self.detected_loops[call_key]
            elapsed = (now - last_detection).total_seconds()
            if elapsed < self.cooldown_seconds:
                return f"[Doom Loop] 工具 '{tool_name}' 仍在冷却期内（{int(self.cooldown_seconds - elapsed)}秒），跳过执行"
        
        # 统计窗口内相同调用的次数
        count = 0
        for record in self.history:
            if record.to_key() == call_key:
                count += 1
        
        # 如果达到阈值，标记为循环
        if count >= self.max_repetitions:
            self.detected_loops[call_key] = now
            return (
                f"[Doom Loop Detected] 工具 '{tool_name}' 已被调用 {count} 次且参数相同。"
                f"这可能表明AI陷入了重复循环。"
                f"\n参数: {json.dumps(arguments, indent=2, default=str)}"
                f"\n建议: 检查工具输出或调整提示词以打破循环。"
            )
        
        return None
    
    def reset(self) -> None:
        """重置检测器状态"""
        self.history.clear()
        self.detected_loops.clear()


class SessionProcessor:
    """会话处理器 - 管理LLM对话循环"""
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.abort_event = asyncio.Event()
        self.current_tool_calls: Dict[str, Any] = {}
        self.doom_loop_detector = DoomLoopDetector()
    
    async def process_user_message(
        self,
        content: str,
        agent_name: Optional[str] = None
    ) -> AsyncIterator[StreamEvent]:
        """
        处理用户消息，启动LLM对话循环

        Yields:
            StreamEvent: 流式事件（text/tool/error等）
        """
        session = SessionStore.get_session(self.session_id)
        if not session:
            yield StreamEvent(
                type=StreamEventType.ERROR,
                data={"error": f"Session {self.session_id} not found"}
            )
            return

        # 确定使用的agent
        if agent_name:
            session.agent = agent_name
            SessionStore.save_session(session)
        agent_name = session.agent

        agent = AgentManager.get(agent_name)
        if not agent:
            yield StreamEvent(
                type=StreamEventType.ERROR,
                data={"error": f"Agent {agent_name} not found"}
            )
            return

        # 创建LLM Provider
        provider = LLMRouter.create_provider_for_agent(agent_name, use_mock=False)
        if not provider:
            yield StreamEvent(
                type=StreamEventType.ERROR,
                data={"error": f"Failed to create LLM provider for {agent_name}"}
            )
            return

        # 添加用户消息到历史
        user_msg = Message(
            id=f"user_{datetime.now().timestamp()}",
            session_id=self.session_id,
            role=MessageRole.USER,
            parts=[MessagePart(type="text", content=content)],
        )
        SessionStore.add_message(self.session_id, user_msg)

        # 获取系统提示词和工具定义
        system_prompt = agent.system_prompt or "You are a helpful assistant."
        tools = self._get_available_tools(agent_name)

        # 重置 doom loop 检测器
        self.doom_loop_detector.reset()

        # 最大迭代次数，防止无限循环
        max_iterations = 100
        iteration = 0

        print(f"\n[DEBUG] === Agent Loop Started ===")
        print(f"[DEBUG] Agent: {agent_name}")
        print(f"[DEBUG] Initial message: {content[:50]}...")

        while iteration < max_iterations:
            iteration += 1
            print(f"\n[DEBUG] --- Iteration {iteration}/{max_iterations} ---")

            # 构建消息历史（包括之前的工具结果）
            messages = self._build_message_history()
            print(f"[DEBUG] Message history count: {len(messages)}")

            # 检查是否需要发送新消息到 LLM
            # 如果最后一条消息是 tool result，需要继续调用 LLM
            needs_llm_call = True
            if messages:
                last_msg = messages[-1]
                if last_msg.get("role") == "tool":
                    # 最后一条是工具结果，需要调用 LLM 继续
                    needs_llm_call = True
                elif last_msg.get("role") == "assistant" and last_msg.get("content"):
                    # 最后一条是assistant的文本回复，检查是否包含工具调用
                    # 如果流结束且没有工具调用，说明对话已完成
                    needs_llm_call = False

            if not needs_llm_call:
                print(f"[DEBUG] No more LLM calls needed, conversation complete")
                break

            full_response = ""
            reasoning_content = ""
            current_tool_call = None
            has_tool_calls = False
            stream_ended = False

            try:
                async for event in provider.stream(
                    messages=messages,
                    system=system_prompt,
                    tools=tools,
                    temperature=float(agent.model.get("temperature", 0.7)) if agent.model else 0.7,
                ):
                    if self.abort_event.is_set():
                        yield StreamEvent(
                            type=StreamEventType.ERROR,
                            data={"error": "Processing aborted"}
                        )
                        return

                    # 处理不同事件类型
                    if event.type == StreamEventType.TEXT_DELTA:
                        text = event.data.get("text", "")
                        full_response += text
                        yield event

                    elif event.type == StreamEventType.REASONING_DELTA:
                        reasoning_text = event.data.get("text", "")
                        reasoning_content += reasoning_text
                        yield event

                    elif event.type == StreamEventType.TOOL_CALL_START:
                        has_tool_calls = True
                        current_tool_call = {
                            "id": event.data.get("id", ""),
                            "name": event.data.get("name", ""),
                            "arguments": ""
                        }
                        yield event

                    elif event.type == StreamEventType.TOOL_CALL_DELTA:
                        if current_tool_call:
                            args_delta = event.data.get("arguments", "")
                            current_tool_call["arguments"] += args_delta

                    elif event.type == StreamEventType.TOOL_CALL_END:
                        tool_call = event.data.get("tool_call", {})

                        # 解析参数
                        raw_args = tool_call.get("arguments", {})
                        if isinstance(raw_args, str) and raw_args:
                            try:
                                arguments = json.loads(raw_args)
                            except json.JSONDecodeError:
                                arguments = {}
                        elif isinstance(raw_args, dict):
                            arguments = raw_args
                        else:
                            arguments = {}

                        current_tool_call = {
                            "id": tool_call.get("id", ""),
                            "name": tool_call.get("name", ""),
                            "arguments": arguments
                        }

                        print(f"[DEBUG] TOOL_CALL_END: name={current_tool_call['name']}, args={current_tool_call['arguments']}")

                        # 记录工具调用用于循环检测
                        self.doom_loop_detector.record_call(
                            current_tool_call["name"],
                            current_tool_call["arguments"]
                        )

                        # 检查是否进入 doom loop
                        loop_warning = self.doom_loop_detector.check_loop(
                            current_tool_call["name"],
                            current_tool_call["arguments"]
                        )

                        if loop_warning:
                            yield StreamEvent(
                                type=StreamEventType.ERROR,
                                data={"error": loop_warning}
                            )

                            tool_msg = Message(
                                id=f"tool_{current_tool_call['id']}",
                                session_id=self.session_id,
                                role=MessageRole.TOOL,
                                parts=[MessagePart(
                                    type="tool_result",
                                    content=loop_warning,
                                    metadata={"tool": current_tool_call["name"], "doom_loop": True, "tool_call_id": current_tool_call["id"]}
                                )],
                            )
                            SessionStore.add_message(self.session_id, tool_msg)
                            current_tool_call = None
                            continue

                        # 执行工具
                        print(f"[DEBUG] Executing tool: {current_tool_call['name']}")
                        tool_result = await self._execute_tool(
                            current_tool_call["name"],
                            current_tool_call["arguments"],
                            agent_name
                        )
                        print(f"[DEBUG] Tool result: success={not tool_result.is_error}")

                        # 将工具结果添加到消息历史
                        tool_msg = Message(
                            id=f"tool_{current_tool_call['id']}",
                            session_id=self.session_id,
                            role=MessageRole.TOOL,
                            parts=[MessagePart(
                                type="tool_result",
                                content=tool_result.output if not tool_result.is_error else tool_result.error,
                                metadata={
                                    "tool": current_tool_call["name"],
                                    "tool_call_id": current_tool_call["id"]
                                }
                            )],
                        )
                        SessionStore.add_message(self.session_id, tool_msg)

                        # 发送 TOOL_RESULT 事件给UI
                        yield StreamEvent(
                            type=StreamEventType.TOOL_RESULT,
                            data={
                                "tool": current_tool_call["name"],
                                "result": tool_result.output if not tool_result.is_error else tool_result.error,
                                "status": "error" if tool_result.is_error else "success"
                            }
                        )

                        current_tool_call = None

                    elif event.type == StreamEventType.ERROR:
                        yield event
                        return

                    elif event.type == StreamEventType.STEP_END:
                        stream_ended = True

                # 流结束，检查是否是否需要继续循环
                print(f"[DEBUG] Stream ended, has_tool_calls={has_tool_calls}, full_response='{full_response[:100]}...'")

                # 如果有工具调用，下一轮会自动包含工具结果
                # 如果没有工具调用且有文本响应，对话完成
                if not has_tool_calls and full_response.strip():
                    # 注意：ASSISTANT 消息已在 app.py 中创建，这里不需要重复添加
                    print(f"[DEBUG] Assistant response complete")
                    break  # 对话完成

            except Exception as e:
                yield StreamEvent(
                    type=StreamEventType.ERROR,
                    data={"error": str(e)}
                )
                print(f"[DEBUG] Iteration {iteration} error: {e}")
                break

        if iteration >= max_iterations:
            print(f"[DEBUG] Reached max iterations ({max_iterations})")
            yield StreamEvent(
                type=StreamEventType.ERROR,
                data={"error": "Max iterations reached, conversation terminated"}
            )

        print(f"[DEBUG] === Agent Loop Ended ===\n")
    
    def _build_message_history(self) -> List[Dict[str, Any]]:
        """构建消息历史供LLM使用"""
        messages = SessionStore.get_messages(self.session_id)
        formatted = []
        
        for msg in messages:
            if msg.role == MessageRole.USER:
                content = "\n".join([p.content for p in msg.parts if p.type == "text"])
                formatted.append({"role": "user", "content": content})
            
            elif msg.role == MessageRole.ASSISTANT:
                content = "\n".join([p.content for p in msg.parts if p.type == "text"])
                formatted.append({"role": "assistant", "content": content})
            
            elif msg.role == MessageRole.TOOL:
                # 工具结果作为function结果
                for part in msg.parts:
                    if part.type == "tool_result":
                        formatted.append({
                            "role": "tool",
                            "tool_call_id": part.metadata.get("tool_call_id", ""),
                            "content": part.content
                        })
        
        return formatted
    
    def _get_available_tools(self, agent_name: str) -> List[Any]:
        """获取Agent可用的工具定义"""
        tools = []
        
        for tool_name in ToolRegistry.list_names():
            # 检查权限
            action = AgentManager.check_permission(agent_name, tool_name, "*")
            if action != PermissionAction.ALLOW:
                continue
            
            tool = ToolRegistry.get(tool_name)
            if tool:
                tools.append(tool.get_definition())
        
        return tools
    
    async def _execute_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        agent_name: str
    ) -> ToolResult:
        """执行工具"""
        tool = ToolRegistry.get(tool_name)
        if not tool:
            return ToolResult(
                output="",
                error=f"Tool {tool_name} not found"
            )
        
        # 创建工具上下文
        ctx = ToolContext(
            session_id=self.session_id,
            message_id=f"msg_{datetime.now().timestamp()}",
            agent=agent_name,
            abort=self.abort_event
        )
        
        try:
            result = await tool.execute(arguments, ctx)
            return result
        except Exception as e:
            return ToolResult(
                output="",
                error=str(e)
            )
    
    def abort(self):
        """中止处理"""
        self.abort_event.set()
