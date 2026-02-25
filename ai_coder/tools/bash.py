import asyncio
import os
import subprocess
import shlex
from typing import Any, Optional

from ai_coder.tools.base import BaseTool, ToolContext, ToolResult


# 元数据最大长度（防止输出过大）
MAX_METADATA_LENGTH = 30000

# 默认超时时间（毫秒）
DEFAULT_TIMEOUT_MS = 2 * 60 * 1000  # 2分钟


class BashTool(BaseTool):
    """Bash shell execution tool - 重写版，参考 opencode-dev 实现"""

    name: str = "bash"
    description: str = """Execute a bash command in the specified directory. Use this when you need to perform system operations, run scripts, or execute shell commands.

Parameters:
- command: The bash command to execute
- description: A brief description of what the command does (3-5 words)
- workdir: The working directory to run the command in (defaults to current directory)
- timeout: Optional timeout in milliseconds"""

    parameters: dict = {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "The bash command to execute"},
            "description": {
                "type": "string",
                "description": "A brief description of what the command does (3-5 words). Examples:\n- ls: Lists files in current directory\n- git status: Shows working tree status\n- npm install: Installs package dependencies\n- mkdir foo: Creates directory 'foo'",
            },
            "workdir": {
                "type": "string",
                "description": "The working directory to run the command in. Defaults to current directory. Use this instead of 'cd' commands.",
            },
            "timeout": {
                "type": "number",
                "description": "Optional timeout in milliseconds (defaults to 120000ms)",
            },
        },
        "required": ["command"],
    }

    # 需要解析路径的命令及其参数位置
    PATH_COMMANDS: dict = {
        "cd": [1],  # cd <path>
        "rm": slice(1, None),  # rm <paths...>
        "cp": [1, 2],  # cp <src> <dst>
        "mv": [1, 2],  # mv <src> <dst>
        "mkdir": [1],  # mkdir <path>
        "touch": [1],  # touch <path>
        "chmod": slice(1, None),  # chmod <mode> <paths...>
        "chown": slice(1, None),  # chown <owner> <paths...>
        "cat": slice(1, None),  # cat <paths...>
    }

    async def execute(self, params: dict[str, Any], ctx: ToolContext) -> ToolResult:
        command = params.get("command", "")
        description = params.get("description", "bash command")
        workdir = params.get("workdir")
        timeout_ms = params.get("timeout", DEFAULT_TIMEOUT_MS)

        if not command:
            return ToolResult(output="", title=description, error="No command provided")

        # 验证超时值
        if timeout_ms is not None and timeout_ms < 0:
            return ToolResult(
                output="",
                title=description,
                error=f"Invalid timeout value: {timeout_ms}. Timeout must be a positive number.",
            )

        # 确定工作目录
        cwd = workdir or os.getcwd()

        # 解析命令提取路径信息（用于权限检查）
        directories, patterns = self._parse_command(command, cwd)

        # 请求外部目录权限
        if directories:
            await self._request_permission(
                ctx,
                permission="external_directory",
                patterns=[os.path.join(d, "*") for d in directories],
                metadata={"directories": list(directories)},
            )

        # 请求 bash 命令权限
        if patterns:
            await self._request_permission(
                ctx,
                permission="bash",
                patterns=list(patterns),
                metadata={"command": command, "patterns": list(patterns)},
            )

        # 检查是否被中止
        if ctx.is_aborted():
            return ToolResult(
                output="",
                title=description,
                error="Command aborted by user",
                metadata={"aborted": True},
            )

        # 执行命令
        return await self._execute_command(
            command=command,
            cwd=cwd,
            timeout_ms=timeout_ms,
            description=description,
            ctx=ctx,
        )

    def _parse_command(self, command: str, cwd: str) -> tuple[set[str], set[str]]:
        """解析命令，提取涉及的目录和命令模式"""
        directories: set[str] = set()
        patterns: set[str] = set()

        try:
            # 使用 shlex 分割命令（保留引号内的内容）
            parts = shlex.split(command)
        except ValueError:
            # 如果解析失败，尝试简单分割
            parts = command.split()

        if not parts:
            return directories, patterns

        cmd = parts[0]

        # 检查是否是路径操作命令
        if cmd in self.PATH_COMMANDS:
            indices = self.PATH_COMMANDS[cmd]

            # 获取需要检查的参数
            if isinstance(indices, slice):
                args = parts[indices]
            else:
                args = [parts[i] for i in indices if i < len(parts)]

            for arg in args:
                # 跳过选项参数（以 - 开头）
                if arg.startswith("-"):
                    continue
                # 跳过 chmod 的模式参数
                if cmd == "chmod" and arg.startswith(("+", "-", "=")):
                    continue

                # 解析路径
                resolved = self._resolve_path(arg, cwd)
                if resolved:
                    # 检查是否在项目目录外
                    if not self._is_in_project(resolved):
                        parent = (
                            os.path.dirname(resolved)
                            if os.path.isfile(resolved)
                            else resolved
                        )
                        directories.add(parent)

            # 非 cd 命令添加到模式
            if cmd != "cd":
                patterns.add(command)
        else:
            # 其他命令也添加到模式
            patterns.add(command)

        return directories, patterns

    def _resolve_path(self, path: str, cwd: str) -> Optional[str]:
        """解析路径为绝对路径"""
        try:
            if os.path.isabs(path):
                return os.path.normpath(path)
            return os.path.normpath(os.path.join(cwd, path))
        except (ValueError, OSError):
            return None

    def _is_in_project(self, path: str) -> bool:
        """检查路径是否在当前项目目录内"""
        try:
            # 获取当前工作目录
            project_dir = os.getcwd()
            # 解析路径
            path = os.path.normpath(path)
            # 检查是否是项目目录的子目录
            return path.startswith(project_dir)
        except (ValueError, OSError):
            return False

    async def _request_permission(
        self,
        ctx: ToolContext,
        permission: str,
        patterns: list[str],
        metadata: dict[str, Any],
    ) -> None:
        """请求权限"""
        if hasattr(ctx, "ask"):
            try:
                # 构建权限请求消息
                perm_request = (
                    f"Permission: {permission}\nPatterns: {', '.join(patterns)}"
                )
                await ctx.ask(perm_request)
            except Exception:
                # 如果权限请求失败，继续执行
                pass

    async def _execute_command(
        self,
        command: str,
        cwd: str,
        timeout_ms: int,
        description: str,
        ctx: ToolContext,
    ) -> ToolResult:
        """执行命令"""
        timed_out = False
        aborted = False

        try:
            # 使用 subprocess 执行
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                env=self._get_env(),
            )

            # 设置超时
            timeout_seconds = timeout_ms / 1000

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(), timeout=timeout_seconds
                )
            except asyncio.TimeoutError:
                timed_out = True
                # 尝试杀死进程树
                self._kill_process_tree(process.pid)
                return ToolResult(
                    output="",
                    title=f"{description} (timeout)",
                    error=f"Command timed out after {timeout_ms}ms",
                    metadata={
                        "timed_out": True,
                        "exit_code": -1,
                        "command": command,
                        "timeout_ms": timeout_ms,
                    },
                )

            # 解码输出
            output = stdout.decode("utf-8", errors="replace")
            error_output = stderr.decode("utf-8", errors="replace")

            # 检查是否被中止
            if ctx.is_aborted():
                aborted = True
                # 如果进程还在运行，杀死它
                if process.returncode is None:
                    self._kill_process_tree(process.pid)

            # 构建完整输出
            full_output = output
            if error_output:
                full_output += f"\n[stderr]:\n{error_output}"

            # 截断输出（用于元数据，防止过大）
            truncated_output = full_output
            metadata_truncated = False
            if len(full_output) > MAX_METADATA_LENGTH:
                truncated_output = (
                    full_output[:MAX_METADATA_LENGTH] + "\n\n...(output truncated)"
                )
                metadata_truncated = True

            # 检查退出码
            if process.returncode != 0 and not timed_out:
                return ToolResult(
                    output=full_output,
                    title=description,
                    error=f"Exit code: {process.returncode}",
                    metadata={
                        "exit_code": process.returncode,
                        "command": command,
                        "output": truncated_output,
                        "description": description,
                        "metadata_truncated": metadata_truncated,
                    },
                )

            # 构建元数据
            result_metadata = {
                "exit_code": process.returncode,
                "command": command,
                "output": truncated_output,
                "description": description,
                "metadata_truncated": metadata_truncated,
            }

            # 添加额外信息
            extra_info: list[str] = []
            if timed_out:
                extra_info.append(
                    f"bash tool terminated command after exceeding timeout {timeout_ms}ms"
                )
            if aborted:
                extra_info.append("User aborted the command")

            if extra_info:
                full_output += (
                    "\n\n<bash_metadata>\n"
                    + "\n".join(extra_info)
                    + "\n</bash_metadata>"
                )

            return ToolResult(
                output=full_output, title=description, metadata=result_metadata
            )

        except Exception as e:
            return ToolResult(
                output="",
                title=description,
                error=str(e),
                metadata={"command": command},
            )

    def _get_env(self) -> dict[str, str]:
        """获取环境变量"""
        return os.environ.copy()

    def _kill_process_tree(self, pid: int) -> None:
        """杀死进程树"""
        try:
            # 使用 ps 命令找到所有子进程
            try:
                result = subprocess.run(
                    ["pgrep", "-P", str(pid)], capture_output=True, text=True
                )
                children = result.stdout.strip().split("\n")

                # 递归杀死子进程
                for child in children:
                    if child:
                        try:
                            self._kill_process_tree(int(child))
                        except (ValueError, ProcessLookupError):
                            pass
            except FileNotFoundError:
                # 如果 pgrep 不可用，直接尝试杀死主进程
                pass

            # 杀死主进程
            try:
                os.kill(pid, 9)
            except ProcessLookupError:
                pass
        except Exception:
            pass


# 注册工具
def register():
    """注册 bash 工具"""
    tool = BashTool()
    from ai_coder.tools.base import ToolRegistry

    ToolRegistry.register(tool)
