import time
import uuid
from typing import Optional
from textual.app import App, ComposeResult, events
from textual.containers import Horizontal, Vertical
from textual.widgets import Header, Footer, Input, Static, ListView, ListItem
from textual import on
from rich.markdown import Markdown

from ai_coder.core.session import SessionStore, Message, MessageRole, MessagePart
from ai_coder.core.processor import SessionProcessor
from ai_coder.core.agent import AgentManager
from ai_coder.llm.provider import StreamEventType
from ai_coder.tools.default_tools import register_default_tools


def get_app_css() -> str:
    return """
    Screen { align: center middle; }
    
    #sidebar { width: 25%; border: solid $primary; }
    #chat { width: 75%; }
    #messages-container { height: 90%; overflow-y: auto; border: solid $primary; }
    #input-container { height: 10%; }
    #message-input { width: 100%; }
    
    .sidebar-title { text-align: center; text-style: bold; padding: 1; }
    
    /* 消息样式 */
    .message-wrapper { width: 100%; height: auto; margin: 0 0 1 0; padding: 0; }
    .message-header-row { width: 100%; height: auto; margin-bottom: 0; }
    .message-avatar { width: 3; height: 3; text-align: center; content-align: center middle; border: solid $primary; background: $surface; margin-right: 1; }
    .message-sender { text-style: bold; content-align: center middle; }
    .message-content-area { width: 100%; height: auto; margin-top: 0; }
    
    .message-wrapper.user .message-content-area { background: $primary-darken-2; border: solid $primary; }
    .message-wrapper.assistant .message-content-area { background: $surface-darken-1; border: solid $success; }
    
    /* Thinking样式 */
    .thought-area { width: 100%; height: auto; background: $surface-darken-2; border: solid $warning; margin-bottom: 1; padding: 0 1; }
    .thought-label { text-style: bold italic; color: $text-muted; margin-bottom: 0; }
    
    /* 通用样式 */
    .message-content { color: $text; padding: 1; }
    .tool-result-area { width: 100%; height: auto; background: $background; border: solid $primary-darken-2; margin-top: 1; padding: 1; }
    .tool-result-label { text-style: bold; color: $success; }
    """


# ========== 组件定义 ==========

class Sidebar(Static):
    """会话侧边栏组件"""
    
    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static("Sessions", classes="sidebar-title")
            yield ListView(id="session-list")


class ChatMessage(Static):
    """单个消息组件 - 负责渲染"""
    
    def __init__(self, message: Message, **kwargs):
        self.message = message
        super().__init__(**kwargs)
    
    def _get_avatar(self) -> str:
        if self.message.role == MessageRole.USER:
            return "👤"
        elif self.message.agent:
            return self.message.agent[0].upper()
        return "🤖"
    
    def _get_sender(self) -> str:
        if self.message.role == MessageRole.USER:
            return "You"
        elif self.message.agent:
            return f"🤖 {self.message.agent}"
        return "🤖 AI"
    
    def _has_code_blocks(self, content: str) -> bool:
        """检测内容是否包含代码块"""
        return '```' in content
    
    def _create_renderable(self, content: str):
        """创建可渲染的内容对象"""
        return Markdown(content, code_theme="monokai") if self._has_code_blocks(content) else content
    
    def _render_part(self, part) -> ComposeResult:
        if part.type == "thought":
            with Vertical(classes="thought-area"):
                yield Static("💭 Thinking...", classes="thought-label")
                yield Static(part.content, classes="message-content")
        elif part.type == "tool_result":
            tool_name = part.metadata.get("tool", "Tool") if part.metadata else "Tool"
            with Vertical(classes="tool-result-area"):
                yield Static(f"🔧 {tool_name}", classes="tool-result-label")
                yield Static(part.content, classes="message-content")
        else:
            renderable = Markdown(part.content, code_theme="monokai") if '```' in part.content else part.content
            yield Static(renderable, classes="message-content")
    
    def compose(self) -> ComposeResult:
        avatar, sender = self._get_avatar(), self._get_sender()
        
        with Vertical(classes=f"message-wrapper {self.message.role.value}"):
            with Horizontal(classes="message-header-row"):
                yield Static(avatar, classes="message-avatar")
                yield Static(sender, classes="message-sender")
            
            with Vertical(classes="message-content-area"):
                for part in self.message.parts:
                    yield from self._render_part(part)
    
    def update_message_content(self, new_message: Message) -> None:
        """增量更新消息内容 - 避免闪屏的核心方法
        
        不重新创建组件，只更新内容区域
        """
        # 更新内部消息引用
        self.message = new_message
        
        # 查找内容区域并更新
        content_area = self.query_one("Vertical.message-content-area", Vertical)
        
        # 清空旧内容（但不删除容器）
        for child in list(content_area.children):
            child.remove()
        
        # 直接挂载新内容（使用 mount 而不是 compose 上下文）
        for part in new_message.parts:
            self._mount_part(content_area, part)
        
        # 刷新显示
        self.refresh()
    
    def _mount_part(self, container: Vertical, part) -> None:
        """将单个part挂载到容器（用于增量更新）"""
        if part.type == "thought":
            # Thinking 区域
            container.mount(Static("💭 Thinking...", classes="thought-label"))
            container.mount(Static(part.content, classes="message-content"))
        elif part.type == "tool_result":
            # 工具结果区域
            tool_name = part.metadata.get("tool", "Tool") if part.metadata else "Tool"
            container.mount(Static(f"🔧 {tool_name}", classes="tool-result-label"))
            container.mount(Static(part.content, classes="message-content"))
        else:
            # 文本内容
            renderable = Markdown(part.content, code_theme="monokai") if '```' in part.content else part.content
            container.mount(Static(renderable, classes="message-content"))


