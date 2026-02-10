"""
OpenRouter provider implementation.
OpenRouter provides a unified API to access various LLM models.
It uses the OpenAI API format.
"""

import json
import asyncio
from typing import AsyncIterator, Dict, Any, List, Optional

from ai_coder.llm.provider import (
    BaseProvider, StreamEvent, StreamEventType, ToolDefinition
)


class OpenRouterProvider(BaseProvider):
    """OpenRouter provider implementation - routes to various LLM models"""
    
    DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "openai/gpt-4o-mini",
        base_url: Optional[str] = None,
        **kwargs
    ):
        super().__init__(api_key, **kwargs)
        self.model = model
        self.base_url = base_url or self.DEFAULT_BASE_URL
        # Extract provider from model (e.g., "openai/gpt-4o" -> "openai")
        self.provider_id = model.split("/")[0] if "/" in model else "openrouter"
    
    async def stream(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        tools: Optional[List[ToolDefinition]] = None,
        temperature: Optional[float] = 0.7,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[StreamEvent]:
        """Stream response from OpenRouter API"""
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
            
            # Add OpenRouter-specific headers for better tracking
            extra_headers = {
                "HTTP-Referer": "https://github.com/ai-coder",
                "X-Title": "AI Coder",
            }
            
            yield StreamEvent(
                type=StreamEventType.STEP_START,
                data={}
            )
            
            stream = await client.chat.completions.create(
                **request_params,
                extra_headers=extra_headers
            )
            
            # 使用字典跟踪多个并行工具调用，key 是 tool_call.index
            current_tool_calls: Dict[int, Dict] = {}
            
            print(f"[DEBUG] OpenRouter: Starting stream")
            
            async for chunk in stream:
                delta = chunk.choices[0].delta
                
                if delta.content:
                    yield StreamEvent(
                        type=StreamEventType.TEXT_DELTA,
                        data={"text": delta.content}
                    )
                
                # 处理工具调用
                if delta.tool_calls:
                    for tool_call in delta.tool_calls:
                        index = getattr(tool_call, 'index', 0)
                        print(f"[DEBUG] OpenRouter: tool_call.index = {index}, id = {tool_call.id}")
                        print(f"[DEBUG] OpenRouter: tool_call.function.name = {tool_call.function.name if tool_call.function else None}")
                        print(f"[DEBUG] OpenRouter: tool_call.function.arguments = {tool_call.function.arguments if tool_call.function else None}")

                        # 新的工具调用（有 id 且不在当前跟踪中）
                        if tool_call.id and index not in current_tool_calls:
                            current_tool_calls[index] = {
                                "id": tool_call.id,
                                "name": tool_call.function.name or "",
                                "arguments": ""
                            }

                            yield StreamEvent(
                                type=StreamEventType.TOOL_CALL_START,
                                data={
                                    "id": tool_call.id,
                                    "name": tool_call.function.name or "",
                                    "index": index
                                }
                            )

                        # 累积参数（同一个工具调用的多个 chunk）
                        if tool_call.function and tool_call.function.arguments:
                            print(f"[DEBUG] OpenRouter: TOOL_CALL_DELTA index={index}, arguments = {tool_call.function.arguments}")
                            if index in current_tool_calls:
                                current_tool_calls[index]["arguments"] += tool_call.function.arguments

                                yield StreamEvent(
                                    type=StreamEventType.TOOL_CALL_DELTA,
                                    data={"arguments": tool_call.function.arguments, "index": index}
                                )
                
                # 检查 finish_reason 处理工具调用结束
                finish_reason = getattr(chunk.choices[0], 'finish_reason', None)
                if finish_reason == "tool_calls" and current_tool_calls:
                    print(f"[DEBUG] OpenRouter: finish_reason=tool_calls, ending {len(current_tool_calls)} tool calls")
                    for index, tool_call in sorted(current_tool_calls.items()):
                        try:
                            args = json.loads(tool_call["arguments"])
                        except json.JSONDecodeError:
                            args = {}
                        
                        yield StreamEvent(
                            type=StreamEventType.TOOL_CALL_END,
                            data={
                                "tool_call": {
                                    "id": tool_call["id"],
                                    "name": tool_call["name"],
                                    "arguments": args
                                },
                                "index": index
                            }
                        )
                    current_tool_calls.clear()
            
            # 处理流结束后仍未结束的工具调用
            if current_tool_calls:
                print(f"[DEBUG] OpenRouter: Stream ended, ending {len(current_tool_calls)} remaining tool calls")
                for index, tool_call in sorted(current_tool_calls.items()):
                    try:
                        args = json.loads(tool_call["arguments"])
                    except json.JSONDecodeError:
                        args = {}
                    
                    yield StreamEvent(
                        type=StreamEventType.TOOL_CALL_END,
                        data={
                            "tool_call": {
                                "id": tool_call["id"],
                                "name": tool_call["name"],
                                "arguments": args
                            },
                            "index": index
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
                data={"error": "openai package not installed. Run: pip install openai"}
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
        """Format messages for OpenRouter (OpenAI-compatible format)
        
        Supports:
        - Regular text messages
        - Tool result messages (role="tool")
        - Assistant messages with tool calls
        """
        formatted = []
        
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            
            if role == "tool":
                # Tool results
                formatted.append({
                    "role": "tool",
                    "tool_call_id": msg.get("tool_call_id", ""),
                    "content": content
                })
            elif role == "assistant":
                # Assistant messages may contain tool calls
                formatted.append({
                    "role": "assistant",
                    "content": content
                })
            elif role == "system":
                # System messages
                if not formatted or formatted[0].get("role") != "system":
                    formatted.insert(0, {
                        "role": "system",
                        "content": content
                    })
            else:
                # Regular user messages
                formatted.append({
                    "role": role,
                    "content": content
                })
        
        return formatted
    
    def format_tools(
        self,
        tools: List[ToolDefinition]
    ) -> List[Dict[str, Any]]:
        """Format tools for OpenRouter (OpenAI-compatible format)
        
        OpenAI-compatible format:
        {
            "type": "function",
            "function": {
                "name": "tool_name",
                "description": "description",
                "parameters": {...}  // JSON Schema
            }
        }
        """
        formatted = []
        for tool in tools:
            params = tool.parameters or {}
            
            # 确保参数格式正确
            if "type" not in params:
                params = {
                    "type": "object",
                    "properties": params.get("properties", {}),
                    "required": params.get("required", [])
                }
            
            formatted.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": params
                }
            })
        
        return formatted


class MockOpenRouterProvider(BaseProvider):
    """Mock OpenRouter provider for testing"""
    
    def __init__(self, api_key: Optional[str] = None, **kwargs):
        super().__init__(api_key or "mock-openrouter-key", **kwargs)
        self.model = kwargs.get("model", "openai/gpt-4o-mini")
    
    async def stream(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        tools: Optional[List[ToolDefinition]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[StreamEvent]:
        """Mock stream response from OpenRouter"""
        
        yield StreamEvent(
            type=StreamEventType.STEP_START,
            data={}
        )
        
        yield StreamEvent(
            type=StreamEventType.TEXT_START,
            data={}
        )
        
        # Get model name for the response
        model_name = self.model.split("/")[-1] if "/" in self.model else self.model
        response_text = f"Hello! I'm an AI assistant powered by OpenRouter using {model_name}."
        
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
