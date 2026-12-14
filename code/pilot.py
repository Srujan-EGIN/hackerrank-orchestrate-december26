"""Explicitly authorized single-case API pilot. Keys never enter command arguments."""
import argparse
from contextlib import closing
from getpass import getpass
from pathlib import Path
import sys

from agent import ModelHarness
from check_keys import local_key
from evidence import EvidenceStore
from main import run_preview


def secret(name):
    value = local_key(name)
    if not value and sys.stdin.isatty():
        value = getpass(f"{name} (hidden): ")
    if not value:
        raise ValueError(f"Missing {name}")
    return value


def providers(primary, fallback=None):
    from langchain_openai import ChatOpenAI
    from openai import APIConnectionError, RateLimitError, InternalServerError
    first = ChatOpenAI(model=primary, api_key=secret("OPENAI_API_KEY"), max_retries=0,
                       timeout=60, store=False)
    active = [("openai", primary, first)]
    if fallback:
        from langchain_google_genai import ChatGoogleGenerativeAI
        second = ChatGoogleGenerativeAI(model=fallback, api_key=secret("GEMINI_API_KEY"),
                                        vertexai=False, max_retries=0, timeout=60)
        active.append(("google", fallback, second))
    return active, (APIConnectionError, RateLimitError, InternalServerError)


def groq_provider():
    from langchain_openai import ChatOpenAI
    from langchain_core.rate_limiters import InMemoryRateLimiter
    name = "openai/gpt-oss-120b"
    # Space out growing tool histories to reduce bursts on Groq's free plan.
    limiter = InMemoryRateLimiter(requests_per_second=1/22, max_bucket_size=1)
    model = ChatOpenAI(model=name, api_key=secret("GROQ_API_KEY"),
                       base_url="https://api.groq.com/openai/v1",
                       use_responses_api=False, max_retries=0, timeout=90,
                       temperature=0, reasoning_effort="low", rate_limiter=limiter)
    return [("groq", name, model)], ()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--openai-model")
    source.add_argument("--groq", action="store_true", help="Groq only, openai/gpt-oss-120b")
    parser.add_argument("--gemini-model", help="Optional fallback model")
    parser.add_argument("--confirmed-free", action="store_true",
                        help="All selected models have verified free access and spending controls")
    args = parser.parse_args()
    if args.groq and args.gemini_model:
        parser.error("Groq pilot runs without fallback.")
    if not args.confirmed_free:
        parser.error("Live calls disabled. Confirm free access and no paid overage.")
    if not sys.stdin.isatty():
        if not local_key("GROQ_API_KEY" if args.groq else "OPENAI_API_KEY") or (args.gemini_model and not local_key("GEMINI_API_KEY")):
            parser.error("Configure keys for the selected providers.")
    with closing(EvidenceStore()) as store:
        if args.case not in store.requests:
            parser.error("Unknown case")
        folder = Path(__file__).resolve().parents[1] / ".runs" / "agent" / args.case
        try:
            if args.groq:
                folder = folder.parent.parent / "groq" / args.case
            config = groq_provider() if args.groq else providers(args.openai_model, args.gemini_model)
            agent = ModelHarness(store, *config)
            summary = run_preview(agent, [args.case], folder)
        except Exception as exc:
            # Never print provider exception bodies, headers or credential fragments.
            raise SystemExit(f"Pilot stopped ({type(exc).__name__}). Check configuration and trace.") from None
        print(summary)


if __name__ == "__main__":
    main()
