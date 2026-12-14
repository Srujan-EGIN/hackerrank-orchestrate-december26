"""Run case_161 against the local Qwen3 model with no cloud fallback."""
import os
from contextlib import closing
from datetime import datetime
from pathlib import Path

for name in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGCHAIN_TRACING"):
    os.environ[name] = "false"

from langchain_ollama import ChatOllama
from agent import ModelHarness, PROMPT
from evidence import EvidenceStore
from main import run_preview


def main():
    name = "qwen3:4b"
    model = ChatOllama(model=name, base_url="http://127.0.0.1:11434",
                       reasoning=True, temperature=0, num_ctx=8192, num_predict=2048,
                       client_kwargs={"trust_env": False, "timeout": 300})
    folder = Path(__file__).resolve().parents[1] / ".runs" / "local" / datetime.now().strftime("%Y%m%d-%H%M%S")
    print(name, folder, flush=True)
    with closing(EvidenceStore()) as store:
        prompt = PROMPT + "\nStart immediately with a tool call. No introductory prose."
        agent = ModelHarness(store, [("ollama", name, model)], (), prompt=prompt)
        print(run_preview(agent, ["case_161"], folder))


if __name__ == "__main__":
    main()
