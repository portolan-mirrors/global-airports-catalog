"""Polite, cached Wikidata Query Service client for the `wikidata-airports` builder.

WDQS rate-limits aggressively (observed 2026-12-02: HTTP 429 "Aggressively rate-limiting to 1 req / min"),
so queries run one at a time, at least `MIN_GAP` seconds apart, with retries on 429 and 5xx. Every raw
result is cached as CSV in the source directory next to a manifest that records the query text, the
UTC time and the SHA-256 of each result. The manifest date is the collection's release.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import re
import subprocess
import time
from pathlib import Path

ENDPOINT = "https://query.wikidata.org/sparql"
USER_AGENT = "portolan-mirrors-global-airports (+https://github.com/portolan-mirrors/global-airports-catalog)"
MIN_GAP = 62  # seconds between requests
_last = [0.0]


def _curl(query: str, dest: Path) -> tuple[int, str]:
    hdr = dest.with_suffix(".hdr")
    cmd = ["curl", "-sS", "-m", "300", "-A", USER_AGENT, "-H", "Accept: text/csv", "--get",
           "--data-urlencode", f"query={query}", "-D", str(hdr), "-o", str(dest) + ".part", ENDPOINT]
    p = subprocess.run(cmd, capture_output=True, text=True)
    head = hdr.read_text() if hdr.exists() else ""
    hdr.unlink(missing_ok=True)
    m = re.match(r"HTTP/[\d.]+ (\d+)", head)
    code = int(m.group(1)) if m else 0
    if p.returncode != 0 and code == 0:
        return 0, p.stderr[-300:]
    ra = re.search(r"(?im)^retry-after:\s*(\d+)", head)
    return code, ra.group(1) if ra else ""


def _bad_row(body: bytes, want: list[str] | None) -> str | None:
    """None if every CSV row holds one field per column, else what is wrong with the body.

    The Wikidata Query Service streams the CSV as it reads, so a query that fails part way
    through leaves a complete HTTP 200 with an incomplete body.
    """
    import csv
    import io

    if not body.endswith(b"\n"):
        return "body ends inside a row"
    reader = csv.reader(io.StringIO(body.decode("utf-8", errors="replace")))
    try:
        header = next(reader)
    except StopIteration:
        return "no header"
    n = len(want) if want else len(header)
    for row_number, row in enumerate(reader, start=2):
        if len(row) != n:
            return f"line {row_number} holds {len(row)} of {n} fields"
    return None


def run_query(name: str, query: str, outdir: Path, manifest: dict, force: bool = False) -> Path:
    """Run one SPARQL query to outdir/<name>.csv unless cached; record it in `manifest`."""
    outdir.mkdir(parents=True, exist_ok=True)
    dest = outdir / f"{name}.csv"
    if dest.exists() and dest.stat().st_size > 0 and not force and name in manifest["queries"]:
        return dest
    for attempt in range(1, 9):
        wait = MIN_GAP - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        t0 = dt.datetime.now(dt.timezone.utc)
        code, extra = _curl(query, dest)
        part = Path(str(dest) + ".part")
        if code == 200 and part.exists() and part.stat().st_size > 0:
            body = part.read_bytes()
            first = body.decode(errors="replace").split("\n", 1)[0].strip()
            m = re.match(r"(?is)\s*select\s+(?:distinct\s+)?((?:\?\w+\s*)+)\s*where", query)
            want = re.findall(r"\?(\w+)", m.group(1)) if m else None
            if want is not None and first.split(",") != want:
                code = 599  # not the CSV we asked for (an error body such as 'upstream request timeout')
            elif (bad := _bad_row(body, want)) is not None:
                # The endpoint answers 200 and then fails: it closes the connection inside a
                # row, or writes its own error dump ("SPARQL-QUERY: queryStr=...
                # TimeoutException") into the body it already started. The response carries no
                # Content-Length, so curl reports success. A cached broken body stops the next
                # build with a DuckDB CSV error, so treat it as a failed attempt.
                code = 598
                extra = bad
            else:
                part.rename(dest)
                rows = sum(1 for _ in dest.open("rb")) - 1
                manifest["queries"][name] = {
                    "query": query, "run_at": t0.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                    "rows": rows, "bytes": dest.stat().st_size,
                    "sha256": hashlib.sha256(dest.read_bytes()).hexdigest()}
                print(f"[wdqs] {name}: {rows:,} rows", flush=True)
                return dest
        print(f"[wdqs] {name}: attempt {attempt} failed (HTTP {code} {extra}); backing off", flush=True)
        part.unlink(missing_ok=True)
        time.sleep(int(extra) + 5 if str(extra).isdigit() else 70)
    raise SystemExit(f"WDQS query {name} failed after retries")
