from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
import os


@dataclass
class ModelConfig:
    """模型配置"""
    provider: str  # openai, anthropic
    model_id: str  # gpt-4o, claude-3-5-sonnet, etc
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 4096
    options: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentModelConfig:
    """Agent的模型配置"""
    provider: str
    model_id: str
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None


class Config:
    """全局配置管理"""
    
    _instance: Optional['Config'] = None
    
    # 默认模型配置 - OpenRouter 作为默认提供商
    DEFAULT_MODELS: Dict[str, ModelConfig] = {
        # OpenRouter 模型（默认）
        "openrouter/step-3.5-flash:free": ModelConfig(
            provider="openrouter",
            model_id="stepfun/step-3.5-flash:free",
            temperature=0.7,
            max_tokens=4096
        ),
        "openrouter/gpt-4o-mini": ModelConfig(
            provider="openrouter",
            model_id="openai/gpt-4o-mini",
            temperature=0.7,
            max_tokens=4096
        ),
        "openrouter/claude-4-5-sonnet": ModelConfig(
            provider="openrouter",
            model_id="anthropic/claude-4.5-sonnet",
            temperature=0.7,
            max_tokens=4096
        ),
        "openrouter/glm-4.5-air:free": ModelConfig(
            provider="openrouter",
            model_id="z-ai/glm-4.5-air:free",
            temperature=0.7,
            max_tokens=4096
        ),
        # 原生提供商（可选）
        "openai/gpt-4o": ModelConfig(
            provider="openai",
            model_id="gpt-4o",
            temperature=0.7,
            max_tokens=4096
        ),
        "openai/gpt-4o-mini": ModelConfig(
            provider="openai",
            model_id="gpt-4o-mini",
            temperature=0.7,
            max_tokens=4096
        ),
        "anthropic/claude-3-5-sonnet": ModelConfig(
            provider="anthropic",
            model_id="claude-3-5-sonnet-20241022",
            temperature=0.7,
            max_tokens=4096
        ),
    }
    
    # Agent默认模型映射 - 使用 OpenRouter
    DEFAULT_AGENT_MODELS: Dict[str, str] = {
        "plan": "openrouter/step-3.5-flash:free",
        "build": "openrouter/step-3.5-flash:free",
        "explore": "openrouter/step-3.5-flash:free",
        "general": "openrouter/step-3.5-flash:free"
    }
    
    def __init__(self):
        self.models: Dict[str, ModelConfig] = dict(self.DEFAULT_MODELS)
        self.agent_models: Dict[str, str] = dict(self.DEFAULT_AGENT_MODELS)
        self.default_model: str = "openrouter/gpt-4o-mini"  # 默认使用 OpenRouter
        self.api_keys: Dict[str, str] = {}
        
        # 从环境变量加载API密钥
        self._load_api_keys_from_env()
    
    def _load_api_keys_from_env(self):
        openrouter_key = os.getenv("OPENROUTER_API_KEY")
        if openrouter_key:
            self.api_keys["openrouter"] = openrouter_key
        openai_key = os.getenv("OPENAI_API_KEY")
        if openai_key:
            self.api_keys["openai"] = openai_key
        anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        if anthropic_key:
            self.api_keys["anthropic"] = anthropic_key
    
    @classmethod
    def get_instance(cls) -> 'Config':
        """获取单例实例"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    @classmethod
    def reset(cls):
        """重置配置（用于测试）"""
        cls._instance = None
    
    def get_model_config(self, model_ref: str) -> Optional[ModelConfig]:
        """获取模型配置"""
        if model_ref in self.models:
            config = self.models[model_ref]
            # 注入API密钥
            if config.provider in self.api_keys:
                config.api_key = self.api_keys[config.provider]
            return config
        return None
    
    def get_agent_model(self, agent_name: str) -> Optional[ModelConfig]:
        """获取Agent的模型配置"""
        model_ref = self.agent_models.get(agent_name, self.default_model)
        return self.get_model_config(model_ref)
    
    def set_agent_model(self, agent_name: str, model_ref: str) -> bool:
        """设置Agent使用的模型"""
        if model_ref in self.models:
            self.agent_models[agent_name] = model_ref
            return True
        return False
    
    def add_model(self, name: str, config: ModelConfig):
        """添加自定义模型配置"""
        self.models[name] = config
    
    def list_models(self) -> List[str]:
        """列出所有可用模型"""
        return list(self.models.keys())
    
    def list_agent_models(self) -> Dict[str, str]:
        """列出Agent模型映射"""
        return dict(self.agent_models)
    
    def set_api_key(self, provider: str, api_key: str):
        """设置API密钥"""
        self.api_keys[provider] = api_key
    
    def get_api_key(self, provider: str) -> Optional[str]:
        """获取API密钥"""
        return self.api_keys.get(provider)


def get_config() -> Config:
    """获取配置实例的便捷函数"""
    return Config.get_instance()
