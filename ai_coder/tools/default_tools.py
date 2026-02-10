import asyncio
import fnmatch
import os
import re
from typing import Dict, Any, List, Optional
import shlex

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


class ReadTool(BaseTool):
    """File reading tool"""
    
    name = "read"
    description = "Read the contents of a file. Use this when you need to examine the contents of a file."
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "The path to the file to read"
            },
            "offset": {
                "type": "integer",
                "description": "Line offset to start reading from (0-based)",
                "default": 0
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of lines to read",
                "default": 100
            }
        },
        "required": ["path"]
    }
    
    async def execute(
        self,
        params: Dict[str, Any],
        ctx: ToolContext
    ) -> ToolResult:
        path = params.get("path", "")
        offset = params.get("offset", 0)
        limit = params.get("limit", 100)
        
        try:
            with open(path, 'r', encoding='utf-8', errors='replace') as f:
                lines = f.readlines()
                
                start = offset
                end = min(offset + limit, len(lines))
                selected_lines = lines[start:end]
                
                content = ''.join(selected_lines)
                
                return ToolResult(
                    output=content,
                    title=f"Read {path}",
                    metadata={
                        "path": path,
                        "total_lines": len(lines),
                        "start_line": start,
                        "end_line": end
                    }
                )
                
        except FileNotFoundError:
            return ToolResult(
                output="",
                title=f"Read {path}",
                error=f"File not found: {path}"
            )
        except Exception as e:
            return ToolResult(
                output="",
                title=f"Read {path}",
                error=str(e)
            )


