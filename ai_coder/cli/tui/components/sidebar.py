import os

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widget import Widget
from textual.widgets import Static

from ai_coder.core.session import SessionStore, MessageRole


class SessionSidebar(Widget):
    def __init__(self, session_id: str = "", **kwargs):
        self.session_id = session_id
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        with Vertical(id="sidebar-panel"):
            yield Static("", id="sidebar-title")

            with Vertical(id="sidebar-context"):
                yield Static("Context", classes="sidebar-section-title")
                yield Static("0 tokens", id="sidebar-tokens")
                yield Static("$0.00 spent", id="sidebar-cost")

            yield Vertical(id="sidebar-sessions-area")

            with Vertical(id="sidebar-bottom"):
                cwd = os.getcwd()
                parts = cwd.rsplit("/", 1)
                if len(parts) == 2:
                    yield Static(f"{parts[0]}/{parts[1]}", id="sidebar-dir")
                else:
                    yield Static(cwd, id="sidebar-dir")
                yield Static("• AI Coder", id="sidebar-brand")

    def update_session(self, session_id: str):
        self.session_id = session_id
        session = SessionStore.get_session(session_id)
        if not session:
            return

        title_widget = self.query_one("#sidebar-title", Static)
        title_widget.update(session.title or "New Session")

        self._update_stats()

    def _update_stats(self):
        if not self.session_id:
            return
        messages = SessionStore.get_messages(self.session_id)
        total_tokens = 0
        total_cost = 0.0
        for msg in messages:
            if msg.role == MessageRole.ASSISTANT:
                total_tokens += msg.tokens
                total_cost += msg.cost

        tokens_widget = self.query_one("#sidebar-tokens", Static)
        tokens_widget.update(f"{total_tokens:,} tokens")

        cost_widget = self.query_one("#sidebar-cost", Static)
        cost_widget.update(f"${total_cost:.4f} spent")
