"""Parse Reddit thread HTML (new shreddit UI, with an old.reddit fallback).

Extracts, from server-rendered HTML:
  - post metadata + selftext (shreddit-post)
  - every rendered shreddit-comment (author, score, created, depth, id,
    permalink, body) - including collapsed and negative-score comments
  - "more replies" expanders, both forms Reddit uses:
      * <faceplate-partial class="more-comments-partial" src="/svc/shreddit/
        more-comments/..."> + hidden cursor input  -> POST target
      * plain <a href="/r/.../comment/<id>/"> permalinks          -> GET target
Standard library only (html.parser).
"""
import html as html_mod
import re
from html.parser import HTMLParser

ATTR_RE = re.compile(r'([\w-]+)(?:\s*=\s*"([^"]*)")?')


def parse_attrs(attr_text):
    return {m.group(1): html_mod.unescape(m.group(2) or "") for m in ATTR_RE.finditer(attr_text)}


def new_comment(attrs):
    return {
        "id": (attrs.get("thingid") or "").replace("t1_", ""),
        "parent_id": "",
        "author": attrs.get("author", ""),
        "score": _to_int(attrs.get("score")),
        "created": attrs.get("created", ""),
        "depth": _to_int(attrs.get("depth")) or 0,
        "permalink": attrs.get("permalink", ""),
        "collapsed": "collapsed" in attrs or attrs.get("aria-hidden") == "true",
        "body": "",
    }


def _to_int(v):
    try:
        return int(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


RTJSON_RE = re.compile(r'^(t[13]_[a-z0-9]+)-post-rtjson-content$')


class ShredditParser(HTMLParser):
    """One pass over a page (or comment-tree fragment) of shreddit HTML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.comments = []          # in document order
        self.post = None
        self.more_partials = []     # {src, params{}} for POST expansion
        self.more_links = []        # /r/.../comment/<id>/ hrefs
        self._capture = None        # {"id":..., "depth":int, "parts":[]}
        self._partial = None        # {"src":..., "params":{}}
        self._link = None           # current <a> href while capturing body text

    # -- helpers ---------------------------------------------------------
    def _start_capture(self, tag_id):
        self._capture = {"id": tag_id.rsplit("-post-rtjson-content", 1)[0],
                         "depth": 1, "parts": []}

    def _feed_text(self, data):
        if self._capture is not None:
            self._capture["parts"].append(data)

    # -- HTMLParser hooks ------------------------------------------------
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "shreddit-comment":
            self.comments.append(new_comment(a))
        elif tag == "shreddit-post" and self.post is None:
            self.post = {
                "id": (a.get("id") or a.get("postid") or "").replace("t3_", ""),
                "title": a.get("post-title", ""),
                "author": a.get("author", ""),
                "score": _to_int(a.get("score")),
                "created": a.get("created-timestamp", a.get("created", "")),
                "permalink": a.get("permalink", ""),
                "comment_count": _to_int(a.get("comment-count")),
                "subreddit": a.get("subreddit-prefixed-name", "").replace("r/", ""),
                "selftext": "",
            }
        elif tag == "faceplate-partial" and "more-comments-partial" in (a.get("class") or ""):
            self._partial = {"src": a.get("src", ""), "params": {}}
        elif tag == "input" and self._partial is not None and a.get("type") == "hidden":
            self._partial["params"][a.get("name", "")] = a.get("value", "")
        elif tag == "div":
            rid = a.get("id") or ""
            if RTJSON_RE.match(rid) and self._capture is None:
                self._start_capture(rid)
            elif self._capture is not None:
                self._capture["depth"] += 1
        elif self._capture is not None:
            if tag in ("p", "li", "pre", "blockquote", "tr", "h1", "h2", "h3", "br"):
                self._capture["parts"].append("\n")
            elif tag == "a":
                self._link = a.get("href")
            elif tag in ("pre", "code"):
                self._capture["parts"].append("`")
        # more-replies permalinks (only meaningful outside a comment body)
        if tag == "a":
            href = a.get("href") or ""
            if "/comment/" in href and self._capture is None:
                self.more_links.append(href)

    def handle_endtag(self, tag):
        if tag == "faceplate-partial" and self._partial is not None:
            if self._partial["src"]:
                self.more_partials.append(self._partial)
            self._partial = None
        elif tag == "a":
            self._link = None
        elif tag == "div" and self._capture is not None:
            self._capture["depth"] -= 1
            if self._capture["depth"] <= 0:
                self._finish_capture()

    def handle_data(self, data):
        self._feed_text(data)

    # -- capture finalisation --------------------------------------------
    def _finish_capture(self):
        cap, self._capture = self._capture, None
        text = "".join(cap["parts"])
        text = re.sub(r"[ \t\u00a0]+", " ", text)
        text = re.sub(r" *\n *", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if cap["id"].startswith("t3_"):
            if self.post is not None and not self.post["selftext"]:
                self.post["selftext"] = text
            return
        cid = cap["id"].replace("t1_", "")
        for c in reversed(self.comments):
            if c["id"] == cid:
                c["body"] = text
                return
        # body seen before its element (should not happen); stash anyway
        self.comments.append({"id": cid, "parent_id": "", "author": "", "score": None,
                              "created": "", "depth": 0, "permalink": "",
                              "collapsed": False, "body": text})


def parse_shreddit(html_text):
    p = ShredditParser()
    p.feed(html_text)
    p.close()
    return p.post, p.comments, p.more_partials, p.more_links


# --------------------------------------------------------------------------
# old.reddit.com fallback (best effort)
# --------------------------------------------------------------------------

OLD_COMMENT_RE = re.compile(
    r'<div class="[^"]*\bcomment\b[^"]*"[^>]*\bdata-fullname="(t1_[a-z0-9]+)"[^>]*'
    r'\bdata-author="([^"]*)"[^>]*(?:\bdata-score="([^"]*)")?', re.I)
OLD_BODY_RE = re.compile(
    r'<div class="md">(.*?)</div>\s*(?:<div class="child"|$)', re.S)


def parse_old_reddit(html_text):
    """Best-effort parse of old.reddit comment HTML."""
    comments = []
    for m in OLD_COMMENT_RE.finditer(html_text):
        comments.append({
            "id": m.group(1).replace("t1_", ""),
            "parent_id": "",
            "author": m.group(2),
            "score": _to_int(m.group(3)),
            "created": "",
            "depth": 0,
            "permalink": "",
            "collapsed": False,
            "body": "",
        })
    links = re.findall(r'href="([^"]*/comments/[a-z0-9]+/[^"]*)"[^>]*>\s*load more comments', html_text)
    return None, comments, [], links