# ========== 处理器 ==========

class StreamHandler:
    """流式响应处理器 - 带防抖机制"""
    
    def __init__(self, chat_view):
        self.chat_view = chat_view
        self.refresh_interval = 0.05  # 200ms 防抖，减少闪屏
        self.last_refresh = 0.0
        self.last_content = ""  # 记录上次内容，避免重复刷新
        self._is_processing = False  # 防止重复处理的状态标记
        self._current_message_id = None  # 当前正在处理的消息ID
    
    def _should_refresh(self) -> bool:
        now = time.time()
        if now - self.last_refresh > self.refresh_interval:
            self.last_refresh = now
            return True
        return False
    
    def _find_existing_ai_message(self) -> Optional[Message]:
        """查找是否已有正在处理的 AI 消息"""
        container = self.chat_view.query_one("#messages-container", Vertical)
        for widget in container.query(ChatMessage):
            msg = widget.message
            if msg.role == MessageRole.ASSISTANT and not msg.parts[1].content.strip():
                # AI 消息但内容为空，表示正在处理中
                return msg
        return None
    
    async def handle_response(self, content: str) -> None:
        # 防止重复处理
        if self._is_processing:
            self.chat_view.notify("请等待上一条消息处理完成", severity="warning")
            return
        
        self._is_processing = True
        
        try:
            ai_message = None  # 初始化ai_message
            print(f"[DEBUG] StreamHandler.handle_response started")
            session = SessionStore.get_session(self.chat_view.session_id)
            if not session:
                print(f"[DEBUG] Session not found")
                self._is_processing = False  # 确保重置状态
                return

            # 重置防抖状态
            self.last_refresh = 0.0
            self.last_content = ""

            agent_name = session.agent
            print(f"[DEBUG] Using agent: {agent_name}")
            
            # 检查是否已有正在处理的 AI 消息，避免重复创建
            existing_message = self._find_existing_ai_message()
            if existing_message:
                ai_message = existing_message
                print(f"[DEBUG] Reusing existing AI message: {ai_message.id}")
            else:
                # 创建AI消息占位符
                ai_message = Message(
                    id=f"msg_{uuid.uuid4().hex[:8]}",
                    session_id=self.chat_view.session_id,
                    role=MessageRole.ASSISTANT,
                    agent=agent_name,
                    parts=[
                        MessagePart(type="thought", content="", metadata={"agent": agent_name}),
                        MessagePart(type="text", content="")
                    ],
                )
                SessionStore.add_message(self.chat_view.session_id, ai_message)
                self.chat_view.add_message(ai_message)
                self._current_message_id = ai_message.id
                print(f"[DEBUG] Created AI message with id: {ai_message.id}")
            
            processor = SessionProcessor(self.chat_view.session_id)
            full_response = ""
            reasoning_content = ""
            
            async for event in processor.process_user_message(content):
                print(f"[DEBUG] Event: {event.type}")
                
                if event.type == StreamEventType.TEXT_DELTA:
                    text = event.data.get("text", "")
                    full_response += text
                    ai_message.parts[1].content = full_response
                    if self._should_refresh():
                        self.chat_view.refresh_message(ai_message.id)
                
                elif event.type == StreamEventType.REASONING_START:
                    self.chat_view.refresh_message(ai_message.id)
                
                elif event.type == StreamEventType.REASONING_DELTA:
                    reasoning_text = event.data.get("text", "")
                    reasoning_content += reasoning_text
                    ai_message.parts[0].content = reasoning_content
                    self.chat_view.refresh_message(ai_message.id)
                
                elif event.type == StreamEventType.TOOL_CALL_START:
                    tool_name = event.data.get("tool", "")
                    print(f"[DEBUG] Tool call: {tool_name}")
                    self.chat_view.notify(f"Using tool: {tool_name}")
                
                elif event.type == StreamEventType.TOOL_RESULT:
                    # 显示工具执行结果
                    tool_name = event.data.get("tool", "")
                    result = event.data.get("result", "")
                    status = event.data.get("status", "success")
                    print(f"[DEBUG] Tool result: {tool_name}, status: {status}")

                    # 将工具结果自动格式化为响应文本并追加到现有内容
                    if status == "success":
                        tool_response = f"\n\n执行工具 `{tool_name}` 的结果:\n\n{result}"
                    else:
                        tool_response = f"\n\n工具 `{tool_name}` 执行失败:\n\n{result}"

                    full_response += tool_response
                    ai_message.parts[1].content = full_response
                    self.chat_view.refresh_message(ai_message.id)
                    self.chat_view.notify(f"Tool {tool_name} completed: {status}")
                
                elif event.type == StreamEventType.ERROR:
                    error = event.data.get("error", "Unknown error")
                    print(f"[DEBUG] Error event: {error}")
                    ai_message.parts[1].content = f"Error: {error}"
                    self.chat_view.refresh_message(ai_message.id)
                    
        except Exception as e:
            print(f"[DEBUG] StreamHandler exception: {e}")
            import traceback
            traceback.print_exc()
            message_id = getattr(self, '_current_message_id', None)
            if message_id:
                # 通过消息ID刷新，而不是通过ai_message对象
                self.chat_view.refresh_message(message_id)
        finally:
            # 重置处理状态
            if ai_message:
                self.chat_view.refresh_message(ai_message.id)
            self._is_processing = False
            self._current_message_id = None


