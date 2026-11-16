# reddit-thread-extractor

Capture a **complete** Reddit comment thread - every comment, including
collapsed and negative-score ones that the default UI hides - and distill it
into a high signal-to-noise digest.

Built because Reddit blocks its JSON API and old.reddit.com from most
datacenter IPs (HTTP 403), so naive scrapers silently return partial threads.
This tool scrapes the server-rendered HTML of the new reddit UI instead and
recursively expands every "more replies" control, exactly like clicking
through the thread by hand.

## What you get

- `<id>-raw.txt` - the full thread, indented by reply depth, with
  `[comment-id] u/author (+score)` headers. Nothing filtered.
- `<id>-capture.json` - structured data: post metadata + every comment
  (id, parent, author, score, created, depth, permalink, body).
- `<id>-meta.json` - capture stats: comments captured vs Reddit's reported
  count, how many were collapsed/negative-score, strategy used.
- `<id>-digest.md` - SNR-filtered digest: noise dropped, substantive
  comments grouped by theme with attribution (see below).

## Install

Python 3.9+, standard library only. No dependencies.

```bash
git clone https://github.com/azjhf-dev/reddit-thread-extractor.git
cd reddit-thread-extractor
```

## Capture a thread

```bash
python3 extract.py "https://www.reddit.com/r/LocalLLaMA/comments/1xx1cu9/..." -o out/
```

Short links (`redd.it/...`, `/s/...`) resolve automatically.

### How the capture works

Three strategies, tried in order until one returns comments:

1. **shreddit_html** (default first): GET the thread page, parse the
   `shreddit-comment` custom elements from the server-rendered HTML, then
   BFS-expand every "more replies" control on every fetched page - both
   forms Reddit uses:
   - `POST /svc/shreddit/more-comments/<sub>/<post>?...` with the `cursor`
     from the `<faceplate-partial>` element (the site's own expander)
   - `/r/<sub>/comments/<id>/comment/<cid>/` permalink pages for deep
     "continue this thread" subtrees
   Comments are deduplicated by id across all pages.
2. **json_api**: `/comments/<id>.json?limit=500&depth=25` plus
   `api/morechildren` for `more` stubs. Best fidelity where it isn't blocked.
3. **old_reddit**: old.reddit.com HTML, best effort.

### If Reddit blocks your network

Reddit 403s most cloud IPs on some or all of these endpoints. Options:

- `REDDIT_COOKIE` - export a logged-in session's `Cookie` header value;
  it is sent with every request.
- `REDDIT_BASE_URL` - point at your own proxy/mirror.
- `REDDIT_USER_AGENT` - override the User-Agent.
- `--from-html` - fetch pages any way you like (e.g. your own browser,
  save-as) and parse offline:

```bash
python3 extract.py --from-html page1.html page2.html -o out/
```

### Offline / CI use with pre-fetched pages

`--from-html` accepts any mix of full pages, comment-tree fragments, and
more-comments responses; everything is parsed and merged by comment id.

## Digest

```bash
python3 digest.py out/1xx1cu9-capture.json            # heuristic, deterministic
python3 digest.py out/1xx1cu9-capture.json --llm      # heuristic + LLM polish
```

The heuristic filter drops one-liners, memes, jokes, "+1"s, and off-topic
noise, and keeps comments carrying information: technical detail, benchmarks,
configs, reasoned disagreement, corrections, and experience reports - always
with `u/author` and score attached. Kept comments are grouped by theme
(benchmarks, quality, hardware support, alternatives, setup, roadmap).

### Optional LLM step

`--llm` sends only the comments that already survived the heuristic filter
to any OpenAI-compatible chat endpoint and asks for a themed digest that
preserves attribution, exact numbers, and genuine disagreement.

| Env var | Default |
| --- | --- |
| `OPENAI_API_KEY` (or `GROQ_API_KEY`) | required for `--llm` |
| `OPENAI_BASE_URL` | `https://api.groq.com/openai/v1` |
| `OPENAI_MODEL` | `llama-3.3-70b-versatile` |

## GitHub Actions

A ready-to-use workflow lives in [`workflows-pending/`](workflows-pending/).
See its README - it becomes active once moved to `.github/workflows/`
(pushing workflow files requires a token with the `workflow` scope).

## Example

[`examples/`](examples/) contains a real capture of
[r/LocalLLaMA - "Basalt 0.4.0: More models, still as fast - Qwen 27B up to 770 tok/s on a 5090"](https://www.reddit.com/r/LocalLLaMA/comments/1xx1cu9/basalt_040_more_models_still_as_fast_qwen_27b_up/).

## License

MIT
