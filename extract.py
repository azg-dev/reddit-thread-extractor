#!/usr/bin/env python3
"""Capture a full Reddit thread (all comments incl. collapsed/low-score).

Usage:
  python3 extract.py <thread-url-or-shortlink> [-o outdir] [--sort score|old] [--strategy auto|html|json]
  python3 extract.py --from-html page1.html page2.html ... [-o outdir]
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reddit_extractor import capture as cap
from reddit_extractor import fetch, parse


def log(*a):
    print(*a, file=sys.stderr)


def from_html(paths):
    post = None
    comments = {}
    for path in paths:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        p, cs, _partials, _links = parse.parse_shreddit(text)
        if p and not post:
            post = p
        for c in cs:
            if c["id"] in comments:
                cap.merge_comment(comments[c["id"]], c)
            else:
                comments[c["id"]] = c
        cap.assign_parents(cs)
    return post or {}, list(comments.values())


def main():
    ap = argparse.ArgumentParser(description="Capture a full Reddit comment thread.")
    ap.add_argument("url", nargs="?", help="Reddit thread URL, redd.it or /s/ short link")
    ap.add_argument("--from-html", nargs="+", metavar="FILE",
                    help="Parse pre-fetched HTML pages instead of fetching (offline/CI use)")
    ap.add_argument("-o", "--outdir", default="out")
    ap.add_argument("--sort", choices=["score", "old"], default="score",
                    help="top-level comment order in the raw capture (default: score)")
    ap.add_argument("--strategy", choices=["auto", "html", "json"], default="auto")
    ap.add_argument("--max-pages", type=int, default=250)
    args = ap.parse_args()

    if args.from_html:
        post, comments = from_html(args.from_html)
        strategy, pages = "from_html", len(args.from_html)
    else:
        if not args.url:
            ap.error("a thread URL is required unless --from-html is used")
        post_id, canon = fetch.resolve_thread_url(args.url)
        log(f"post id: {post_id}")
        post, comments, strategy, pages = cap.capture(post_id, canon, args.strategy, log)

    if not comments:
        log("ERROR: no comments captured.")
        sys.exit(1)

    roots = cap.build_tree(comments)
    os.makedirs(args.outdir, exist_ok=True)
    slug = (post.get("id") or "thread")
    raw_path = os.path.join(args.outdir, f"{slug}-raw.txt")
    json_path = os.path.join(args.outdir, f"{slug}-capture.json")
    meta_path = os.path.join(args.outdir, f"{slug}-meta.json")

    with open(raw_path, "w", encoding="utf-8") as f:
        f.write(cap.render_raw(post, roots, args.sort))
    serial = []
    for c in comments:
        d = {k: v for k, v in c.items() if k != "children"}
        serial.append(d)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"post": post, "comments": serial}, f, ensure_ascii=False, indent=1)
    neg = sum(1 for c in comments if (c.get("score") or 0) < 0)
    collapsed = sum(1 for c in comments if c.get("collapsed"))
    meta = {
        "captured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "strategy": strategy, "pages": pages,
        "comments_captured": len(comments),
        "comments_reported_by_reddit": (post or {}).get("comment_count"),
        "negative_score": neg, "collapsed": collapsed,
        "post": {k: (post or {}).get(k) for k in ("id", "title", "author", "score", "permalink")},
    }
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    log(f"captured {len(comments)} comments "
        f"(reddit reports {meta['comments_reported_by_reddit']}) "
        f"incl. {neg} negative-score, {collapsed} collapsed")
    log(f"wrote {raw_path}\nwrote {json_path}\nwrote {meta_path}")


if __name__ == "__main__":
    main()
