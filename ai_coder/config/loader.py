import os
import yaml
from typing import Dict, Any, Optional
from pathlib import Path

from ai_coder.config.settings import Config, ModelConfig


class ConfigLoader:
    """配置文件加载器"""
    
    # 全局配置路径
    GLOBAL_CONFIG_DIR = Path.home() / ".ai-coder"
    GLOBAL_CONFIG_FILE = GLOBAL_CONFIG_DIR / "config.yaml"
    
    # 项目级配置路径
    PROJECT_CONFIG_DIR = ".ai-coder"
    PROJECT_CONFIG_FILE = "config.yaml"
    
    @classmethod
    def load(cls, project_path: Optional[str] = None) -> Dict[str, Any]:
        """
        加载配置文件
        
        加载顺序（后面的覆盖前面的）：
        1. 全局默认配置
        2. 全局配置文件 (~/.ai-coder/config.yaml)
        3. 项目级配置文件 (./.ai-coder/config.yaml)
        
        Args:
            project_path: 项目路径，如果提供则加载项目级配置
            
        Returns:
            合并后的配置字典
        """
        config = {}
        
        # 1. 加载全局配置
        global_config = cls._load_global_config()
        config = cls._merge_configs(config, global_config)
        
        # 2. 加载项目级配置（如果提供了项目路径）
        if project_path:
            project_config = cls._load_project_config(project_path)
            config = cls._merge_configs(config, project_config)
        
        return config
    
    @classmethod
    def _load_global_config(cls) -> Dict[str, Any]:
        """加载全局配置文件"""
        if cls.GLOBAL_CONFIG_FILE.exists():
            return cls._load_yaml_file(cls.GLOBAL_CONFIG_FILE)
        return {}
    
    @classmethod
    def _load_project_config(cls, project_path: str) -> Dict[str, Any]:
        """加载项目级配置文件"""
        project_config_path = Path(project_path) / cls.PROJECT_CONFIG_DIR / cls.PROJECT_CONFIG_FILE
        if project_config_path.exists():
            return cls._load_yaml_file(project_config_path)
        return {}
    
    @classmethod
    def _load_yaml_file(cls, path: Path) -> Dict[str, Any]:
        """加载YAML文件"""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        except Exception as e:
            print(f"Warning: Failed to load config from {path}: {e}")
            return {}
    
    @classmethod
    def _merge_configs(cls, base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        """深度合并两个字典"""
        result = base.copy()
        
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = cls._merge_configs(result[key], value)
            else:
                result[key] = value
        
        return result
    
    @classmethod
    def apply_to_config(cls, config_dict: Dict[str, Any]) -> None:
        """将配置字典应用到Config实例"""
        config = Config.get_instance()
        
        # 应用默认模型
        if "default_model" in config_dict:
            config.default_model = config_dict["default_model"]
        
        # 应用模型配置
        if "models" in config_dict:
            for name, model_data in config_dict["models"].items():
                model_config = ModelConfig(
                    provider=model_data.get("provider", "openai"),
                    model_id=model_data.get("model", "gpt-4o"),
                    api_key=model_data.get("api_key"),
                    base_url=model_data.get("base_url"),
                    temperature=model_data.get("temperature", 0.7),
                    max_tokens=model_data.get("max_tokens", 4096),
                )
                config.add_model(name, model_config)
        
        # 应用Agent模型映射
        if "agents" in config_dict:
            for agent_name, agent_data in config_dict["agents"].items():
                if isinstance(agent_data, dict) and "model" in agent_data:
                    config.set_agent_model(agent_name, agent_data["model"])
        
        # 应用API密钥
        if "api_keys" in config_dict:
            for provider, key in config_dict["api_keys"].items():
                config.set_api_key(provider, key)
    
    @classmethod
    def create_default_config(cls) -> str:
        """创建默认配置文件内容"""
        return """# AI Coder 配置文件
# 可以放在 ~/.ai-coder/config.yaml (全局) 或 ./.ai-coder/config.yaml (项目级)

# 默认模型
default_model: openai/gpt-4o

# 自定义模型配置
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
    max_tokens: 4096
  
  anthropic/claude-3-5-sonnet:
    provider: anthropic
    model: claude-3-5-sonnet-20241022
    temperature: 0.7
    max_tokens: 4096

# Agent 模型映射
agents:
  build:
    model: openai/gpt-4o
  explore:
    model: openai/gpt-4o-mini

# API 密钥 (也可以从环境变量读取)
# api_keys:
#   openai: sk-...
#   anthropic: sk-ant-...
"""
    
    @classmethod
    def init_global_config(cls) -> None:
        """初始化全局配置目录和文件"""
        cls.GLOBAL_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        
        if not cls.GLOBAL_CONFIG_FILE.exists():
            with open(cls.GLOBAL_CONFIG_FILE, 'w', encoding='utf-8') as f:
                f.write(cls.create_default_config())
            print(f"Created default config at {cls.GLOBAL_CONFIG_FILE}")
    
    @classmethod
    def init_project_config(cls, project_path: str) -> None:
        """初始化项目级配置"""
        project_config_dir = Path(project_path) / cls.PROJECT_CONFIG_DIR
        project_config_dir.mkdir(parents=True, exist_ok=True)
        
        project_config_file = project_config_dir / cls.PROJECT_CONFIG_FILE
        if not project_config_file.exists():
            with open(project_config_file, 'w', encoding='utf-8') as f:
                f.write(cls.create_default_config())
            print(f"Created default config at {project_config_file}")


def load_config(project_path: Optional[str] = None) -> Config:
    """
    加载配置并应用到Config实例
    
    Args:
        project_path: 项目路径，如果提供则加载项目级配置
        
    Returns:
        配置实例
    """
    # 加载配置文件
    config_dict = ConfigLoader.load(project_path)
    
    # 应用到Config实例
    ConfigLoader.apply_to_config(config_dict)
    
    return Config.get_instance()
