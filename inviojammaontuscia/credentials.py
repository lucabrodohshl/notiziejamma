"""Local credentials shared by the GUI and the legacy scripts."""

import json
import os
import tempfile
from pathlib import Path


CREDENTIALS_FILE = Path(__file__).resolve().parent / "data" / "secrets.json"


def load_credentials(path=CREDENTIALS_FILE):
    path = Path(path)
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def save_credentials(credentials, path=CREDENTIALS_FILE):
    """Write a private local file atomically, with owner-only permissions."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as file:
            temporary_path = Path(file.name)
            json.dump(credentials, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.chmod(temporary_path, 0o600)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def get_credential(name, *environment_names):
    """Prefer the saved app setting, then an explicitly supplied environment variable."""
    value = load_credentials().get(name, "")
    if value:
        return value
    return next((os.environ[key] for key in environment_names if os.environ.get(key)), "")


def get_gemini_key():
    return get_credential("gemini_api_key", "GOOGLE_API_KEY", "GEMINI_API_KEY")
