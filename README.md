# tech-pulse

A small command-line news aggregator. It fetches the front pages of a few tech
news sites, parses them with BeautifulSoup, ranks and summarizes the headlines,
and writes a clean **Markdown** and/or **JSON** digest.

Sources:

| key          | site                          | data scraped                          |
|--------------|-------------------------------|---------------------------------------|
| `hackernews` | https://news.ycombinator.com/ | title, link, points, comments         |
| `lobsters`   | https://lobste.rs/            | title, link, votes, comments, tags    |
| `slashdot`   | https://slashdot.org/         | title, source link, comments          |

No API keys or accounts are needed.

## How the summary works

The summary is extractive and deterministic. It does not call an LLM.

- **Top headlines**: each story gets a "heat" score in `[0, 1]`:
  `0.8 × engagement / max engagement in that source + 0.2 × front-page position`,
  where engagement is `points + 2 × comments`. Scores are normalized **per source**
  so one large site doesn't push the others out of the list.
- **Trending keywords**: the most common words across all titles, counted once
  per title, with stopwords removed. A word needs at least 2 mentions.
- **Headline sentence**: a one-line overview of the story count, the hottest
  story and the top keywords.

If a source fails (network error, non-200 response, or a layout change that
leaves 0 parsed stories), the digest still builds from the other sources. The
failure is recorded in the output. The exit code is `1` only if **every** source
failed.

## Install

Requires Python 3.9+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt   # or: pip install -e ".[test]"
```

## Run

```bash
python -m tech_pulse                         # Markdown digest to stdout
python -m tech_pulse -f json                 # JSON to stdout
python -m tech_pulse -f both -o out/digest   # writes out/digest.md and out/digest.json
python -m tech_pulse -s hackernews,lobsters -n 5 --per-source 5
```

If you installed with `pip install -e .`, the `tech-pulse` command does the same thing.

Options:

| flag | default | meaning |
|------|---------|---------|
| `-s, --sources` | all | comma-separated source keys |
| `-f, --format` | `markdown` | `markdown`, `json` or `both` |
| `-o, --output` | stdout | output file (base name when `--format both`) |
| `-n, --top` | 10 | number of top headlines |
| `--per-source` | 10 | stories listed under each source |
| `--timeout` | 15 | HTTP timeout in seconds |

Progress messages, including the HTTP status for each source, go to stderr. The
digest itself goes to stdout or to the output file.

### JSON shape

```json
{
  "generated_at": "2026-12-11T04:04:24+00:00",
  "summary": {
    "total_stories": 70, "sources_ok": 3, "sources_total": 3,
    "trending_keywords": [{"keyword": "ai", "count": 5}],
    "headline": "70 stories from Hacker News, Lobsters, Slashdot. Hottest: ..."
  },
  "top_headlines": [
    {"source": "Lobsters", "title": "...", "url": "...", "score": 86, "comments": 37,
     "discussion_url": "...", "tags": ["programming"], "rank": 3, "heat": 0.97}
  ],
  "sources": [
    {"key": "hackernews", "name": "Hacker News", "url": "...", "status_code": 200,
     "ok": true, "error": null, "story_count": 30, "stories": ["..."]}
  ]
}
```

`score` and `comments` are `null` when a site doesn't show them. For example,
Slashdot doesn't show vote counts, and Hacker News job posts have neither.

## Test

```bash
pytest                       # full suite, including live HTTP tests
TECH_PULSE_OFFLINE=1 pytest  # skip the live network tests
pytest -m "not network"      # same thing, using the pytest marker
```

| file | what it covers |
|------|----------------|
| `tests/test_live.py` | **Acceptance 1**: each source returns HTTP 200 and its live HTML parses into stories (needs internet) |
| `tests/test_parsers.py` | **Acceptance 2**: parsers extract titles, links, scores, comments and tags from fixture HTML |
| `tests/test_repo_files.py` | **Acceptance 3**: `README.md` and `LICENSE` exist |
| `tests/test_summarize.py` | ranking, keywords, digest structure, JSON/Markdown rendering, fetch error handling |
| `tests/test_cli.py` | CLI output modes and exit codes, with fetching mocked |

The fixtures in `tests/fixtures/` are small hand-written HTML files that copy
the markup structure of each site. If a site changes its layout, the live tests
fail with a "layout may have changed" message, and the parser in
`tech_pulse/sources.py` needs updating.

## Project layout

```
tech_pulse/
  sources.py    # HTTP fetching + one BeautifulSoup parser per site
  summarize.py  # ranking, keywords, digest assembly
  render.py     # JSON / Markdown output
  cli.py        # argparse entry point (python -m tech_pulse)
tests/
```

## Adding a source

Write a `parse_<site>(html) -> list[Story]` function in `tech_pulse/sources.py`,
register it in `SOURCES`, and add a fixture and a parser test.

## Notes

- Each run makes one request per source, with a `tech-pulse/<version>`
  User-Agent. Please don't run it in a tight loop.
- Scraping depends on each site's HTML. Hacker News also has an official API,
  which would be a more stable option if HTML scraping becomes unreliable.

## License

MIT. See [LICENSE](LICENSE).
