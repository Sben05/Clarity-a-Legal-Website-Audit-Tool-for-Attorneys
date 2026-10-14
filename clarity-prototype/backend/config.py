"""Backend-only settings; .env is data, never sourced as shell code."""
import os
from pathlib import Path

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


def setting(name, default=""):
    if name in os.environ:
        return os.environ[name]
    if ENV_PATH.is_file():
        for line in ENV_PATH.read_text().splitlines():
            key, separator, value = line.strip().partition("=")
            if separator and key == name:
                return value.strip().strip("\"'")
    return default
