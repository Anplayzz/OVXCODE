# OVXCODE 3.2.0

OVXCODE is a Termux-focused hybrid developer terminal with a manual plugin manager and a first plugin-runtime layer. It does **not** bundle an AI model, paid AI API, or autonomous AI builder.

## Install from this source archive (Termux)

Extract the ZIP, open the extracted `OVXCODE-3.2.0` folder in Termux, then run:

```bash
bash start.sh
```

Open a new Termux session (or run `source ~/.bashrc`) and start OVXCODE from any directory:

```bash
ovx
```

The installer uses an isolated Python virtual environment under `~/.local/share/ovxcode/`. It leaves `~/.ovxcode` plugin data, marketplaces, configuration, and project folders untouched.

## Package installation status

The repository includes a Termux Debian package build recipe under `packaging/termux/`. Build a local `.deb` with:

```bash
bash packaging/termux/build-deb.sh
```

A user can test a locally built package with `dpkg -i ovxcode_3.2.0_all.deb` (after satisfying its dependencies). **`pkg install ovxcode` is not available until the project publishes this package in a signed Termux-compatible APT repository and users add that repository.** This ZIP does not silently claim that a public package repository already exists.

## Plugin Center

Run `/plugin` to open the interactive Plugin Center.

- **Discover:** search plugins in configured marketplaces.
- **Installed:** inspect and export skills into the current project.
- **Runtime:** inspect detected plugin components and see what OVXCODE can currently support.
- **Marketplaces:** add and manage GitHub marketplace repositories.
- Search text is handled by the search field; ordinary letters are not global shortcuts.
- Tab / Shift+Tab changes tabs; Up/Down selects; Enter opens details/actions; Esc closes or returns.

## Plugin runtime capabilities

| Component | OVXCODE 3.2.0 behavior |
|---|---|
| Agent Skills (`SKILL.md`) | Detects and exports skill folders into the current project's `.ovxcode/plugins/` directory for manual use |
| Python scripts | Lists scripts; `/plugin run <plugin> <script.py> [args...]` asks for confirmation before execution |
| Plugin command files | Detects and reports configured command resources; it does not pretend to host every Claude command format |
| MCP servers | Detects metadata only; an MCP client/adapter is not included in this release |
| Hooks | Detects metadata only; never auto-runs hooks |
| LSP servers | Detects metadata only; an LSP client/adapter is not included in this release |
| Agents | Metadata only; no AI model is bundled or invoked |

Activate a skill plugin in a project with:

```text
/plugin use ui-ux-pro-max
```

This copies the discovered skill directories into `.ovxcode/plugins/ui-ux-pro-max/skills/` and writes `.ovxcode/plugins.json` plus `.ovxcode/BUILDER_CONTEXT.md`. Developers can read and use those resources in their editor or build workflow without an AI API.

Inspect runtime support:

```text
/plugin runtime ui-ux-pro-max
```

Run a trusted Python script only after reviewing its source:

```text
/plugin run <plugin> <script.py> [args...]
```

## Main commands

```text
/help
/about
/settings
/plugin
/plugin marketplace add <owner/repo>
/plugin marketplace list
/plugin install <plugin[@marketplace]>
/plugin list
/plugin inspect <plugin>
/plugin runtime <plugin>
/plugin use <plugin>
/plugin deactivate <plugin>
/plugin run <plugin> <script.py> [args...]
/plugin remove <plugin>
/pkg install <package>
/pkg update
/pkg upgrade
/project create <name>
/clear
/exit
```

Anything not starting with `/` is passed to the Termux shell.

## Security

Marketplace repositories and plugins are third-party content. Review them before installing or using them. OVXCODE blocks symlinked plugin installs, validates plugin paths, requires explicit confirmation before running plugin Python scripts, and does not automatically execute hooks, MCP servers, LSP servers, or arbitrary scripts.
