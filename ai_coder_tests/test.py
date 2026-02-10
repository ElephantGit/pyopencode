from ai_coder.core.agent import AgentManager
from ai_coder.permission.rules import PermissionAction

# 初始化
AgentManager.initialize()

# 检查权限
action = AgentManager.check_permission("build", "bash", "*")
print(f"bash: {action}")  # allow

action = AgentManager.check_permission("explore", "edit", "*")
print(f"edit: {action}")  # deny

# 列出代理
for agent in AgentManager.list():
    print(f"- {agent.name}: {agent.mode.value}")
