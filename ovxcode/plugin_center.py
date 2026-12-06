from __future__ import annotations

from prompt_toolkit import Application
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import Layout
from prompt_toolkit.layout.containers import HSplit, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.styles import Style
from prompt_toolkit.filters import Condition
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.widgets import TextArea
from prompt_toolkit.application.current import get_app

from .managers.plugins import PluginManager
from .ui import console, success, warning, error

TABS = ["Plugins", "Discover", "Installed", "Runtime", "Marketplaces"]

class PluginCenter:
    """Keyboard-driven plugin browser inspired by a compact terminal plugin store."""

    def __init__(self):
        self.manager = PluginManager()
        self.tab = 1
        self.query = ""
        self.index = 0
        self.message = "Type to search · ↑/↓ navigate · Enter details/actions · Tab switches tabs · Esc closes"
        self.detail = None
        self.running = True
        self.search = TextArea(height=1, prompt="⌕ Search: ", multiline=False, wrap_lines=False)
        self.search.buffer.on_text_changed += self._search_changed
        self.kb = KeyBindings()
        self._bind_keys()
        self.app = Application(
            layout=Layout(HSplit([
                Window(FormattedTextControl(self._header), height=2),
                self.search,
                Window(FormattedTextControl(self._body), wrap_lines=False),
                Window(FormattedTextControl(self._footer), height=2),
            ])),
            key_bindings=self.kb,
            style=Style.from_dict({
                "": "bg:#08090d #e7eaf0",
                "selected": "bg:#d7d9ff #11131a bold",
                "muted": "#9299a8",
                "accent": "#aeb4ff bold",
                "good": "#8dd9b7",
                "warn": "#f0c987",
            }),
            full_screen=True,
            mouse_support=True,
        )

    def _search_changed(self, _):
        self.query = self.search.text.strip()
        self.index = 0
        self.detail = None
        self.app.invalidate()

    def _bind_keys(self):
        @self.kb.add("c-c")
        @self.kb.add("escape")
        def close(event):
            if self.detail:
                self.detail = None
                self.message = "Back to plugin list"
                event.app.invalidate()
            else:
                event.app.exit()

        @self.kb.add("tab")
        def next_tab(event):
            self.tab = (self.tab + 1) % len(TABS)
            self.index = 0
            self.detail = None
            self.message = "Tab changed"
            event.app.invalidate()

        @self.kb.add("s-tab")
        def prev_tab(event):
            self.tab = (self.tab - 1) % len(TABS)
            self.index = 0
            self.detail = None
            event.app.invalidate()

        @self.kb.add("up")
        def up(event):
            self.index = max(0, self.index - 1)
            event.app.invalidate()

        @self.kb.add("down")
        def down(event):
            self.index = min(max(0, len(self._rows()) - 1), self.index + 1)
            event.app.invalidate()

        @self.kb.add("enter")
        def enter(event):
            self._activate_selected()
            event.app.invalidate()

        # Do not bind ordinary letters globally: the search TextArea must receive
        # every character (including i/u/d/x) as text. Actions are performed
        # with Enter from the details view instead.


    def _rows(self):
        if self.tab == 1:
            return self.manager.discover_plugins(self.query)
        if self.tab == 2:
            return self.manager.installed_plugins()
        if self.tab == 3:
            return self.manager.installed_plugins()
        if self.tab == 4:
            return self.manager.marketplace_entries()
        return []

    def _selected(self):
        rows = self._rows()
        return rows[self.index] if rows and 0 <= self.index < len(rows) else None

    def _row_name(self, row):
        if not row:
            return None
        if self.tab == 1:
            return row["item"].get("name")
        if self.tab in (2, 3):
            return row.get("name")
        return None

    def _activate_selected(self):
        if self.detail:
            kind, row = self.detail
            if kind == "discover":
                name = row["item"].get("name")
                if name:
                    self.manager.install(name)
                    self.message = f"Install requested: {name}"
                self.detail = None
                return
            if kind == "installed":
                name = row.get("name")
                if name:
                    self.manager.use(name)
                    self.message = f"Project resources exported: {name}"
                self.detail = None
                return
            if kind == "runtime":
                self.message = f"Runtime inventory: {row.get('name')} · Esc back"
                return
            self.message = "Marketplace details"
            return
        row = self._selected()
        if not row:
            return
        if self.tab == 1:
            item = row["item"]
            self.detail = ("discover", row)
            self.message = f"{item.get('name')} · I install · Esc back"
        elif self.tab == 2:
            self.detail = ("installed", row)
            self.message = f"{row['name']} · Enter to export project resources · Esc back"
        elif self.tab == 3:
            self.detail = ("runtime", row)
            self.message = f"{row['name']} · Enter runtime inventory"
        elif self.tab == 4:
            self.detail = ("marketplace", row)
            self.message = "Marketplace details"

    def _header(self):
        fragments = [("class:accent", "  /plugin  "), ("", "  ")]
        for i, tab in enumerate(TABS):
            label = f" {tab} "
            fragments.append(("class:selected" if i == self.tab else "class:muted", label))
            fragments.append(("", "  "))
        fragments.append(("class:muted", "  (←/→ or tab to cycle)"))
        return FormattedText(fragments)

    def _body(self):
        if self.detail:
            kind, row = self.detail
            if kind == "discover":
                item = row["item"]
                lines = [
                    ("class:accent", f"  {item.get('name', 'Unknown')}\n"),
                    ("", f"  Marketplace: {row.get('source')}\n"),
                    ("", f"  Version: {item.get('version', 'unknown')}\n\n"),
                    ("", f"  {item.get('description', 'No description supplied.')}\n\n"),
                    ("class:good", "  Press Enter again to install this plugin.\n"),
                    ("class:muted", "  Third-party plugin: review its source before installing.\n"),
                ]
                return FormattedText(lines)
            if kind == "runtime":
                inventory = self.manager.runtime_inventory(row.get("name", "")) or {}
                rec = row.get("record", {})
                lines = [("class:accent", f"  {row['name']}  v{rec.get('version', 'unknown')}\n\n"),
                         ("", f"  Agent Skills: {len(inventory.get('skills', []))} · project export supported\n"),
                         ("", f"  Python scripts: {len(inventory.get('python_scripts', []))} · explicit run with confirmation\n"),
                         ("", f"  Plugin command resources: {len(inventory.get('command_files', []))} · inspect/manual use\n"),
                         ("", f"  MCP servers: {'detected only' if inventory.get('mcp_servers') else 'none detected'}\n"),
                         ("", f"  Hooks: {'detected only; never auto-run' if inventory.get('hooks') else 'none detected'}\n"),
                         ("", f"  LSP servers: {'detected only' if inventory.get('lsp_servers') else 'none detected'}\n"),
                         ("", f"  Agents: {'metadata only; no AI model' if inventory.get('agents') else 'none detected'}\n\n"),
                         ("class:muted", "  Python scripts can be run from the command prompt with /plugin run.\n"),
                         ("class:muted", "  MCP and LSP adapters are not included in this release.\n")]
                for script in inventory.get("python_scripts", []):
                    lines.append(("class:muted", f"  • {script}\n"))
                return FormattedText(lines)
            if kind == "installed":
                rec = row.get("record", {})
                lines = [("class:accent", f"  {row['name']}  v{rec.get('version', 'unknown')}\n"),
                         ("", f"  {rec.get('description', '')}\n"),
                         ("", f"  Detected skills: {len(row.get('skills', []))}\n\n"),
                         ("class:good", "  Press Enter again to export its skills into this project.\n")]
                for skill in row.get("skills", []):
                    lines.append(("", f"  • {skill['name']} — {skill['description']}\n"))
                lines.extend([("", "\n  Esc back · use /plugin deactivate or /plugin remove from the command prompt")])
                return FormattedText(lines)
            return FormattedText([("", f"  {row.get('source')}\n  {row.get('path')}")])

        rows = self._rows()
        lines = []
        if self.tab == 1:
            lines.append(("", f"\n  Discover plugins ({len(rows)})\n"))
            lines.append(("", "  Type to search in the search field below.\n\n"))
            for i, row in enumerate(rows):
                item = row["item"]
                marker = "› " if i == self.index else "  "
                style = "class:selected" if i == self.index else ""
                desc = str(item.get("description", "")).replace("\n", " ")
                lines.append((style, f"{marker}○ {item.get('name')}  ·  {row.get('marketplace_id')}\n"))
                lines.append(("class:muted", f"      {desc[:88]}\n"))
        elif self.tab == 2:
            lines.append(("", f"\n  Installed plugins ({len(rows)})\n\n"))
            for i, row in enumerate(rows):
                rec = row.get("record", {})
                marker = "› " if i == self.index else "  "
                style = "class:selected" if i == self.index else ""
                lines.append((style, f"{marker}● {row['name']}  ·  v{rec.get('version', 'unknown')}  ·  {len(row.get('skills', []))} skills\n"))
                lines.append(("class:muted", f"      {str(rec.get('description', ''))[:88]}\n"))
        elif self.tab == 3:
            lines.append(("", f"\n  Plugin Runtime ({len(rows)})\n\n"))
            for i, row in enumerate(rows):
                marker = "› " if i == self.index else "  "
                style = "class:selected" if i == self.index else ""
                lines.append((style, f"{marker}▣ {row['name']}  ·  {len(row.get('skills', []))} skills\n"))
                lines.append(("class:muted", "      Enter for component support and available resources\n"))
        elif self.tab == 4:
            lines.append(("", f"\n  Marketplaces ({len(rows)})\n\n"))
            for i, row in enumerate(rows):
                marker = "› " if i == self.index else "  "
                style = "class:selected" if i == self.index else ""
                lines.append((style, f"{marker}◆ {row.get('source')}\n"))
                lines.append(("class:muted", f"      {row.get('path')}\n"))
            lines.append(("", "\n  Add one from the command prompt: /plugin marketplace add owner/repo"))
        else:
            lines.append(("", "\n  Plugin Center\n"))
            lines.append(("", "  Browse, install, and manage plugins manually."))
        if not rows:
            lines.append(("class:muted", "\n  Nothing here yet. Add a marketplace or clear your search."))
        return FormattedText(lines)

    def _footer(self):
        hints = "  ↑/↓ navigate · Enter details/action · Tab switch tabs · Esc back/close"
        return FormattedText([("class:muted", f"\n  {self.message}\n{hints}")])

    def run(self):
        self.app.run()
