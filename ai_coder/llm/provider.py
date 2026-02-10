from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncIterator, Dict, Any, List, Optional, Callable
from enum import Enum


class StreamEventType(str, Enum):
    TEXT_START = "text_start"
    TEXT_DELTA = "text_delta"
    TEXT_END = "text_end"
    TOOL_CALL_START = "tool_call_start"
    TOOL_CALL_DELTA = "tool_call_delta"
    TOOL_CALL_END = "tool_call_end"
    TOOL_RESULT = "tool_result"
    REASONING_START = "reasoning_start"
    REASONING_DELTA = "reasoning_delta"
    REASONING_END = "reasoning_end"
    STEP_START = "step_start"
    STEP_END = "step_end"
    ERROR = "error"
    FINISH = "finish"


@dataclass
class StreamEvent:
    type: StreamEventType
    data: Dict[str, Any]


@dataclass
class ToolDefinition:
    name: str
    description: str
    parameters: Dict[str, Any]


class BaseProvider(ABC):
    """LLM提供商抽象基类"""
    
    def __init__(self, api_key: Optional[str] = None, **kwargs):
        self.api_key = api_key
        self.config = kwargs
    
    @abstractmethod
    async def stream(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        tools: Optional[List[ToolDefinition]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncIterator[StreamEvent]:
        """流式生成响应"""
        pass
    
    @abstractmethod
    def format_messages(
        self,
        messages: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """格式化消息为提供商特定格式"""
        pass
    
    @abstractmethod
    def format_tools(
        self,
        tools: List[ToolDefinition]
    ) -> List[Dict[str, Any]]:
        """格式化工具为提供商特定格式"""
        pass


class ProviderRegistry:
    """提供商注册表"""
    
    _providers: Dict[str, type] = {}
    
    @classmethod
    def register(cls, name: str, provider_class: type):
        cls._providers[name] = provider_class
    
    @classmethod
    def get(cls, name: str) -> Optional[type]:
        return cls._providers.get(name)
    
    @classmethod
    def list(cls) -> List[str]:
        return list(cls._providers.keys())
    
    @classmethod
    def create(cls, name: str, **kwargs) -> Optional[BaseProvider]:
        provider_class = cls._providers.get(name)
        if provider_class:
            return provider_class(**kwargs)
        return None
