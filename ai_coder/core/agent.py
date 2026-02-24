import os
from enum import Enum
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field

from ai_coder.permission.rules import PermissionRule, PermissionEvaluator, PermissionAction
from ai_coder.config.settings import Config


def load_tools_guide() -> str:
    """Load tools guide from file."""
    prompt_dir = os.path.join(os.path.dirname(__file__), "prompts")
    tools_file = os.path.join(prompt_dir, "tools.txt")
    
    if os.path.exists(tools_file):
        with open(tools_file, 'r', encoding='utf-8') as f:
            return f.read().strip()
    return ""


def load_prompt(agent_name: str) -> str:
    """Load agent prompt from file. Falls back to default if file not found."""
    prompt_dir = os.path.join(os.path.dirname(__file__), "prompts")
    prompt_file = os.path.join(prompt_dir, f"{agent_name}.txt")
    
    # Load tools guide
    tools_guide = load_tools_guide()
    
    if os.path.exists(prompt_file):
        with open(prompt_file, 'r', encoding='utf-8') as f:
            prompt = f.read().strip()
            # Append tools guide to prompt
            if tools_guide:
                prompt = f"{prompt}\n\n{tools_guide}"
            return prompt

    # Fallback prompts if files don't exist
    fallbacks = {
        "build": "You are a helpful AI coding assistant. Help users write, read, and edit code.",
        "explore": "You are a file search specialist. Help users find and explore code in the codebase.",
        "general": "You are a helpful AI assistant. Help users with various tasks.",
        "plan": "You are a planning expert. Help users create structured implementation plans.",
    }
    base_prompt = fallbacks.get(agent_name, "You are a helpful AI assistant.")
    # Append tools guide to fallback prompt
    if tools_guide:
        base_prompt = f"{base_prompt}\n\n{tools_guide}"
    return base_prompt


class AgentMode(str, Enum):
    PRIMARY = "primary"
    SUBAGENT = "subagent"
    ALL = "all"


@dataclass
class AgentInfo:
    name: str
    mode: AgentMode
    description: Optional[str] = None
    is_native: bool = False
    is_hidden: bool = False
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    color: Optional[str] = None
    permissions: List[PermissionRule] = field(default_factory=list)
    model: Optional[Dict[str, str]] = None
    system_prompt: Optional[str] = None
    max_steps: Optional[int] = None
    options: Dict[str, Any] = field(default_factory=dict)
    
    def get_model_config(self) -> Optional[Dict[str, str]]:
        """获取模型配置"""
        if self.model:
            return self.model
        # 从全局配置获取
        config = Config.get_instance()
        return config.get_agent_model(self.name)


