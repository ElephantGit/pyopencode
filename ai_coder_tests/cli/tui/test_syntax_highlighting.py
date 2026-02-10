"""TUI 界面测试 - 语法高亮功能"""

import pytest
from rich.markdown import Markdown

from ai_coder.cli.tui.app import ChatMessage
from ai_coder.core.session import Message, MessageRole, MessagePart


class TestChatMessageSyntaxHighlighting:
    """测试 ChatMessage 的语法高亮功能"""
    
    def test_detect_code_blocks_with_python(self):
        """测试检测 Python 代码块"""
        content = """Here's some code:
```python
def hello():
    return 'world'
```
More text."""
        
        msg = Message(
            id='test1',
            session_id='test_session',
            role=MessageRole.ASSISTANT,
            parts=[MessagePart(type='text', content=content)]
        )
        chat_msg = ChatMessage(msg)
        
        assert chat_msg._has_code_blocks(content) is True
    
    def test_detect_code_blocks_without_language(self):
        """测试检测无语言标识的代码块"""
        content = """Here's some code:
```
some plain code
```
More text."""
        
        msg = Message(
            id='test1',
            session_id='test_session',
            role=MessageRole.ASSISTANT,
            parts=[MessagePart(type='text', content=content)]
        )
        chat_msg = ChatMessage(msg)
        
        assert chat_msg._has_code_blocks(content) is True
    
    def test_no_code_blocks(self):
        """测试纯文本内容（无代码块）"""
        content = "This is just plain text without any code blocks."
        
        msg = Message(
            id='test1',
            session_id='test_session',
            role=MessageRole.ASSISTANT,
            parts=[MessagePart(type='text', content=content)]
        )
        chat_msg = ChatMessage(msg)
        
        assert chat_msg._has_code_blocks(content) is False
    
    def test_create_renderable_with_code(self):
        """测试为代码内容创建可渲染对象"""
        content = """```python
def test():
    pass
```"""
        
        msg = Message(
            id='test1',
            session_id='test_session',
            role=MessageRole.ASSISTANT,
            parts=[MessagePart(type='text', content=content)]
        )
        chat_msg = ChatMessage(msg)
        
        renderable = chat_msg._create_renderable(content)
        assert isinstance(renderable, Markdown)
    
    def test_create_renderable_without_code(self):
        """测试为纯文本创建可渲染对象"""
        content = "Just plain text"
        
        msg = Message(
            id='test1',
            session_id='test_session',
            role=MessageRole.ASSISTANT,
            parts=[MessagePart(type='text', content=content)]
        )
        chat_msg = ChatMessage(msg)
        
        renderable = chat_msg._create_renderable(content)
        assert isinstance(renderable, str)
        assert renderable == content
    
    def test_multiple_code_blocks(self):
        """测试多个代码块"""
        content = """First code:
```python
x = 1
```

Second code:
```javascript
const y = 2;
```"""
        
        msg = Message(
            id='test1',
            session_id='test_session',
            role=MessageRole.ASSISTANT,
            parts=[MessagePart(type='text', content=content)]
        )
        chat_msg = ChatMessage(msg)
        
        assert chat_msg._has_code_blocks(content) is True
        renderable = chat_msg._create_renderable(content)
        assert isinstance(renderable, Markdown)
    
    def test_inline_code_not_detected(self):
        """测试行内代码（单个反引号）不应被检测为代码块"""
        content = "Use `print()` function in Python"
        
        msg = Message(
            id='test1',
            session_id='test_session',
            role=MessageRole.ASSISTANT,
            parts=[MessagePart(type='text', content=content)]
        )
        chat_msg = ChatMessage(msg)
        
        # 行内代码不应该触发代码块检测
        # 注意：当前实现只检测 ```，所以行内代码 ` 会被忽略
        assert chat_msg._has_code_blocks(content) is False
    
    def test_various_languages(self):
        """测试各种编程语言的代码块"""
        languages = ['python', 'javascript', 'typescript', 'java', 'cpp', 'go', 'rust', 'bash']
        
        for lang in languages:
            content = f"""```{lang}
code here
```"""
            
            msg = Message(
                id='test1',
                session_id='test_session',
                role=MessageRole.ASSISTANT,
                parts=[MessagePart(type='text', content=content)]
            )
            chat_msg = ChatMessage(msg)
            
            assert chat_msg._has_code_blocks(content) is True, f"Failed for language: {lang}"
            renderable = chat_msg._create_renderable(content)
            assert isinstance(renderable, Markdown), f"Should return Markdown for {lang}"
