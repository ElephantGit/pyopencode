"""命令注册和导出"""

from ai_coder.cli.tui.commands.base import (
    Command,
    CommandInfo,
    CommandRegistry,
    command,
)

# 导出基础类
__all__ = [
    "Command",
    "CommandInfo",
    "CommandRegistry",
    "command",
    "register_all_commands",
]


def register_all_commands():
    """注册所有内置命令"""
    # 延迟导入，避免循环依赖
    from ai_coder.cli.tui.commands.builtin import models
    # 其他命令在这里导入

    # 导入即注册（通过装饰器）
    pass
