"""SNR digest: drop noise, keep substantive comments, group by theme.

Two modes:
  - heuristic (default, no dependencies, deterministic)
  - LLM-polished (optional; see llm.py) - the heuristic filter runs first and
    only kept comments are sent to the model.
"""
import html
import re

NOISE_PATTERNS = [
    r"^\s*(this|nice|lol+|lmao|lmfao|haha+|wow|cool|based|same|same here|\+1|upvoted|agreed|yup|yes|no|ok|okay)\W*$",
    r"came here to (say|post) this",
    r"underrated comment",
    r"^(thanks|thank you|ty)\W*$",
    r"r/whoosh|r/wooo?sh",
    r"^\W*$",
]
NOISE_RE = re.compile("|".join(f"(?:{p})" for p in NOISE_PATTERNS), re.I)

SUBSTANCE_HINTS = re.compile(
    r"(https?://|\d+(\.\d+)?\s?(tok/s|t/s|gb|gib|mb|w|%|k tokens?|tokens?/s)|"
    r"```|\b(benchmark|kld|top-1|quant|iq\d|q\d_k|nvfp4|bf16|fp16|int8|kernel|vram|"
    r"prefill|decode|context|regression|workaround|config|error|bug|fork|pull request|pr #)\b)",
    re.I)

THEMES = [
    ("Quality, quantization & accuracy", r"kld|top-1|quant|nvfp4|bf16|fp16|int8|q4_k|q\d_k|iq\d|quality|degradation|wikitext|perplexity|swe-?bench|terminal-?bench"),
    ("Speed claims & independent benchmarks", r"tok/s|t/s|prefill|decode|throughput|benchmark|latency|speculative|structured output|tokens/s|speed"),
    ("Hardware support & compatibility", r"\b(5090|5080|5070|4090|4080|3090|3080|gpu|vram|amd|rdna|ada|ampere|blackwell|windows|linux|multi-?gpu|layer split)\b"),
    ("Alternatives & comparisons", r"vs\.?|versus|compared|alternative|fork|adamant|ninfer|infernix|llama\.cpp|vllm|strata|faster than"),
    ("Setup, config & usage reports", r"config|setting|install|setup|windows|swap|ram|mmap|expert-?cache|kv|tuning|guide|how (to|do)"),
    ("Release scope & roadmap", r"roadmap|upcoming|planned|wip|work in progress|support for|next release|qwen 4|video|files in chat|router|multi model"),
]


def is_noise(comment):
    body = (comment.get("body") or "").strip()
    if not body or body in ("[deleted]", "[removed]"):
        return True
    if NOISE_RE.search(body):
        return True
    if len(body) < 60 and not SUBSTANCE_HINTS.search(body):
        return True
    return False


def keep(comment, op_author=None):
    """SNR decision with attribution kept. OP/dev replies always survive
    unless they are pure noise."""
    body = (comment.get("body") or "").strip()
    if not body or body in ("[deleted]", "[removed]"):
        return False
    if is_noise(comment):
        return False
    if op_author and comment.get("author") == op_author:
        return True
    if SUBSTANCE_HINTS.search(body):
        return True
    if len(body) >= 120:
        return True
    if (comment.get("score") or 0) >= 5 and len(body) >= 60:
        return True
    return False


def theme_of(comment):
    body = comment.get("body") or ""
    for name, pat in THEMES:
        if re.search(pat, body, re.I):
            return name
    return "Other substantive discussion"


def build_digest(post, comments, op_author=None):
    """Return (digest_markdown, kept, dropped)."""
    kept, dropped = [], []
    for c in comments:
        (kept if keep(c, op_author) else dropped).append(c)
    groups = {}
    for c in kept:
        groups.setdefault(theme_of(c), []).append(c)
    lines = []
    title = post.get("title") or "(untitled)"
    lines.append(f"# Thread digest - {html.escape(title)}")
    lines.append("")
    url = post.get('url') or post.get('permalink') or ''
    if url.startswith('/'):
        url = 'https://www.reddit.com' + url
    lines.append(f"**Thread:** {url}")
    if post.get("author"):
        lines.append(f"**OP:** u/{post['author']} | **Score:** {post.get('score','?')}")
    lines.append(f"**Comments:** {len(comments)} captured, {len(kept)} kept, {len(dropped)} filtered as noise")
    lines.append("")
    for name, _ in THEMES:
        if name not in groups:
            continue
        lines.append(f"## {name}")
        lines.append("")
        for c in sorted(groups[name], key=lambda x: -(x.get("score") or 0)):
            body = " ".join((c.get("body") or "").split())
            lines.append(f"- **u/{c.get('author','?')}** ({c.get('score','?')}): {body}")
        lines.append("")
    if "Other substantive discussion" in groups:
        lines.append("## Other substantive discussion")
        lines.append("")
        for c in sorted(groups["Other substantive discussion"], key=lambda x: -(x.get("score") or 0)):
            body = " ".join((c.get("body") or "").split())
            lines.append(f"- **u/{c.get('author','?')}** ({c.get('score','?')}): {body}")
        lines.append("")
    return "\n".join(lines), kept, dropped


LLM_SYSTEM = (
    "You are filtering and summarising a Reddit comment thread for an expert reader. "
    "You are given the substantive comments that survived a heuristic filter, as "
    "author/score/depth/body. Produce a markdown digest grouped by theme. Rules: "
    "keep attribution (u/username and score) on every claim; keep exact numbers, "
    "configs, links and corrections; preserve genuine disagreement - do not flatten "
    "it into consensus; drop hype, jokes and thanks. End with a short 'Open questions' "
    "section listing claims that were disputed but not resolved.")


def llm_digest(post, kept, heuristic_md):
    from . import llm
    payload = [f"POST: {post.get('title','')} by u/{post.get('author','?')} (+{post.get('score','?')})\n"]
    for c in kept:
        body = " ".join((c.get("body") or "").split())
        payload.append(f"[depth {c.get('depth',0)}] u/{c.get('author','?')} ({c.get('score','?')}): {body}")
    payload.append("\n---\nHeuristic pre-digest for reference:\n" + heuristic_md[:6000])
    return llm.chat(LLM_SYSTEM, "\n".join(payload))
