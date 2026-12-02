"""The SpecStream calls the research agent makes. Standard library only, Python 3.9+.

web_search   GET  /v1/web-search      $5 per 1,000, or $1 per 1,000 with fast=True
extract      POST /v1/extract         $0.80 per 1,000 pages, a page with no text is free
research     POST /v1/research        a cited report: $0.10 quick, $0.30 standard, $1.00 deep
find_table   POST /v1/parse, /v1/capacity/quotes, /v1/capacity/executions, GET /v1/finds/{id}/rows
             Deep Search: rows from the live web with a source URL on each value, never above max_cents
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.specstream.ai"


class SpecStreamError(RuntimeError):
    pass


def _call(method: str, path: str, body: dict | None = None, params: dict | None = None, key: bool = True) -> dict:
    headers = {"Accept": "application/json", "User-Agent": "deep-research-agent-specstream/1.0"}
    if key:
        api_key = os.environ.get("SPECSTREAM_API_KEY", "")
        if not api_key:
            raise SystemExit("Set SPECSTREAM_API_KEY. Create a key under Agents & API at https://specstream.ai/workspace")
        headers["Authorization"] = f"Bearer {api_key}"
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    query = "?" + urllib.parse.urlencode({k: v for k, v in (params or {}).items() if v not in (None, "")}) if params else ""
    request = urllib.request.Request(API + path + query, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=120) as reply:
            payload = json.load(reply)
    except urllib.error.HTTPError as error:
        try:
            message = json.load(error).get("error", {}).get("message")
        except ValueError:
            message = None
        raise SpecStreamError(f"HTTP {error.code}: {message or error.reason}") from None
    return payload.get("data", payload)


def web_search(q: str, fast: bool = False, num: int = 10) -> dict:
    """kind ('fact' or 'list'), answer (value, page, sources), rows and ranked sources (url, title, site, snippet)."""
    return _call("GET", "/v1/web-search", params={"q": q, "num": num, "speed": "fast" if fast else ""})


def extract(urls: list[str], query: str = "", max_chars: int = 4000) -> list[dict]:
    """Each page's url, status, title, published and text. With query, only the passages that answer it."""
    body: dict = {"urls": urls[:20], "format": "markdown"}
    if query:
        body.update(query=query[:2000], max_chars=max_chars)
    return _call("POST", "/v1/extract", body)["results"]


def research(question: str, depth: str = "quick", poll_seconds: int = 10, timeout_seconds: int = 900) -> dict:
    """Start a cited research report and wait for it. report.content has [n] markers; report.citations their pages."""
    started = _call("POST", "/v1/research", {"input": question, "depth": depth})
    deadline = time.time() + timeout_seconds
    while True:
        current = _call("GET", f"/v1/research/{started['id']}")
        if current.get("status") in ("completed", "failed", "cancelled") or time.time() > deadline:
            return current
        time.sleep(poll_seconds)


def find_table(request: str, max_results: int, max_cents: int, wait_seconds: int = 1800) -> dict:
    """Deep Search: read the request, price it, run it only within max_cents, and return its rows."""
    reading = _call("POST", "/v1/parse", {"q": request, "locale": "en-US"}, key=False)
    if reading.get("status") != "runnable":
        return {"status": "needs_edit", "read_as": reading.get("canonical_sentence") or request}
    quote = _call("POST", "/v1/capacity/quotes", {"ast_hash": reading["ast_hash"], "operation": "find", "requested_units": max_results})
    maximum = int(quote.get("maximum_cents") or 0)
    if maximum > max_cents:
        return {"status": "over_maximum", "maximum_cents": maximum, "read_as": reading.get("canonical_sentence")}
    # The same request in the same hour reuses its run, so a retried script never buys the table twice.
    hour = time.strftime("%Y-%m-%dT%H", time.gmtime())
    key = "dra-" + hashlib.sha256(f"{request}|{max_results}|{max_cents}|{hour}".encode()).hexdigest()[:32]
    run = _call("POST", "/v1/capacity/executions", {
        "quote_id": quote["quote_id"], "quote_hash": quote["quote_hash"], "confirm_max_cents": maximum, "idempotency_key": key,
    })
    find_id = run["find_id"]
    deadline = time.time() + wait_seconds
    while True:
        table = rows(find_id)
        if table["status"] in ("completed", "partial", "failed", "cancelled", "expired") or time.time() > deadline:
            return {**table, "maximum_cents": maximum, "read_as": reading.get("canonical_sentence")}
        time.sleep(20)


def rows(find_id: str) -> dict:
    """Every row of a Deep Search run so far, flat: each column, each value's page as <column>_source, the row's
    source_url and checked_at. Reading is free."""
    out, cursor, status = [], "", "running"
    while True:
        page = _call("GET", f"/v1/finds/{find_id}/rows", params={"limit": 100, "cursor": cursor})
        status = page.get("status") or status
        flat = {str(f.get("id")): f for f in page.get("flat_rows") or []}
        for record in page.get("rows") or []:
            extra = flat.get(f"{find_id}:{record.get('entity_id')}", {})
            row = {}
            for cell in record.get("details") or record.get("cells") or []:
                label = str(cell.get("label") or cell.get("column_id") or "").strip()
                if label:
                    row[label] = "" if cell.get("absence") else (cell.get("display") if cell.get("display") is not None else cell.get("value", ""))
            row.update({k: v for k, v in extra.items() if k.endswith("_source") and k[:-7] in extra})
            row["source_url"] = extra.get("source_url", "")
            row["checked_at"] = extra.get("checked_at", "")
            out.append(row)
        nxt = page.get("next_cursor") or ""
        if not nxt or nxt == cursor:
            break
        cursor = nxt
    return {"find_id": find_id, "status": status, "rows": out, "link": f"https://specstream.ai/workspace/collections/{find_id}"}
