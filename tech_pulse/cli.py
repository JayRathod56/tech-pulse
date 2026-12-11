"""Command-line entry point: ``python -m tech_pulse``."""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from .render import to_json, to_markdown
from .sources import SOURCES, fetch_source
from .summarize import build_digest


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="tech-pulse", description="Aggregate tech headlines into a digest.")
    p.add_argument("-s", "--sources", default=",".join(SOURCES),
                   help=f"comma-separated sources (default: all). Available: {', '.join(SOURCES)}")
    p.add_argument("-f", "--format", choices=["markdown", "json", "both"], default="markdown",
                   help="output format (default: markdown)")
    p.add_argument("-o", "--output", type=Path,
                   help="output file path. With --format both, used as a base name "
                        "(writes <path>.md and <path>.json). Default: stdout")
    p.add_argument("-n", "--top", type=int, default=10, help="number of top headlines (default: 10)")
    p.add_argument("--per-source", type=int, default=10, help="stories listed per source (default: 10)")
    p.add_argument("--timeout", type=float, default=15, help="HTTP timeout in seconds (default: 15)")
    args = p.parse_args(argv)
    keys = [k.strip().lower() for k in args.sources.split(",") if k.strip()]
    unknown = [k for k in keys if k not in SOURCES]
    if unknown or not keys:
        p.error(f"unknown source(s): {', '.join(unknown) or '(none given)'}")
    args.source_keys = keys
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    selected = [SOURCES[k] for k in args.source_keys]
    with requests.Session() as session, ThreadPoolExecutor(max_workers=len(selected)) as pool:
        results = list(pool.map(lambda src: fetch_source(src, session, args.timeout), selected))

    for r in results:
        status = f"HTTP {r.status_code}" if r.status_code else "no response"
        msg = f"{len(r.stories)} stories" if r.ok else r.error
        print(f"[tech-pulse] {r.source.name}: {status}, {msg}", file=sys.stderr)

    digest = build_digest(results, top_n=args.top, per_source=args.per_source)

    outputs = []
    if args.format in ("markdown", "both"):
        outputs.append((".md", to_markdown(digest)))
    if args.format in ("json", "both"):
        outputs.append((".json", to_json(digest)))

    if args.output is None:
        sys.stdout.write("\n".join(text for _, text in outputs))
    else:
        for ext, text in outputs:
            path = args.output if args.format != "both" else args.output.with_suffix(ext)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            print(f"[tech-pulse] wrote {path}", file=sys.stderr)

    # Exit non-zero only if every source failed.
    return 0 if any(r.ok for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
