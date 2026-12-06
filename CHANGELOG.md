# OVXCODE 3.2.0

- Added a Plugin Runtime tab to Plugin Center.
- Added `/plugin runtime <plugin>` component inventory.
- Project activation now copies discovered Agent Skill folders into the project's `.ovxcode/plugins/` tree, so developers can read/use the files directly in their own editor workflow.
- Retained explicit, confirmation-gated Python script execution.
- Added Termux `start.sh` bootstrap installer that creates an isolated venv and an `ovx` launcher.
- Added a Termux Debian package build recipe. A public APT repository is still required before `pkg install ovxcode` can work for everyone.
- Kept normal search typing free from global single-letter shortcuts.
- No AI model, paid AI API, or automatic AI builder added.
