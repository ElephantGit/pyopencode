from typing import List, Dict, Any, Callable

from textual.app import ComposeResult
from textual.containers import Container, Vertical, Horizontal
from textual.screen import ModalScreen
from textual.widgets import Static, Input, ListView, ListItem

from ai_coder.core.session import SessionStore, Message, MessageRole
from ai_coder.config.settings import Config


class CommandItem(ListItem):
    def __init__(
        self, name: str, description: str, key: str, callback: Callable, **kwargs
    ):
        self.command_name = name
        self.description = description
        self.key = key
        self.callback = callback
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Static(self.command_name, classes="cmd-name")
            yield Static(self.description, classes="cmd-desc")
            yield Static(self.key, classes="cmd-key")


class CommandPalette(ModalScreen):
    BINDINGS = [
        ("escape", "dismiss", "Close"),
    ]

    def __init__(self, commands: List[Dict[str, Any]], **kwargs):
        self.commands = commands
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        with Container(id="command-palette"):
            yield Input(placeholder="Type command...", id="command-input")
            items = [
                CommandItem(
                    cmd["name"],
                    cmd["description"],
                    cmd.get("key", ""),
                    cmd["callback"],
                )
                for cmd in self.commands
            ]
            yield ListView(*items, id="command-results")

    def on_mount(self):
        self.query_one("#command-input", Input).focus()

    def on_input_changed(self, event):
        query = event.value.lower()
        list_view = self.query_one("#command-results", ListView)
        list_view.clear()
        for cmd in self.commands:
            if query in cmd["name"].lower() or query in cmd["description"].lower():
                list_view.append(
                    CommandItem(
                        cmd["name"],
                        cmd["description"],
                        cmd.get("key", ""),
                        cmd["callback"],
                    )
                )

    def on_list_view_selected(self, event: ListView.Selected):
        item = event.item
        if isinstance(item, CommandItem):
            self.dismiss(item.callback)


class HelpScreen(ModalScreen):
    BINDINGS = [
        ("escape", "dismiss", "Close"),
        ("q", "dismiss", "Close"),
    ]

    def compose(self) -> ComposeResult:
        with Container(classes="dialog-container"):
            yield Static("Help", classes="dialog-title")
            with Vertical(classes="dialog-content"):
                with Vertical(classes="help-section"):
                    yield Static("General", classes="section-title")
                    yield Static("ctrl+q   Quit")
                    yield Static("ctrl+n   New session")
                    yield Static("ctrl+p   Command palette")
                    yield Static("ctrl+b   Toggle sidebar")
                    yield Static("f1       Help")

                with Vertical(classes="help-section"):
                    yield Static("Navigation", classes="section-title")
                    yield Static("ctrl+l   Focus chat")
                    yield Static("ctrl+f   Search messages")

                with Vertical(classes="help-section"):
                    yield Static("Session", classes="section-title")
                    yield Static("ctrl+d   Delete session")
                    yield Static("ctrl+e   Export session")

                with Vertical(classes="help-section"):
                    yield Static("Agents", classes="section-title")
                    yield Static("@agent   Switch agent")

            yield Static("Press ESC to close", classes="dialog-footer")


class SearchScreen(ModalScreen):
    BINDINGS = [
        ("escape", "dismiss", "Close"),
    ]

    def __init__(self, messages: List[Message], **kwargs):
        self.all_messages = messages
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        with Container(id="search-panel"):
            yield Static("Search", classes="dialog-title")
            yield Input(placeholder="Search...", id="search-input")
            yield ListView(id="search-results")

    def on_mount(self):
        self.query_one("#search-input", Input).focus()

    def on_input_changed(self, event):
        query = event.value.lower()
        list_view = self.query_one("#search-results", ListView)
        list_view.clear()
        if not query:
            return
        for msg in self.all_messages:
            for part in msg.parts:
                if query in part.content.lower():
                    preview = part.content[:50].replace("\n", " ")
                    sender = (
                        "You" if msg.role == MessageRole.USER else (msg.agent or "AI")
                    )
                    list_view.append(ListItem(Static(f"[{sender}] {preview}")))


class ModelSelectScreen(ModalScreen[str | None]):
    BINDINGS = [
        ("escape", "dismiss", "Close"),
    ]

    def compose(self) -> ComposeResult:
        with Container(id="model-select-dialog"):
            yield Static("选择模型", classes="dialog-title")
            yield Input(placeholder="搜索模型...", id="model-search-input")
            yield ListView(id="model-list")

    def on_mount(self):
        config = Config.get_instance()
        list_view = self.query_one("#model-list", ListView)
        for model_name in sorted(config.list_models()):
            list_view.append(ListItem(Static(model_name)))
        self.query_one("#model-search-input", Input).focus()

    def on_input_changed(self, event):
        query = event.value.lower()
        list_view = self.query_one("#model-list", ListView)
        list_view.clear()
        config = Config.get_instance()
        for model_name in sorted(config.list_models()):
            if query in model_name.lower():
                list_view.append(ListItem(Static(model_name)))

    def on_list_view_selected(self, event: ListView.Selected):
        item = event.item
        static_widget = item.children[0]
        if isinstance(static_widget, Static):
            model_name = str(static_widget.render())
            self.dismiss(model_name)