class EditTool(BaseTool):
    """File editing tool"""
    
    name = "edit"
    description = "Edit a file by replacing specific text. Use this when you need to modify file contents."
    parameters = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "The path to the file to edit"
            },
            "old_string": {
                "type": "string",
                "description": "The text to replace"
            },
            "new_string": {
                "type": "string",
                "description": "The replacement text"
            }
        },
        "required": ["path", "old_string", "new_string"]
    }
    
    async def execute(
        self,
        params: Dict[str, Any],
        ctx: ToolContext
    ) -> ToolResult:
        path = params.get("path", "")
        old_string = params.get("old_string", "")
        new_string = params.get("new_string", "")
        
        try:
            with open(path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
            
            if old_string not in content:
                return ToolResult(
                    output="",
                    title=f"Edit {path}",
                    error="Old string not found in file"
                )
            
            new_content = content.replace(old_string, new_string, 1)
            
            with open(path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            
            return ToolResult(
                output=f"Successfully edited {path}",
                title=f"Edit {path}",
                metadata={
                    "path": path,
                    "replacements": 1
                }
            )
            
        except FileNotFoundError:
            return ToolResult(
                output="",
                title=f"Edit {path}",
                error=f"File not found: {path}"
            )
        except Exception as e:
            return ToolResult(
                output="",
                title=f"Edit {path}",
                error=str(e)
            )


class TaskTool(BaseTool):
    """Task delegation tool - for subagent invocation"""
    
    name = "task"
    description = "Launch a subagent to handle a specific task. Use this when you need to delegate work to a specialized agent."
    parameters = {
        "type": "object",
        "properties": {
            "subagent_type": {
                "type": "string",
                "description": "The type of agent to use (e.g., 'explore', 'general')"
            },
            "description": {
                "type": "string",
                "description": "Brief description of the task (3-5 words)"
            },
            "prompt": {
                "type": "string",
                "description": "Detailed instructions for the subagent"
            }
        },
        "required": ["subagent_type", "description", "prompt"]
    }
    
    async def execute(
        self,
        params: Dict[str, Any],
        ctx: ToolContext
    ) -> ToolResult:
        subagent_type = params.get("subagent_type", "")
        description = params.get("description", "")
        prompt = params.get("prompt", "")
        
        from ai_coder.core.agent import AgentManager
        
        agent = AgentManager.get(subagent_type)
        if not agent:
            available = AgentManager.list_names()
            return ToolResult(
                output="",
                title=description,
                error=f"Unknown agent '{subagent_type}'. Available: {', '.join(available)}"
            )
        
        if agent.mode.value == "primary":
            return ToolResult(
                output="",
                title=description,
                error=f"Cannot use primary agent '{subagent_type}' as subagent"
            )
        
        return ToolResult(
            output=f"Task delegated to @{subagent_type} agent:\n{prompt}",
            title=f"@{subagent_type}: {description}",
            metadata={
                "subagent": subagent_type,
                "task": description
            }
        )


class GlobTool(BaseTool):
    """File pattern matching tool"""
    
    name = "glob"
    description = "Fast file pattern matching tool. Find files matching a pattern. Supports glob patterns like '**/*.py' or 'src/**/*.ts'. Returns matching file paths sorted by modification time."
    parameters = {
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Glob pattern to match files (e.g., '**/*.py', 'src/**/*.ts')"
            },
            "path": {
                "type": "string",
                "description": "Base directory to search in (default: current directory)",
                "default": "."
            }
        },
        "required": ["pattern"]
    }
    
    async def execute(
        self,
        params: Dict[str, Any],
        ctx: ToolContext
    ) -> ToolResult:
        pattern = params.get("pattern", "")
        base_path = params.get("path", ".")
        
        if not pattern:
            return ToolResult(
                output="",
                title="glob",
                error="No pattern provided"
            )
        
        try:
            matches = []
            
            # Handle recursive patterns with **
            if "**" in pattern:
                # Convert **/pattern to walk directories
                parts = pattern.split("**")
                prefix = parts[0].rstrip("/") if parts[0] else "."
                suffix = parts[1].lstrip("/") if len(parts) > 1 else ""
                
                search_path = os.path.join(base_path, prefix) if prefix != "." else base_path
                
                for root, dirs, files in os.walk(search_path):
                    for filename in files:
                        if fnmatch.fnmatch(filename, suffix) or fnmatch.fnmatch(filename, pattern):
                            full_path = os.path.join(root, filename)
                            rel_path = os.path.relpath(full_path, base_path)
                            matches.append((rel_path, os.path.getmtime(full_path)))
            else:
                # Simple pattern without ** - only search in the specified directory
                search_path = base_path
                try:
                    for filename in os.listdir(search_path):
                        full_path = os.path.join(search_path, filename)
                        if os.path.isfile(full_path) and fnmatch.fnmatch(filename, pattern):
                            rel_path = os.path.relpath(full_path, base_path)
                            matches.append((rel_path, os.path.getmtime(full_path)))
                except OSError:
                    pass
            
            # Sort by modification time (newest first)
            matches.sort(key=lambda x: x[1], reverse=True)
            
            # Format output
            if matches:
                output_lines = [f"Found {len(matches)} file(s) matching '{pattern}':"]
                output_lines.extend([path for path, _ in matches])
            else:
                output_lines = [f"No files found matching pattern: {pattern}"]
            
            return ToolResult(
                output="\n".join(output_lines),
                title=f"glob: {pattern}",
                metadata={
                    "pattern": pattern,
                    "match_count": len(matches),
                    "matches": [path for path, _ in matches]
                }
            )
            
        except Exception as e:
            return ToolResult(
                output="",
                title="glob",
                error=str(e)
            )


