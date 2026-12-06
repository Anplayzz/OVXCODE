from __future__ import annotations
import os
import shlex
import subprocess
from pathlib import Path
from rich.table import Table
from .ui import console, success, warning, error
from .config import APP_DIR, PLUGIN_DIR, MARKETPLACE_DIR, load_config
from .managers.plugins import PluginManager
from .plugin_center import PluginCenter

HELP = [
    ("/help", "Show command reference"),
    ("/about", "About OVXCODE"),
    ("/clear", "Clear the screen"),
    ("/exit", "Exit OVXCODE"),
    ("/settings", "Show configuration and paths"),
    ("/plugin", "Open interactive Plugin Center"),
    ("/plugin marketplace add <owner/repo>", "Add a GitHub marketplace repository"),
    ("/plugin marketplace list", "List configured marketplaces"),
    ("/plugin install <plugin[@marketplace]>", "Install a marketplace plugin"),
    ("/plugin list", "List installed plugins"),
    ("/plugin inspect <plugin>", "Inspect plugin skills and capabilities"),
    ("/plugin runtime <plugin>", "Show detected components and runtime support"),
    ("/plugin use <plugin>", "Activate plugin metadata in this project"),
    ("/plugin deactivate <plugin>", "Deactivate plugin in this project"),
    ("/plugin run <plugin> <script.py> [args...]", "Explicitly run a plugin Python script"),
    ("/plugin remove <plugin>", "Remove an installed plugin"),
    ("/pkg install <package>", "Install a Termux package"),
    ("/pkg update", "Update Termux package indexes"),
    ("/pkg upgrade", "Upgrade Termux packages"),
    ("/project create <name>", "Create a starter project"),
    ("<shell command>", "Run a normal Termux shell command"),
]

class CommandRouter:
    def __init__(self, on_exit):
        self.on_exit = on_exit
        self.plugins = PluginManager()

    def complete_words(self):
        return [row[0] for row in HELP]

    def handle(self, raw):
        value = raw.strip()
        if not value:
            return
        if not value.startswith("/"):
            self.run_shell(value)
            return
        try:
            args = shlex.split(value)
        except ValueError as exc:
            error(str(exc)); return
        command = args[0].lower()
        if command == "/help":
            table = Table("Command", "Description", border_style="bright_blue")
            for cmd, desc in HELP: table.add_row(cmd, desc)
            console.print(table)
        elif command == "/about":
            console.print("[bold bright_cyan]OVXCODE 3.2[/bold bright_cyan] is a Python-powered hybrid developer terminal.")
            console.print("No AI model or paid AI API is included. Plugins are managed for manual use.")
        elif command == "/clear":
            console.clear()
        elif command == "/exit":
            self.on_exit()
        elif command == "/settings":
            cfg = load_config()
            console.print(f"Home: {APP_DIR}\\nPlugins: {PLUGIN_DIR}\\nMarketplaces: {MARKETPLACE_DIR}\\nConfigured marketplaces: {len(cfg.get('marketplaces', []))}")
        elif command == "/plugin":
            if len(args) == 1:
                PluginCenter().run()
            else:
                self.plugin_command(args[1:])
        elif command == "/pkg":
            self.pkg_command(args[1:])
        elif command == "/project":
            self.project_command(args[1:])
        else:
            error(f"Unknown OVXCODE command: {command}. Type /help.")

    def run_shell(self, command):
        shell = os.environ.get("SHELL") or "/data/data/com.termux/files/usr/bin/bash"
        try:
            subprocess.run(command, shell=True, executable=shell, cwd=os.getcwd())
        except KeyboardInterrupt:
            console.print()
        except OSError as exc:
            error(f"Could not start shell command: {exc}")

    def plugin_command(self, args):
        if not args:
            PluginCenter().run(); return
        action = args[0].lower()
        if action == "marketplace":
            if len(args) >= 3 and args[1] == "add": self.plugins.add_marketplace(args[2])
            elif len(args) >= 2 and args[1] == "list": self.plugins.list_marketplaces()
            else: warning("Usage: /plugin marketplace add <owner/repo> | list")
        elif action == "install" and len(args) >= 2: self.plugins.install(args[1])
        elif action == "list": self.plugins.list_plugins()
        elif action == "inspect" and len(args) >= 2: self.plugins.inspect(args[1])
        elif action == "runtime" and len(args) >= 2: self.plugins.show_runtime(args[1])
        elif action == "use" and len(args) >= 2: self.plugins.use(args[1])
        elif action == "deactivate" and len(args) >= 2: self.plugins.deactivate(args[1])
        elif action == "run" and len(args) >= 3: self.plugins.run_script(args[1], args[2], args[3:])
        elif action == "remove" and len(args) >= 2: self.plugins.remove(args[1])
        else: warning("Usage: /plugin [marketplace add|list | install|list|inspect|runtime|use|deactivate|run|remove]")

    def pkg_command(self, args):
        if not args:
            warning("Usage: /pkg install <name> | update | upgrade"); return
        action = args[0].lower()
        if action not in {"install", "update", "upgrade", "search", "show", "remove"}:
            error(f"Unsupported pkg action: {action}"); return
        if action == "install" and len(args) < 2:
            warning("Usage: /pkg install <package>"); return
        if action in {"search", "show", "remove"} and len(args) < 2:
            warning(f"Usage: /pkg {action} <package>"); return
        cmd = ["pkg", action] + args[1:]
        console.print(f"[ovx.muted]Running: {' '.join(shlex.quote(x) for x in cmd)}[/ovx.muted]")
        try: subprocess.run(cmd, check=False)
        except FileNotFoundError: error("Termux pkg was not found.")
        except KeyboardInterrupt: console.print()

    def project_command(self, args):
        if len(args) < 2 or args[0] != "create":
            warning("Usage: /project create <name>"); return
        name = args[1]
        if name in {".", ".."} or "/" in name or "\\\\" in name:
            error("Choose a simple project folder name."); return
        target = Path.cwd() / name
        try:
            target.mkdir(parents=False, exist_ok=False)
            (target / "README.md").write_text(f"# {name}\\n\\nCreated with OVXCODE 3.2.\\n", encoding="utf-8")
            success(f"Created project: {target}")
        except FileExistsError: error("That folder already exists.")
        except OSError as exc: error(str(exc))
