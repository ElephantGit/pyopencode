import pytest
import asyncio
import tempfile
import os

from ai_coder.tools.base import ToolContext, ToolResult, ToolRegistry, BaseTool
from ai_coder.tools.default_tools import BashTool, ReadTool, EditTool, TaskTool, GlobTool, GrepTool


class TestToolContext:
    def test_create_context(self):
        ctx = ToolContext(
            session_id="session_1",
            message_id="msg_1",
            agent="build"
        )
        
        assert ctx.session_id == "session_1"
        assert ctx.message_id == "msg_1"
        assert ctx.agent == "build"
        assert not ctx.is_aborted()
    
    def test_context_aborted(self):
        ctx = ToolContext(
            session_id="session_1",
            message_id="msg_1",
            agent="build"
        )
        
        ctx.abort.set()
        assert ctx.is_aborted()


class TestToolResult:
    def test_success_result(self):
        result = ToolResult(
            output="success",
            title="Test",
            metadata={"key": "value"}
        )
        
        assert result.output == "success"
        assert result.title == "Test"
        assert not result.is_error
        assert result.error is None
    
    def test_error_result(self):
        result = ToolResult(
            output="",
            title="Test",
            error="Something went wrong"
        )
        
        assert result.is_error
        assert result.error == "Something went wrong"


class TestBashTool:
    def setup_method(self):
        self.tool = BashTool()
        self.ctx = ToolContext("session_1", "msg_1", "build")
    
    @pytest.mark.asyncio
    async def test_bash_echo(self):
        result = await self.tool.execute(
            {"command": "echo hello", "description": "test echo"},
            self.ctx
        )
        
        assert not result.is_error
        assert "hello" in result.output
        assert result.title == "test echo"
    
    @pytest.mark.asyncio
    async def test_bash_no_command(self):
        result = await self.tool.execute(
            {"command": "", "description": "empty"},
            self.ctx
        )
        
        assert result.is_error
        assert "No command" in result.error
    
    @pytest.mark.asyncio
    async def test_bash_stderr(self):
        result = await self.tool.execute(
            {"command": "echo error >&2", "description": "test stderr"},
            self.ctx
        )
        
        assert not result.is_error
        assert "error" in result.output
    
    def test_bash_definition(self):
        definition = self.tool.get_definition()
        
        assert definition.name == "bash"
        assert "bash" in definition.description.lower()
        assert "command" in definition.parameters["properties"]


class TestReadTool:
    def setup_method(self):
        self.tool = ReadTool()
        self.ctx = ToolContext("session_1", "msg_1", "build")
        
        self.temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False)
        self.temp_file.write("line1\nline2\nline3\n")
        self.temp_file.close()
    
    def teardown_method(self):
        os.unlink(self.temp_file.name)
    
    @pytest.mark.asyncio
    async def test_read_file(self):
        result = await self.tool.execute(
            {"path": self.temp_file.name},
            self.ctx
        )
        
        assert not result.is_error
        assert "line1" in result.output
        assert result.metadata["total_lines"] == 3
    
    @pytest.mark.asyncio
    async def test_read_with_offset(self):
        result = await self.tool.execute(
            {"path": self.temp_file.name, "offset": 1, "limit": 2},
            self.ctx
        )
        
        assert not result.is_error
        assert "line1" not in result.output
        assert "line2" in result.output
    
    @pytest.mark.asyncio
    async def test_read_nonexistent(self):
        result = await self.tool.execute(
            {"path": "/nonexistent/file.txt"},
            self.ctx
        )
        
        assert result.is_error
        assert "not found" in result.error.lower()


