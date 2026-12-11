#!/usr/bin/env python3
"""Ask the local code model for pyo synthesis code and print it to stdout.

Standalone helper for testing sound-design prompts outside the GUI:

    python tools/codellama_worker.py --prompt-file prompt.txt

Works with any OpenAI-compatible local server (LM Studio, Ollama) via
llm_backend.py; the model is whatever is loaded (or DADA_CODE_MODEL / --model).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import llm_backend  # noqa: E402


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--prompt-file", required=True)
    p.add_argument("--model", default=None, help="override the auto-detected model")
    args = p.parse_args()

    if not os.path.exists(args.prompt_file):
        print(f"ERROR: prompt file not found: {args.prompt_file}", file=sys.stderr)
        sys.exit(3)
    if args.model:
        os.environ["DADA_CODE_MODEL"] = args.model
    if not llm_backend.available():
        print("ERROR: no local LLM server (start LM Studio's server or Ollama)", file=sys.stderr)
        sys.exit(2)

    with open(args.prompt_file, "r", encoding="utf-8") as f:
        prompt = f.read()

    r = llm_backend.chat("code", [
        {"role": "system", "content": "You are an expert audio synthesis programmer. Generate clean Python code using pyo."},
        {"role": "user", "content": prompt},
    ], max_tokens=700)
    if not r.ok:
        print(f"ERROR: no answer from {r.model}", file=sys.stderr)
        sys.exit(4)
    print(r.text)


if __name__ == "__main__":
    main()
