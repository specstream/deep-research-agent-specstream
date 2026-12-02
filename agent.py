"""A deep research agent on SpecStream: cited answers, cited reports and source-checked tables.

    python agent.py ask "Which EU countries have adopted the AI Act's GPAI code of practice?"
    python agent.py report "How are US hospitals using ambient AI scribes in 2026?" --depth standard
    python agent.py table "Series A fintech startups in Germany that raised in 2026" --max-results 25 --max-usd 5 --verify

ask     search, read the best pages for the passages that answer, search again for pages that would not open,
        and write a Markdown brief where every claim carries its page. About $0.01 a question.
report  SpecStream's research report: a written answer with a citation on each sentence. $0.10 to $1.00.
table   Deep Search builds a table from the live web; --verify reads each row's pages again and marks the
        values a page still states. Never costs more than --max-usd.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from urllib.parse import urlparse

from specstream import SpecStreamError, extract, find_table, research, web_search


def site(url: str) -> str:
    return urlparse(url).netloc.removeprefix("www.")


def ask(question: str, pages: int = 6) -> str:
    # Step 1: one search with the full engine, which also answers a question that has one answer.
    first = web_search(question)
    sources = [s for s in first.get("sources") or [] if s.get("url")]
    # Step 2: read the best pages, one per site, for the passages that answer the question.
    chosen, seen_sites = [], set()
    for s in sources:
        if site(s["url"]) not in seen_sites:
            chosen.append(s)
            seen_sites.add(site(s["url"]))
        if len(chosen) == pages:
            break
    read = extract([s["url"] for s in chosen], query=question, max_chars=2500)
    # Step 3: a page that would not open is searched by its title, and the first copy on another site is read.
    retry = []
    for page, source in zip(read, chosen):
        if page.get("status") != "ok" and source.get("title"):
            alt = web_search(f'"{source["title"][:120]}"', fast=True, num=5).get("sources") or []
            alt = [a for a in alt if a.get("url") and site(a["url"]) not in seen_sites]
            if alt:
                retry.append(alt[0])
                seen_sites.add(site(alt[0]["url"]))
    if retry:
        read += extract([a["url"] for a in retry], query=question, max_chars=2500)
    evidence = [p for p in read if p.get("status") == "ok" and (p.get("text") or "").strip()]

    # Step 4: the answer counts as confirmed when the text of two or more sites states it.
    answer = first.get("answer") or {}
    value = (answer.get("value") or "").strip()
    stating = [p for p in evidence if value and value.lower() in (p.get("text") or "").lower()]
    lines = [f"# {question}", ""]
    if value:
        sites = len({site(p["url"]) for p in stating})
        if sites >= 2:
            mark = f"confirmed: stated on {sites} sites"
        elif sites == 1:
            mark = "stated on 1 site, not confirmed"
        else:
            mark = "from the search engine's reading, not confirmed"
        lines += [f"**Answer:** {value} ({mark}; first read at {answer.get('page', '')})", ""]
    lines += ["## Evidence", ""]
    for n, p in enumerate(evidence, 1):
        passage = re.sub(r"\s+", " ", p.get("text") or "").strip()[:900]
        when = f", published {p['published']}" if p.get("published") else ""
        lines += [f"[{n}] **{p.get('title') or site(p['url'])}** ({site(p['url'])}{when})", f"> {passage}", ""]
    lines += ["## Sources", ""] + [f"[{n}] {p['url']}" for n, p in enumerate(evidence, 1)]
    return "\n".join(lines)


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9.%$]+", " ", str(text).lower()).strip()


def verify(table: list[dict]) -> list[dict]:
    """Read each row's pages again and mark which of its values a page still states."""
    urls = sorted({u for r in table for k, u in r.items() if (k.endswith("_source") or k == "source_url") and u})
    texts: dict[str, str] = {}
    for i in range(0, len(urls), 20):
        for page in extract(urls[i:i + 20]):
            texts[page["url"]] = norm(page.get("text") or "") if page.get("status") == "ok" else ""
    for r in table:
        fields = [k for k in r if not k.endswith("_source") and k not in ("source_url", "checked_at") and str(r[k]).strip()]
        stated = [k for k in fields if norm(r[k]) and norm(r[k]) in texts.get(r.get(f"{k}_source") or r.get("source_url") or "", "")]
        r["verified_fields"] = f"{len(stated)}/{len(fields)}"
    return table


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    a = sub.add_parser("ask")
    a.add_argument("question")
    a.add_argument("--pages", type=int, default=6)
    r = sub.add_parser("report")
    r.add_argument("question")
    r.add_argument("--depth", choices=["quick", "standard", "deep"], default="quick")
    t = sub.add_parser("table")
    t.add_argument("request")
    t.add_argument("--max-results", type=int, default=25)
    t.add_argument("--max-usd", type=float, required=True, help="the most this table may cost; nothing runs above it")
    t.add_argument("--verify", action="store_true", help="read each row's pages again ($0.80 per 1,000 pages)")
    t.add_argument("--csv", default="table.csv")
    args = parser.parse_args()

    try:
        if args.mode == "ask":
            print(ask(args.question, args.pages))
        elif args.mode == "report":
            done = research(args.question, args.depth)
            report = done.get("report") or {}
            print(report.get("content") or f"Report {done.get('id')}: {done.get('status')}")
            for n, c in enumerate(report.get("sources") or [], 1):
                print(f"[{n}] {c.get('url') if isinstance(c, dict) else c}")
        else:
            table = find_table(args.request, args.max_results, round(args.max_usd * 100))
            if table["status"] == "needs_edit":
                raise SystemExit(f'SpecStream read the request as "{table["read_as"]}". Add the place or the conditions every row meets.')
            if table["status"] == "over_maximum":
                raise SystemExit(f"Nothing ran: this table can cost up to ${table['maximum_cents'] / 100:.2f}, above --max-usd.")
            found = verify(table["rows"]) if args.verify else table["rows"]
            if found:
                columns = list(dict.fromkeys(k for row in found for k in row))
                with open(args.csv, "w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=columns)
                    writer.writeheader()
                    writer.writerows(found)
            print(f"{table['read_as']}: {len(found)} rows ({table['status']}), at most ${table['maximum_cents'] / 100:.2f}")
            print(f"Wrote {args.csv}. Open the table: {table['link']}")
    except SpecStreamError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
