import time
import uuid
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, ScrollableContainer
from textual.widget import Widget
from textual.widgets import Input, Static, ListView, ListItem
from textual.screen import ModalScreen

from ai_coder.core.session import SessionStore, Message, MessageRole, MessagePart
from ai_coder.core.processor import SessionProcessor
from ai_coder.core.agent import AgentManager
from ai_coder.llm.provider import StreamEventType
from ai_coder.tools.default_tools import register_default_tools
from ai_coder.cli.tui.theme import get_theme
from ai_coder.cli.tui.components.header import SessionHeader
from ai_coder.cli.tui.components.footer import SessionFooter
from ai_coder.cli.tui.components.messages import (
    UserMessageWidget,
    AssistantMessageWidget,
)
from ai_coder.cli.tui.components.prompt import PromptInput
from ai_coder.cli.tui.components.sidebar import SessionSidebar
from ai_coder.cli.tui.components.dialogs import CommandPalette, HelpScreen, SearchScreen


def get_app_css() -> str:
    t = get_theme()
    return f"""
    Screen {{
      background: {t.background};
    }}

    #main-container {{
      width: 100%;
      height: 100%;
    }}

    #chat {{
      width: 1fr;
      height: 100%;
    }}

    #sidebar {{
      width: auto;
      height: 100%;
    }}

    #chat-area {{
      width: 100%;
      height: 100%;
      padding: 1 2;
    }}

    #chat-header {{
      layout: horizontal;
      height: 3;
      padding: 1 2 1 2;
      background: {t.background_panel};
      border-left: solid {t.border};
    }}

    #header-title {{
      width: 1fr;
      text-style: bold;
      color: {t.text};
    }}

    #header-context {{
      width: auto;
      color: {t.text_muted};
    }}

    #messages-scroll {{
      height: 1fr;
      background: {t.background};
      border: none;
    }}

    #messages-area {{
      height: auto;
      width: 100%;
    }}

    UserMessageWidget {{
      height: auto;
    }}

    AssistantMessageWidget {{
      height: auto;
    }}

    ToolInlineWidget {{
      height: auto;
    }}

    ThinkingWidget {{
      height: auto;
    }}

    .user-message {{
      margin-top: 1;
      padding: 1 0 1 2;
      background: {t.background_panel};
      border-left: solid {t.primary};
      height: auto;
    }}

    .user-message-text {{
      color: {t.text};
      height: auto;
    }}

    .assistant-message {{
      margin-top: 1;
      padding-left: 3;
      height: auto;
    }}

    .assistant-text {{
      color: {t.text};
      height: auto;
    }}

    .assistant-text.code {{
      height: auto;
    }}

    .assistant-footer {{
      color: {t.text_muted};
      margin-top: 1;
      height: auto;
    }}

    .tool-inline {{
      height: auto;
      padding-left: 3;
    }}

    .tool-success {{
      color: {t.text_muted};
    }}

    .tool-error {{
      color: {t.error};
    }}

    ToolCallWidget {{
      height: auto;
    }}

    .tool-call {{
      height: auto;
      padding-left: 3;
    }}

    .tool-call.pending {{
      color: {t.text_muted};
      text-style: italic;
    }}

    .tool-call.completed {{
      color: {t.success};
    }}

    .thinking-block {{
      margin-top: 1;
      padding-left: 2;
      border-left: solid {t.border_subtle};
      height: auto;
    }}

    .thinking-text {{
      color: {t.text_muted};
      text-style: italic;
      height: auto;
    }}

    #chat-prompt {{
      height: auto;
      max-height: 12;
    }}

    #prompt-container {{
      height: auto;
      max-height: 12;
      border-left: solid {t.primary};
    }}

    #prompt-input-area {{
      background: {t.background_element};
      padding: 1 2;
      height: auto;
    }}

    #message-input {{
      background: {t.background_element};
      border: none;
      color: {t.text};
      min-height: 1;
      max-height: 6;
    }}

    #message-input:focus {{
      border: none;
    }}

    #prompt-info {{
      height: 1;
      margin-top: 1;
    }}

    #prompt-agent {{
      width: auto;
      color: {t.primary};
      margin-right: 1;
    }}

    #prompt-model {{
      width: 1fr;
      color: {t.text_muted};
    }}

    #prompt-status {{
      height: 1;
      padding: 0 2;
    }}

    #prompt-loading {{
      width: auto;
      color: {t.text_muted};
    }}

    #prompt-hints {{
      width: 1fr;
      content-align: right middle;
      color: {t.text_muted};
    }}

    #hint-commands {{
      width: auto;
      color: {t.text_muted};
    }}

    #chat-footer {{
      layout: horizontal;
      height: 1;
      padding: 0 2;
    }}

    #footer-directory {{
      width: 1fr;
      color: {t.text_muted};
    }}

    #footer-status-hint {{
      width: auto;
      color: {t.text_muted};
    }}

    #sidebar-panel {{
      width: 42;
      height: 100%;
      background: {t.background_panel};
      padding: 1 2;
      display: none;
    }}

    #sidebar-panel.visible {{
      display: block;
    }}

    #sidebar-title {{
      text-style: bold;
      color: {t.text};
      height: auto;
      margin-bottom: 1;
    }}

    #sidebar-context {{
      height: auto;
      margin-bottom: 1;
    }}

    .sidebar-section-title {{
      text-style: bold;
      color: {t.text};
      height: auto;
    }}

    #sidebar-tokens {{
      color: {t.text_muted};
      height: auto;
    }}

    #sidebar-cost {{
      color: {t.text_muted};
      height: auto;
    }}

    #sidebar-sessions-area {{
      height: 1fr;
    }}

    #sidebar-bottom {{
      height: auto;
      margin-top: 1;
    }}

    #sidebar-dir {{
      color: {t.text_muted};
      height: auto;
    }}

    #sidebar-brand {{
      color: {t.text_muted};
      height: auto;
    }}

    ScrollableContainer {{
      scrollbar-background: {t.background_element};
      scrollbar-color: {t.border};
      scrollbar-color-hover: {t.primary};
      scrollbar-color-active: {t.primary};
    }}

    ModalScreen {{
      align: center middle;
      background: rgba(10, 10, 10, 0.9);
    }}

    .dialog-container {{
      width: 60;
      height: auto;
      max-height: 80%;
      background: {t.background_panel};
      border: solid {t.primary};
      padding: 2;
    }}

    .dialog-title {{
      text-align: center;
      text-style: bold;
      color: {t.primary};
      margin-bottom: 1;
    }}

    .dialog-content {{
      margin: 1 0;
    }}

    .dialog-footer {{
      text-align: center;
      color: {t.text_muted};
      margin-top: 1;
    }}

    .help-section {{
      margin: 1 0;
      padding: 1;
      border-left: solid {t.border_subtle};
    }}

    .section-title {{
      text-style: bold;
      color: {t.primary};
      margin-bottom: 1;
    }}

    #command-palette {{
      width: 70;
      max-width: 90;
      background: {t.background_panel};
      border: solid {t.accent};
    }}

    #command-input {{
      background: {t.background_element};
      border: none;
      border-bottom: solid {t.border};
      color: {t.text};
    }}

    #command-results {{
      height: 20;
      background: transparent;
      border: none;
    }}

    CommandItem {{
      padding: 0 1;
      height: 1;
    }}

    CommandItem:hover {{
      background: {t.background_element};
    }}

    .cmd-name {{
      width: 30%;
      text-style: bold;
      color: {t.text};
    }}

    .cmd-desc {{
      width: 50%;
      color: {t.text_muted};
    }}

    .cmd-key {{
      width: 20%;
      content-align: right middle;
      color: {t.primary};
    }}

    #search-panel {{
      width: 60;
      background: {t.background_panel};
      border: solid {t.warning};
    }}

    #search-input {{
      background: {t.background_element};
      border: none;
      border-bottom: solid {t.border};
      color: {t.text};
    }}

    #search-results {{
      height: 15;
      background: transparent;
    }}

    #model-select-dialog {{
      width: 60;
      background: {t.background_panel};
      border: solid {t.primary};
    }}

    #model-search-input {{
      background: {t.background_element};
      border: none;
      border-bottom: solid {t.border};
      color: {t.text};
    }}

    #model-list {{
      height: 15;
      background: transparent;
      border: none;
    }}

    #model-list ListItem {{
      padding: 0 1;
      height: 1;
    }}

    #model-list ListItem:hover {{
      background: {t.background_element};
    }}
  """


