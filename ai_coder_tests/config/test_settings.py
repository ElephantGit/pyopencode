import pytest
import os
from ai_coder.config.settings import Config, ModelConfig, get_config


class TestModelConfig:
    def test_create_model_config(self):
        config = ModelConfig(
            provider="openai",
            model_id="gpt-4o",
            temperature=0.5,
            max_tokens=2048
        )
        
        assert config.provider == "openai"
        assert config.model_id == "gpt-4o"
        assert config.temperature == 0.5
        assert config.max_tokens == 2048
    
    def test_model_config_defaults(self):
        config = ModelConfig(
            provider="anthropic",
            model_id="claude-3"
        )
        
        assert config.temperature == 0.7  # default
        assert config.max_tokens == 4096  # default
        assert config.api_key is None
        assert config.base_url is None


class TestConfig:
    def setup_method(self):
        Config.reset()
    
    def teardown_method(self):
        Config.reset()
    
    def test_singleton(self):
        config1 = Config.get_instance()
        config2 = Config.get_instance()
        
        assert config1 is config2
    
    def test_default_models(self):
        config = Config.get_instance()
        
        models = config.list_models()
        assert "openai/gpt-4o" in models
        assert "openai/gpt-4o-mini" in models
        assert "anthropic/claude-3-5-sonnet" in models
    
    def test_get_model_config(self):
        config = Config.get_instance()
        
        model_config = config.get_model_config("openai/gpt-4o")
        
        assert model_config is not None
        assert model_config.provider == "openai"
        assert model_config.model_id == "gpt-4o"
    
    def test_get_nonexistent_model(self):
        config = Config.get_instance()
        
        result = config.get_model_config("nonexistent/model")
        
        assert result is None
    
    def test_default_agent_models(self):
        config = Config.get_instance()
        
        agent_models = config.list_agent_models()
        
        # Default is now openrouter
        assert agent_models["build"] == "openrouter/gpt-4o"
        assert agent_models["explore"] == "openrouter/gpt-4o-mini"
    
    def test_get_agent_model(self):
        config = Config.get_instance()
        
        model_config = config.get_agent_model("build")
        
        assert model_config is not None
        # Default is now openrouter
        assert model_config.provider == "openrouter"
        assert model_config.model_id == "openai/gpt-4o"
    
    def test_set_agent_model(self):
        config = Config.get_instance()
        
        result = config.set_agent_model("build", "anthropic/claude-3-5-sonnet")
        
        assert result is True
        assert config.agent_models["build"] == "anthropic/claude-3-5-sonnet"
    
    def test_set_agent_model_invalid(self):
        config = Config.get_instance()
        
        result = config.set_agent_model("build", "nonexistent/model")
        
        assert result is False
    
    def test_add_custom_model(self):
        config = Config.get_instance()
        
        custom_model = ModelConfig(
            provider="openai",
            model_id="gpt-3.5-turbo",
            temperature=0.5
        )
        config.add_model("custom/gpt-3.5", custom_model)
        
        assert "custom/gpt-3.5" in config.list_models()
        
        retrieved = config.get_model_config("custom/gpt-3.5")
        assert retrieved.model_id == "gpt-3.5-turbo"
    
    def test_api_key_management(self):
        config = Config.get_instance()
        
        config.set_api_key("openai", "test-key-123")
        
        assert config.get_api_key("openai") == "test-key-123"
    
    def test_get_config_convenience(self):
        config = get_config()
        
        assert config is Config.get_instance()


class TestConfigWithEnvVars:
    def setup_method(self):
        Config.reset()
        # Store original env vars
        self.orig_openai = os.environ.get("OPENAI_API_KEY")
        self.orig_anthropic = os.environ.get("ANTHROPIC_API_KEY")
    
    def teardown_method(self):
        Config.reset()
        # Restore original env vars
        if self.orig_openai is not None:
            os.environ["OPENAI_API_KEY"] = self.orig_openai
        elif "OPENAI_API_KEY" in os.environ:
            del os.environ["OPENAI_API_KEY"]
            
        if self.orig_anthropic is not None:
            os.environ["ANTHROPIC_API_KEY"] = self.orig_anthropic
        elif "ANTHROPIC_API_KEY" in os.environ:
            del os.environ["ANTHROPIC_API_KEY"]
    
    def test_load_api_keys_from_env(self):
        os.environ["OPENAI_API_KEY"] = "env-openai-key"
        os.environ["ANTHROPIC_API_KEY"] = "env-anthropic-key"
        
        config = Config.get_instance()
        
        assert config.get_api_key("openai") == "env-openai-key"
        assert config.get_api_key("anthropic") == "env-anthropic-key"
    
    def test_api_key_injected_to_model_config(self):
        os.environ["OPENAI_API_KEY"] = "test-api-key"
        Config.reset()  # Reset to reload env vars
        
        config = Config.get_instance()
        model_config = config.get_model_config("openai/gpt-4o")
        
        assert model_config.api_key == "test-api-key"
