import pytest
from ai_coder.core.session import SessionStore, Session, Message, MessageRole, MessagePart


class TestSessionStore:
    def setup_method(self):
        SessionStore.clear()
    
    def teardown_method(self):
        SessionStore.clear()
    
    def test_create_session(self):
        session = SessionStore.create_session(agent="build")
        
        assert session.id is not None
        assert session.agent == "build"
        assert session.title is not None
    
    def test_get_session(self):
        session = SessionStore.create_session()
        retrieved = SessionStore.get_session(session.id)
        
        assert retrieved == session
    
    def test_get_nonexistent_session(self):
        result = SessionStore.get_session("nonexistent")
        
        assert result is None
    
    def test_list_sessions(self):
        session1 = SessionStore.create_session()
        session2 = SessionStore.create_session()
        
        sessions = SessionStore.list_sessions()
        
        assert len(sessions) == 2
        assert session1 in sessions
        assert session2 in sessions
    
    def test_add_message(self):
        session = SessionStore.create_session()
        message = Message(
            id="msg_1",
            session_id=session.id,
            role=MessageRole.USER,
            parts=[MessagePart(type="text", content="Hello")],
        )
        
        SessionStore.add_message(session.id, message)
        messages = SessionStore.get_messages(session.id)
        
        assert len(messages) == 1
        assert messages[0] == message
    
    def test_get_messages_empty(self):
        messages = SessionStore.get_messages("nonexistent")
        
        assert messages == []
    
    def test_clear(self):
        SessionStore.create_session()
        SessionStore.clear()
        
        assert SessionStore.list_sessions() == []


class TestMessage:
    def test_create_message(self):
        message = Message(
            id="msg_1",
            session_id="session_1",
            role=MessageRole.USER,
            parts=[MessagePart(type="text", content="Hello")],
        )
        
        assert message.id == "msg_1"
        assert message.session_id == "session_1"
        assert message.role == MessageRole.USER
        assert len(message.parts) == 1
    
    def test_message_with_agent(self):
        message = Message(
            id="msg_1",
            session_id="session_1",
            role=MessageRole.ASSISTANT,
            agent="build",
            parts=[MessagePart(type="text", content="Hi")],
        )
        
        assert message.agent == "build"


class TestMessageRole:
    def test_role_values(self):
        assert MessageRole.USER.value == "user"
        assert MessageRole.ASSISTANT.value == "assistant"
        assert MessageRole.SYSTEM.value == "system"
        assert MessageRole.TOOL.value == "tool"
