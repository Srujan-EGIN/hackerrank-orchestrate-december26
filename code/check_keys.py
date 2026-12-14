"""List visible model IDs only. No prompts, campaign data or inference requests."""
from getpass import getpass
import os
from pathlib import Path
import sys
import httpx


def local_key(name):
    if os.getenv(name):
        return os.environ[name]
    path = Path(__file__).resolve().parents[1] / ".env"
    if path.is_file() and name in {"OPENAI_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"}:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            field, sep, value = line.partition("=")
            if sep and field.strip() == name:
                return value.strip().strip("\"'")
    return None


def candidates(provider, key):
    if provider == "OpenAI":
        url = "https://api.openai.com/v1/models"
        headers = {"Authorization": "Bearer " + key}
    elif provider == "Gemini":
        url = "https://generativelanguage.googleapis.com/v1beta/models"
        headers = {"x-goog-api-key": key}
    else:
        raise ValueError("Unknown provider")
    response = httpx.get(url, headers=headers, timeout=20, follow_redirects=False)
    if response.status_code != 200:
        response.raise_for_status()
    data = response.json()
    if provider == "OpenAI":
        models = [m["id"] for m in data["data"] if m["id"].startswith("gpt-")]
    else:
        models = [m["name"].removeprefix("models/") for m in data["models"]
                  if "generateContent" in m.get("supportedGenerationMethods", [])]
    return sorted(models)


def check(provider, key):
    return "Model listing succeeded. Visible candidates on first page: " + ", ".join(candidates(provider, key))


def main():
    for name, variable in [("OpenAI", "OPENAI_API_KEY"), ("Gemini", "GEMINI_API_KEY")]:
        key = local_key(variable)
        if not key and sys.stdin.isatty():
            key = getpass(f"{variable} (hidden, Enter to skip): ")
        if not key:
            print(name, "skipped. Key unavailable.")
            continue
        try:
            print(name, check(name, key))
        except Exception as exc:
            print(name, "check failed", type(exc).__name__)
    print("No inference requested. Free credit and billing status remain unverified.")


if __name__ == "__main__":
    main()
