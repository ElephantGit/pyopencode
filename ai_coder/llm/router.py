from typing import Optional, Dict, Any

from ai_coder.llm.provider import BaseProvider
from ai_coder.llm.openai import OpenAIProvider, MockOpenAIProvider
from ai_coder.llm.anthropic import AnthropicProvider, MockAnthropicProvider
from ai_coder.llm.openrouter import OpenRouterProvider, MockOpenRouterProvider
from ai_coder.config.settings import Config, ModelConfig


class LLMRouter:
    """LLM Provider路由器"""
    
    # Default provider is now openrouter
    DEFAULT_PROVIDER = "openrouter"
    
    _providers: Dict[str, Any] = {
        "openrouter": OpenRouterProvider,
        "openai": OpenAIProvider,
        "anthropic": AnthropicProvider,
    }
    
    _mock_providers: Dict[str, Any] = {
        "openrouter": MockOpenRouterProvider,
        "openai": MockOpenAIProvider,
        "anthropic": MockAnthropicProvider,
    }
    
    @classmethod
    def create_provider(
        cls,
        model_config: ModelConfig,
        use_mock: bool = False
    ) -> Optional[BaseProvider]:
        """根据模型配置创建提供商实例"""
        
        if use_mock:
            provider_class = cls._mock_providers.get(model_config.provider)
        else:
            provider_class = cls._providers.get(model_config.provider)
        
        if not provider_class:
            return None
        
        return provider_class(
            api_key=model_config.api_key,
            model=model_config.model_id,
            base_url=model_config.base_url
        )
    
    @classmethod
    def create_provider_for_agent(
        cls,
        agent_name: str,
        use_mock: bool = False
    ) -> Optional[BaseProvider]:
        """为指定Agent创建提供商"""
        # 先检查agent是否存在
        from ai_coder.core.agent import AgentManager
        agent = AgentManager.get(agent_name)
        if not agent:
            return None
        
        config = Config.get_instance()
        model_config = config.get_agent_model(agent_name)
        
        if not model_config:
            return None
        
        return cls.create_provider(model_config, use_mock)
    
    @classmethod
    def get_agent_model_info(cls, agent_name: str) -> Optional[Dict[str, str]]:
        """获取Agent模型信息"""
        # 先检查agent是否存在
        from ai_coder.core.agent import AgentManager
        agent = AgentManager.get(agent_name)
        if not agent:
            return None
        
        config = Config.get_instance()
        model_config = config.get_agent_model(agent_name)
        
        if not model_config:
            return None
        
        return {
            "provider": model_config.provider,
            "model": model_config.model_id,
            "temperature": str(model_config.temperature),
            "max_tokens": str(model_config.max_tokens),
        }
    
    @classmethod
    def list_supported_providers(cls) -> list:
        """列出支持的提供商"""
        return list(cls._providers.keys())
