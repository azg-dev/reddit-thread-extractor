# Example: r/LocalLLaMA Basalt 0.4.0 thread

Thread: https://www.reddit.com/r/LocalLLaMA/comments/1xx1cu9/basalt_040_more_models_still_as_fast_qwen_27b_up/
Captured 2026-11-16.

- Reddit reported 67 comments; the capture holds 58, including 3
  negative-score and 1 collapsed comment. (At capture time a handful of
  very fresh low-score comments were still rendering; deleted comments
  never render at all.)
- `basalt-040-thread-raw.txt` - full thread with reply structure.
- `basalt-040-thread-capture.json` - structured data.
- `basalt-040-thread-meta.json` - capture stats.
- `basalt-040-thread-digest.md` - heuristic SNR digest (36 of 58 comments
  kept; run `digest.py --llm` for the LLM-polished version).
