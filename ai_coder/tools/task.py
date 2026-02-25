from typing import Dict, Any
from ai_coder.tools.base import BaseTool, ToolContext, ToolResult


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
