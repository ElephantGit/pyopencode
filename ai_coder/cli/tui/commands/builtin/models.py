from ai_coder.cli.tui.commands.base import command, Command
from ai_coder.config.settings import Config, ModelConfig


@command(
    name="models",
    description="切换当前会话使用的模型",
    usage="/models [model_name]",
    aliases=["model", "m"],
)
class ModelsCommand(Command):
    async def execute(self, args: str) -> bool:
        config = Config.get_instance()

        if args:
            await self._switch_model(args.strip(), config)
        else:
            self._show_model_selector(config)

        return True

    async def _switch_model(self, model_name: str, config: Config):
        available_models = config.list_models()

        if model_name in available_models:
            session = self._get_current_session()
            if session:
                session.model = model_name
                from ai_coder.core.session import SessionStore

                SessionStore.save_session(session)
                self.app.notify(f"已切换到模型: {model_name}")
                self._update_prompt_display(model_name)
        else:
            matches = [m for m in available_models if model_name.lower() in m.lower()]
            if len(matches) == 1:
                await self._switch_model(matches[0], config)
            elif len(matches) > 1:
                self.app.notify(
                    f"多个模型匹配 '{model_name}': {', '.join(matches[:3])}...",
                    severity="warning",
                )
            else:
                self.app.notify(f"未知模型: {model_name}", severity="error")

    def _show_model_selector(self, config: Config):
        from ai_coder.cli.tui.components.dialogs import ModelSelectScreen

        def on_model_selected(model_name: str | None):
            if model_name:
                import asyncio

                asyncio.create_task(self._switch_model(model_name, config))

        self.app.push_screen(ModelSelectScreen(), on_model_selected)

    def _get_current_session(self):
        try:
            chat_view = self.app.query_one("#chat")
            if chat_view and hasattr(chat_view, "session_id") and chat_view.session_id:
                from ai_coder.core.session import SessionStore

                return SessionStore.get_session(chat_view.session_id)
        except Exception:
            pass
        return None

    def _update_prompt_display(self, model_name: str):
        try:
            prompt = self.app.query_one("#chat-prompt")
            if prompt and hasattr(prompt, "set_model"):
                prompt.set_model(model_name)
        except Exception:
            pass