class TestEditTool:
    def setup_method(self):
        self.tool = EditTool()
        self.ctx = ToolContext("session_1", "msg_1", "build")
        
        self.temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False)
        self.temp_file.write("old content here")
        self.temp_file.close()
    
    def teardown_method(self):
        if os.path.exists(self.temp_file.name):
            os.unlink(self.temp_file.name)
    
    @pytest.mark.asyncio
    async def test_edit_file(self):
        result = await self.tool.execute(
            {
                "path": self.temp_file.name,
                "old_string": "old content",
                "new_string": "new content"
            },
            self.ctx
        )
        
        assert not result.is_error
        
        with open(self.temp_file.name, 'r') as f:
            content = f.read()
        
        assert "new content" in content
        assert "old content" not in content
    
    @pytest.mark.asyncio
    async def test_edit_nonexistent_string(self):
        result = await self.tool.execute(
            {
                "path": self.temp_file.name,
                "old_string": "not found",
                "new_string": "new"
            },
            self.ctx
        )
        
        assert result.is_error
        assert "not found" in result.error.lower()
    
    @pytest.mark.asyncio
    async def test_edit_nonexistent_file(self):
        result = await self.tool.execute(
            {
                "path": "/nonexistent/file.txt",
                "old_string": "old",
                "new_string": "new"
            },
            self.ctx
        )
        
        assert result.is_error


class TestTaskTool:
    def setup_method(self):
        self.tool = TaskTool()
        self.ctx = ToolContext("session_1", "msg_1", "build")
        
        from ai_coder.core.agent import AgentManager
        AgentManager.reset()
        AgentManager.initialize()
    
    def teardown_method(self):
        from ai_coder.core.agent import AgentManager
        AgentManager.reset()
    
    @pytest.mark.asyncio
    async def test_task_valid_subagent(self):
        result = await self.tool.execute(
            {
                "subagent_type": "explore",
                "description": "Test task",
                "prompt": "Do something"
            },
            self.ctx
        )
        
        assert not result.is_error
        assert "explore" in result.output.lower()
        assert "Do something" in result.output
    
    @pytest.mark.asyncio
    async def test_task_invalid_agent(self):
        result = await self.tool.execute(
            {
                "subagent_type": "nonexistent",
                "description": "Test",
                "prompt": "Do"
            },
            self.ctx
        )
        
        assert result.is_error
        assert "Unknown" in result.error
    
    @pytest.mark.asyncio
    async def test_task_primary_agent(self):
        result = await self.tool.execute(
            {
                "subagent_type": "build",
                "description": "Test",
                "prompt": "Do"
            },
            self.ctx
        )
        
        assert result.is_error
        assert "primary" in result.error.lower()


class TestToolRegistry:
    def setup_method(self):
        ToolRegistry.clear()
    
    def teardown_method(self):
        ToolRegistry.clear()
    
    def test_register_and_get(self):
        tool = BashTool()
        ToolRegistry.register(tool)
        
        retrieved = ToolRegistry.get("bash")
        assert retrieved == tool
    
    def test_get_nonexistent(self):
        result = ToolRegistry.get("nonexistent")
        assert result is None
    
    def test_list(self):
        ToolRegistry.register(BashTool())
        ToolRegistry.register(ReadTool())
        
        tools = ToolRegistry.list()
        assert len(tools) == 2
    
    def test_list_names(self):
        ToolRegistry.register(BashTool())
        ToolRegistry.register(ReadTool())
        
        names = ToolRegistry.list_names()
        assert "bash" in names
        assert "read" in names
    
    def test_get_definitions(self):
        ToolRegistry.register(BashTool())
        
        definitions = ToolRegistry.get_definitions()
        assert len(definitions) == 1
        assert definitions[0].name == "bash"
    
    def test_clear(self):
        ToolRegistry.register(BashTool())
        ToolRegistry.clear()
        
        assert ToolRegistry.list() == []


