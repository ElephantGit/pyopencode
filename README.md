# AI Coder

An AI-powered coding assistant with a beautiful TUI interface, built with Textual.

## Features

- **Multi-Agent System**: build (primary), explore (subagent), and more
- **Permission Control**: Fine-grained tool permission management
- **Tool System**: bash, read, edit, task (subagent invocation)
- **TUI Interface**: Beautiful terminal interface built with Textual
- **Multi-LLM Support**: OpenAI, Anthropic Claude, and more

## Quick Start

### Installation

```bash
# From PyPI
pip install ai-coder

# From source
pip install .
```

### Basic Usage

```bash
# Show help
ai-coder --help

# List available agents
ai-coder agent-list

# Start interactive session
ai-coder run

# Use specific agent
ai-coder run --agent explore
```

### TUI Controls

- `Ctrl+Q`: Quit
- `Ctrl+N`: New Session
- `Ctrl+D`: Delete Session

**Commands:**
- Type directly: Send message
- `@explore`: Switch to explore agent
- `@build`: Switch back to build agent

## Configuration

### Environment Variables

```bash
# OpenAI
export OPENAI_API_KEY="your-openai-key"

# Anthropic
export ANTHROPIC_API_KEY="your-anthropic-key"

# OpenRouter
export OPENROUTER_API_KEY="your-openrouter-key"
```

### Configuration File

AI Coder supports YAML configuration:

```yaml
# ~/.ai-coder/config.yaml
default_model: openai/gpt-4o

models:
  openai/gpt-4o:
    provider: openai
    model: gpt-4o
    temperature: 0.7
    max_tokens: 4096

agents:
  build:
    model: openai/gpt-4o
  explore:
    model: openai/gpt-4o-mini
```
## Development

```bash
# Clone the repository
git clone https://github.com/yourusername/ai-coder.git
cd ai-coder

# Install in development mode
pip install -e ".[dev]"

# Run tests
pytest ai_coder_tests/ -v

# Build package
python -m build

# Publish to PyPI
twine upload dist/*
```

## License

MIT License - see [LICENSE](LICENSE) for details.
