import asyncio
from typing import Dict, Any
from ai_coder.tools.base import BaseTool, ToolContext, ToolResult


class BashTool(BaseTool):
    """Bash shell execution tool"""
    
    name = "bash"
    description = "Execute a bash command in the specified directory. Use this when you need to perform system operations, run scripts, or execute shell commands."
    parameters = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The bash command to execute"
            },
            "description": {
                "type": "string",
                "description": "A brief description of what the command does (3-5 words)"
            },
            "timeout": {
                "type": "integer",
                "description": "Timeout in seconds (default: 60)",
                "default": 60
            }
        },
        "required": ["command"]
    }
    
    async def execute(
        self,
        params: Dict[str, Any],
        ctx: ToolContext
    ) -> ToolResult:
        command = params.get("command", "")
        description = params.get("description", "bash command")
        timeout = params.get("timeout", 60)
        
        if not command:
            return ToolResult(
                output="",
                title=description,
                error="No command provided"
            )
        
        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                process.kill()
                return ToolResult(
                    output="",
                    title=f"{description} (timeout)",
                    error=f"Command timed out after {timeout} seconds"
                )
            
            output = stdout.decode('utf-8', errors='replace')
            error_output = stderr.decode('utf-8', errors='replace')
            
            full_output = output
            if error_output:
                full_output += f"\n[stderr]:\n{error_output}"
            
            if process.returncode != 0:
                return ToolResult(
                    output=full_output,
                    title=description,
                    error=f"Exit code: {process.returncode}"
                )
            
            return ToolResult(
                output=full_output,
                title=description,
                metadata={
                    "exit_code": process.returncode,
                    "command": command
                }
            )
            
        except Exception as e:
            return ToolResult(
                output="",
                title=description,
                error=str(e)
            )
