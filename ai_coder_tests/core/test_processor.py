import pytest
import asyncio
import time
from datetime import datetime, timedelta

from ai_coder.core.processor import SessionProcessor, DoomLoopDetector, ToolCallRecord
from ai_coder.core.session import SessionStore, MessageRole
from ai_coder.core.agent import AgentManager
from ai_coder.tools.default_tools import register_default_tools
from ai_coder.llm.provider import StreamEventType


class TestSessionProcessor:
    def setup_method(self):
        AgentManager.reset()
        AgentManager.initialize()
        SessionStore.clear()
        register_default_tools()
    
    def teardown_method(self):
        AgentManager.reset()
        SessionStore.clear()
    
    def test_create_processor(self):
        session = SessionStore.create_session(agent="build")
        processor = SessionProcessor(session.id)
        
        assert processor.session_id == session.id
        assert not processor.abort_event.is_set()
    
    @pytest.mark.asyncio
    async def test_process_user_message(self):
        import pdb;pdb.set_trace()
        session = SessionStore.create_session(agent="build")
        processor = SessionProcessor(session.id)
        
        events = []
        async for event in processor.process_user_message("Hello"):
            events.append(event)
        
        # 检查有文本事件
        text_events = [e for e in events if e.type == StreamEventType.TEXT_DELTA]
        assert len(text_events) > 0
        
        # 检查消息被保存
        messages = SessionStore.get_messages(session.id)
        assert len(messages) == 2  # user + assistant
        assert messages[0].role == MessageRole.USER
        assert messages[1].role == MessageRole.ASSISTANT
    
    @pytest.mark.asyncio
    async def test_process_with_agent_switch(self):
        session = SessionStore.create_session(agent="build")
        processor = SessionProcessor(session.id)
        
        # 切换到 explore agent
        events = []
        async for event in processor.process_user_message("Hello", agent_name="explore"):
            events.append(event)
        
        # 检查会话agent被更新（需要从store重新获取以获取最新值）
        updated_session = SessionStore.get_session(session.id)
        assert updated_session.agent == "explore"
    
    @pytest.mark.asyncio
    async def test_process_nonexistent_session(self):
        processor = SessionProcessor("nonexistent")
        
        events = []
        async for event in processor.process_user_message("Hello"):
            events.append(event)
        
        # 应该返回错误事件
        error_events = [e for e in events if e.type == StreamEventType.ERROR]
        assert len(error_events) == 1
        assert "not found" in error_events[0].data.get("error", "").lower()
    
    @pytest.mark.asyncio
    async def test_process_nonexistent_agent(self):
        session = SessionStore.create_session(agent="nonexistent")
        processor = SessionProcessor(session.id)
        
        events = []
        async for event in processor.process_user_message("Hello"):
            events.append(event)
        
        # 应该返回错误事件
        error_events = [e for e in events if e.type == StreamEventType.ERROR]
        assert len(error_events) == 1
    
    @pytest.mark.asyncio
    async def test_abort_processing(self):
        session = SessionStore.create_session(agent="build")
        processor = SessionProcessor(session.id)
        
        # 立即中止
        processor.abort()
        
        events = []
        async for event in processor.process_user_message("Hello"):
            events.append(event)
        
        # 应该收到中止错误
        error_events = [e for e in events if e.type == StreamEventType.ERROR]
        assert len(error_events) == 1
        assert "aborted" in error_events[0].data.get("error", "").lower()
    
    def test_build_message_history(self):
        session = SessionStore.create_session(agent="build")
        processor = SessionProcessor(session.id)
        
        # 添加一些消息
        from ai_coder.core.session import Message, MessagePart
        SessionStore.add_message(session.id, Message(
            id="1", session_id=session.id, role=MessageRole.USER,
            parts=[MessagePart(type="text", content="Hello")]
        ))
        SessionStore.add_message(session.id, Message(
            id="2", session_id=session.id, role=MessageRole.ASSISTANT,
            parts=[MessagePart(type="text", content="Hi")]
        ))
        
        messages = processor._build_message_history()
        
        assert len(messages) == 2
        assert messages[0]["role"] == "user"
        assert messages[0]["content"] == "Hello"
        assert messages[1]["role"] == "assistant"
        assert messages[1]["content"] == "Hi"
    
    def test_get_available_tools_build(self):
        session = SessionStore.create_session(agent="build")
        processor = SessionProcessor(session.id)
        
        tools = processor._get_available_tools("build")
        
        # build agent 应该有所有工具
        tool_names = [t.name for t in tools]
        assert "bash" in tool_names
        assert "read" in tool_names
        assert "edit" in tool_names
        assert "task" in tool_names
    
    def test_get_available_tools_explore(self):
        session = SessionStore.create_session(agent="explore")
        processor = SessionProcessor(session.id)
        
        tools = processor._get_available_tools("explore")
        
        # explore agent 只有部分工具
        tool_names = [t.name for t in tools]
        assert "read" in tool_names
        assert "bash" not in tool_names  # 被拒绝
        assert "edit" not in tool_names  # 被拒绝
