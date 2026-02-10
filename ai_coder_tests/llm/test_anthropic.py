import pytest
from ai_coder.llm.anthropic import AnthropicProvider, MockAnthropicProvider
from ai_coder.llm.provider import StreamEventType, ToolDefinition


class TestAnthropicProvider:
    def test_create_provider(self):
        provider = AnthropicProvider(
            api_key="test-key",
            model="claude-3-5-sonnet-20241022"
        )
        
        assert provider.api_key == "test-key"
        assert provider.model == "claude-3-5-sonnet-20241022"
        assert provider.base_url == "https://api.anthropic.com"
    
    def test_create_provider_with_custom_url(self):
        provider = AnthropicProvider(
            api_key="test-key",
            model="claude-3-opus-20240229",
            base_url="https://custom.anthropic.com"
        )
        
        assert provider.base_url == "https://custom.anthropic.com"
    
    def test_format_messages_simple(self):
        provider = AnthropicProvider()
        
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"}
        ]
        
        formatted = provider.format_messages(messages)
        
        assert len(formatted) == 2
        assert formatted[0]["role"] == "user"
        assert formatted[0]["content"] == "Hello"
        assert formatted[1]["role"] == "assistant"
    
    def test_format_messages_skips_system(self):
        provider = AnthropicProvider()
        
        messages = [
            {"role": "system", "content": "System prompt"},
            {"role": "user", "content": "Hello"}
        ]
        
        formatted = provider.format_messages(messages)
        
        assert len(formatted) == 1
        assert formatted[0]["role"] == "user"
    
    def test_format_messages_tool_role(self):
        provider = AnthropicProvider()
        
        messages = [
            {"role": "assistant", "content": "I'll help"},
            {"role": "tool", "content": "result", "tool_call_id": "call_123"}
        ]
        
        formatted = provider.format_messages(messages)
        
        assert len(formatted) == 2
        assert formatted[1]["role"] == "user"
        assert formatted[1]["content"][0]["type"] == "tool_result"
        assert formatted[1]["content"][0]["tool_use_id"] == "call_123"
    
    def test_format_tools(self):
        provider = AnthropicProvider()
        
        tools = [
            ToolDefinition(
                name="bash",
                description="Execute bash command",
                parameters={
                    "type": "object",
                    "properties": {
                        "command": {"type": "string"}
                    }
                }
            )
        ]
        
        formatted = provider.format_tools(tools)
        
        assert len(formatted) == 1
        assert formatted[0]["name"] == "bash"
        assert formatted[0]["description"] == "Execute bash command"
        assert "input_schema" in formatted[0]


class TestMockAnthropicProvider:
    @pytest.mark.asyncio
    async def test_mock_stream(self):
        provider = MockAnthropicProvider()
        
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
    async def test_mock_text_content(self):
        provider = MockAnthropicProvider()
        
        text_events = []
        async for event in provider.stream([{"role": "user", "content": "Hello"}]):
            if event.type == StreamEventType.TEXT_DELTA:
                text_events.append(event.data.get("text", ""))
        
        full_text = "".join(text_events)
        assert "Hello from Claude" in full_text
    
    def test_mock_format_messages(self):
        provider = MockAnthropicProvider()
        
        messages = [
            {"role": "system", "content": "Ignore this"},
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi"}
        ]
        
        formatted = provider.format_messages(messages)
        
        assert len(formatted) == 2
        assert formatted[0]["role"] == "user"
        assert formatted[1]["role"] == "assistant"
    
    def test_mock_format_tools(self):
        provider = MockAnthropicProvider()
        
        tools = [
            ToolDefinition(name="test", description="Test tool", parameters={})
        ]
        
        formatted = provider.format_tools(tools)
        
        assert formatted == []