class AgentManager:
    _agents: Dict[str, AgentInfo] = {}
    _initialized: bool = False
    
    @classmethod
    def _create_default_permissions(cls) -> List[PermissionRule]:
        defaults = PermissionEvaluator.from_config({
            "*": "allow",
            "question": "deny",
        })
        return defaults
    
    @classmethod
    def _create_build_agent(cls) -> AgentInfo:
        defaults = cls._create_default_permissions()
        overrides = PermissionEvaluator.from_config({
            "question": "allow",
        })
        
        # 从配置获取模型
        config = Config.get_instance()
        model_config = config.get_agent_model("build")
        
        model_dict = None
        if model_config:
            model_dict = {
                "provider": model_config.provider,
                "model": model_config.model_id,
                "temperature": str(model_config.temperature),
                "max_tokens": str(model_config.max_tokens),
            }
        
        return AgentInfo(
            name="build",
            mode=AgentMode.PRIMARY,
            is_native=True,
            permissions=PermissionEvaluator.merge(defaults, overrides),
            model=model_dict,
            system_prompt=load_prompt("build"),
        )
    
    @classmethod
    def _create_explore_agent(cls) -> AgentInfo:
        defaults = cls._create_default_permissions()
        overrides = PermissionEvaluator.from_config({
            "*": "deny",
            "grep": "allow",
            "glob": "allow",
            "read": "allow",
        })
        
        # 从配置获取模型
        config = Config.get_instance()
        model_config = config.get_agent_model("explore")
        
        model_dict = None
        if model_config:
            model_dict = {
                "provider": model_config.provider,
                "model": model_config.model_id,
                "temperature": str(model_config.temperature),
                "max_tokens": str(model_config.max_tokens),
            }
        
        return AgentInfo(
            name="explore",
            mode=AgentMode.SUBAGENT,
            is_native=True,
            description="Fast agent specialized for exploring codebases. Use this when you need to quickly find files by patterns, search code for keywords, or answer questions about the codebase.",
            permissions=PermissionEvaluator.merge(defaults, overrides),
            system_prompt=load_prompt("explore"),
            model=model_dict,
        )

    @classmethod
    def _create_general_agent(cls) -> AgentInfo:
        """Create a general-purpose agent for complex research tasks"""
        defaults = cls._create_default_permissions()
        overrides = PermissionEvaluator.from_config({
            "question": "deny",
        })

        config = Config.get_instance()
        model_config = config.get_agent_model("general")

        model_dict = None
        if model_config:
            model_dict = {
                "provider": model_config.provider,
                "model": model_config.model_id,
                "temperature": str(model_config.temperature),
                "max_tokens": str(model_config.max_tokens),
            }

        return AgentInfo(
            name="general",
            mode=AgentMode.SUBAGENT,
            is_native=True,
            description="General-purpose agent for researching complex questions and executing multi-step tasks. Use this agent to execute multiple units of work in parallel.",
            permissions=PermissionEvaluator.merge(defaults, overrides),
            system_prompt=load_prompt("general"),
            model=model_dict,
        )

    @classmethod
    def _create_plan_agent(cls) -> AgentInfo:
        """Create a planning agent for creating implementation plans"""
        defaults = cls._create_default_permissions()
        overrides = PermissionEvaluator.from_config({
            "question": "allow",
        })

        config = Config.get_instance()
        model_config = config.get_agent_model("plan")

        model_dict = None
        if model_config:
            model_dict = {
                "provider": model_config.provider,
                "model": model_config.model_id,
                "temperature": str(model_config.temperature),
                "max_tokens": str(model_config.max_tokens),
            }

        return AgentInfo(
            name="plan",
            mode=AgentMode.PRIMARY,
            is_native=True,
            description="Planning agent for creating detailed implementation plans and roadmaps",
            permissions=PermissionEvaluator.merge(defaults, overrides),
            system_prompt=load_prompt("plan"),
            model=model_dict,
        )

    @classmethod
    def initialize(cls) -> None:
        if cls._initialized:
            return
        
        cls._agents = {
            "build": cls._create_build_agent(),
            "explore": cls._create_explore_agent(),
            "general": cls._create_general_agent(),
            "plan": cls._create_plan_agent(),
        }
        cls._initialized = True
    
    @classmethod
    def reset(cls) -> None:
        cls._agents = {}
        cls._initialized = False
    
    @classmethod
    def get(cls, name: str) -> Optional[AgentInfo]:
        cls.initialize()
        return cls._agents.get(name)
    
    @classmethod
    def list(cls) -> List[AgentInfo]:
        cls.initialize()
        return list(cls._agents.values())
    
    @classmethod
    def list_names(cls) -> List[str]:
        cls.initialize()
        return list(cls._agents.keys())
    
    @classmethod
    def get_default(cls) -> str:
        cls.initialize()
        
        for name, agent in cls._agents.items():
            if agent.mode != AgentMode.SUBAGENT and not agent.is_hidden:
                return name
        
        raise ValueError("No primary visible agent found")
    
    @classmethod
    def register(cls, agent: AgentInfo) -> None:
        cls.initialize()
        cls._agents[agent.name] = agent
    
    @classmethod
    def unregister(cls, name: str) -> bool:
        cls.initialize()
        if name in cls._agents:
            del cls._agents[name]
            return True
        return False
    
    @classmethod
    def check_permission(
        cls,
        agent_name: str,
        tool: str,
        target: str
    ) -> PermissionAction:
        agent = cls.get(agent_name)
        if not agent:
            return PermissionAction.DENY
        
        return PermissionEvaluator.evaluate(tool, target, agent.permissions)
    
    @classmethod
    def update_permission(
        cls,
        agent_name: str,
        rules: List[PermissionRule]
    ) -> bool:
        agent = cls.get(agent_name)
        if not agent:
            return False
        
        agent.permissions = rules
        return True
    
    @classmethod
    def get_agent_model_info(cls, agent_name: str) -> Optional[Dict[str, str]]:
        """获取Agent的模型信息"""
        agent = cls.get(agent_name)
        if not agent:
            return None
        
        if agent.model:
            return agent.model
        
        # 从全局配置获取
        config = Config.get_instance()
        model_config = config.get_agent_model(agent_name)
        
        if model_config:
            return {
                "provider": model_config.provider,
                "model": model_config.model_id,
                "temperature": str(model_config.temperature),
                "max_tokens": str(model_config.max_tokens),
            }
        
        return None
