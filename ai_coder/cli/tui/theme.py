from dataclasses import dataclass
from typing import Dict


@dataclass
class ThemeColors:
    primary: str = "#fab283"
    secondary: str = "#5c9cf5"
    accent: str = "#9d7cd8"

    error: str = "#e06c75"
    warning: str = "#f5a742"
    success: str = "#7fd88f"
    info: str = "#56b6c2"

    text: str = "#eeeeee"
    text_muted: str = "#808080"

    background: str = "#0a0a0a"
    background_panel: str = "#141414"
    background_element: str = "#1e1e1e"

    border: str = "#484848"
    border_active: str = "#606060"
    border_subtle: str = "#3c3c3c"

    diff_added: str = "#4fd6be"
    diff_removed: str = "#c53b53"


THEMES: Dict[str, ThemeColors] = {
    "opencode": ThemeColors(),
    "catppuccin": ThemeColors(
        primary="#f5c2e7",
        secondary="#89b4fa",
        accent="#cba6f7",
        error="#f38ba8",
        warning="#fab387",
        success="#a6e3a1",
        info="#94e2d5",
        text="#cdd6f4",
        text_muted="#6c7086",
        background="#1e1e2e",
        background_panel="#24243e",
        background_element="#313244",
        border="#585b70",
        border_active="#7f849c",
        border_subtle="#45475a",
    ),
    "dracula": ThemeColors(
        primary="#ff79c6",
        secondary="#8be9fd",
        accent="#bd93f9",
        error="#ff5555",
        warning="#ffb86c",
        success="#50fa7b",
        info="#8be9fd",
        text="#f8f8f2",
        text_muted="#6272a4",
        background="#282a36",
        background_panel="#2d2f3d",
        background_element="#343746",
        border="#44475a",
        border_active="#6272a4",
        border_subtle="#3b3d4f",
    ),
}


def get_theme(name: str = "opencode") -> ThemeColors:
    return THEMES.get(name, THEMES["opencode"])
