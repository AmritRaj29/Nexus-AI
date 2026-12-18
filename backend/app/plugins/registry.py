import json
from pathlib import Path
from app.plugins.calculator.plugin import CalculatorPlugin

PLUGIN_DIR = Path(__file__).parent
_PLUGINS = {
    "calculator": {
        "manifest": json.loads((PLUGIN_DIR / "calculator" / "manifest.json").read_text(encoding="utf-8")),
        "instance": CalculatorPlugin(),
        "enabled": True,
    }
}

def list_plugins():
    return [
        {**item["manifest"], "enabled": item["enabled"]}
        for item in _PLUGINS.values()
    ]

def set_plugin_enabled(plugin_id: str, enabled: bool):
    if plugin_id not in _PLUGINS:
        raise KeyError(plugin_id)
    _PLUGINS[plugin_id]["enabled"] = enabled
    return {**_PLUGINS[plugin_id]["manifest"], "enabled": enabled}

def run_plugin(plugin_id: str, payload: dict):
    item = _PLUGINS.get(plugin_id)
    if not item:
        raise KeyError(plugin_id)
    if not item["enabled"]:
        raise PermissionError("This plugin is disabled.")
    return item["instance"].run(payload)
