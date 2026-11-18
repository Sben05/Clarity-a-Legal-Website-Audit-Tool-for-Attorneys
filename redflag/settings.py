"""Local settings: the Gemini key and model. Stored in data/settings.json on this computer."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(os.environ.get('CLARITY_DATA_DIR', os.path.join(ROOT, 'data')), 'settings.json')


def load():
    try:
        with open(FILE) as f:
            s = json.load(f)
    except (OSError, ValueError):
        s = {}
    if not s.get("key") and os.environ.get("GEMINI_API_KEY"):
        s["key"] = os.environ["GEMINI_API_KEY"]
    if not s.get("model") and os.environ.get("GEMINI_MODEL"):
        s["model"] = os.environ["GEMINI_MODEL"]
    return s


def save(s):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE, "w") as f:
        json.dump(s, f)
    os.chmod(FILE, 0o600)
