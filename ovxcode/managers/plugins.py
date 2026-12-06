from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path, PurePosixPath

from rich.table import Table

from ..config import PLUGIN_DIR, MARKETPLACE_DIR, load_config, save_config
from ..ui import console, success, warning, error

REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
NAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+$")

def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))

def _safe_relative(value: str) -> Path:
    value = str(value).replace("\\\\", "/")
    posix = PurePosixPath(value)
    if posix.is_absolute() or any(part in ("..", "") for part in posix.parts):
        raise ValueError("Marketplace contains an unsafe relative path.")
    return Path(*[p for p in posix.parts if p not in ("", ".")])

class PluginManager:
    """Manual Claude-compatible marketplace and Agent Skills manager."""

    def _marketplace_catalog(self, root: Path):
        for candidate in (root / ".claude-plugin" / "marketplace.json", root / "marketplace.json"):
            if candidate.is_file():
                return candidate
        return None

    def _plugin_manifest(self, root: Path):
        for candidate in (root / ".claude-plugin" / "plugin.json", root / "plugin.json"):
            if candidate.is_file():
                return candidate
        return None

    def add_marketplace(self, source: str):
        if not REPO_PATTERN.fullmatch(source):
            error("Use a GitHub repository in owner/repo format.")
            return False
        if shutil.which("git") is None:
            error("Git is required. Install it with: pkg install git")
            return False
        owner, repo = source.split("/", 1)
        folder = MARKETPLACE_DIR / f"{owner}-{repo}"
        if folder.exists():
            if not self._marketplace_catalog(folder):
                warning("Repository exists but has no supported marketplace catalog.")
                return False
            self._register_marketplace(source, folder)
            success(f"Marketplace registered: {source}")
            return True
        url = f"https://github.com/{owner}/{repo}.git"
        console.print(f"Cloning [ovx.accent]{source}[/ovx.accent] ...")
        try:
            result = subprocess.run(["git", "clone", "--depth", "1", url, str(folder)],
                                    check=False, timeout=180)
        except (OSError, subprocess.TimeoutExpired) as exc:
            shutil.rmtree(folder, ignore_errors=True)
            error(f"Could not clone marketplace: {exc}")
            return False
        if result.returncode != 0:
            shutil.rmtree(folder, ignore_errors=True)
            error("Git clone failed. Check the repository and network.")
            return False
        catalog_path = self._marketplace_catalog(folder)
        try:
            if not catalog_path:
                raise ValueError("No marketplace.json or .claude-plugin/marketplace.json found.")
            catalog = _read_json(catalog_path)
            if not isinstance(catalog.get("plugins"), list):
                raise ValueError("Catalog must contain a plugins array.")
            for item in catalog["plugins"]:
                if not isinstance(item, dict) or not item.get("name"):
                    raise ValueError("Every plugin entry must be an object with a name.")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            shutil.rmtree(folder, ignore_errors=True)
            error(f"Invalid marketplace catalog: {exc}")
            return False
        self._register_marketplace(source, folder)
        success(f"Marketplace added: {source} ({len(catalog['plugins'])} plugins)")
        return True

    def _register_marketplace(self, source, folder):
        cfg = load_config()
        entries = [x for x in cfg.get("marketplaces", []) if x.get("source", "").lower() != source.lower()]
        entries.append({"source": source, "path": str(folder.resolve())})
        cfg["marketplaces"] = entries
        save_config(cfg)

    def marketplace_entries(self):
        return load_config().get("marketplaces", [])

    def list_marketplaces(self):
        entries = self.marketplace_entries()
        if not entries:
            warning("No marketplaces added yet.")
            return
        table = Table("Marketplace", "Plugins", "Local path")
        for entry in entries:
            root = Path(entry.get("path", ""))
            catalog_path = self._marketplace_catalog(root) if root.is_dir() else None
            try:
                count = str(len(_read_json(catalog_path).get("plugins", []))) if catalog_path else "?"
            except Exception:
                count = "invalid"
            table.add_row(entry.get("source", "?"), count, str(root))
        console.print(table)

    def _catalog_plugins(self):
        found = []
        for marketplace in self.marketplace_entries():
            root = Path(marketplace.get("path", "")).resolve()
            catalog_file = self._marketplace_catalog(root) if root.is_dir() else None
            if not catalog_file:
                continue
            try:
                catalog = _read_json(catalog_file)
            except (OSError, json.JSONDecodeError):
                continue
            market_id = catalog.get("name") or marketplace.get("source", "")
            for item in catalog.get("plugins", []):
                if isinstance(item, dict) and item.get("name"):
                    found.append((item, root, marketplace.get("source", ""), market_id))
        return found

    def discover_plugins(self, query=""):
        query = query.casefold().strip()
        results = []
        for item, root, source, market_id in self._catalog_plugins():
            haystack = " ".join(str(item.get(k, "")) for k in ("name", "description", "version")).casefold()
            if not query or query in haystack:
                results.append({"item": item, "root": root, "source": source, "marketplace_id": market_id})
        return results

    def _find_plugin(self, requested):
        name, _, hint = requested.partition("@")
        matches = []
        for item, root, source, market_id in self._catalog_plugins():
            if item.get("name", "").lower() != name.lower():
                continue
            if hint and hint.lower() not in {source.lower(), market_id.lower(), source.split("/")[-1].lower()}:
                continue
            matches.append((item, root, source, market_id))
        return matches

    def install(self, requested):
        matches = self._find_plugin(requested)
        if not matches:
            error(f"Plugin '{requested}' was not found in configured marketplaces.")
            warning("Add its GitHub marketplace first.")
            return False
        if len(matches) > 1:
            warning("Plugin name is ambiguous. Use plugin@marketplace.")
            return False
        item, market_root, source, market_id = matches[0]
        name = str(item["name"])
        if not NAME_PATTERN.fullmatch(name):
            error("Plugin name contains unsupported characters.")
            return False
        source_value = item.get("source", item.get("path", "./"))
        if isinstance(source_value, dict):
            error("Remote source objects are not supported by this local marketplace adapter.")
            return False
        try:
            rel = _safe_relative(str(source_value or "./"))
            source_dir = (market_root / rel).resolve()
            source_dir.relative_to(market_root.resolve())
        except (ValueError, OSError) as exc:
            error(f"Unsafe plugin source: {exc}")
            return False
        if not source_dir.is_dir():
            error("Plugin source directory does not exist.")
            return False
        manifest = self._plugin_manifest(source_dir)
        if not manifest:
            error("Plugin source has no plugin.json manifest.")
            return False
        try:
            metadata = _read_json(manifest)
            if not isinstance(metadata, dict):
                raise ValueError("Manifest must be a JSON object.")
        except Exception as exc:
            error(f"Invalid plugin manifest: {exc}")
            return False
        destination = PLUGIN_DIR / name
        if destination.exists():
            warning("Plugin already installed.")
            return False
        for path in source_dir.rglob("*"):
            if path.is_symlink():
                error(f"Plugin contains a symbolic link; refusing install: {path.relative_to(source_dir)}")
                return False
        try:
            shutil.copytree(source_dir, destination,
                            ignore=shutil.ignore_patterns(".git", ".github", "node_modules", ".venv", "__pycache__"))
            record = {
                "name": name,
                "version": str(metadata.get("version") or item.get("version") or "unknown"),
                "description": str(metadata.get("description") or item.get("description") or ""),
                "marketplace": source,
                "marketplace_id": market_id,
                "installed_path": str(destination.resolve()),
                "installed_at": datetime.now().isoformat(timespec="seconds"),
                "manifest": str(self._plugin_manifest(destination).relative_to(destination)),
                "capabilities": self._capabilities(metadata),
            }
            (destination / ".ovxcode-install.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        except Exception as exc:
            shutil.rmtree(destination, ignore_errors=True)
            error(f"Installation failed: {exc}")
            return False
        success(f"Installed {name} v{record['version']}.")
        skills = self._discover_skills(destination, metadata)
        if skills:
            console.print(f"[ovx.good]Detected {len(skills)} skill(s):[/ovx.good] " + ", ".join(s["name"] for s in skills))
        else:
            warning("Installed, but no SKILL.md files were detected.")
        inactive = [k for k in ("hooks", "mcpServers", "lspServers") if record["capabilities"].get(k)]
        if inactive:
            warning("Detected " + ", ".join(inactive) + "; these are not started automatically.")
        return True

    def _capabilities(self, metadata):
        return {key: bool(metadata.get(key)) for key in ("skills", "commands", "agents", "hooks", "mcpServers", "lspServers")}

    def _skill_roots(self, plugin_root, metadata):
        configured = metadata.get("skills", [])
        if isinstance(configured, str):
            configured = [configured]
        roots = []
        for value in configured if isinstance(configured, list) else []:
            try:
                rel = _safe_relative(str(value))
                path = (plugin_root / rel).resolve()
                path.relative_to(plugin_root.resolve())
                if path.is_dir():
                    roots.append(path)
            except (ValueError, OSError):
                pass
        for rel in (".claude/skills", ".agents/skills", "skills"):
            candidate = plugin_root / rel
            if candidate.is_dir() and candidate not in roots:
                roots.append(candidate)
        return roots

    def _discover_skills(self, plugin_root, metadata=None):
        metadata = metadata or self._load_installed_metadata(plugin_root)
        found = []
        for root in self._skill_roots(plugin_root, metadata):
            for skill_file in root.rglob("SKILL.md"):
                try:
                    skill_file.resolve().relative_to(plugin_root.resolve())
                    content = skill_file.read_text(encoding="utf-8")
                except (ValueError, OSError, UnicodeError):
                    continue
                name, description = skill_file.parent.name, ""
                front = re.match(r"(?s)^---\s*\n(.*?)\n---", content)
                if front:
                    for line in front.group(1).splitlines():
                        if line.lower().startswith("name:"):
                            name = line.split(":", 1)[1].strip().strip("\"'")
                        elif line.lower().startswith("description:"):
                            description = line.split(":", 1)[1].strip().strip("\"'")
                found.append({"name": name, "path": str(skill_file.parent.resolve()),
                              "skill_file": str(skill_file.resolve()), "description": description})
        return list({x["skill_file"]: x for x in found}.values())

    def _load_installed_metadata(self, root):
        manifest = self._plugin_manifest(root)
        try:
            return _read_json(manifest) if manifest else {}
        except Exception:
            return {}

    def installed_plugins(self):
        rows = [p for p in PLUGIN_DIR.iterdir() if p.is_dir()] if PLUGIN_DIR.exists() else []
        results = []
        for folder in sorted(rows):
            try:
                record = _read_json(folder / ".ovxcode-install.json")
            except Exception:
                record = {}
            results.append({"name": folder.name, "record": record, "skills": self._discover_skills(folder)})
        return results

    def list_plugins(self):
        rows = self.installed_plugins()
        if not rows:
            warning("No plugins installed.")
            return
        table = Table("Plugin", "Version", "Skills", "Description")
        for row in rows:
            rec = row["record"]
            table.add_row(row["name"], str(rec.get("version", "—")), str(len(row["skills"])),
                          str(rec.get("description", "—"))[:72])
        console.print(table)

    def inspect(self, name):
        target = PLUGIN_DIR / name
        if not NAME_PATTERN.fullmatch(name) or not target.is_dir():
            error("That plugin is not installed.")
            return
        try:
            record = _read_json(target / ".ovxcode-install.json")
        except Exception:
            record = {}
        console.print(f"[bold]{target.name}[/bold]  v{record.get('version', 'unknown')}")
        console.print(record.get("description", ""))
        skills = self._discover_skills(target)
        if skills:
            console.print("[bold ovx.accent]Skills[/bold ovx.accent]")
            for skill in skills:
                console.print(f" • {skill['name']}: {skill['description']}")
                console.print(f"   {skill['skill_file']}")
        else:
            warning("No SKILL.md files detected.")

    def use(self, name):
        """Expose plugin skills inside the current project for manual use."""
        target = PLUGIN_DIR / name
        if not NAME_PATTERN.fullmatch(name) or not target.is_dir():
            error("That plugin is not installed.")
            return False
        skills = self._discover_skills(target)
        if not skills:
            error("No discoverable SKILL.md files to activate.")
            return False

        workspace = Path.cwd() / ".ovxcode"
        workspace.mkdir(parents=True, exist_ok=True)
        export_root = workspace / "plugins" / name / "skills"
        export_root.mkdir(parents=True, exist_ok=True)
        exported = []
        try:
            for skill in skills:
                source = Path(skill["path"]).resolve()
                source.relative_to(target.resolve())
                if any(item.is_symlink() for item in source.rglob("*")):
                    raise ValueError(f"Skill contains a symbolic link: {skill['name']}")
                safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "-", skill["name"]).strip(".-") or "skill"
                destination = export_root / safe_name
                if destination.exists():
                    shutil.rmtree(destination)
                shutil.copytree(source, destination,
                                ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv", "node_modules"))
                exported.append({
                    **skill,
                    "path": str(destination.resolve()),
                    "skill_file": str((destination / "SKILL.md").resolve()),
                    "source_path": skill["path"],
                })
        except (OSError, ValueError) as exc:
            error(f"Could not export plugin skills into this project: {exc}")
            return False

        state_file = workspace / "plugins.json"
        try:
            state = _read_json(state_file) if state_file.exists() else {"plugins": []}
            if not isinstance(state, dict) or not isinstance(state.get("plugins", []), list):
                raise ValueError("Invalid plugin state")
        except Exception:
            error("Project .ovxcode/plugins.json is invalid; back it up before changing it.")
            return False
        entries = [x for x in state.get("plugins", []) if x.get("name") != name]
        entries.append({"name": name, "version": self._installed_version(target),
                        "path": str(target.resolve()), "skills": exported})
        state["plugins"] = entries
        state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")

        guide = workspace / "BUILDER_CONTEXT.md"
        lines = ["# OVXCODE Project Plugin Resources", "",
                 "These third-party resources were copied into this project for manual use.",
                 "Read the relevant SKILL.md and review its instructions before applying them.",
                 "OVXCODE does not include an AI model or automatically execute plugin instructions.", ""]
        for plugin in entries:
            lines.append(f"## {plugin['name']} (v{plugin.get('version', 'unknown')})")
            for item in plugin.get("skills", []):
                lines.append(f"- {item['name']}: `{item['skill_file']}`")
                if item.get("description"):
                    lines.append(f"  - {item['description']}")
            lines.append("")
        guide.write_text("\n".join(lines), encoding="utf-8")
        success(f"Activated {name}: exported {len(exported)} skill(s) into this project.")
        console.print(f"[ovx.muted]Project resources: {export_root}[/ovx.muted]")
        console.print("[ovx.muted]Use these files directly in your editor or builder. No AI service is required.[/ovx.muted]")
        return True

    def runtime_inventory(self, name):
        """Describe what OVXCODE can expose or run without implying unsupported adapters."""
        target = PLUGIN_DIR / name
        if not NAME_PATTERN.fullmatch(name) or not target.is_dir():
            error("That plugin is not installed.")
            return None
        record = {}
        try:
            record = _read_json(target / ".ovxcode-install.json")
        except Exception:
            pass
        metadata = self._load_installed_metadata(target)
        skills = self._discover_skills(target, metadata)
        python_scripts = sorted(str(p.relative_to(target)) for p in target.rglob("*.py")
                                if p.is_file() and not any(part in {"__pycache__", ".venv", "node_modules"} for part in p.parts))
        command_files = []
        commands_value = metadata.get("commands", [])
        if isinstance(commands_value, str):
            commands_value = [commands_value]
        for value in commands_value if isinstance(commands_value, list) else []:
            try:
                path = (target / _safe_relative(value)).resolve()
                path.relative_to(target.resolve())
                if path.exists():
                    command_files.append(str(path.relative_to(target)))
            except (ValueError, OSError):
                continue
        return {
            "name": name,
            "version": record.get("version", "unknown"),
            "skills": skills,
            "python_scripts": python_scripts,
            "command_files": command_files,
            "mcp_servers": bool(metadata.get("mcpServers")),
            "hooks": bool(metadata.get("hooks")),
            "lsp_servers": bool(metadata.get("lspServers")),
            "agents": bool(metadata.get("agents")),
        }

    def show_runtime(self, name):
        from rich.table import Table
        data = self.runtime_inventory(name)
        if not data:
            return
        console.print(f"[bold ovx.accent]{data['name']}[/bold ovx.accent] · v{data['version']}")
        table = Table("Component", "Detected", "OVXCODE support")
        table.add_row("Agent Skills", str(len(data["skills"])), "Project export / manual use")
        table.add_row("Python scripts", str(len(data["python_scripts"])), "Explicit run with confirmation")
        table.add_row("Plugin commands", str(len(data["command_files"])), "Inspect files; no automatic command host")
        table.add_row("MCP servers", "Yes" if data["mcp_servers"] else "No", "Detected only; MCP adapter not included")
        table.add_row("Hooks", "Yes" if data["hooks"] else "No", "Detected only; never auto-run")
        table.add_row("LSP servers", "Yes" if data["lsp_servers"] else "No", "Detected only; LSP adapter not included")
        table.add_row("Agents", "Yes" if data["agents"] else "No", "Not run; no AI model included")
        console.print(table)
        if data["skills"]:
            console.print("[bold]Skills[/bold]")
            for item in data["skills"]:
                console.print(f" • {item['name']} — {item['skill_file']}")
        if data["python_scripts"]:
            console.print("[bold]Python scripts (manual execution only)[/bold]")
            for item in data["python_scripts"]:
                console.print(f" • {item}")
        console.print(f"[ovx.muted]Run a script: /plugin run {name} <script.py> [args...][/ovx.muted]")

    def deactivate(self, name):
        state_file = Path.cwd() / ".ovxcode" / "plugins.json"
        if not state_file.exists():
            warning("No plugins are activated in this project.")
            return False
        try:
            state = _read_json(state_file)
        except Exception as exc:
            error(f"Could not read project plugin state: {exc}")
            return False
        before = len(state.get("plugins", []))
        state["plugins"] = [x for x in state.get("plugins", []) if x.get("name") != name]
        if len(state["plugins"]) == before:
            warning(f"{name} is not active in this project.")
            return False
        state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")
        success(f"Deactivated {name} in this project.")
        return True

    def _installed_version(self, target):
        try:
            return _read_json(target / ".ovxcode-install.json").get("version", "unknown")
        except Exception:
            return "unknown"

    def run_script(self, name, script, args):
        target = (PLUGIN_DIR / name).resolve()
        try:
            target.relative_to(PLUGIN_DIR.resolve())
            script_path = (target / _safe_relative(script)).resolve()
            script_path.relative_to(target)
        except (ValueError, OSError) as exc:
            error(f"Unsafe path: {exc}")
            return
        if not target.is_dir() or not script_path.is_file() or script_path.suffix != ".py":
            error("Only Python scripts inside an installed plugin can be run.")
            return
        warning("This executes third-party code. Continue only if you trust the plugin.")
        if console.input("Run this script? [y/N] ").strip().lower() != "y":
            warning("Cancelled.")
            return
        try:
            subprocess.run([sys.executable, str(script_path), *args], cwd=str(Path.cwd()), check=False)
        except (OSError, KeyboardInterrupt) as exc:
            error(f"Could not run plugin script: {exc}")

    def remove(self, name):
        if not NAME_PATTERN.fullmatch(name):
            error("Invalid plugin name.")
            return False
        target = PLUGIN_DIR / name
        if not target.is_dir():
            error("That plugin is not installed.")
            return False
        shutil.rmtree(target)
        success(f"Removed plugin: {name}")
        return True
