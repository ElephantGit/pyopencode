import pytest
import tempfile
import os
from datetime import datetime

from ai_coder.core.session_db import SessionDatabase, PersistentSessionStore
from ai_coder.core.session import Session, Message, MessageRole, MessagePart


class TestSessionDatabase:
    def setup_method(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test.db")
        self.db = SessionDatabase(self.db_path)
    
    def teardown_method(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_database_created(self):
        assert os.path.exists(self.db_path)
    
    def test_save_and_get_session(self):
        session = Session(
            id="test_1",
            title="Test Session",
            agent="build",
            model="gpt-4",
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        
        self.db.save_session(session)
        retrieved = self.db.get_session("test_1")
        
        assert retrieved is not None
        assert retrieved.id == "test_1"
        assert retrieved.title == "Test Session"
        assert retrieved.agent == "build"
    
    def test_get_nonexistent_session(self):
        result = self.db.get_session("nonexistent")
        assert result is None
    
    def test_list_sessions(self):
        # Create multiple sessions
        for i in range(3):
            session = Session(
                id=f"session_{i}",
                title=f"Session {i}",
                agent="build",
                created_at=datetime.now(),
                updated_at=datetime.now(),
            )
            self.db.save_session(session)
        
        sessions = self.db.list_sessions()
        assert len(sessions) == 3
    
    def test_delete_session(self):
        session = Session(
            id="to_delete",
            title="Delete Me",
            agent="build",
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        
        self.db.save_session(session)
        assert self.db.get_session("to_delete") is not None
        
        deleted = self.db.delete_session("to_delete")
        assert deleted is True
        assert self.db.get_session("to_delete") is None
    
    def test_save_and_get_message(self):
        # First create a session
        session = Session(
            id="msg_test",
            title="Message Test",
            agent="build",
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        self.db.save_session(session)
        
        # Create a message
        message = Message(
            id="msg_1",
            session_id="msg_test",
            role=MessageRole.USER,
            parts=[MessagePart(type="text", content="Hello")],
            created_at=datetime.now(),
        )
        
        self.db.save_message(message)
        messages = self.db.get_messages("msg_test")
        
        assert len(messages) == 1
        assert messages[0].id == "msg_1"
        assert messages[0].role == MessageRole.USER
        assert len(messages[0].parts) == 1
        assert messages[0].parts[0].content == "Hello"
    
    def test_message_count(self):
        # Create session and messages
        session = Session(
            id="count_test",
            title="Count Test",
            agent="build",
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        self.db.save_session(session)
        
        for i in range(5):
            message = Message(
                id=f"msg_{i}",
                session_id="count_test",
                role=MessageRole.USER,
                parts=[MessagePart(type="text", content=f"Message {i}")],
                created_at=datetime.now(),
            )
            self.db.save_message(message)
        
        count = self.db.get_message_count("count_test")
        assert count == 5


class TestPersistentSessionStore:
    def setup_method(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "store.db")
        PersistentSessionStore._initialized = False
        PersistentSessionStore._db = None
    
    def teardown_method(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        PersistentSessionStore._initialized = False
        PersistentSessionStore._db = None
    
    def test_initialize(self):
        PersistentSessionStore.initialize(self.db_path)
        assert PersistentSessionStore._initialized is True
        assert os.path.exists(self.db_path)
    
    def test_create_session(self):
        PersistentSessionStore.initialize(self.db_path)
        session = PersistentSessionStore.create_session(agent="explore")
        
        assert session.id.startswith("session_")
        assert session.agent == "explore"
        
        # Verify it was saved
        retrieved = PersistentSessionStore.get_session(session.id)
        assert retrieved is not None
        assert retrieved.id == session.id
    
    def test_list_sessions(self):
        PersistentSessionStore.initialize(self.db_path)
        
        # Create multiple sessions
        sessions = []
        for _ in range(3):
            sessions.append(PersistentSessionStore.create_session())
        
        listed = PersistentSessionStore.list_sessions()
        assert len(listed) == 3
    
    def test_add_and_get_messages(self):
        PersistentSessionStore.initialize(self.db_path)
        
        session = PersistentSessionStore.create_session()
        
        message = Message(
            id="test_msg",
            session_id=session.id,
            role=MessageRole.ASSISTANT,
            parts=[MessagePart(type="text", content="Test response")],
            agent="build",
            created_at=datetime.now(),
        )
        
        PersistentSessionStore.add_message(session.id, message)
        messages = PersistentSessionStore.get_messages(session.id)
        
        assert len(messages) == 1
        assert messages[0].parts[0].content == "Test response"
    
    def test_delete_session(self):
        PersistentSessionStore.initialize(self.db_path)
        
        session = PersistentSessionStore.create_session()
        session_id = session.id
        
        # Add a message
        message = Message(
            id="msg",
            session_id=session_id,
            role=MessageRole.USER,
            parts=[MessagePart(type="text", content="Hi")],
            created_at=datetime.now(),
        )
        PersistentSessionStore.add_message(session_id, message)
        
        # Delete session
        deleted = PersistentSessionStore.delete_session(session_id)
        assert deleted is True
        
        # Verify deleted
        assert PersistentSessionStore.get_session(session_id) is None
        assert PersistentSessionStore.get_messages(session_id) == []
    
    def test_get_stats(self):
        PersistentSessionStore.initialize(self.db_path)
        
        # Create sessions and messages
        for _ in range(2):
            session = PersistentSessionStore.create_session()
            for _ in range(3):
                message = Message(
                    id=f"msg_{datetime.now().timestamp()}",
                    session_id=session.id,
                    role=MessageRole.USER,
                    parts=[MessagePart(type="text", content="Test")],
                    created_at=datetime.now(),
                )
                PersistentSessionStore.add_message(session.id, message)
        
        stats = PersistentSessionStore.get_stats()
        assert stats["session_count"] == 2
        assert stats["message_count"] == 6
        assert stats["db_path"] == self.db_path
    
    def test_clear(self):
        PersistentSessionStore.initialize(self.db_path)
        
        # Create sessions
        for _ in range(3):
            PersistentSessionStore.create_session()
        
        assert len(PersistentSessionStore.list_sessions()) == 3
        
        PersistentSessionStore.clear()
        
        assert len(PersistentSessionStore.list_sessions()) == 0
