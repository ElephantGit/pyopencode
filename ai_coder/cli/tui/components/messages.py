from datetime import datetime
from typing import Optional

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widget import Widget
from textual.widgets import Static
from rich.markdown import Markdown

from ai_coder.core.session import Message, MessageRole, MessagePart


def _format_time(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def _has_code_blocks(content: str) -> bool:
    return "```" in content


class UserMessageWidget(Widget):
    def __init__(self, message: Message, **kwargs):
        self.message = message
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        text = ""
        for part in self.message.parts:
            if part.type == "text":
                text += part.content

        with Vertical(classes="user-message"):
            yield Static(text, classes="user-message-text")


class ToolCallWidget(Widget):
    """工具调用 Pending 状态显示"""

    TOOL_ICONS = {
        "bash": "⚡",
        "read": "📄",
        "write": "✏️",
        "edit": "✏️",
        "grep": "🔍",
        "glob": "📂",
        "task": "⚙",
        "default": "⚙",
    }

    def __init__(self, part: MessagePart, **kwargs):
        self.part = part
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        tool_name = (
            self.part.metadata.get("tool", "tool") if self.part.metadata else "tool"
        )
        status = (
            self.part.metadata.get("status", "pending")
            if self.part.metadata
            else "pending"
        )
        icon = self.TOOL_ICONS.get(tool_name, self.TOOL_ICONS["default"])

        if status == "pending":
            yield Static(f"~ {tool_name}...", classes="tool-call pending")
        else:
            yield Static(f"{icon} {tool_name}", classes="tool-call completed")


class ToolInlineWidget(Widget):
    """工具结果显示（内联）"""

    TOOL_ICONS = {
        "bash": "⚡",
        "read": "📄",
        "write": "✏️",
        "edit": "✏️",
        "grep": "🔍",
        "glob": "📂",
        "task": "⚙",
        "default": "⚙",
    }

    def __init__(self, part: MessagePart, **kwargs):
        self.part = part
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        tool_name = ""
        status = "success"
        if self.part.metadata:
            tool_name = self.part.metadata.get("tool", "tool")
            status = self.part.metadata.get("status", "success")

        icon = self.TOOL_ICONS.get(tool_name, self.TOOL_ICONS["default"])
        display_name = tool_name

        content_preview = self.part.content[:80] if self.part.content else ""
        content_preview = content_preview.replace("\n", " ")

        if status == "error":
            yield Static(
                f"{icon} {display_name} — error", classes="tool-inline tool-error"
            )
        else:
            yield Static(
                f"{icon} {display_name} {content_preview}",
                classes="tool-inline tool-success",
            )


class ThinkingWidget(Widget):
    def __init__(self, content: str, **kwargs):
        self.thinking_content = content
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        with Vertical(classes="thinking-block"):
            preview = self.thinking_content[:200]
            if len(self.thinking_content) > 200:
                preview += "..."
            yield Static(f"Thinking: {preview}", classes="thinking-text")


class AssistantMessageWidget(Widget):
    def __init__(self, message: Message, **kwargs):
        self.message = message
        super().__init__(**kwargs)

    def _has_code_blocks(self, content: str) -> bool:
        return _has_code_blocks(content)

    def compose(self) -> ComposeResult:
        with Vertical(classes="assistant-message"):
            for part in self.message.parts:
                if part.type == "thought":
                    yield ThinkingWidget(part.content)
                elif part.type == "tool_call":
                    # 工具调用 Pending 状态
                    yield ToolCallWidget(part)
                elif part.type == "tool_result":
                    # 工具执行结果
                    yield ToolInlineWidget(part)
                elif part.type == "text" and part.content.strip():
                    if _has_code_blocks(part.content):
                        renderable = Markdown(
                            part.content,
                            code_theme="monokai",
                            inline_code_theme="monokai",
                        )
                        yield Static(renderable, classes="assistant-text code")
                    else:
                        yield Static(part.content, classes="assistant-text")

            agent_name = self.message.agent or "AI"
            yield Static(f"▣ {agent_name.capitalize()}", classes="assistant-footer")
