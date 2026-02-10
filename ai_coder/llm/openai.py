import json
import asyncio
from typing import AsyncIterator, Dict, Any, List, Optional

from ai_coder.llm.provider import (
    BaseProvider, StreamEvent, StreamEventType, ToolDefinition
)


class OpenAIProvider(BaseProvider):
    """OpenAI提供商实现"""
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o-mini",
        base_url: Optional[str] = None,
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        self.model = model
        self.base_url = base_url
    
    async def stream(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        tools: Optional[List[ToolDefinition]] = None,
        temperature: Optional[float] = 0.7,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[StreamEvent]:
        """流式生成响应"""
        try:
            from openai import AsyncOpenAI
            
            client = AsyncOpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
            )
            
            formatted_messages = self.format_messages(messages)
            if system:
                formatted_messages.insert(0, {
                    "role": "system",
                    "content": system
                })
            
            request_params = {
                "model": self.model,
                "messages": formatted_messages,
                "temperature": temperature,
                "stream": True,
            }
            
            if max_tokens:
                request_params["max_tokens"] = max_tokens
            
            if tools:
                request_params["tools"] = self.format_tools(tools)
            
            yield StreamEvent(
                type=StreamEventType.STEP_START,
                data={}
            )
            
            stream = await client.chat.completions.create(**request_params)
            
            current_tool_call = None
            
            async for chunk in stream:
                delta = chunk.choices[0].delta
                
                if delta.content:
                    yield StreamEvent(
                        type=StreamEventType.TEXT_DELTA,
                        data={"text": delta.content}
                    )
                
                if delta.tool_calls:
                    for tool_call in delta.tool_calls:
                        if tool_call.id:
                            if current_tool_call:
                                yield StreamEvent(
                                    type=StreamEventType.TOOL_CALL_END,
                                    data={"tool_call": current_tool_call}
                                )
                            
                            current_tool_call = {
                                "id": tool_call.id,
                                "name": tool_call.function.name or "",
                                "arguments": ""
                            }
                            
                            yield StreamEvent(
                                type=StreamEventType.TOOL_CALL_START,
                                data={"id": tool_call.id}
                            )
                        
                        if tool_call.function and tool_call.function.arguments:
                            if current_tool_call:
                                current_tool_call["arguments"] += tool_call.function.arguments
                            
                            yield StreamEvent(
                                type=StreamEventType.TOOL_CALL_DELTA,
                                data={"arguments": tool_call.function.arguments}
                            )
            
            if current_tool_call:
                try:
                    args = json.loads(current_tool_call["arguments"])
                except json.JSONDecodeError:
                    args = {}
                
                yield StreamEvent(
                    type=StreamEventType.TOOL_CALL_END,
                    data={
                        "tool_call": {
                            "id": current_tool_call["id"],
                            "name": current_tool_call["name"],
                            "arguments": args
                        }
                    }
                )
            
            yield StreamEvent(
                type=StreamEventType.TEXT_END,
                data={}
            )
            
            yield StreamEvent(
                type=StreamEventType.STEP_END,
                data={}
            )
            
        except ImportError:
            yield StreamEvent(
                type=StreamEventType.ERROR,
                data={"error": "openai package not installed"}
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
        """格式化消息为OpenAI格式"""
        formatted = []
        
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            
            if role == "tool":
                formatted.append({
                    "role": "tool",
                    "tool_call_id": msg.get("tool_call_id", ""),
                    "content": content
                })
            else:
                formatted.append({
                    "role": role,
                    "content": content
                })
        
        return formatted
    
    def format_tools(
        self,
        tools: List[ToolDefinition]
    ) -> List[Dict[str, Any]]:
        """格式化工具为OpenAI格式"""
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters
                }
            }
            for tool in tools
        ]


class MockOpenAIProvider(BaseProvider):
    """Mock OpenAI提供商用于测试"""
    
    def __init__(self, api_key: Optional[str] = None, **kwargs):
        super().__init__(api_key or "mock-key", **kwargs)
        self.responses = kwargs.get("responses", [])
        self.response_index = 0
    
    async def stream(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        tools: Optional[List[ToolDefinition]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[StreamEvent]:
        """模拟流式响应"""
        
        yield StreamEvent(
            type=StreamEventType.STEP_START,
            data={}
        )
        
        yield StreamEvent(
            type=StreamEventType.TEXT_START,
            data={}
        )
        
        response_text = "Hello! I'm a mock AI assistant."
        
        words = response_text.split()
        for word in words:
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
        return messages
    
    def format_tools(
        self,
        tools: List[ToolDefinition]
    ) -> List[Dict[str, Any]]:
        return []
