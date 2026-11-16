#!/usr/bin/env python3
"""SNR-filter a captured thread and produce a markdown digest.

Usage:
  python3 digest.py out/<id>-capture.json [-o digest.md] [--llm]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reddit_extractor import digest as dg
from reddit_extractor import llm as llm_mod


def main():
    ap = argparse.ArgumentParser(description="SNR digest of a captured Reddit thread.")
    ap.add_argument("capture_json")
    ap.add_argument("-o", "--out")
    ap.add_argument("--llm", action="store_true",
                    help="Polish with an OpenAI-compatible LLM (env: OPENAI_API_KEY or GROQ_API_KEY, "
                         "OPENAI_BASE_URL default https://api.groq.com/openai/v1, OPENAI_MODEL)")
    args = ap.parse_args()

    with open(args.capture_json, encoding="utf-8") as f:
        data = json.load(f)
    post, comments = data["post"], data["comments"]
    md, kept, dropped = dg.build_digest(post, comments, op_author=post.get("author"))

    if args.llm:
        if not llm_mod.configured():
            print("ERROR: --llm needs OPENAI_API_KEY or GROQ_API_KEY in the environment", file=sys.stderr)
            sys.exit(1)
        md = dg.llm_digest(post, kept, md)

    out = args.out or args.capture_json.replace("-capture.json", "-digest.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write(md if md.endswith("\n") else md + "\n")
    print(f"kept {len(kept)} / {len(comments)} comments; wrote {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
