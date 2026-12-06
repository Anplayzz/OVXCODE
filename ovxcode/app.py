from __future__ import annotations
from prompt_toolkit import PromptSession
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.styles import Style
from . import __version__
from .config import APP_DIR, ensure_layout
from .commands import CommandRouter
from .ui import banner, console

class OVXCompleter(Completer):
    COMMANDS = [
        "/help", "/about", "/clear", "/exit", "/settings", "/plugin",
        "/plugin marketplace add ", "/plugin marketplace list",
        "/plugin install ", "/plugin list", "/plugin inspect ", "/plugin runtime ",
        "/plugin use ", "/plugin deactivate ", "/plugin remove ",
        "/plugin run ", "/pkg install ", "/pkg update", "/pkg upgrade",
        "/pkg search ", "/project create ",
    ]
    def get_completions(self, document, complete_event):
        text = document.text_before_cursor
        if not text.startswith("/"):
            return
        for item in self.COMMANDS:
            if item.startswith(text):
                yield Completion(item[len(text):], start_position=0)

STYLE = Style.from_dict({
    "prompt": "bold #aeb4ff",
    "path": "#8dd9b7",
    "separator": "bold #d7a6ff",
    "bottom-toolbar": "bg:#111923 #b2bfdc",
})

def main():
    ensure_layout()
    history_path = APP_DIR / "history"
    session = PromptSession(
        history=FileHistory(str(history_path)),
        auto_suggest=AutoSuggestFromHistory(),
        completer=OVXCompleter(),
        complete_while_typing=True,
        key_bindings=KeyBindings(),
        style=STYLE,
        enable_history_search=True,
    )
    running = True
    def stop():
        nonlocal running
        running = False
    router = CommandRouter(stop)
    console.clear()
    banner(__version__)
    console.print("[ovx.muted]Type /help for commands · Tab to complete · Ctrl-C to cancel[/ovx.muted]")
    while running:
        try:
            raw = session.prompt(
                [("class:prompt", "ovx"), ("class:separator", " ❯ "), ("class:path", str(__import__("pathlib").Path.cwd()) + " ")],
                bottom_toolbar=f" OVXCODE {__version__}  |  HYBRID TERMINAL  |  TAB: COMPLETE  |  CTRL-C: CLEAR",
            )
        except KeyboardInterrupt:
            console.print("[ovx.muted]Input cancelled.[/ovx.muted]")
            continue
        except EOFError:
            break
        try:
            router.handle(raw)
        except KeyboardInterrupt:
            console.print("[ovx.muted]Command interrupted.[/ovx.muted]")
        except Exception as exc:
            console.print(f"[bold red]OVXCODE internal error:[/bold red] {exc}")
    console.print("[ovx.muted]OVXCODE session closed.[/ovx.muted]")