class InputHandler:
    """输入处理器"""
    
    def __init__(self, chat_view):
        self.chat_view = chat_view
    
    def handle_input(self, event) -> Optional[str]:
        if not event.value.strip():
            return None
        
        content = event.value
        
        if content.startswith("@"):
            parts = content.split(maxsplit=1)
            agent_name = parts[0][1:]
            agent = AgentManager.get(agent_name)
            
            if agent:
                session = SessionStore.get_session(self.chat_view.session_id)
                if session:
                    session.agent = agent_name
                    self.chat_view.notify(f"Switched to agent: {agent_name}")
                    self.chat_view.clear_input()
            else:
                self.chat_view.notify(f"Agent not found: {agent_name}", severity="error")
            return None
        
        return content
    
    def create_user_message(self, content: str) -> Message:
        return Message(
            id=f"msg_{uuid.uuid4().hex[:8]}",
            session_id=self.chat_view.session_id,
            role=MessageRole.USER,
            parts=[MessagePart(type="text", content=content)],
        )


# ========== 视图定义 ==========

class ChatView(Static):
    """聊天界面 - 负责消息管理和用户输入"""
    
    def __init__(self, session_id: str = "", **kwargs):
        self.session_id = session_id
        super().__init__(**kwargs)
    
    def compose(self) -> ComposeResult:
        with Vertical():
            yield Vertical(id="messages-container")
            with Horizontal(id="input-container"):
                yield Input(placeholder="Type message or @agent...", id="message-input")
    
    def on_mount(self) -> None:
        self.load_messages()
        self.stream_handler = StreamHandler(self)
        self.input_handler = InputHandler(self)
    
    def load_messages(self) -> None:
        if not self.session_id:
            return
        container = self.query_one("#messages-container", Vertical)
        container.remove_children()
        messages = SessionStore.get_messages(self.session_id)
        for message in messages:
            container.mount(ChatMessage(message))
    
    def add_message(self, message: Message) -> None:
        container = self.query_one("#messages-container", Vertical)
        container.mount(ChatMessage(message))
        container.scroll_end()

    def refresh_message(self, message_id: str) -> None:
        """优化后的刷新 - 增量更新，避免闪屏"""
        container = self.query_one("#messages-container", Vertical)

        # 查找消息组件
        target_widget = None
        for widget in container.query(ChatMessage):
            if widget.message.id == message_id:
                target_widget = widget
                break

        if not target_widget:
            return

        # 关键优化：直接使用组件内部的消息引用，而不是从 SessionStore 获取
        # 因为消息数据已经在内存中被 StreamHandler 更新了
        message_data = target_widget.message
        
        # 调用增量更新
        target_widget.update_message_content(message_data)
    
    def clear_input(self) -> None:
        input_widget = self.query_one("#message-input", Input)
        input_widget.value = ""
    
    def on_input_submitted(self, event) -> None:
        content = self.input_handler.handle_input(event)
        if content is None:
            return
        
        self.clear_input()
        user_message = self.input_handler.create_user_message(content)
        SessionStore.add_message(self.session_id, user_message)
        self.add_message(user_message)
        
        self.run_worker(self.stream_handler.handle_response(content))


