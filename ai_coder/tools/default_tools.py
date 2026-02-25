from ai_coder.tools.bash import BashTool
from ai_coder.tools.read import ReadTool
from ai_coder.tools.edit import EditTool
from ai_coder.tools.write import WriteTool
from ai_coder.tools.grep import GrepTool
from ai_coder.tools.glob import GlobTool
from ai_coder.tools.task import TaskTool


def register_default_tools():
    """Register default tools"""
    ToolRegistry.register(BashTool())
    ToolRegistry.register(ReadTool())
    ToolRegistry.register(EditTool())
    ToolRegistry.register(WriteTool())  # 新增：文件创建工具
    ToolRegistry.register(TaskTool())
    ToolRegistry.register(GlobTool())
    ToolRegistry.register(GrepTool())


from ai_coder.tools.base import ToolRegistry
