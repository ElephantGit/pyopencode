import typer
from typing import Optional

from ai_coder.core.agent import AgentManager
from ai_coder.cli.tui.app import AICoderApp

app = typer.Typer(name="ai-coder", help="AI-powered coding assistant CLI")


@app.command()
def run(
    path: str = typer.Argument(".", help="Working directory"),
    agent: Optional[str] = typer.Option(None, "--agent", "-a", help="Agent to use"),
    no_tui: bool = typer.Option(False, "--no-tui", help="Disable TUI"),
):
    """Start interactive session"""
    AgentManager.initialize()
    
    if no_tui:
        typer.echo("REPL mode not implemented yet")
        raise typer.Exit(1)
    
    tui_app = AICoderApp(agent=agent)
    tui_app.run()


@app.command()
def agent_list():
    """List all available agents"""
    AgentManager.initialize()
    agents = AgentManager.list()
    
    typer.echo("Available agents:")
    for agent in agents:
        mode = agent.mode.value
        native = "(built-in)" if agent.is_native else "(custom)"
        typer.echo(f"  - {agent.name}: {mode} {native}")


@app.command()
def agent_create(
    name: str = typer.Argument(..., help="Agent name"),
    mode: str = typer.Option("subagent", "--mode", help="Agent mode"),
):
    """Create a new agent"""
    typer.echo(f"Creating agent: {name} (mode: {mode})")
    typer.echo("Agent creation not fully implemented yet")


def main():
    app()


if __name__ == "__main__":
    main()
