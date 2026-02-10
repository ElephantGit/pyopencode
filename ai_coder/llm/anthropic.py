import json
from typing import AsyncIterator, Dict, Any, List, Optional

from ai_coder.llm.provider import (
    BaseProvider, StreamEvent, StreamEventType, ToolDefinition
)


class AnthropicProvider(BaseProvider):
    """Anthropic Claude provider implementation"""
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "claude-3-5-sonnet-20241022",
        base_url: Optional[str] = None,
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        self.model = model
        self.base_url = base_url or "https://api.anthropic.com"
    
    async def stream(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        tools: Optional[List[ToolDefinition]] = None,
        temperature: Optional[float] = 0.7,
        max_tokens: Optional[int] = 4096,
    ) -> AsyncIterator[StreamEvent]:
        """Stream response from Anthropic API"""
        try:
            import anthropic
            
            client = anthropic.AsyncAnthropic(
                api_key=self.api_key,
                base_url=self.base_url,
            )
            
            formatted_messages = self.format_messages(messages)
            
            request_params = {
                "model": self.model,
                "messages": formatted_messages,
                "max_tokens": max_tokens or 4096,
                "temperature": temperature,
                "stream": True,
            }
            
            if system:
                request_params["system"] = system
            
            if tools:
                request_params["tools"] = self.format_tools(tools)
            
            # TODO: 临时禁用thinking进行测试
            # 启用扩展思考功能（如果模型支持）
            # if "claude-3-7" in self.model or "claude-3-5-sonnet-20241022" in self.model:
            #     request_params["thinking"] = {
            #         "type": "enabled",
            #         "budget_tokens": 1024
            #     }
            
            yield StreamEvent(
                type=StreamEventType.STEP_START,
                data={}
            )
            
            current_block_type = None
            current_tool_use = None
            
            async with client.messages.stream(**request_params) as stream:
                print(f"[DEBUG] Starting stream")
                async for event in stream:
                    print(f"[DEBUG] Anthropic event: {event.type}")
                    if event.type == "content_block_start":
                        current_block_type = event.content_block.type
                        
                        if event.content_block.type == "tool_use":
                            current_tool_use = {
                                "id": event.content_block.id,
                                "name": event.content_block.name,
                                "input": {}
                            }
                            yield StreamEvent(
                                type=StreamEventType.TOOL_CALL_START,
                                data={
                                    "id": event.content_block.id,
                                    "name": event.content_block.name
                                }
                            )
                        
                        elif event.content_block.type == "thinking":
                            yield StreamEvent(
                                type=StreamEventType.REASONING_START,
                                data={}
                            )
                        
                        elif event.content_block.type == "text":
                            yield StreamEvent(
                                type=StreamEventType.TEXT_START,
                                data={}
                            )
                    
                    elif event.type == "content_block_delta":
                        if event.delta.type == "text_delta":
                            yield StreamEvent(
                                type=StreamEventType.TEXT_DELTA,
                                data={"text": event.delta.text}
                            )
                        
                        elif event.delta.type == "thinking_delta":
                            yield StreamEvent(
                                type=StreamEventType.REASONING_DELTA,
                                data={"text": event.delta.thinking}
                            )
                        
                        elif event.delta.type == "input_json_delta":
                            if current_tool_use:
                                try:
                                    partial_input = json.loads(event.delta.partial_json)
                                    current_tool_use["input"].update(partial_input)
                                except json.JSONDecodeError:
                                    pass
                            
                            yield StreamEvent(
                                type=StreamEventType.TOOL_CALL_DELTA,
                                data={"arguments": event.delta.partial_json}
                            )
                    
                    elif event.type == "content_block_stop":
                        if current_block_type == "tool_use" and current_tool_use:
                            yield StreamEvent(
                                type=StreamEventType.TOOL_CALL_END,
                                data={
                                    "tool_call": {
                                        "id": current_tool_use["id"],
                                        "name": current_tool_use["name"],
                                        "arguments": current_tool_use["input"]
                                    }
                                }
                            )
                            current_tool_use = None
                        
                        elif current_block_type == "thinking":
                            yield StreamEvent(
                                type=StreamEventType.REASONING_END,
                                data={}
                            )
                        
                        elif current_block_type == "text":
                            yield StreamEvent(
                                type=StreamEventType.TEXT_END,
                                data={}
                            )
                        
                        current_block_type = None
                    
                    elif event.type == "message_stop":
                        yield StreamEvent(
                            type=StreamEventType.STEP_END,
                            data={}
                        )
                    
                    else:
                        # 未知事件类型，记录日志
                        print(f"[DEBUG] Unknown Anthropic event type: {event.type}")
                
        except ImportError:
            yield StreamEvent(
                type=StreamEventType.ERROR,
                data={"error": "anthropic package not installed"}
            )
        except Exception as e:
            yield StreamEvent(
                type=StreamEventType.ERROR,
                data={"error": str(e)}
            )
    
    def format_messages(
        self,
        messages: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Format messages for Anthropic API
        
        Anthropic requires tool results to be in this format:
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": "call_abc123",  // Must match the tool call ID
                    "content": "result content"
                }
            ]
        }
        """
        formatted = []
        
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            
            if role == "system":
                continue
            
            if role == "tool":
                # Anthropic requires tool results as user message with tool_result content blocks
                tool_use_id = msg.get("tool_call_id", "")
                
                # 如果 tool_use_id 为空，生成一个占位ID（避免API报错）
                if not tool_use_id:
                    tool_use_id = f"call_{id(tool_use_id)}"
                
                formatted.append({
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": tool_use_id,
                            "content": content
                        }
                    ]
                })
            elif role == "assistant":
                # Assistant messages can contain tool use blocks
                if isinstance(content, str):
                    formatted.append({
                        "role": "assistant",
                        "content": content
                    })
                else:
                    formatted.append({
                        "role": "assistant",
                        "content": content
                    })
            else:
                formatted.append({
                    "role": "user",
                    "content": content
                })
        
        return formatted
    
    def format_tools(
        self,
        tools: List[ToolDefinition]
    ) -> List[Dict[str, Any]]:
        """Format tools for Anthropic API
        
        Anthropic requires tools in this format:
        {
            "name": "tool_name",
            "description": "description",
            "input_schema": {
                "type": "object",
                "properties": {...},
                "required": [...]
            }
        }
        """
        formatted = []
        for tool in tools:
            params = tool.parameters or {}
            
            # 确保 input_schema 格式正确
            if "type" not in params:
                params = {
                    "type": "object",
                    "properties": params.get("properties", {}),
                    "required": params.get("required", [])
                }
            
            formatted.append({
                "name": tool.name,
                "description": tool.description,
                "input_schema": params
            })
        
        return formatted


class MockAnthropicProvider(BaseProvider):
    """Mock Anthropic provider for testing"""
    
    def __init__(self, api_key: Optional[str] = None, **kwargs):
        super().__init__(api_key or "mock-key", **kwargs)
    
    async def stream(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        tools: Optional[List[ToolDefinition]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[StreamEvent]:
        """Mock stream response"""
        import asyncio
        
        yield StreamEvent(
            type=StreamEventType.STEP_START,
            data={}
        )
        
        yield StreamEvent(
            type=StreamEventType.TEXT_START,
            data={}
        )
        
        response = "Hello from Claude! This is a mock response."
        
        for word in response.split():
            yield StreamEvent(
                type=StreamEventType.TEXT_DELTA,
                data={"text": word + " "}
            )
            await asyncio.sleep(0.01)
        
        yield StreamEvent(
            type=StreamEventType.TEXT_END,
            data={}
        )
        
        yield StreamEvent(
            type=StreamEventType.STEP_END,
            data={}
        )
    
    def format_messages(
        self,
        messages: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        return [
            {
                "role": msg.get("role", "user"),
                "content": msg.get("content", "")
            }
            for msg in messages
            if msg.get("role") != "system"
        ]
    
    def format_tools(
        self,
        tools: List[ToolDefinition]
    ) -> List[Dict[str, Any]]:
        return []