class TestGlobTool:
    def setup_method(self):
        self.tool = GlobTool()
        self.ctx = ToolContext("session_1", "msg_1", "build")
        
        # Create a temporary directory with test files
        self.temp_dir = tempfile.mkdtemp()
        
        # Create test files
        open(os.path.join(self.temp_dir, "test1.py"), 'w').close()
        open(os.path.join(self.temp_dir, "test2.py"), 'w').close()
        open(os.path.join(self.temp_dir, "readme.md"), 'w').close()
        
        # Create subdirectory
        subdir = os.path.join(self.temp_dir, "subdir")
        os.makedirs(subdir)
        open(os.path.join(subdir, "test3.py"), 'w').close()
    
    def teardown_method(self):
        # Cleanup
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    @pytest.mark.asyncio
    async def test_glob_python_files(self):
        result = await self.tool.execute(
            {"pattern": "*.py", "path": self.temp_dir},
            self.ctx
        )
        
        assert not result.is_error
        assert "test1.py" in result.output
        assert "test2.py" in result.output
        assert "test3.py" not in result.output  # Not in root
    
    @pytest.mark.asyncio
    async def test_glob_recursive(self):
        result = await self.tool.execute(
            {"pattern": "**/*.py", "path": self.temp_dir},
            self.ctx
        )
        
        assert not result.is_error
        assert "test1.py" in result.output
        assert "test2.py" in result.output
        assert "test3.py" in result.output  # Now found recursively
    
    @pytest.mark.asyncio
    async def test_glob_no_pattern(self):
        result = await self.tool.execute(
            {"pattern": "", "path": self.temp_dir},
            self.ctx
        )
        
        assert result.is_error
        assert "No pattern" in result.error
    
    @pytest.mark.asyncio
    async def test_glob_no_matches(self):
        result = await self.tool.execute(
            {"pattern": "*.nonexistent", "path": self.temp_dir},
            self.ctx
        )
        
        assert not result.is_error
        assert "No files found" in result.output


class TestGrepTool:
    def setup_method(self):
        self.tool = GrepTool()
        self.ctx = ToolContext("session_1", "msg_1", "build")
        
        # Create a temporary directory with test files
        self.temp_dir = tempfile.mkdtemp()
        
        # Create test files with content
        with open(os.path.join(self.temp_dir, "file1.py"), 'w') as f:
            f.write("def hello_world():\n    pass\n")
        
        with open(os.path.join(self.temp_dir, "file2.py"), 'w') as f:
            f.write("class MyClass:\n    def hello(self):\n        pass\n")
        
        with open(os.path.join(self.temp_dir, "readme.md"), 'w') as f:
            f.write("# hello world\nThis is a readme\n")
    
    def teardown_method(self):
        # Cleanup
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    @pytest.mark.asyncio
    async def test_grep_find_pattern(self):
        result = await self.tool.execute(
            {"pattern": "hello", "path": self.temp_dir},
            self.ctx
        )
        
        assert not result.is_error
        assert "file1.py" in result.output
        assert "file2.py" in result.output
        assert "readme.md" in result.output
    
    @pytest.mark.asyncio
    async def test_grep_regex_pattern(self):
        result = await self.tool.execute(
            {"pattern": "def .*\\(", "path": self.temp_dir},
            self.ctx
        )
        
        assert not result.is_error
        assert "file1.py" in result.output
        assert "file2.py" in result.output
    
    @pytest.mark.asyncio
    async def test_grep_with_include(self):
        result = await self.tool.execute(
            {"pattern": "hello", "path": self.temp_dir, "include": "*.py"},
            self.ctx
        )
        
        assert not result.is_error
        assert "file1.py" in result.output
        assert "file2.py" in result.output
        assert "readme.md" not in result.output  # Excluded by include pattern
    
    @pytest.mark.asyncio
    async def test_grep_no_pattern(self):
        result = await self.tool.execute(
            {"pattern": "", "path": self.temp_dir},
            self.ctx
        )
        
        assert result.is_error
        assert "No pattern" in result.error
    
    @pytest.mark.asyncio
    async def test_grep_invalid_regex(self):
        result = await self.tool.execute(
            {"pattern": "[invalid", "path": self.temp_dir},
            self.ctx
        )
        
        assert result.is_error
        assert "Invalid regex" in result.error
    
    @pytest.mark.asyncio
    async def test_grep_no_matches(self):
        result = await self.tool.execute(
            {"pattern": "nonexistent_pattern_xyz", "path": self.temp_dir},
            self.ctx
        )
        
        assert not result.is_error
        assert "No files found" in result.output
