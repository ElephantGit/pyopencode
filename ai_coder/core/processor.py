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
    """
    def __init__(
        self,
        max_repetitions: int = 15,
        window_size: int = 20,
        cooldown_seconds: float = 60.0
    ):
        self.max_repetitions = max_repetitions
        self.window_size = window_size
        self.cooldown_seconds = cooldown_seconds
        self.history: List[ToolCallRecord] = []
        self.detected_loops: Dict[Tuple[str, str], datetime] = {}
    
    def _hash_arguments(self, arguments: Dict[str, Any]) -> str:
        serialized = json.dumps(arguments, sort_keys=True, default=str)
        return hashlib.md5(serialized.encode()).hexdigest()
    
    def record_call(self, tool_name: str, arguments: Dict[str, Any]) -> None:
        record = ToolCallRecord(
            tool_name=tool_name,
            arguments_hash=self._hash_arguments(arguments),
            timestamp=datetime.now()
        )
        self.history.append(record)
        if len(self.history) > self.window_size:
            self.history.pop(0)
    
    def check_loop(self, tool_name: str, arguments: Dict[str, Any]) -> Optional[str]:
        args_hash = self._hash_arguments(arguments)
        call_key = (tool_name, args_hash)
        now = datetime.now()
        
        if call_key in self.detected_loops:
            last_detection = self.detected_loops[call_key]
            elapsed = (now - last_detection).total_seconds()
            if elapsed < self.cooldown_seconds:
                return f"[Doom Loop] 工具 '{tool_name}' 仍在冷却期内。"
        
        count = sum(1 for record in self.history if record.to_key() == call_key)
        if count >= self.max_repetitions:
            self.detected_loops[call_key] = now
            return f"[Doom Loop Detected] 工具 '{tool_name}' 已重复调用 {count} 次。"
        return None

    def reset(self) -> None:
        self.history.clear()
        self.detected_loops.clear()


class SessionProcessor:
    """会话处理器 - 管理LLM对话循环与消息持久化"""
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.abort_event = asyncio.Event()
        self.doom_loop_detector = DoomLoopDetector()
    
    async def process_user_message(
        self,
        content: str,
        agent_name: Optional[str] = None
    ) -> AsyncIterator[StreamEvent]:
        session = SessionStore.get_session(self.session_id)
        if not session:
            yield StreamEvent(type=StreamEventType.ERROR, data={"error": f"Session {self.session_id} not found"})
            return

        # 更新并保存 Agent 状态
        if agent_name:
            session.agent = agent_name
            SessionStore.save_session(session)
        agent_name = session.agent

        agent = AgentManager.get(agent_name)
        provider = LLMRouter.create_provider_for_agent(agent_name, use_mock=False)
        
        if not agent or not provider:
            yield StreamEvent(type=StreamEventType.ERROR, data={"error": "Agent or Provider missing"})
            return

        # 修复点 1: 必须首先持久化用户发送的消息，否则后续历史重构会缺失首句
        user_msg = Message(
            id=f"user_{datetime.now().timestamp()}",
            session_id=self.session_id,
            role=MessageRole.USER,
            parts=[MessagePart(type="text", content=content)],
        )
        # SessionStore.add_message(self.session_id, user_msg)

        system_prompt = agent.system_prompt or "You are a helpful assistant."
        tools = self._get_available_tools(agent_name)
        self.doom_loop_detector.reset()

        max_iterations = 100
        iteration = 0

        while iteration < max_iterations:
            iteration += 1
            # 修复点 2: 每次迭代从 Store 重新构建历史，确保持久化内容被正确载入
            messages = self._build_message_history()

            full_response_text = ""
            current_turn_tool_calls = [] # 记录本轮 Assistant 生成的所有工具调用意图
            has_active_tool_calls = False

            try:
                async for event in provider.stream(
                    messages=messages,
                    system=system_prompt,
                    tools=tools,
                    temperature=float(agent.model.get("temperature", 0.7)) if agent.model else 0.7,
                ):
                    if self.abort_event.is_set():
                        yield StreamEvent(type=StreamEventType.ERROR, data={"error": "Aborted by user"})
                        return

                    if event.type == StreamEventType.TEXT_DELTA:
                        text = event.data.get("text", "")
                        full_response_text += text
                        yield event

                    elif event.type == StreamEventType.TOOL_CALL_END:
                        has_active_tool_calls = True
                        tool_call = event.data.get("tool_call", {})
                        
                        raw_args = tool_call.get("arguments", {})
                        arguments = json.loads(raw_args) if isinstance(raw_args, str) else raw_args

                        # 记录工具调用意图，符合 API 规范格式
                        tc_data = {
                            "id": tool_call.get("id"),
                            "type": "function",
                            "function": {
                                "name": tool_call.get("name"),
                                "arguments": json.dumps(arguments) if isinstance(arguments, dict) else arguments
                            }
                        }
                        current_turn_tool_calls.append(tc_data)

                        # 循环检测与工具执行
                        loop_warning = self.doom_loop_detector.check_loop(tool_call.get("name"), arguments)
                        if loop_warning:
                            yield StreamEvent(type=StreamEventType.ERROR, data={"error": loop_warning})
                            self._record_tool_result(tc_data["id"], tc_data["function"]["name"], loop_warning)
                            continue

                        self.doom_loop_detector.record_call(tool_call.get("name"), arguments)
                        result = await self._execute_tool(tool_call.get("name"), arguments, agent_name)
                        
                        # 修复点 3: 持久化工具结果，关联 tool_call_id
                        self._record_tool_result(
                            tc_data["id"], 
                            tc_data["function"]["name"], 
                            result.output if not result.is_error else result.error
                        )
                        
                        yield StreamEvent(
                            type=StreamEventType.TOOL_RESULT,
                            data={"tool": tool_call.get("name"), "result": result.output, "status": "success"}
                        )

                # 修复点 4: 本轮推理结束，持久化 Assistant 的回复（文本 + 关键的 tool_calls）
                if full_response_text or current_turn_tool_calls:
                    parts = []
                    if full_response_text:
                        parts.append(MessagePart(type="text", content=full_response_text))
                    
                    if current_turn_tool_calls:
                        # 将工具调用列表存入 metadata，以便 _build_message_history 还原
                        parts.append(MessagePart(
                            type="tool_calls", 
                            content="", 
                            metadata={"tool_calls": current_turn_tool_calls}
                        ))

                    ast_msg = Message(
                        id=f"ast_{datetime.now().timestamp()}",
                        session_id=self.session_id,
                        role=MessageRole.ASSISTANT,
                        parts=parts,
                        agent=agent_name
                    )
                    SessionStore.add_message(self.session_id, ast_msg)

                # 若无工具调用则意味着回复结束，跳出循环
                if not has_active_tool_calls:
                    break

            except Exception as e:
                yield StreamEvent(type=StreamEventType.ERROR, data={"error": f"Internal Error: {str(e)}"})
                break

    def _record_tool_result(self, call_id: str, tool_name: str, content: str):
        """辅助方法：持久化工具执行结果消息"""
        tool_msg = Message(
            id=f"tool_res_{datetime.now().timestamp()}",
            session_id=self.session_id,
            role=MessageRole.TOOL,
            parts=[MessagePart(
                type="tool_result",
                content=content,
                metadata={"tool_call_id": call_id, "tool_name": tool_name}
            )],
        )
        SessionStore.add_message(self.session_id, tool_msg)

    def _build_message_history(self) -> List[Dict[str, Any]]:
        """
        修复点 5: 核心还原逻辑。
        从 Message 对象转换为符合 OpenAI/Claude 等模型接口的 Dict 格式。
        """
        messages = SessionStore.get_messages(self.session_id)
        formatted = []
        
        for msg in messages:
            if msg.role == MessageRole.USER:
                content = "\n".join([p.content for p in msg.parts if p.type == "text"])
                formatted.append({"role": "user", "content": content})
            
            elif msg.role == MessageRole.ASSISTANT:
                text_content = ""
                tool_calls = []
                
                for part in msg.parts:
                    if part.type == "text":
                        text_content += part.content
                    elif part.type == "tool_calls" and part.metadata:
                        # 从 metadata 中提取之前存入的 tool_calls 列表
                        tool_calls.extend(part.metadata.get("tool_calls", []))
                
                entry = {"role": "assistant", "content": text_content or None}
                if tool_calls:
                    entry["tool_calls"] = tool_calls
                formatted.append(entry)
            
            elif msg.role == MessageRole.TOOL:
                for part in msg.parts:
                    if part.type == "tool_result" and part.metadata:
                        # 构造 Tool 角色特有的 tool_call_id 字段
                        formatted.append({
                            "role": "tool",
                            "tool_call_id": part.metadata.get("tool_call_id"),
                            "content": part.content
                        })
        return formatted
    
    def _get_available_tools(self, agent_name: str) -> List[Any]:
        """获取 Agent 可用的工具定义列表"""
        tools = []
        for tool_name in ToolRegistry.list_names():
            action = AgentManager.check_permission(agent_name, tool_name, "*")
            if action == PermissionAction.ALLOW:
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
        """执行具体的工具逻辑"""
        tool = ToolRegistry.get(tool_name)
        if not tool:
            return ToolResult(output="", error=f"Tool {tool_name} not found")
        
        ctx = ToolContext(
            session_id=self.session_id,
            message_id=f"msg_{datetime.now().timestamp()}",
            agent=agent_name,
            abort=self.abort_event
        )
        
        try:
            return await tool.execute(arguments, ctx)
        except Exception as e:
            return ToolResult(output="", error=str(e))
    
    def abort(self):
        """取消当前执行流程"""
        self.abort_event.set()