class WriteTool(BaseTool):
    """File creation tool"""
    
    name = "write"
    description = "Create a new file with the specified content. Use this when you need to create a new file from scratch."
    parameters = {
        "type": "object",
        "properties": {
            "filePath": {
                "type": "string",
                "description": "The path to the file to create"
            },
            "content": {
                "type": "string",
                "description": "The content to write to the file"
            }
        },
        "required": ["filePath", "content"]
    }
    
    async def execute(
        self,
        params: Dict[str, Any],
        ctx: ToolContext
    ) -> ToolResult:
        filePath = params.get("filePath", "")
        content = params.get("content", "")
        
        if not filePath:
            return ToolResult(
                output="",
                title="Write file",
                error="No file path provided"
            )
        
        try:
            # Ensure parent directory exists
            parent_dir = os.path.dirname(filePath)
            if parent_dir and not os.path.exists(parent_dir):
                os.makedirs(parent_dir, exist_ok=True)
            
            with open(filePath, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return ToolResult(
                output=f"Successfully created file: {filePath}",
                title=f"Write {filePath}",
                metadata={
                    "path": filePath,
                    "content_length": len(content),
                    "lines": content.count('\n') + 1 if content else 0
                }
            )
            
        except PermissionError:
            return ToolResult(
                output="",
                title=f"Write {filePath}",
                error=f"Permission denied: {filePath}"
            )
        except Exception as e:
            return ToolResult(
                output="",
                title=f"Write {filePath}",
                error=str(e)
            )


class GrepTool(BaseTool):
    """Content search tool with regex support"""
    
    name = "grep"
    description = "Fast content search tool. Search file contents using regular expressions. Returns file paths with matches sorted by modification time."
    parameters = {
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Regular expression pattern to search for"
            },
            "path": {
                "type": "string",
                "description": "Base directory to search in (default: current directory)",
                "default": "."
            },
            "include": {
                "type": "string",
                "description": "File pattern to include (e.g., '*.py', '*.ts')",
                "default": "*"
            }
        },
        "required": ["pattern"]
    }
    
    async def execute(
        self,
        params: Dict[str, Any],
        ctx: ToolContext
    ) -> ToolResult:
        pattern = params.get("pattern", "")
        base_path = params.get("path", ".")
        include_pattern = params.get("include", "*")
        
        if not pattern:
            return ToolResult(
                output="",
                title="grep",
                error="No pattern provided"
            )
        
        try:
            regex = re.compile(pattern, re.MULTILINE)
        except re.error as e:
            return ToolResult(
                output="",
                title="grep",
                error=f"Invalid regex pattern: {e}"
            )
        
        try:
            matches = []
            MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB limit
            MAX_MATCHES = 100  # Limit total matches
            
            for root, dirs, files in os.walk(base_path):
                # Skip hidden directories
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                
                for filename in files:
                    if not fnmatch.fnmatch(filename, include_pattern):
                        continue
                    
                    if filename.startswith("."):
                        continue
                    
                    file_path = os.path.join(root, filename)
                    
                    # Check file size
                    try:
                        file_size = os.path.getsize(file_path)
                        if file_size > MAX_FILE_SIZE:
                            continue
                    except OSError:
                        continue
                    
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                            content = f.read()
                            
                            if regex.search(content):
                                rel_path = os.path.relpath(file_path, base_path)
                                mtime = os.path.getmtime(file_path)
                                matches.append((rel_path, mtime))
                                
                                if len(matches) >= MAX_MATCHES:
                                    break
                                    
                    except (IOError, OSError, UnicodeDecodeError):
                        continue
                
                if len(matches) >= MAX_MATCHES:
                    break
            
            # Sort by modification time (newest first)
            matches.sort(key=lambda x: x[1], reverse=True)
            
            # Format output
            if matches:
                output_lines = [f"Found {len(matches)} file(s) containing '{pattern}':"]
                output_lines.extend([path for path, _ in matches])
            else:
                output_lines = [f"No files found containing pattern: {pattern}"]
            
            return ToolResult(
                output="\n".join(output_lines),
                title=f"grep: {pattern}",
                metadata={
                    "pattern": pattern,
                    "include": include_pattern,
                    "match_count": len(matches),
                    "matches": [path for path, _ in matches]
                }
            )
            
        except Exception as e:
            return ToolResult(
                output="",
                title="grep",
                error=str(e)
            )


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