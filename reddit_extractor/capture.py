"""Thread capture orchestration.

Strategies (tried in order until one yields comments):
  1. shreddit_html - new reddit HTML pages + "more replies" expansion via
     POST /svc/shreddit/more-comments/... partials and /comment/<id>/
     permalink pages. This is the strategy that works when Reddit blocks
     the JSON API (common on datacenter IPs).
  2. json_api      - /comments/<id>.json + api/morechildren (best fidelity
     when not blocked).
  3. old_reddit    - old.reddit.com HTML (best effort).

Offline inputs are also supported (extract.py --from-html / --from-json),
which is how CI runs can consume pages fetched elsewhere.
"""
import json
import re
import urllib.parse

from . import fetch, parse


class Comment:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def merge_comment(dst, src):
    """Fill missing fields of dst from src (same comment seen on two pages)."""
    for k, v in src.items():
        if k == "body":
            if len(v or "") > len(dst.get("body") or ""):
                dst["body"] = v
        elif k == "score":
            if v is not None:
                dst["score"] = v
        elif not dst.get(k) and v:
            dst[k] = v


def assign_parents(ordered):
    """Rebuild parent_id from document order + depth (stack method)."""
    stack = []
    for c in ordered:
        d = c.get("depth") or 0
        while stack and (stack[-1].get("depth") or 0) >= d:
            stack.pop()
        if not c.get("parent_id"):
            c["parent_id"] = stack[-1]["id"] if stack else ""
        stack.append(c)


