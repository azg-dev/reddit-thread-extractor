# workflows-pending/

`extract.yml` is the finished GitHub Actions workflow for this repo, but it
is **not active yet**.

GitHub refuses pushes that add or modify files under `.github/workflows/`
unless the pushing token has the `workflow` scope. The token currently in use
has only the `repo` scope, so this file waits here.

## To activate

1. Give the token the `workflow` scope
   (github.com/settings/tokens -> edit token -> tick `workflow`), or use a
   new fine-grained token with **Actions: Read and write** on this repo.
2. Move the file:

   ```bash
   mkdir -p .github/workflows
   git mv workflows-pending/extract.yml .github/workflows/extract.yml
   git commit -m "Enable extract workflow"
   git push
   ```

3. Optional secrets (repo Settings -> Secrets and variables -> Actions):
   - `REDDIT_COOKIE` - Cookie header value from a logged-in reddit.com
     session. Strongly recommended: Reddit blocks GitHub-hosted runner IPs
     on the JSON API, and sometimes on HTML pages too. The cookie is sent
     with every request (`REDDIT_COOKIE` env var is read automatically).
   - `GROQ_API_KEY` - enables the LLM-polished digest when a run's
     `use_llm` input is true.

4. Run it: Actions -> "Extract Reddit thread" -> Run workflow -> paste a
   thread URL. Artifacts contain the raw capture, structured JSON, stats,
   and the digest.

Without `REDDIT_COOKIE` the workflow may still work - the HTML strategy
with browser-like headers sometimes gets through - but expect intermittent
403s from GitHub-hosted runners.