class StreamHandler:
    def __init__(self, chat_view: "ChatView"):
        self.chat_view = chat_view
        self.refresh_interval = 0.05
        self.last_refresh = 0.0
        self._is_processing = False
        self._current_message_id: Optional[str] = None
        self._content_buffer = ""

    def _should_refresh(self) -> bool:
        now = time.time()
        if now - self.last_refresh > self.refresh_interval:
            self.last_refresh = now
            return True
        return False

    async def handle_response(self, content: str) -> None:
        if self._is_processing:
            self.chat_view.notify("请等待上一条消息处理完成", severity="warning")
            return

        self._is_processing = True
        self.chat_view.set_loading(True)

        ai_message = None
        try:
            session = SessionStore.get_session(self.chat_view.session_id)
            if not session:
                self._is_processing = False
                self.chat_view.set_loading(False)
                return

            self.last_refresh = 0.0
            self._content_buffer = ""
            agent_name = session.agent

            ai_message = Message(
                id=f"msg_{uuid.uuid4().hex[:8]}",
                session_id=self.chat_view.session_id,
                role=MessageRole.ASSISTANT,
                agent=agent_name,
                parts=[MessagePart(type="text", content="")],
            )
            self.chat_view.add_message(ai_message)
            self._current_message_id = ai_message.id

            processor = SessionProcessor(self.chat_view.session_id)
            full_response = ""

            async for event in processor.process_user_message(content):
                if event.type == StreamEventType.TEXT_DELTA:
                    text = event.data.get("text", "")
                    full_response += text
                    ai_message.parts[0].content = full_response

                    self._content_buffer += text
                    if len(self._content_buffer) > 100 or self._should_refresh():
                        self.chat_view.refresh_message(ai_message.id)
                        self._content_buffer = ""

                elif event.type == StreamEventType.REASONING_START:
                    self.chat_view.refresh_message(ai_message.id)

                elif event.type == StreamEventType.REASONING_DELTA:
                    reasoning_text = event.data.get("text", "")
                    if len(ai_message.parts) == 1:
                        ai_message.parts.insert(
                            0, MessagePart(type="thought", content="")
                        )
                    ai_message.parts[0].content += reasoning_text
                    self.chat_view.refresh_message(ai_message.id)

                elif event.type == StreamEventType.TOOL_CALL_START:
                    tool_name = event.data.get("name", "")
                    tool_id = event.data.get("id", "")
                    self.chat_view.notify(f"⚙ {tool_name}")

                    # 检查是否已存在相同 id 的 tool_call，避免重复添加
                    existing_tool_call = False
                    for part in ai_message.parts:
                        if (
                            part.type == "tool_call"
                            and part.metadata.get("id") == tool_id
                        ):
                            existing_tool_call = True
                            break

                    if not existing_tool_call:
                        # 添加 tool_call part 显示 pending 状态
                        ai_message.parts.append(
                            MessagePart(
                                type="tool_call",
                                content="",
                                metadata={
                                    "tool": tool_name,
                                    "id": tool_id,
                                    "status": "pending",
                                },
                            )
                        )
                        self.chat_view.refresh_message(ai_message.id)

                elif event.type == StreamEventType.TOOL_RESULT:
                    tool_name = event.data.get("tool", "")
                    result = event.data.get("result", "")
                    status = event.data.get("status", "success")
                    tool_id = event.data.get("tool_call_id", "")

                    # 查找对应的 tool_call part 并标记为完成
                    tool_call_found = False
                    for part in ai_message.parts:
                        if (
                            part.type == "tool_call"
                            and part.metadata.get("id") == tool_id
                        ):
                            part.metadata["status"] = "completed"
                            tool_call_found = True
                            break

                    # 添加 tool_result part
                    ai_message.parts.append(
                        MessagePart(
                            type="tool_result",
                            content=result,
                            metadata={"tool": tool_name, "status": status},
                        )
                    )
                    self.chat_view.refresh_message(ai_message.id)

                elif event.type == StreamEventType.ERROR:
                    error = event.data.get("error", "Unknown error")
                    ai_message.parts[0].content = f"Error: {error}"
                    self.chat_view.refresh_message(ai_message.id)
                    self.chat_view.notify(f"Error: {error}", severity="error")

            if ai_message:
                self.chat_view.refresh_message(ai_message.id)
                SessionStore.add_message(self.chat_view.session_id, ai_message)

        except Exception as e:
            self.chat_view.notify(f"Error: {str(e)}", severity="error")
        finally:
            if ai_message:
                self.chat_view.refresh_message(ai_message.id)
            self._is_processing = False
            self._current_message_id = None
            self.chat_view.set_loading(False)


