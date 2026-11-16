"""HTTP fetching with Reddit-block-aware retries.

Reddit aggressively blocks datacenter IPs (403) on its JSON API and sometimes
on HTML pages. This module:
  - sends full browser-like headers by default,
  - honours REDDIT_COOKIE (a logged-in session cookie string) when set,
  - retries with backoff on 403/429/5xx,
  - allows a base-URL override (REDDIT_BASE_URL) for proxies/mirrors.
Uses only the standard library.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

BROWSER_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
}


class FetchError(Exception):
    def __init__(self, url, status, body_preview=""):
        super().__init__(f"HTTP {status} for {url}: {body_preview[:200]}")
        self.url = url
        self.status = status


def user_agent():
    return os.environ.get("REDDIT_USER_AGENT", DEFAULT_UA)


def http_get(url, accept=None, retries=4, timeout=30):
    """GET url with browser-like headers and backoff. Returns response text."""
    headers = dict(BROWSER_HEADERS)
    headers["User-Agent"] = user_agent()
    if accept:
        headers["Accept"] = accept
    cookie = os.environ.get("REDDIT_COOKIE")
    if cookie:
        headers["Cookie"] = cookie
    delay = 2.0
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last = e
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                pass
            if e.code in (403, 429) or e.code >= 500:
                time.sleep(delay)
                delay *= 2
                continue
            raise FetchError(url, e.code, body)
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            time.sleep(delay)
            delay *= 2
    if isinstance(last, urllib.error.HTTPError):
        raise FetchError(url, last.code)
    raise FetchError(url, 0, str(last))


def resolve_thread_url(url):
    """Normalise any Reddit thread URL (incl. redd.it and /s/ short links)
    to (post_id, canonical_url)."""
    url = url.strip()
    if "redd.it/" in url or "/s/" in url:
        # Follow redirects to the canonical URL.
        req = urllib.request.Request(url, headers={"User-Agent": user_agent()})
        with urllib.request.urlopen(req, timeout=30) as resp:
            url = resp.geturl()
    m = None
    for pat in (r"/comments/([a-z0-9]+)", r"^https?://(?:www\.)?reddit\.com/([a-z0-9]+)/?$"):
        m = __import__("re").search(pat, url, __import__("re").I)
        if m:
            break
    if not m:
        raise ValueError(f"Could not find a Reddit post id in URL: {url}")
    post_id = m.group(1)
    return post_id, url


def base_url(host="www.reddit.com"):
    return os.environ.get("REDDIT_BASE_URL", f"https://{host}").rstrip("/")
