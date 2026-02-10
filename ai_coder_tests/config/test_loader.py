import pytest
import tempfile
import os
from pathlib import Path

from ai_coder.config.loader import ConfigLoader, load_config
from ai_coder.config.settings import Config, ModelConfig


class TestConfigLoader:
    def setup_method(self):
        Config.reset()
    
    def teardown_method(self):
        Config.reset()
    
    def test_load_nonexistent_config(self):
        """测试加载不存在的配置文件"""
        config = ConfigLoader.load(project_path="/nonexistent/path")
        assert config == {}
    
    def test_merge_configs(self):
        """测试配置合并"""
        base = {
            "default_model": "openai/gpt-4o",
            "models": {
                "model1": {"provider": "openai", "model": "gpt-4"}
            }
        }
        override = {
            "default_model": "anthropic/claude",
            "models": {
                "model2": {"provider": "anthropic", "model": "claude-3"}
            }
        }
        
        result = ConfigLoader._merge_configs(base, override)
        
        assert result["default_model"] == "anthropic/claude"
        assert "model1" in result["models"]
        assert "model2" in result["models"]
    
    def test_load_yaml_file(self, tmp_path):
        """测试加载YAML文件"""
        config_file = tmp_path / "test_config.yaml"
        config_file.write_text("""
default_model: openai/gpt-4o
models:
  custom-model:
    provider: openai
    model: gpt-3.5-turbo
""")
        
        result = ConfigLoader._load_yaml_file(config_file)
        
        assert result["default_model"] == "openai/gpt-4o"
        assert "custom-model" in result["models"]
    
    def test_load_yaml_file_not_found(self):
        """测试加载不存在的YAML文件"""
        result = ConfigLoader._load_yaml_file(Path("/nonexistent/file.yaml"))
        assert result == {}
    
    def test_apply_to_config(self):
        """测试将配置应用到Config实例"""
        config = Config.get_instance()
        
        config_dict = {
            "default_model": "custom/default",
            "models": {
                "custom/model": {
                    "provider": "openai",
                    "model": "gpt-3.5-turbo",
                    "temperature": 0.5,
                    "max_tokens": 2048
                }
            },
            "agents": {
                "test-agent": {
                    "model": "custom/model"
                }
            },
            "api_keys": {
                "openai": "test-key"
            }
        }
        
        ConfigLoader.apply_to_config(config_dict)
        
        assert config.default_model == "custom/default"
        assert "custom/model" in config.list_models()
        assert config.agent_models.get("test-agent") == "custom/model"
        assert config.get_api_key("openai") == "test-key"
    
    def test_create_default_config(self):
        """测试创建默认配置内容"""
        config_content = ConfigLoader.create_default_config()
        
        assert "default_model" in config_content
        assert "models:" in config_content
        assert "agents:" in config_content
    
    def test_init_global_config(self, tmp_path, monkeypatch):
        """测试初始化全局配置"""
        # 使用临时目录
        monkeypatch.setattr(ConfigLoader, 'GLOBAL_CONFIG_DIR', tmp_path / ".ai-coder")
        monkeypatch.setattr(ConfigLoader, 'GLOBAL_CONFIG_FILE', tmp_path / ".ai-coder" / "config.yaml")
        
        ConfigLoader.init_global_config()
        
        assert (tmp_path / ".ai-coder" / "config.yaml").exists()
    
    def test_init_project_config(self, tmp_path):
        """测试初始化项目配置"""
        ConfigLoader.init_project_config(str(tmp_path))
        
        assert (tmp_path / ".ai-coder" / "config.yaml").exists()


class TestLoadConfig:
    def setup_method(self):
        Config.reset()
    
    def teardown_method(self):
        Config.reset()
    
    def test_load_config_without_project(self):
        """测试加载配置（无项目路径）"""
        config = load_config()
        
        assert isinstance(config, Config)
        # Default is now openrouter
        assert config.default_model == "openrouter/gpt-4o-mini"
    
    def test_load_config_with_project(self, tmp_path):
        """测试加载配置（有项目路径）"""
        # 创建项目级配置文件
        project_config_dir = tmp_path / ".ai-coder"
        project_config_dir.mkdir()
        config_file = project_config_dir / "config.yaml"
        config_file.write_text("""
default_model: custom/model
models:
  custom/model:
    provider: openai
    model: gpt-3.5-turbo
""")
        
        config = load_config(project_path=str(tmp_path))
        
        assert config.default_model == "custom/model"
        assert "custom/model" in config.list_models()


class TestConfigFileStructure:
    """测试配置文件结构"""
    
    def test_full_config_structure(self, tmp_path):
        """测试完整配置结构"""
        config_file = tmp_path / "config.yaml"
        config_file.write_text("""
# AI Coder Configuration
default_model: openai/gpt-4o

models:
  openai/gpt-4o:
    provider: openai
    model: gpt-4o
    temperature: 0.7
    max_tokens: 4096
  
  openai/gpt-4o-mini:
    provider: openai
    model: gpt-4o-mini
    temperature: 0.7
    max_tokens: 2048

agents:
  build:
    model: openai/gpt-4o
  explore:
    model: openai/gpt-4o-mini

api_keys:
  openai: sk-test123
""")
        
        result = ConfigLoader._load_yaml_file(config_file)
        
        assert result["default_model"] == "openai/gpt-4o"
        assert "models" in result
        assert "agents" in result
        assert "api_keys" in result
        assert result["api_keys"]["openai"] == "sk-test123"
