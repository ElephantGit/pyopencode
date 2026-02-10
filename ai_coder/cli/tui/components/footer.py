import os

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static


class SessionFooter(Widget):
    def compose(self) -> ComposeResult:
        cwd = os.getcwd()
        yield Static(cwd, id="footer-directory")
        yield Static("/status", id="footer-status-hint")
