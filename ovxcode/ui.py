from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.theme import Theme

theme = Theme({
    "ovx.accent": "bold #2a6cff",
    "ovx.purple": "bold #d7a6ff",
    "ovx.muted": "#9baab5",
    "ovx.good": "#9ed9c4",
    "ovx.warn": "#f4cc91",
    "ovx.error": "#ff8f9e",
})
console = Console(theme=theme, highlight=False)

def banner(version):
    title = Text()
    title.append("OVX", style="bold #2a6cff")
    title.append("CODE", style="bold #d7a6ff")
    title.append(f"  v{version}", style="bold #9baab5")
    body = Text("A focused workspace for building. Your tools. Your terminal.", style="white")
    console.print(Panel.fit(body, title=title, border_style="#d7a6ff", padding=(0, 2)))

def success(message):
    console.print(f"[ovx.good]✓[/ovx.good] {message}")

def warning(message):
    console.print(f"[ovx.warn]![/ovx.warn] {message}")

def error(message):
    console.print(f"[ovx.error]×[/ovx.error] {message}")
