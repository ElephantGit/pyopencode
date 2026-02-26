import os
from typing import Dict, Any
from ai_coder.tools.base import BaseTool, ToolContext, ToolResult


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