class ShredditHTMLStrategy:
    """Fetch thread pages, expand every 'more replies' control."""

    name = "shreddit_html"

    def __init__(self, max_pages=250, log=print):
        self.max_pages = max_pages
        self.log = log
        self.comments = {}
        self.post = None
        self.pages_fetched = 0

    def _abs(self, href):
        if href.startswith("http"):
            return href
        return fetch.base_url() + href

    def _ingest(self, html_text, source):
        post, comments, partials, links = parse.parse_shreddit(html_text)
        if post and not self.post:
            self.post = post
        for c in comments:
            if c["id"] in self.comments:
                merge_comment(self.comments[c["id"]], c)
            else:
                self.comments[c["id"]] = c
        assign_parents(comments)
        return partials, links

    def run(self, post_id, thread_url):
        # 1. main page
        html_text = fetch.http_get(self._abs(thread_url) if thread_url.startswith("/") else thread_url)
        self.pages_fetched += 1
        partial_q, link_q = self._ingest(html_text, "main")
        seen_partial, seen_link = set(), set()

        # 2. BFS over more-comments partials and comment permalinks
        while (partial_q or link_q) and self.pages_fetched < self.max_pages:
            if partial_q:
                p = partial_q.pop(0)
                key = (p["src"], tuple(sorted(p["params"].items())))
                if key in seen_partial:
                    continue
                seen_partial.add(key)
                url = self._abs(p["src"].replace("&amp;", "&"))
                body = urllib.parse.urlencode(p["params"]).encode()
                try:
                    text = fetch.http_post(url, body) if hasattr(fetch, "http_post") else self._post(url, body)
                except fetch.FetchError as e:
                    self.log(f"  partial POST failed ({e.status}); falling back to permalink if any")
                    continue
                self.pages_fetched += 1
                ps, ls = self._ingest(text, "partial")
                partial_q.extend(ps)
                for l in ls:
                    if l not in seen_link:
                        link_q.append(l)
            else:
                l = link_q.pop(0)
                base = l.split("?")[0]
                if base in seen_link:
                    continue
                seen_link.add(base)
                try:
                    text = fetch.http_get(self._abs(base))
                except fetch.FetchError:
                    continue
                self.pages_fetched += 1
                ps, ls = self._ingest(text, "permalink")
                partial_q.extend(ps)
                for l2 in ls:
                    if l2.split("?")[0] not in seen_link:
                        link_q.append(l2)
        return self

    def _post(self, url, body):
        import urllib.request, urllib.error, os, time
        headers = {
            "User-Agent": fetch.user_agent(),
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "*/*",
        }
        cookie = os.environ.get("REDDIT_COOKIE")
        if cookie:
            headers["Cookie"] = cookie
        delay = 2.0
        for _ in range(4):
            req = urllib.request.Request(url, data=body, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    return resp.read().decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                if e.code in (403, 429) or e.code >= 500:
                    time.sleep(delay); delay *= 2; continue
                raise fetch.FetchError(url, e.code)
            except urllib.error.URLError as e:
                time.sleep(delay); delay *= 2
        raise fetch.FetchError(url, 0, "max retries")


class JSONAPIStrategy:
    name = "json_api"

    def __init__(self, log=print):
        self.log = log
        self.comments = {}
        self.post = None
        self.pages_fetched = 0

    def _walk(self, children, depth):
        out = []
        for ch in children:
            if ch.get("kind") == "more":
                continue
            if ch.get("kind") != "t1":
                continue
            d = ch["data"]
            out.append({
                "id": d.get("id", ""),
                "parent_id": (d.get("parent_id") or "").replace("t1_", "").replace("t3_", ""),
                "author": d.get("author", ""),
                "score": d.get("score"),
                "created": d.get("created_utc", ""),
                "depth": d.get("depth", depth),
                "permalink": d.get("permalink", ""),
                "collapsed": bool(d.get("collapsed")),
                "body": d.get("body", ""),
            })
            reps = (d.get("replies") or {}).get("data", {}).get("children", []) if isinstance(d.get("replies"), dict) else []
            out.extend(self._walk(reps, depth + 1))
        return out

    def run(self, post_id, thread_url):
        url = f"{fetch.base_url()}/comments/{post_id}.json?limit=500&depth=25&sort=old&raw_json=1"
        data = json.loads(fetch.http_get(url, accept="application/json"))
        self.pages_fetched += 1
        post_data = data[0]["data"]["children"][0]["data"]
        self.post = {
            "id": post_id, "title": post_data.get("title", ""),
            "author": post_data.get("author", ""), "score": post_data.get("score"),
            "created": post_data.get("created_utc", ""), "permalink": post_data.get("permalink", ""),
            "comment_count": post_data.get("num_comments"), "subreddit": post_data.get("subreddit", ""),
            "selftext": post_data.get("selftext", ""),
        }
        for c in self._walk(data[1]["data"]["children"], 0):
            self.comments[c["id"]] = c
        # expand "more" stubs
        mores = []
        def collect(children):
            for ch in children:
                if ch.get("kind") == "more" and ch["data"].get("children"):
                    mores.append(ch["data"]["children"])
                elif ch.get("kind") == "t1" and isinstance(ch["data"].get("replies"), dict):
                    collect(ch["data"]["replies"]["data"]["children"])
        collect(data[1]["data"]["children"])
        for ids in mores:
            for chunk in (ids[i:i + 100] for i in range(0, len(ids), 100)):
                q = urllib.parse.urlencode({
                    "link_id": f"t3_{post_id}", "children": ",".join(chunk),
                    "api_type": "json", "limit_children": "false", "depth": "25", "sort": "old",
                })
                mu = f"{fetch.base_url()}/api/morechildren.json?{q}"
                try:
                    md = json.loads(fetch.http_get(mu, accept="application/json"))
                except (fetch.FetchError, json.JSONDecodeError):
                    continue
                self.pages_fetched += 1
                for thing in md.get("jquery", []):
                    pass  # morechildren returns jquery-ish payload; use "json" key instead
                j = md.get("json", {}).get("data", {}).get("things", [])
                for c in self._walk(j, 0):
                    if c["id"] in self.comments:
                        merge_comment(self.comments[c["id"]], c)
                    else:
                        self.comments[c["id"]] = c
        return self


def capture(post_id, thread_url, strategy="auto", log=print):
    strategies = [ShredditHTMLStrategy, JSONAPIStrategy]
    if strategy == "json":
        strategies = [JSONAPIStrategy]
    elif strategy == "html":
        strategies = [ShredditHTMLStrategy]
    last_err = None
    for cls in strategies:
        s = cls(log=log)
        try:
            s.run(post_id, thread_url)
        except fetch.FetchError as e:
            last_err = e
            log(f"strategy {cls.name} failed: {e}")
            continue
        if s.comments:
            log(f"strategy {cls.name}: {len(s.comments)} comments from {s.pages_fetched} page(s)")
            return s.post or {}, list(s.comments.values()), cls.name, s.pages_fetched
    raise RuntimeError(f"All capture strategies failed. Last error: {last_err}. "
                       "Reddit may be blocking this network - try REDDIT_COOKIE, "
                       "REDDIT_BASE_URL, or --from-html with pages saved from a browser.")


def build_tree(comments):
    by_id = {c["id"]: c for c in comments}
    roots = []
    for c in comments:
        c["children"] = []
    for c in comments:
        p = by_id.get(c.get("parent_id") or "")
        (p["children"] if p else roots).append(c)
    return roots


def render_raw(post, roots, sort="score"):
    def key(c):
        return -(c.get("score") if c.get("score") is not None else -10**9)
    lines = []
    if post:
        lines.append(f"# {post.get('title','')}")
        lines.append(f"u/{post.get('author','?')} (+{post.get('score','?')}) - r/{post.get('subreddit','')}")
        if post.get("selftext"):
            lines.append("")
            lines.append(post["selftext"])
        lines.append("")
    def walk(c, indent):
        score = c.get("score")
        s = f"+{score}" if score is not None and score >= 0 else (str(score) if score is not None else "?")
        flag = " [collapsed]" if c.get("collapsed") else ""
        lines.append(f"{'  ' * indent}[{c['id']}] u/{c.get('author','?')} ({s}){flag}")
        body = (c.get("body") or "").strip()
        for line in body.splitlines():
            lines.append(f"{'  ' * (indent + 1)}{line}")
        kids = sorted(c["children"], key=key) if sort == "score" else c["children"]
        for k in kids:
            walk(k, indent + 1)
    ordered = sorted(roots, key=key) if sort == "score" else roots
    for c in ordered:
        walk(c, 0)
    return "\n".join(lines) + "\n"
