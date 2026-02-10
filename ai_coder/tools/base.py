from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable
import asyncio


@dataclass
class ToolContext:
    """工具执行上下文"""
    session_id: str
    message_id: str
    agent: str
    abort: asyncio.Event = field(default_factory=asyncio.Event)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    async def ask(self, question: str) -> bool:
        """询问用户确认"""
        return True
    
    def is_aborted(self) -> bool:
        return self.abort.is_set()


@dataclass
class ToolResult:
    """工具执行结果"""
    output: str
    title: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    
    @property
    def is_error(self) -> bool:
        return self.error is not None


@dataclass
class ToolDefinition:
    """工具定义"""
    name: str
    description: str
    parameters: Dict[str, Any]


class BaseTool(ABC):
    """工具基类"""
    
    name: str = ""
    description: str = ""
    parameters: Dict[str, Any] = field(default_factory=dict)
    
    @abstractmethod
    async def execute(
        self,
        params: Dict[str, Any],
        ctx: ToolContext
    ) -> ToolResult:
        """执行工具"""
        pass
    
    def get_definition(self) -> ToolDefinition:
        """获取工具定义"""
        return ToolDefinition(
            name=self.name,
            description=self.description,
            parameters=self.parameters
        )


class ToolRegistry:
    """工具注册表"""
    
    _tools: Dict[str, BaseTool] = {}
    
    @classmethod
    def register(cls, tool: BaseTool) -> None:
        cls._tools[tool.name] = tool
    
    @classmethod
    def get(cls, name: str) -> Optional[BaseTool]:
        return cls._tools.get(name)
    
    @classmethod
    def list(cls) -> List[BaseTool]:
        return list(cls._tools.values())
    
    @classmethod
    def list_names(cls) -> List[str]:
        return list(cls._tools.keys())
    
    @classmethod
    def get_definitions(cls) -> List[ToolDefinition]:
        return [tool.get_definition() for tool in cls._tools.values()]
    
    @classmethod
    def clear(cls) -> None:
        cls._tools.clear()
    
    @classmethod
    def filter_by_names(cls, names: List[str]) -> List[BaseTool]:
        return [cls._tools[name] for name in names if name in cls._tools]


def tool(
    name: Optional[str] = None,
    description: Optional[str] = None,
    parameters: Optional[Dict[str, Any]] = None
):
    """工具装饰器"""
    def decorator(func: Callable) -> BaseTool:
        tool_name = name or func.__name__
        tool_desc = description or func.__doc__ or ""
        tool_params = parameters or {}
        
        class DynamicTool(BaseTool):
            name = tool_name
            description = tool_desc
            parameters = tool_params
            
            async def execute(self, params: Dict[str, Any], ctx: ToolContext) -> ToolResult:
                return await func(params, ctx)
        
        tool_instance = DynamicTool()
        ToolRegistry.register(tool_instance)
        
        return tool_instance
    
    return decorator
