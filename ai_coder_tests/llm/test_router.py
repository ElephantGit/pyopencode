import pytest
from ai_coder.llm.router import LLMRouter
from ai_coder.config.settings import Config, ModelConfig
from ai_coder.llm.openai import MockOpenAIProvider
from ai_coder.llm.anthropic import MockAnthropicProvider


class TestLLMRouter:
    def setup_method(self):
        Config.reset()
    
    def teardown_method(self):
        Config.reset()
    
    def test_list_supported_providers(self):
        providers = LLMRouter.list_supported_providers()
        
        assert "openrouter" in providers
        assert "openai" in providers
        assert "anthropic" in providers
    
    def test_create_provider_openai(self):
        config = Config.get_instance()
        model_config = config.get_model_config("openai/gpt-4o")
        
        provider = LLMRouter.create_provider(model_config, use_mock=True)
        
        assert provider is not None
        assert isinstance(provider, MockOpenAIProvider)
    
    def test_create_provider_anthropic(self):
        config = Config.get_instance()
        model_config = config.get_model_config("anthropic/claude-3-5-sonnet")
        
        provider = LLMRouter.create_provider(model_config, use_mock=True)
        
        assert provider is not None
        assert isinstance(provider, MockAnthropicProvider)
    
    def test_create_provider_for_agent_build(self):
        from ai_coder.core.agent import AgentManager
        AgentManager.reset()
        AgentManager.initialize()
        
        provider = LLMRouter.create_provider_for_agent("build", use_mock=True)
        info = LLMRouter.get_agent_model_info("build")
        
        assert provider is not None
        assert info is not None
        assert info["provider"] == "openrouter"
        assert info["model"] == "openai/gpt-4o"
    
    def test_create_provider_for_agent_explore(self):
        from ai_coder.core.agent import AgentManager
        AgentManager.reset()
        AgentManager.initialize()
        
        provider = LLMRouter.create_provider_for_agent("explore", use_mock=True)
        info = LLMRouter.get_agent_model_info("explore")
        
        assert provider is not None
        assert info is not None
        assert info["provider"] == "openrouter"
        assert info["model"] == "openai/gpt-4o-mini"
    
    def test_create_provider_for_nonexistent_agent(self):
        provider = LLMRouter.create_provider_for_agent("nonexistent", use_mock=True)
        
        assert provider is None
    
    def test_get_agent_model_info(self):
        from ai_coder.core.agent import AgentManager
        AgentManager.reset()
        AgentManager.initialize()
        
        info = LLMRouter.get_agent_model_info("build")
        
        assert info is not None
        assert "provider" in info
        assert "model" in info
        assert "temperature" in info
        assert "max_tokens" in info
    
    def test_model_info_matches_config(self):
        from ai_coder.core.agent import AgentManager
        AgentManager.reset()
        AgentManager.initialize()
        
        config = Config.get_instance()
        model_config = config.get_agent_model("build")
        info = LLMRouter.get_agent_model_info("build")
        
        assert info["provider"] == model_config.provider
        assert info["model"] == model_config.model_id
        assert info["temperature"] == str(model_config.temperature)
