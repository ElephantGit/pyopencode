from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Dict, Any
from enum import Enum


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


@dataclass
class MessagePart:
    type: str
    content: str
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class Message:
    id: str
    session_id: str
    role: MessageRole
    parts: List[MessagePart]
    agent: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    tokens: int = 0
    cost: float = 0.0


@dataclass
class Session:
    id: str
    title: Optional[str] = None
    agent: str = "build"
    model: str = "default"
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)


class InMemorySessionStore:
    """In-memory session store for testing and fallback"""
    def __init__(self):
        _sessions: Dict[str, Session] = {}
        _messages: Dict[str, List[Message]] = {}
        _counter: int = 0

    @classmethod
    def create_session(cls, agent: str = "build") -> Session:
        cls._counter += 1
        session_id = f"session_{cls._counter}"
        session = Session(
            id=session_id,
            agent=agent,
            title=f"New Session {cls._counter}",
        )
        cls._sessions[session_id] = session
        cls._messages[session_id] = []
        return session

    @classmethod
    def get_session(cls, session_id: str) -> Optional[Session]:
        return cls._sessions.get(session_id)

    @classmethod
    def list_sessions(cls) -> List[Session]:
        return list(cls._sessions.values())

    @classmethod
    def add_message(cls, session_id: str, message: Message) -> None:
        if session_id not in cls._messages:
            cls._messages[session_id] = []
        cls._messages[session_id].append(message)

        session = cls._sessions.get(session_id)
        if session:
            session.updated_at = datetime.now()

    @classmethod
    def get_messages(cls, session_id: str) -> List[Message]:
        return cls._messages.get(session_id, [])

    @classmethod
    def clear(cls) -> None:
        cls._sessions.clear()
        cls._messages.clear()
        cls._counter = 0

    @classmethod
    def save_session(cls, session: Session) -> None:
        """保存会话（内存存储无需额外操作）"""
        cls._sessions[session.id] = session


# Try to import persistent store, fallback to in-memory if not available
try:
    from ai_coder.core.session_db import PersistentSessionStore
    SessionStore = PersistentSessionStore
except ImportError:
    SessionStore = InMemorySessionStore
