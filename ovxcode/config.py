from pathlib import Path
import json

APP_DIR = Path.home() / ".ovxcode"
CONFIG_FILE = APP_DIR / "config.json"
PLUGIN_DIR = APP_DIR / "plugins"
MARKETPLACE_DIR = APP_DIR / "marketplaces"
CACHE_DIR = APP_DIR / "cache"

DEFAULT_CONFIG = {
    "theme": "cyan",
    "shell": "/data/data/com.termux/files/usr/bin/bash",
    "marketplaces": [],
    "first_run": True,
}

def ensure_layout():
    for path in (APP_DIR, PLUGIN_DIR, MARKETPLACE_DIR, CACHE_DIR):
        path.mkdir(parents=True, exist_ok=True)
    if not CONFIG_FILE.exists():
        save_config(DEFAULT_CONFIG.copy())

def load_config():
    ensure_layout()
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Config must be a JSON object")
        merged = DEFAULT_CONFIG.copy()
        merged.update(data)
        return merged
    except (OSError, json.JSONDecodeError, ValueError):
        return DEFAULT_CONFIG.copy()

def save_config(data):
    APP_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
