#!/usr/bin/env python3
"""Build the `reference/wikidata-airports` collection end to end.

    python tools/collections/build_wikidata-airports.py [--refresh] [--fetch-only] [--skip-tiles]

Queries the Wikidata Query Service (CC0) with a handful of flat SPARQL queries, caches every raw
result in sources/reference-wikidata/queries/ (the manifest date is the release), merges them with
DuckDB, matches to OurAirports (tools/refmatch.py) and writes:

  staging/publish/reference/wikidata-airports/wikidata-airports.parquet
  staging/publish/reference/wikidata-airports/wikidata-airports.pmtiles
  catalog/reference/wikidata-airports/{collection.json,README.md,AGENTS.md,styles/*.json}

The queries and why they are flat are in docs/research/identifiers-traffic.md section 1.3 (one grouped
query timed out on WDQS). Every number in the docs is computed here.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from aircommon import (  # noqa: E402
    PUBLIC_BASE, BIN, browser_url, catalog_dir, coll_path, gpio_sort, log as _log, match,
    publish_dir, run, source_dir, step, style_doc, tmp_dir, tylertoo, write_collection,
    write_readme, write_style_files, REGISTRY,
)
import oacommon as oa  # noqa: E402
import refmatch  # noqa: E402
import wdqs  # noqa: E402

ID = "wikidata-airports"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)
QDIR = SRC / "queries"
MANIFEST = QDIR / "manifest.json"
ATTRIBUTION = "Wikidata (CC0)"
LICENSING = "https://www.wikidata.org/wiki/Wikidata:Licensing"
REG_FILE = ROOT / "tools" / "sources.d" / "reference.json"


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Part 0: queries. All restricted to items that carry P239, P238 or P240.
# ---------------------------------------------------------------------------
CODED = "{ ?item wdt:P239 [] } UNION { ?item wdt:P238 [] } UNION { ?item wdt:P240 [] }"
QUERIES = {
    "codes": "SELECT ?item ?p ?v WHERE { VALUES ?p { wdt:P239 wdt:P238 wdt:P240 } ?item ?p ?v }",
    "coord": f"SELECT ?item ?coord ?rank WHERE {{ {CODED} ?item p:P625 ?st . ?st ps:P625 ?coord ; wikibase:rank ?rank }}",
    "country": f"""SELECT ?item ?c ?iso ?cl WHERE {{ {CODED} ?item wdt:P17 ?c .
  OPTIONAL {{ ?c wdt:P297 ?iso }} OPTIONAL {{ ?c rdfs:label ?cl FILTER(LANG(?cl) = 'en') }} }}""",
    "class": f"SELECT ?item ?type WHERE {{ {CODED} ?item wdt:P31 ?type }}",
    "label": f"SELECT ?item ?l WHERE {{ {CODED} ?item rdfs:label ?l FILTER(LANG(?l) = 'en') }}",
    "enwiki": f"SELECT ?item ?a WHERE {{ {CODED} ?a schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> }}",
    "operator": f"""SELECT ?item ?op ?opl WHERE {{ {CODED} ?item wdt:P137 ?op .
  OPTIONAL {{ ?op rdfs:label ?opl FILTER(LANG(?opl) = 'en') }} }}""",
    "status": f"""SELECT ?item ?s ?sl WHERE {{ {CODED} ?item wdt:P5817 ?s .
  OPTIONAL {{ ?s rdfs:label ?sl FILTER(LANG(?sl) = 'en') }} }}""",
    "dates": f"SELECT ?item ?p ?d WHERE {{ {CODED} VALUES ?p {{ wdt:P1619 wdt:P571 wdt:P576 }} ?item ?p ?d }}",
    "patronage": f"""SELECT ?item ?n ?t ?rank ?part WHERE {{ {CODED} ?item p:P3872 ?s .
  ?s ps:P3872 ?n ; wikibase:rank ?rank . OPTIONAL {{ ?s pq:P585 ?t }} OPTIONAL {{ ?s pq:P518 ?part }} }}""",
    "class_labels": f"""SELECT ?c ?l WHERE {{ ?c rdfs:label ?l FILTER(LANG(?l) = 'en')
  {{ SELECT DISTINCT ?c WHERE {{ {CODED} ?item wdt:P31 ?c }} }} }}""",
    "aerodrome_classes": "SELECT DISTINCT ?c WHERE { ?c wdt:P279* wd:Q62447 }",
}


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text())
    return {"endpoint": wdqs.ENDPOINT, "user_agent": wdqs.USER_AGENT, "queries": {}, "date": None}


def fetch(force: bool = False) -> dict:
    QDIR.mkdir(parents=True, exist_ok=True)
    man = load_manifest()
    if force:
        man = {"endpoint": wdqs.ENDPOINT, "user_agent": wdqs.USER_AGENT, "queries": {}, "date": None}
    if man["date"] is None:
        man["date"] = dt.datetime.now(dt.timezone.utc).date().isoformat()
    for name, q in QUERIES.items():
        wdqs.run_query(name, q, QDIR, man, force=force)
        MANIFEST.write_text(json.dumps(man, indent=2) + "\n")
    man["complete"] = True
    MANIFEST.write_text(json.dumps(man, indent=2) + "\n")
    return man


def main_fetch_only() -> int:
    man = fetch(force="--refresh" in sys.argv)
    log(f"fetched {len(man['queries'])} queries, release {man['date']}")
    return 0


if __name__ == "__main__" and "--fetch-only" in sys.argv:
    raise SystemExit(main_fetch_only())
