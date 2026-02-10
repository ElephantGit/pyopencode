import json
import os
import sqlite3
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path

from ai_coder.core.session import Session, Message, MessageRole, MessagePart


class SessionDatabase:
    """SQLite database for session persistence"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._ensure_db()
    
    def _ensure_db(self):
        """Create database and tables if they don't exist"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            # Enable foreign key support
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    agent TEXT NOT NULL DEFAULT 'build',
                    model TEXT NOT NULL DEFAULT 'default',
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    parts TEXT NOT NULL,
                    agent TEXT,
                    created_at TIMESTAMP NOT NULL,
                    tokens INTEGER DEFAULT 0,
                    cost REAL DEFAULT 0.0,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                )
            """)
            
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_messages_session 
                ON messages(session_id, created_at)
            """)
            
            conn.commit()
    
    def save_session(self, session: Session) -> None:
        """Save or update a session"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO sessions 
                (id, title, agent, model, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session.id,
                    session.title,
                    session.agent,
                    session.model,
                    session.created_at.isoformat(),
                    session.updated_at.isoformat(),
                )
            )
            conn.commit()
    
    def get_session(self, session_id: str) -> Optional[Session]:
        """Get a session by ID"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM sessions WHERE id = ?",
                (session_id,)
            )
            row = cursor.fetchone()
            
            if row:
                return Session(
                    id=row["id"],
                    title=row["title"],
                    agent=row["agent"],
                    model=row["model"],
                    created_at=datetime.fromisoformat(row["created_at"]),
                    updated_at=datetime.fromisoformat(row["updated_at"]),
                )
            return None
    
    def list_sessions(self) -> List[Session]:
        """List all sessions, ordered by updated_at desc"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM sessions ORDER BY updated_at DESC"
            )
            rows = cursor.fetchall()
            
            return [
                Session(
                    id=row["id"],
                    title=row["title"],
                    agent=row["agent"],
                    model=row["model"],
                    created_at=datetime.fromisoformat(row["created_at"]),
                    updated_at=datetime.fromisoformat(row["updated_at"]),
                )
                for row in rows
            ]
    
    def delete_session(self, session_id: str) -> bool:
        """Delete a session and its messages"""
        with sqlite3.connect(self.db_path) as conn:
            # Enable foreign key support for this connection
            conn.execute("PRAGMA foreign_keys = ON")
            cursor = conn.execute(
                "DELETE FROM sessions WHERE id = ?",
                (session_id,)
            )
            conn.commit()
            return cursor.rowcount > 0
    
    def save_message(self, message: Message) -> None:
        """Save a message"""
        parts_json = json.dumps([
            {"type": p.type, "content": p.content, "metadata": p.metadata}
            for p in message.parts
        ])
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO messages 
                (id, session_id, role, parts, agent, created_at, tokens, cost)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message.id,
                    message.session_id,
                    message.role.value,
                    parts_json,
                    message.agent,
                    message.created_at.isoformat(),
                    message.tokens,
                    message.cost,
                )
            )
            conn.commit()
    
    def get_messages(self, session_id: str) -> List[Message]:
        """Get all messages for a session"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                """
                SELECT * FROM messages 
                WHERE session_id = ? 
                ORDER BY created_at ASC
                """,
                (session_id,)
            )
            rows = cursor.fetchall()
            
            messages = []
            for row in rows:
                parts_data = json.loads(row["parts"])
                parts = [
                    MessagePart(
                        type=p["type"],
                        content=p["content"],
                        metadata=p.get("metadata")
                    )
                    for p in parts_data
                ]
                
                messages.append(Message(
                    id=row["id"],
                    session_id=row["session_id"],
                    role=MessageRole(row["role"]),
                    parts=parts,
                    agent=row["agent"],
                    created_at=datetime.fromisoformat(row["created_at"]),
                    tokens=row["tokens"],
                    cost=row["cost"],
                ))
            
            return messages
    
    def get_message_count(self, session_id: str) -> int:
        """Get the number of messages in a session"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE session_id = ?",
                (session_id,)
            )
            return cursor.fetchone()[0]


class PersistentSessionStore:
    """Session store with SQLite persistence"""
    
    _instance: Optional['PersistentSessionStore'] = None
    _db: Optional[SessionDatabase] = None
    _initialized: bool = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @classmethod
    def initialize(cls, db_path: Optional[str] = None) -> None:
        """Initialize with database path"""
        if cls._initialized:
            return
        
        if db_path is None:
            # Default to ~/.ai-coder/sessions.db
            home = Path.home()
            db_path = str(home / ".ai-coder" / "sessions.db")
        
        cls._db = SessionDatabase(db_path)
        cls._initialized = True
    
    @classmethod
    def _ensure_initialized(cls) -> None:
        """Ensure the store is initialized"""
        if not cls._initialized:
            cls.initialize()
    
    @classmethod
    def create_session(cls, agent: str = "build") -> Session:
        cls._ensure_initialized()
        
        # Generate ID based on timestamp
        counter = int(datetime.now().timestamp() * 1000)
        session_id = f"session_{counter}"
        
        session = Session(
            id=session_id,
            agent=agent,
            title=f"New Session",
        )
        
        cls._db.save_session(session)
        return session
    
    @classmethod
    def get_session(cls, session_id: str) -> Optional[Session]:
        cls._ensure_initialized()
        return cls._db.get_session(session_id)
    
    @classmethod
    def list_sessions(cls) -> List[Session]:
        cls._ensure_initialized()
        return cls._db.list_sessions()
    
    @classmethod
    def add_message(cls, session_id: str, message: Message) -> None:
        cls._ensure_initialized()
        cls._db.save_message(message)
        
        # Update session's updated_at
        session = cls._db.get_session(session_id)
        if session:
            session.updated_at = datetime.now()
            cls._db.save_session(session)
    
    @classmethod
    def get_messages(cls, session_id: str) -> List[Message]:
        cls._ensure_initialized()
        return cls._db.get_messages(session_id)
    
    @classmethod
    def delete_session(cls, session_id: str) -> bool:
        cls._ensure_initialized()
        return cls._db.delete_session(session_id)

    @classmethod
    def save_session(cls, session: Session) -> None:
        cls._ensure_initialized()
        cls._db.save_session(session)
    
    @classmethod
    def clear(cls) -> None:
        """Clear all sessions (use with caution)"""
        cls._ensure_initialized()
        sessions = cls._db.list_sessions()
        for session in sessions:
            cls._db.delete_session(session.id)
    
    @classmethod
    def get_stats(cls) -> Dict[str, Any]:
        """Get database statistics"""
        cls._ensure_initialized()
        sessions = cls._db.list_sessions()
        total_messages = sum(
            cls._db.get_message_count(s.id) for s in sessions
        )
        
        return {
            "session_count": len(sessions),
            "message_count": total_messages,
            "db_path": cls._db.db_path,
        }


# Backwards compatibility - use PersistentSessionStore as SessionStore
SessionStore = PersistentSessionStore
