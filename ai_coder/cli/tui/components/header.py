from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Static

from ai_coder.core.session import SessionStore, MessageRole


class SessionHeader(Widget):
    def __init__(self, session_id: str = "", **kwargs):
        self.session_id = session_id
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        yield Static("# New Session", id="header-title")
        yield Static("", id="header-context")

    def update_session(self, session_id: str):
        self.session_id = session_id
        session = SessionStore.get_session(session_id)
        if not session:
            return

        title_widget = self.query_one("#header-title", Static)
        title_widget.update(f"# {session.title or 'New Session'}")

        self._update_context()

    def _update_context(self):
        if not self.session_id:
            return
        messages = SessionStore.get_messages(self.session_id)
        total_tokens = 0
        total_cost = 0.0
        for msg in messages:
            if msg.role == MessageRole.ASSISTANT:
                total_tokens += msg.tokens
                total_cost += msg.cost

        context_widget = self.query_one("#header-context", Static)
        if total_tokens > 0:
            cost_str = f"${total_cost:.4f}"
            context_widget.update(f"{total_tokens:,} ({cost_str})")
        else:
            context_widget.update("")
