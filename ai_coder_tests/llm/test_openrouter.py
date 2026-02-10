import pytest
from ai_coder.llm.openrouter import OpenRouterProvider, MockOpenRouterProvider
from ai_coder.llm.provider import StreamEventType, ToolDefinition


class TestOpenRouterProvider:
    def test_create_provider(self):
        provider = OpenRouterProvider(
            api_key="test-key",
            model="openai/gpt-4o"
        )
        
        assert provider.api_key == "test-key"
        assert provider.model == "openai/gpt-4o"
        assert provider.base_url == "https://openrouter.ai/api/v1"
        assert provider.provider_id == "openai"
    
    def test_create_provider_custom_url(self):
        provider = OpenRouterProvider(
            api_key="test-key",
            model="anthropic/claude-3.5-sonnet",
            base_url="https://custom.openrouter.ai/api/v1"
        )
        
        assert provider.base_url == "https://custom.openrouter.ai/api/v1"
        assert provider.provider_id == "anthropic"
    
    def test_format_messages(self):
        provider = OpenRouterProvider()
        
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"}
        ]
        
        formatted = provider.format_messages(messages)
        
        assert len(formatted) == 2
        assert formatted[0]["role"] == "user"
        assert formatted[0]["content"] == "Hello"
    
    def test_format_tools(self):
        provider = OpenRouterProvider()
        
        tools = [
            ToolDefinition(
                name="bash",
                description="Execute bash command",
                parameters={"type": "object", "properties": {}}
            )
        ]
        
        formatted = provider.format_tools(tools)
        
        assert len(formatted) == 1
        assert formatted[0]["type"] == "function"
        assert formatted[0]["function"]["name"] == "bash"


class TestMockOpenRouterProvider:
    @pytest.mark.asyncio
    async def test_mock_stream(self):
        provider = MockOpenRouterProvider(model="openai/gpt-4o")
        
        events = []
        async for event in provider.stream([{"role": "user", "content": "Hello"}]):
            events.append(event)
        
        event_types = [e.type for e in events]
        
        assert StreamEventType.STEP_START in event_types
        assert StreamEventType.TEXT_START in event_types
        assert StreamEventType.TEXT_DELTA in event_types
        assert StreamEventType.TEXT_END in event_types
        assert StreamEventType.STEP_END in event_types
    
    @pytest.mark.asyncio
    async def test_mock_includes_model_name(self):
        provider = MockOpenRouterProvider(model="anthropic/claude-3-opus")
        
        text_events = []
        async for event in provider.stream([{"role": "user", "content": "Hello"}]):
            if event.type == StreamEventType.TEXT_DELTA:
                text_events.append(event.data.get("text", ""))
        
        full_text = "".join(text_events)
        assert "claude-3-opus" in full_text
        assert "OpenRouter" in full_text
