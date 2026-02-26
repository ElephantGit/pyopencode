import os
import fnmatch
from typing import Dict, Any
from ai_coder.tools.base import BaseTool, ToolContext, ToolResult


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
