from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widget import Widget
from textual.widgets import Static, Input


class PromptInput(Widget):
    def __init__(self, agent_name: str = "build", model_name: str = "", **kwargs):
        self.agent_name = agent_name
        self.model_name = model_name
        self._is_loading = False
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        with Vertical(id="prompt-container"):
            with Vertical(id="prompt-input-area"):
                yield Input(
                    placeholder="Ask anything... (/models to switch)",
                    id="message-input",
                )
                with Horizontal(id="prompt-info"):
                    yield Static(self.agent_name.capitalize(), id="prompt-agent")
                    yield Static(self.model_name, id="prompt-model")

            with Horizontal(id="prompt-status"):
                yield Static("", id="prompt-loading")
                with Horizontal(id="prompt-hints"):
                    yield Static("ctrl+p commands", id="hint-commands")

    def set_agent(self, name: str):
        self.agent_name = name
        agent_widget = self.query_one("#prompt-agent", Static)
        agent_widget.update(name.capitalize())

    def set_model(self, name: str):
        self.model_name = name
        model_widget = self.query_one("#prompt-model", Static)
        model_widget.update(name)

    def set_loading(self, loading: bool):
        self._is_loading = loading
        loading_widget = self.query_one("#prompt-loading", Static)
        hints_widget = self.query_one("#prompt-hints", Horizontal)

        if loading:
            loading_widget.update("⠋ Thinking...")
            loading_widget.display = True
            hints_widget.display = False
            self._animate_spinner()
        else:
            loading_widget.update("")
            loading_widget.display = False
            hints_widget.display = True

    def _animate_spinner(self):
        if not self._is_loading:
            return
        frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
        loading_widget = self.query_one("#prompt-loading", Static)
        current = str(loading_widget.render())
        if current and len(current) > 0:
            idx = frames.find(current[0])
            next_idx = (idx + 1) % len(frames)
            loading_widget.update(f"{frames[next_idx]} Thinking...")
        self.set_timer(0.08, self._animate_spinner)
