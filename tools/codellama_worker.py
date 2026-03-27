#!/usr/bin/env python3
"""Small wrapper that calls ollama.chat with a prompt file and prints the LLM output to stdout.

This file is invoked via subprocess with lowered niceness to reduce impact on audio.
"""
import sys
import os
import argparse

try:
    import ollama
except Exception as e:
    print(f"ERROR: failed to import ollama: {e}", file=sys.stderr)
    sys.exit(2)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--prompt-file", required=True)
    p.add_argument("--model", default="codellama:7b")
    args = p.parse_args()

    if not os.path.exists(args.prompt_file):
        print(f"ERROR: prompt file not found: {args.prompt_file}", file=sys.stderr)
        sys.exit(3)

    with open(args.prompt_file, "r", encoding="utf-8") as f:
        prompt = f.read()

    try:
        resp = ollama.chat(
            model=args.model,
            messages=[
                {"role": "system", "content": "You are an expert audio synthesis programmer. Generate clean Python code using pyo."},
                {"role": "user", "content": prompt}
            ],
        )
        # Ollama's client returns message content on resp.message.content in recent versions
        text = resp.message.content if hasattr(resp, 'message') else str(resp)
        # Print raw content to stdout for the parent process to capture
        print(text)
    except Exception as e:
        print(f"ERROR: ollama.chat failed: {e}", file=sys.stderr)
        sys.exit(4)


if __name__ == '__main__':
    main()