# ========== 主应用 ==========

class AICoderApp(App):
    """AI编程助手 TUI 主应用"""
    
    CSS = get_app_css()
    
    BINDINGS = [
        ("ctrl+q", "quit", "Quit"),
        ("ctrl+n", "new_session", "New Session"),
        ("ctrl+d", "delete_session", "Delete Session"),
    ]
    
    def __init__(self, agent: Optional[str] = None, **kwargs):
        self.default_agent = agent
        self.current_session_id: Optional[str] = None
        super().__init__(**kwargs)
    
    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            yield Sidebar(id="sidebar")
            yield ChatView(id="chat")
        yield Footer()
    
    def on_mount(self) -> None:
        AgentManager.initialize()
        register_default_tools()
        self.action_new_session()
        self.update_session_list()
    
    def action_new_session(self) -> None:
        agent = self.default_agent or AgentManager.get_default()
        session = SessionStore.create_session(agent=agent)
        self.current_session_id = session.id

        chat_view = self.query_one("#chat", ChatView)
        chat_view.session_id = session.id
        chat_view.load_messages()
        self.update_session_list()

        # 自动选中新建的 session
        list_view = self.query_one("#session-list", ListView)
        list_view.index = len(list_view.children) - 1

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """处理 ListView 选中事件，切换右侧聊天内容"""
        list_view = self.query_one("#session-list", ListView)
        if list_view.index is None:
            return

        sessions = SessionStore.list_sessions()
        if list_view.index >= len(sessions):
            return

        selected_session = sessions[list_view.index]

        # 切换到选中的 session
        self.current_session_id = selected_session.id

        chat_view = self.query_one("#chat", ChatView)
        chat_view.session_id = selected_session.id
        chat_view.load_messages()
    
    def update_session_list(self) -> None:
        list_view = self.query_one("#session-list", ListView)
        list_view.clear()
        for session in SessionStore.list_sessions():
            label = f"{session.title} ({session.agent})"
            list_view.append(ListItem(Static(label)))

    def action_delete_session(self) -> None:
        """删除左侧列表中选中的 session"""
        list_view = self.query_one("#session-list", ListView)

        # 检查是否有选中项
        if list_view.index is None:
            self.notify("没有选中的会话", severity="warning")
            return

        sessions = SessionStore.list_sessions()
        if list_view.index >= len(sessions):
            return

        selected_session = sessions[list_view.index]

        # 不能删除当前活跃的 session
        if selected_session.id == self.current_session_id:
            self.notify("不能删除当前会话，请切换到其他会话后再删除", severity="warning")
            return

        # 删除 session
        SessionStore.delete_session(selected_session.id)
        self.update_session_list()
        self.notify(f"已删除会话: {selected_session.title}", severity="information")

    def on_key(self, event: events.Key) -> None:
        """处理全局快捷键"""
        # 检查 ctrl+d 删除会话
        if event.key == "ctrl_d":
            self.action_delete_session()
