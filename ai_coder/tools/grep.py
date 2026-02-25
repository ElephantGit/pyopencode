import re
import fnmatch
from typing import Dict, Any
from ai_coder.tools.base import BaseTool, ToolContext, ToolResult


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
