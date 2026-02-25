from typing import Dict, Any
from ai_coder.tools.base import BaseTool, ToolContext, ToolResult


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