class ChatView(Widget):
    def __init__(self, session_id: str = "", **kwargs):
        self.session_id = session_id
        self._message_cache: Dict[str, Widget] = {}
        self._is_loading = False
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        with Vertical(id="chat-area"):
            yield SessionHeader(id="chat-header")

            with ScrollableContainer(id="messages-scroll"):
                yield Vertical(id="messages-area")

            yield PromptInput(id="chat-prompt")
            yield SessionFooter(id="chat-footer")

    def on_mount(self):
        self.stream_handler = StreamHandler(self)
        self.load_messages()
        self.update_header()

    def update_header(self):
        session = SessionStore.get_session(self.session_id)
        if not session:
            return
        header = self.query_one("#chat-header", SessionHeader)
        header.update_session(self.session_id)

        prompt = self.query_one("#chat-prompt", PromptInput)
        prompt.set_agent(session.agent)

    def set_loading(self, loading: bool):
        self._is_loading = loading
        prompt = self.query_one("#chat-prompt", PromptInput)
        prompt.set_loading(loading)

    def load_messages(self):
        if not self.session_id:
            return

        container = self.query_one("#messages-area", Vertical)
        container.remove_children()
        self._message_cache.clear()

        messages = SessionStore.get_messages(self.session_id)
        for message in messages:
            self.add_message(message, animate=False)

        scroll = self.query_one("#messages-scroll", ScrollableContainer)
        scroll.scroll_end()

    def add_message(self, message: Message, animate: bool = True):
        container = self.query_one("#messages-area", Vertical)

        if message.role == MessageRole.USER:
            widget = UserMessageWidget(message)
        elif message.role == MessageRole.ASSISTANT:
            widget = AssistantMessageWidget(message)
        else:
            widget = Static(
                message.parts[0].content if message.parts else "",
                classes="assistant-text",
            )

        if animate:
            widget.styles.opacity = 0
            container.mount(widget)
            widget.styles.animate("opacity", 1, duration=0.15)
        else:
            container.mount(widget)

        self._message_cache[message.id] = widget

        scroll = self.query_one("#messages-scroll", ScrollableContainer)
        scroll.scroll_end(animate=True)
    
    def refresh_message(self, message_id: str):
        if message_id not in self._message_cache:
            return

        old_widget = self._message_cache[message_id]
        if not hasattr(old_widget, "message"):
            return

        container = self.query_one("#messages-area", Vertical)
        new_widget = AssistantMessageWidget(old_widget.message)
        old_widget.remove()
        container.mount(new_widget)
        self._message_cache[message_id] = new_widget

        scroll = self.query_one("#messages-scroll", ScrollableContainer)
        scroll.scroll_end(animate=False)

    def on_input_submitted(self, event: Input.Submitted):
        if event.input.id == "message-input":
            self.send_message()

    def send_message(self):
        if self._is_loading:
            return

        input_widget = self.query_one("#message-input", Input)
        content = input_widget.value.strip()

        if not content:
            return

        # 处理斜杠命令
        from ai_coder.cli.tui.commands.base import CommandRegistry

        if CommandRegistry.is_command(content):
            name, args = CommandRegistry.parse(content)
            command_class = CommandRegistry.get(name)

            if command_class:
                command = command_class(self.app)
                import asyncio

                asyncio.create_task(command.execute(args))
                input_widget.value = ""
                return
            else:
                self.notify(f"未知命令: /{name}", severity="error")
                return

        if content.startswith("@"):
            parts = content.split(maxsplit=1)
            agent_name = parts[0][1:]
            agent = AgentManager.get(agent_name)

            if agent:
                session = SessionStore.get_session(self.session_id)
                if session:
                    session.agent = agent_name
                    SessionStore.save_session(session)
                    self.update_header()
                    self.notify(f"Switched to {agent_name}")
            else:
                self.notify(f"Agent not found: {agent_name}", severity="error")

            input_widget.value = ""
            return

        user_message = Message(
            id=f"msg_{uuid.uuid4().hex[:8]}",
            session_id=self.session_id,
            role=MessageRole.USER,
            parts=[MessagePart(type="text", content=content)],
        )

        SessionStore.add_message(self.session_id, user_message)
        self.add_message(user_message)
        input_widget.value = ""

        self.run_worker(self.stream_handler.handle_response(content))

    def export_session(self):
        messages = SessionStore.get_messages(self.session_id)
        if not messages:
            self.notify("No messages to export", severity="warning")
            return

        lines: List[str] = []
        lines.append("# Session Export\n")
        lines.append(f"Exported at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        lines.append("-" * 50 + "\n\n")

        for msg in messages:
            sender = "You" if msg.role == MessageRole.USER else (msg.agent or "AI")
            time_str = msg.created_at.strftime("%H:%M")
            lines.append(f"## {sender} ({time_str})\n\n")

            for part in msg.parts:
                if part.type == "text":
                    lines.append(f"{part.content}\n\n")
                elif part.type == "thought":
                    lines.append(f"_Thinking: {part.content}_\n\n")
                elif part.type == "tool_result":
                    tool_name = (
                        part.metadata.get("tool", "Tool") if part.metadata else "Tool"
                    )
                    lines.append(
                        f"**Tool ({tool_name}):**\n```\n{part.content}\n```\n\n"
                    )

        export_path = Path.home() / ".ai-coder" / "exports"
        export_path.mkdir(parents=True, exist_ok=True)
        filename = (
            f"session_{self.session_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        )
        filepath = export_path / filename
        filepath.write_text("".join(lines), encoding="utf-8")
        self.notify(f"Exported to: {filepath}", severity="information")


class AICoderApp(App):
    CSS = get_app_css()

    BINDINGS = [
        ("ctrl+q", "quit_app", "Quit"),
        ("ctrl+n", "new_session", "New Session"),
        ("ctrl+d", "delete_session", "Delete Session"),
        ("ctrl+e", "export_session", "Export"),
        ("ctrl+b", "toggle_sidebar", "Toggle Sidebar"),
        ("ctrl+l", "focus_chat", "Focus Chat"),
        ("ctrl+f", "search", "Search"),
        ("ctrl+p", "command_palette", "Command Palette"),
        ("f1", "help", "Help"),
    ]

    def __init__(self, agent: Optional[str] = None, **kwargs):
        self.default_agent = agent
        self.current_session_id: Optional[str] = None
        self._sidebar_visible = False
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        with Horizontal(id="main-container"):
            yield ChatView(id="chat")
            yield SessionSidebar(id="sidebar")

    def on_mount(self):
        AgentManager.initialize()
        register_default_tools()
        # 注册所有斜杠命令
        from ai_coder.cli.tui.commands import register_all_commands

        register_all_commands()
        self.action_new_session()
        self.action_focus_chat()

    def action_new_session(self):
        agent = self.default_agent or AgentManager.get_default()
        session = SessionStore.create_session(agent=agent)
        self.current_session_id = session.id

        chat_view = self.query_one("#chat", ChatView)
        chat_view.session_id = session.id
        chat_view.load_messages()
        chat_view.update_header()

        sidebar = self.query_one("#sidebar", SessionSidebar)
        sidebar.update_session(session.id)

        self.notify("New session created")

    def action_delete_session(self):
        sessions = SessionStore.list_sessions()
        if len(sessions) <= 1:
            self.notify("Cannot delete the only session", severity="warning")
            return

        if self.current_session_id:
            SessionStore.delete_session(self.current_session_id)
            remaining = SessionStore.list_sessions()
            if remaining:
                self.current_session_id = remaining[0].id
                chat_view = self.query_one("#chat", ChatView)
                chat_view.session_id = remaining[0].id
                chat_view.load_messages()
                chat_view.update_header()
            self.notify("Session deleted")

    def action_export_session(self):
        chat_view = self.query_one("#chat", ChatView)
        chat_view.export_session()

    def action_toggle_sidebar(self):
        self._sidebar_visible = not self._sidebar_visible
        sidebar = self.query_one("#sidebar-panel")
        if self._sidebar_visible:
            sidebar.add_class("visible")
        else:
            sidebar.remove_class("visible")

    def action_focus_chat(self):
        input_widget = self.query_one("#message-input", Input)
        input_widget.focus()

    def action_search(self):
        chat_view = self.query_one("#chat", ChatView)
        messages = SessionStore.get_messages(chat_view.session_id)
        self.push_screen(SearchScreen(messages))

    def action_command_palette(self):
        commands = [
            {
                "name": "New Session",
                "description": "Create a new chat session",
                "key": "ctrl+n",
                "callback": self.action_new_session,
            },
            {
                "name": "Delete Session",
                "description": "Delete current session",
                "key": "ctrl+d",
                "callback": self.action_delete_session,
            },
            {
                "name": "Export Session",
                "description": "Export session to markdown",
                "key": "ctrl+e",
                "callback": self.action_export_session,
            },
            {
                "name": "Toggle Sidebar",
                "description": "Show/hide sidebar",
                "key": "ctrl+b",
                "callback": self.action_toggle_sidebar,
            },
            {
                "name": "Focus Chat",
                "description": "Focus chat input",
                "key": "ctrl+l",
                "callback": self.action_focus_chat,
            },
            {
                "name": "Search",
                "description": "Search messages",
                "key": "ctrl+f",
                "callback": self.action_search,
            },
            {
                "name": "Help",
                "description": "Show keyboard shortcuts",
                "key": "F1",
                "callback": self.action_help,
            },
            {
                "name": "Quit",
                "description": "Exit application",
                "key": "ctrl+q",
                "callback": self.action_quit_app,
            },
        ]
        self.push_screen(CommandPalette(commands))

    def action_help(self):
        self.push_screen(HelpScreen())

    def action_quit_app(self):
        self.exit()