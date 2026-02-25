from typing import Dict, Any
from ai_coder.tools.base import BaseTool, ToolContext, ToolResult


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
