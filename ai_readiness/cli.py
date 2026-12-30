"""Command line: ai-readiness https://example.com"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .checks import run

MARKS = {"pass": "✓", "warn": "!", "fail": "✗", "info": "i"}
COLORS = {"pass": "\033[32m", "warn": "\033[33m", "fail": "\033[31m", "info": "\033[36m"}


def render(report: dict, color: bool) -> str:
    def c(status: str, text: str) -> str:
        return f"{COLORS[status]}{text}\033[0m" if color else text

    lines = [f"\nAI readiness for {report['url']}", f"Score: {report['score']}/100 (grade {report['grade']})\n"]
    for r in report["checks"]:
        pts = f"{r['points']}/{r['max_points']}" if r["max_points"] else "  "
        lines.append(f" {c(r['status'], MARKS[r['status']])} {r['title']:<32} {pts:>6}  {r['detail']}")
    fixes = [r for r in report["checks"] if r["fix"] and r["status"] in ("fail", "warn")]
    if fixes:
        fixes.sort(key=lambda r: (r["status"] != "fail", -(r["max_points"] - r["points"])))
        lines.append("\nFix first:")
        for i, r in enumerate(fixes[:5], 1):
            lines.append(f" {i}. {r['fix']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ai-readiness", description="Check how ready a page is for AI search and AI assistants.")
    p.add_argument("url", nargs="+", help="Page URL, for example https://example.com")
    p.add_argument("--json", action="store_true", help="Print JSON instead of a table")
    p.add_argument("--min-score", type=int, default=0, help="Exit with code 1 if any page scores lower (for CI)")
    p.add_argument("--timeout", type=float, default=15.0, help="Seconds to wait for each request (default 15)")
    p.add_argument("--no-color", action="store_true", help="Plain output")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = p.parse_args(argv)

    reports = [run(u, timeout=args.timeout) for u in args.url]
    if args.json:
        print(json.dumps(reports if len(reports) > 1 else reports[0], indent=2, ensure_ascii=False))
    else:
        color = sys.stdout.isatty() and not args.no_color
        for report in reports:
            print(render(report, color))
    return 1 if any(r["score"] < args.min_score for r in reports) else 0
