import pytest
from ai_coder.core.agent import AgentManager, AgentInfo, AgentMode
from ai_coder.permission.rules import PermissionRule, PermissionAction, PermissionEvaluator


class TestAgentInfo:
    def test_create_agent(self):
        agent = AgentInfo(
            name="test",
            mode=AgentMode.PRIMARY,
            description="Test agent",
        )
        
        assert agent.name == "test"
        assert agent.mode == AgentMode.PRIMARY
        assert agent.description == "Test agent"
        assert agent.is_native is False
        assert agent.is_hidden is False
    
    def test_create_agent_with_permissions(self):
        rules = [PermissionRule("read", "*", PermissionAction.ALLOW)]
        agent = AgentInfo(
            name="test",
            mode=AgentMode.SUBAGENT,
            permissions=rules,
        )
        
        assert len(agent.permissions) == 1
        assert agent.permissions[0].tool == "read"


class TestAgentManager:
    def setup_method(self):
        AgentManager.reset()
    
    def teardown_method(self):
        AgentManager.reset()
    
    def test_initialize_creates_default_agents(self):
        AgentManager.initialize()
        
        agents = AgentManager.list()
        names = AgentManager.list_names()
        
        assert len(agents) == 4
        assert "build" in names
        assert "explore" in names
        assert "general" in names
        assert "plan" in names
    
    def test_get_existing_agent(self):
        AgentManager.initialize()
        
        agent = AgentManager.get("build")
        
        assert agent is not None
        assert agent.name == "build"
        assert agent.mode == AgentMode.PRIMARY
        assert agent.is_native is True
    
    def test_get_nonexistent_agent(self):
        AgentManager.initialize()
        
        agent = AgentManager.get("nonexistent")
        
        assert agent is None
    
    def test_list_returns_all_agents(self):
        AgentManager.initialize()
        
        agents = AgentManager.list()
        
        assert len(agents) == 4
    
    def test_list_names(self):
        AgentManager.initialize()
        
        names = AgentManager.list_names()
        
        assert "build" in names
        assert "explore" in names
    
    def test_get_default_returns_primary(self):
        AgentManager.initialize()
        
        default = AgentManager.get_default()
        
        assert default == "build"
    
    def test_get_default_with_no_agents(self):
        AgentManager.reset()
        AgentManager._initialized = True
        AgentManager._agents = {}
        
        with pytest.raises(ValueError, match="No primary visible agent found"):
            AgentManager.get_default()
    
    def test_register_new_agent(self):
        AgentManager.initialize()
        
        new_agent = AgentInfo(
            name="custom",
            mode=AgentMode.SUBAGENT,
        )
        AgentManager.register(new_agent)
        
        assert AgentManager.get("custom") == new_agent
        assert len(AgentManager.list()) == 5
    
    def test_unregister_existing_agent(self):
        AgentManager.initialize()
        
        result = AgentManager.unregister("explore")
        
        assert result is True
        assert AgentManager.get("explore") is None
        assert len(AgentManager.list()) == 3
    
    def test_unregister_nonexistent_agent(self):
        AgentManager.initialize()
        
        result = AgentManager.unregister("nonexistent")
        
        assert result is False
    
    def test_check_permission_allow(self):
        AgentManager.initialize()
        
        result = AgentManager.check_permission("build", "read", "file.txt")
        
        assert result == PermissionAction.ALLOW
    
    def test_check_permission_deny(self):
        AgentManager.initialize()
        
        result = AgentManager.check_permission("explore", "edit", "file.txt")
        
        assert result == PermissionAction.DENY
    
    def test_check_permission_nonexistent_agent(self):
        result = AgentManager.check_permission("nonexistent", "read", "file.txt")
        
        assert result == PermissionAction.DENY
    
    def test_update_permission(self):
        AgentManager.initialize()
        
        new_rules = [PermissionRule("edit", "*", PermissionAction.ALLOW)]
        result = AgentManager.update_permission("build", new_rules)
        
        assert result is True
        agent = AgentManager.get("build")
        assert agent.permissions == new_rules
    
    def test_update_permission_nonexistent_agent(self):
        new_rules = [PermissionRule("edit", "*", PermissionAction.ALLOW)]
        result = AgentManager.update_permission("nonexistent", new_rules)
        
        assert result is False


class TestBuildAgent:
    def setup_method(self):
        AgentManager.reset()
    
    def test_build_agent_mode(self):
        agent = AgentManager.get("build")
        
        assert agent.mode == AgentMode.PRIMARY
    
    def test_build_agent_permissions(self):
        agent = AgentManager.get("build")
        
        read_result = PermissionEvaluator.evaluate("read", "file.py", agent.permissions)
        assert read_result == PermissionAction.ALLOW
        
        question_result = PermissionEvaluator.evaluate("question", "*", agent.permissions)
        assert question_result == PermissionAction.ALLOW


class TestExploreAgent:
    def setup_method(self):
        AgentManager.reset()
    
    def test_explore_agent_mode(self):
        agent = AgentManager.get("explore")
        
        assert agent.mode == AgentMode.SUBAGENT
    
    def test_explore_agent_has_description(self):
        agent = AgentManager.get("explore")
        
        assert agent.description is not None
        assert "exploring" in agent.description.lower()
    
    def test_explore_agent_permissions(self):
        agent = AgentManager.get("explore")
        
        grep_result = PermissionEvaluator.evaluate("grep", "*", agent.permissions)
        assert grep_result == PermissionAction.ALLOW
        
        edit_result = PermissionEvaluator.evaluate("edit", "file.py", agent.permissions)
        assert edit_result == PermissionAction.DENY
    
    def test_explore_agent_has_system_prompt(self):
        agent = AgentManager.get("explore")
        
        assert agent.system_prompt is not None
