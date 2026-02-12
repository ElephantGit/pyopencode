"""命令系统基础模块"""

from dataclasses import dataclass, field
from typing import Dict, Type, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from ai_coder.cli.tui.app import AICoderApp


@dataclass
class CommandInfo:
    """命令信息"""

    name: str
    description: str
    usage: str = ""
    aliases: List[str] = field(default_factory=list)


class Command:
    """命令基类"""

    def __init__(self, app: "AICoderApp"):
        self.app = app

    @property
    def info(self) -> CommandInfo:
        """返回命令信息 - 子类必须通过装饰器设置"""
        raise NotImplementedError(
            "Command must define info property via @command decorator"
        )

    async def execute(self, args: str) -> bool:
        """
        执行命令
        :param args: 命令参数（去掉命令名后的部分）
        :return: True = 命令已处理，不再发送给 AI；False = 继续正常流程
        """
        raise NotImplementedError("Command must implement execute method")


class CommandRegistry:
    """命令注册中心"""

    _commands: Dict[str, Type[Command]] = {}
    _aliases: Dict[str, str] = {}  # 别名 -> 真实命令名

    @classmethod
    def register(cls, command_class: Type[Command]) -> Type[Command]:
        """注册命令（可作为装饰器使用）"""
        info = command_class._get_info()
        cls._commands[info.name] = command_class
        for alias in info.aliases:
            cls._aliases[alias] = info.name
        return command_class

    @classmethod
    def get(cls, name: str) -> Optional[Type[Command]]:
        """获取命令类"""
        # 先检查是否是直接命令名
        if name in cls._commands:
            return cls._commands[name]
        # 再检查别名
        if name in cls._aliases:
            return cls._commands[cls._aliases[name]]
        return None

    @classmethod
    def list_commands(cls) -> List[CommandInfo]:
        """列出所有命令信息"""
        return [cmd_class._get_info() for cmd_class in cls._commands.values()]

    @classmethod
    def is_command(cls, text: str) -> bool:
        """检查文本是否是命令"""
        return text.strip().startswith("/")

    @classmethod
    def parse(cls, text: str) -> tuple[str, str]:
        """
        解析命令
        :return: (命令名, 参数)
        """
        parts = text.strip().split(maxsplit=1)
        name = parts[0][1:]  # 去掉 "/"
        args = parts[1] if len(parts) > 1 else ""
        return name, args


def command(name: str, description: str, usage: str = "", aliases: List[str] = None):
    """命令装饰器工厂"""

    def decorator(cls: Type[Command]) -> Type[Command]:
        # 设置类属性
        cls._cmd_name = name
        cls._cmd_description = description
        cls._cmd_usage = usage
        cls._cmd_aliases = aliases or []

        # 添加 info 属性
        @property
        def info_prop(self):
            return CommandInfo(
                name=self._cmd_name,
                description=self._cmd_description,
                usage=self._cmd_usage,
                aliases=self._cmd_aliases,
            )

        @classmethod
        def get_info(cls):
            return CommandInfo(
                name=cls._cmd_name,
                description=cls._cmd_description,
                usage=cls._cmd_usage,
                aliases=cls._cmd_aliases,
            )

        cls.info = info_prop
        cls._get_info = get_info

        # 注册到注册中心
        CommandRegistry.register(cls)
        return cls

    return decorator
