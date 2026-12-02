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
    "patronage": f"""SELECT ?item ?n ?t ?prec ?rank ?part ?pl WHERE {{ {CODED} ?item p:P3872 ?s .
  ?s ps:P3872 ?n ; wikibase:rank ?rank . OPTIONAL {{ ?s pq:P585 ?t }}
  OPTIONAL {{ ?s pqv:P585 ?tv . ?tv wikibase:timePrecision ?prec }} OPTIONAL {{ ?s pq:P518 ?part }}
  OPTIONAL {{ ?s pq:P2348 ?per . ?per rdfs:label ?pl FILTER(LANG(?pl) = 'en') }} }}""",
    "property_labels": """SELECT ?p ?l ?d WHERE { VALUES ?p { wd:P239 wd:P238 wd:P240 wd:P625 wd:P3872 wd:P585 wd:P17 wd:P297 wd:P137
  wd:P31 wd:P5817 wd:P1619 wd:P571 wd:P576 wd:P518 wd:P2348 } ?p rdfs:label ?l FILTER(LANG(?l) = 'en')
  OPTIONAL { ?p schema:description ?d FILTER(LANG(?d) = 'en') } }""",
    "aerodrome_classes": "SELECT DISTINCT ?c WHERE { ?c wdt:P279* wd:Q62447 }",
}


CSV_OPTS = "header=true, all_varchar=true, delim=',', quote='\"', escape='\"'"


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text())
    return {"endpoint": wdqs.ENDPOINT, "user_agent": wdqs.USER_AGENT, "queries": {}, "date": None}


def class_labels_query() -> str:
    """Labels of the P31 values seen on the coded items: a VALUES query built from the cached `class` result."""
    import duckdb
    qids = [r[0].rsplit("/", 1)[-1] for r in duckdb.connect().execute(
        f"SELECT DISTINCT type FROM read_csv('{(QDIR / 'class.csv').as_posix()}', {CSV_OPTS})").fetchall()]
    return ("SELECT ?c ?l WHERE { VALUES ?c { " + " ".join(f"wd:{q}" for q in sorted(qids))
            + " } ?c rdfs:label ?l FILTER(LANG(?l) = 'en') }")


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
        if name == "class":
            wdqs.run_query("class_labels", class_labels_query(), QDIR, man, force=force)
            MANIFEST.write_text(json.dumps(man, indent=2) + "\n")
    man["complete"] = True
    MANIFEST.write_text(json.dumps(man, indent=2) + "\n")
    return man



# ---------------------------------------------------------------------------
# Part 1: merge the cached query results into one row per item
# ---------------------------------------------------------------------------
# Classes by precedence for `primary_class`; most specific first. Labels come from Wikidata (class_labels query).
CLASS_PRECEDENCE = [
    ("Q502074", "heliport"), ("Q3143713", "seaplane base"), ("Q2265915", "glider airfield"), ("Q3631092", "airstrip"),
    ("Q695850", "airbase"), ("Q644371", "international airport"), ("Q94993988", "commercial traffic aerodrome"),
    ("Q1248784", "airport"), ("Q62447", "aerodrome"),
]
OTHER_AERODROME = "other aerodrome subclass"
NOT_AERODROME = "not an aerodrome class"
# Statuses (P5817 labels) grouped by this catalog for the status style.
STATUS_GROUPS = {
    "in use": ["in use", "active", "open to the public", "in partial operation"],
    "closed or out of use": ["decommissioned", "permanently closed", "not in operation", "abandoned", "out of service",
                             "demolished or destroyed", "closed to the public", "mothballing", "temporarily closed"],
    "planned or under construction": ["proposed building or structure", "building or structure under construction",
                                      "built but not yet in use", "structure under reconstruction"],
}
STATUS_NONE = "no status stated"


def build_merged(con) -> dict:
    q = lambda n: (QDIR / f"{n}.csv").as_posix()
    csv = lambda n, cols=None: f"read_csv('{q(n)}', {CSV_OPTS})"
    qid = lambda c: f"replace({c}, 'http://www.wikidata.org/entity/', '')"
    con.execute(f"CREATE OR REPLACE TEMP TABLE codes AS SELECT DISTINCT {qid('item')} AS qid, regexp_extract(p, 'P[0-9]+$') AS prop, trim(v) AS v FROM {csv('codes')} WHERE trim(v) <> ''")
    fam = ", ".join(f"'{c}'" for c, _ in CLASS_PRECEDENCE)
    con.execute(f"""CREATE OR REPLACE TEMP TABLE aer AS
        SELECT DISTINCT {qid('c')} AS cls FROM {csv('aerodrome_classes')} UNION SELECT unnest([{fam}])""")
    con.execute(f"CREATE OR REPLACE TEMP TABLE cls AS SELECT DISTINCT {qid('item')} AS qid, {qid('type')} AS cls FROM {csv('class')}")
    con.execute("CREATE OR REPLACE TEMP TABLE air_items AS SELECT DISTINCT qid FROM cls WHERE cls IN (SELECT cls FROM aer)")
    con.execute("""CREATE OR REPLACE TEMP TABLE universe AS
        SELECT qid FROM codes WHERE prop IN ('P239', 'P240')
        UNION SELECT qid FROM codes WHERE prop = 'P238' AND qid IN (SELECT qid FROM air_items)""")
    stats = {}
    stats["raw_items"] = con.execute("SELECT count(DISTINCT qid) FROM codes").fetchone()[0]
    stats["universe"] = con.execute("SELECT count(*) FROM universe").fetchone()[0]
    stats["iata_only_rejected"] = con.execute("""SELECT count(*) FROM (SELECT DISTINCT qid FROM codes WHERE prop = 'P238'
        EXCEPT SELECT qid FROM universe)""").fetchone()[0]
    con.execute("""CREATE OR REPLACE TEMP TABLE code_agg AS
        SELECT qid,
          list(DISTINCT v ORDER BY v) FILTER (WHERE prop = 'P239') AS icaos,
          list(DISTINCT v ORDER BY v) FILTER (WHERE prop = 'P238') AS iatas,
          list(DISTINCT v ORDER BY v) FILTER (WHERE prop = 'P240') AS faas
        FROM codes WHERE qid IN (SELECT qid FROM universe) GROUP BY qid""")
    # coordinates: non-deprecated statements, preferred rank first, then first by text
    con.execute(f"""CREATE OR REPLACE TEMP TABLE coord_best AS
        SELECT qid, coord, n_coords FROM (
          SELECT {qid('item')} AS qid, coord, count(DISTINCT coord) OVER (PARTITION BY item) AS n_coords,
                 row_number() OVER (PARTITION BY item ORDER BY (rank LIKE '%PreferredRank') DESC, coord) AS rn
          FROM (SELECT DISTINCT item, coord, rank FROM {csv('coord')} WHERE rank NOT LIKE '%DeprecatedRank')) WHERE rn = 1""")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE label_en AS SELECT {qid('item')} AS qid, min(l) AS label FROM {csv('label')} GROUP BY 1""")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE country AS
        SELECT qid, c AS country_qid, iso, cl, n FROM (
          SELECT {qid('item')} AS qid, {qid('c')} AS c, iso, cl, count(DISTINCT c) OVER (PARTITION BY item) AS n,
                 row_number() OVER (PARTITION BY item ORDER BY (iso <> '') DESC, iso, c) AS rn
          FROM (SELECT DISTINCT * FROM {csv('country')})) WHERE rn = 1""")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE class_lab AS SELECT {qid('c')} AS cls, min(l) AS label FROM {csv('class_labels')} GROUP BY 1""")
    prec_case = "CASE " + " ".join(f"WHEN list_contains(cl, '{c}') THEN '{n}'" for c, n in CLASS_PRECEDENCE)
    con.execute(f"""CREATE OR REPLACE TEMP TABLE class_agg AS
        SELECT qid, cl AS class_qids, labels AS class_labels,
               {prec_case} WHEN is_aer THEN '{OTHER_AERODROME}' ELSE '{NOT_AERODROME}' END AS class_group,
               is_aer AS is_aerodrome_class
        FROM (SELECT c.qid, list(DISTINCT c.cls ORDER BY c.cls) AS cl,
                     array_to_string(list(DISTINCT coalesce(l.label, c.cls) ORDER BY coalesce(l.label, c.cls)), ' | ') AS labels,
                     bool_or(a.cls IS NOT NULL) AS is_aer
              FROM cls c LEFT JOIN class_lab l ON l.cls = c.cls LEFT JOIN aer a ON a.cls = c.cls GROUP BY c.qid)""")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE operator AS
        SELECT {qid('item')} AS qid, array_to_string(list(DISTINCT coalesce(nullif(opl, ''), {qid('op')}) ORDER BY coalesce(nullif(opl, ''), {qid('op')})), ' | ') AS operator
        FROM {csv('operator')} GROUP BY 1""")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE status AS
        SELECT qid, sl AS operational_status, n FROM (
          SELECT {qid('item')} AS qid, coalesce(nullif(sl, ''), {qid('s')}) AS sl, count(DISTINCT s) OVER (PARTITION BY item) AS n,
                 row_number() OVER (PARTITION BY item ORDER BY coalesce(nullif(sl, ''), s)) AS rn
          FROM (SELECT DISTINCT * FROM {csv('status')})) WHERE rn = 1""")
    iso = lambda col: f"CASE WHEN regexp_matches({col}, '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}') THEN left({col}, 10) END"
    con.execute(f"""CREATE OR REPLACE TEMP TABLE dates AS
        SELECT {qid('item')} AS qid,
               min({iso('d')}) FILTER (WHERE p LIKE '%P1619') AS opening_date,
               min({iso('d')}) FILTER (WHERE p LIKE '%P571') AS inception_date,
               max({iso('d')}) FILTER (WHERE p LIKE '%P576') AS closed_date
        FROM {csv('dates')} GROUP BY 1""")
    # patronage: annual statements only (time precision 9 = year), not deprecated, not 'applies to part'
    con.execute(f"""CREATE OR REPLACE TEMP TABLE pat_all AS
        SELECT DISTINCT {qid('item')} AS qid, try_cast(n AS DOUBLE) AS n, t, prec, rank, part FROM {csv('patronage')}""")
    stats["pat_statements"] = con.execute("SELECT count(*) FROM pat_all").fetchone()[0]
    con.execute("""CREATE OR REPLACE TEMP TABLE pat_ok AS
        SELECT qid, n, left(t, 10) AS d, CAST(left(t, 4) AS INTEGER) AS y, rank FROM pat_all
        WHERE prec = '9' AND (part IS NULL OR part = '') AND rank NOT LIKE '%DeprecatedRank' AND n IS NOT NULL
          AND regexp_matches(t, '^[0-9]{4}-')""")
    con.execute("""CREATE OR REPLACE TEMP TABLE pat AS
        SELECT qid, n AS patronage, y AS patronage_year, d AS patronage_date, k AS patronage_annual_statements FROM (
          SELECT *, count(*) OVER (PARTITION BY qid) AS k,
                 row_number() OVER (PARTITION BY qid ORDER BY d DESC, (rank LIKE '%PreferredRank') DESC, n DESC) AS rn FROM pat_ok) WHERE rn = 1""")
    stats["pat_annual_used"] = con.execute("SELECT count(*) FROM pat_ok").fetchone()[0]
    stats["pat_items_all"] = con.execute("SELECT count(DISTINCT qid) FROM pat_all WHERE qid IN (SELECT qid FROM universe)").fetchone()[0]
    stats["pat_items_used"] = con.execute("SELECT count(*) FROM pat WHERE qid IN (SELECT qid FROM universe)").fetchone()[0]
    stats["pat_prec"] = dict(con.execute("SELECT coalesce(prec, 'none'), count(*) FROM pat_all GROUP BY 1 ORDER BY 2 DESC").fetchall())
    con.execute(f"""CREATE OR REPLACE TEMP TABLE enwiki AS SELECT {qid('item')} AS qid, min(a) AS url FROM {csv('enwiki')} GROUP BY 1""")
    sg = "CASE " + " ".join(f"WHEN s.operational_status IN ({', '.join(repr(x) for x in v)}) THEN '{k}'" for k, v in STATUS_GROUPS.items())
    con.execute(f"""CREATE OR REPLACE TEMP TABLE merged AS
        SELECT u.qid, CAST(substr(u.qid, 2) AS BIGINT) AS qn, l.label AS label_en,
               ca.icaos[1] AS icao, ca.iatas[1] AS iata, ca.faas[1] AS faa,
               array_to_string(list_concat(
                  list_transform(ca.icaos[2:], x -> 'P239:' || x), list_concat(
                  list_transform(ca.iatas[2:], x -> 'P238:' || x), list_transform(ca.faas[2:], x -> 'P240:' || x))), '|') AS other_codes,
               CASE WHEN cb.coord IS NOT NULL THEN CAST(regexp_extract(cb.coord, 'Point\\(([-0-9.eE]+) ', 1) AS DOUBLE) END AS lon,
               CASE WHEN cb.coord IS NOT NULL THEN CAST(regexp_extract(cb.coord, ' ([-0-9.eE]+)\\)', 1) AS DOUBLE) END AS lat,
               coalesce(cb.n_coords, 0) AS n_coords,
               c.country_qid, nullif(c.iso, '') AS country_iso2, c.cl AS country_name,
               ag.class_qids, ag.class_labels, coalesce(ag.class_group, '{NOT_AERODROME}') AS class_group,
               coalesce(ag.is_aerodrome_class, false) AS is_aerodrome_class,
               op.operator, s.operational_status,
               CASE WHEN s.operational_status IS NULL THEN '{STATUS_NONE}' ELSE coalesce({sg} END, 'other status') END AS status_class,
               d.opening_date, d.inception_date, d.closed_date,
               p.patronage, p.patronage_year, p.patronage_date, p.patronage_annual_statements,
               w.url AS wikipedia_en
        FROM universe u
        LEFT JOIN code_agg ca USING (qid) LEFT JOIN label_en l USING (qid) LEFT JOIN coord_best cb USING (qid)
        LEFT JOIN country c USING (qid) LEFT JOIN class_agg ag USING (qid) LEFT JOIN operator op USING (qid)
        LEFT JOIN status s USING (qid) LEFT JOIN dates d USING (qid) LEFT JOIN pat p USING (qid) LEFT JOIN enwiki w USING (qid)""")
    stats["merged"] = con.execute("SELECT count(*) FROM merged").fetchone()[0]
    return stats


# ---------------------------------------------------------------------------
# Part 2: match to OurAirports, write the GeoParquet
# ---------------------------------------------------------------------------
def build_parquet(release: str) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = oa.connect()
    refmatch.prepare(con)
    stats = build_merged(con)
    fam = (f"CASE class_group WHEN 'heliport' THEN 'heliport' WHEN 'seaplane base' THEN 'seaplane' "
           f"WHEN '{NOT_AERODROME}' THEN NULL ELSE 'airport' END")
    wiki = refmatch.wiki_norm_sql("wikipedia_en")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE src AS
        SELECT qn * 8 AS sid, qid AS item, label_en AS name, lon, lat, icao, iata, faa, {wiki} AS wiki, {fam} AS family FROM merged
        UNION ALL
        SELECT qn * 8 + k AS sid, qid, label_en, lon, lat,
               CASE WHEN kind = 'P239' THEN v END, CASE WHEN kind = 'P238' THEN v END, CASE WHEN kind = 'P240' THEN v END, NULL, {fam}
        FROM (SELECT m.*, e.kind, e.v, row_number() OVER (PARTITION BY m.qid ORDER BY e.kind, e.v) AS k
              FROM merged m JOIN (SELECT qid, 'P239' AS kind, unnest(icaos[2:]) AS v FROM code_agg
                                  UNION ALL SELECT qid, 'P238', unnest(iatas[2:]) FROM code_agg
                                  UNION ALL SELECT qid, 'P240', unnest(faas[2:]) FROM code_agg) e USING (qid))
        WHERE k <= 7""")
    mstats = refmatch.match(con, "src", "src_match")
    con.execute("""CREATE OR REPLACE TEMP TABLE item_match AS
        SELECT item, ourairports_id, match_rule, match_rules, match_confidence, match_km, match_name_similarity FROM (
          SELECT s.item, m.*, row_number() OVER (PARTITION BY s.item ORDER BY
             CASE m.match_confidence WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
             length(m.match_rules) - length(replace(m.match_rules, '+', '')) DESC, m.match_km NULLS LAST, m.sid) AS rn
          FROM src s JOIN src_match m ON m.sid = s.sid) WHERE rn = 1""")
    stats["match_items"] = con.execute("SELECT count(*) FROM item_match").fetchone()[0]
    sql = f"""
    SELECT m.qid, 'https://www.wikidata.org/wiki/' || m.qid AS wikidata_url, m.label_en,
           m.icao, m.iata, m.faa, m.other_codes,
           m.country_qid, m.country_iso2, m.country_name,
           m.class_qids, m.class_labels, m.class_group, m.is_aerodrome_class,
           m.operator, m.operational_status, m.status_class, m.opening_date, m.inception_date, m.closed_date,
           m.patronage::BIGINT AS patronage, m.patronage_year::INTEGER AS patronage_year, m.patronage_date,
           m.patronage_annual_statements::INTEGER AS patronage_annual_statements, m.wikipedia_en, m.n_coords::INTEGER AS n_coords,
           CASE WHEN m.icao IS NOT NULL AND m.iata IS NOT NULL THEN 'ICAO and IATA'
                WHEN m.icao IS NOT NULL THEN 'ICAO, no IATA' WHEN m.iata IS NOT NULL THEN 'IATA, no ICAO'
                ELSE 'FAA LID only' END AS code_class,
           CASE WHEN m.patronage >= 10000000 THEN 6 WHEN m.patronage >= 1000000 THEN 5 WHEN m.patronage > 0 THEN 4
                WHEN m.icao IS NOT NULL AND m.iata IS NOT NULL THEN 3 WHEN m.icao IS NOT NULL OR m.iata IS NOT NULL THEN 2 ELSE 1 END::INTEGER AS tile_rank,
           i.ourairports_id, o.ident AS ourairports_ident, o.type AS ourairports_type,
           i.match_rule AS ourairports_match_rule, i.match_rules AS ourairports_match_rules,
           i.match_confidence AS ourairports_match_confidence, i.match_km AS ourairports_match_km,
           i.match_name_similarity AS ourairports_match_name_similarity,
           coalesce(i.match_confidence, 'no OurAirports match') AS match_class,
           CASE WHEN m.lon BETWEEN -180 AND 180 AND m.lat BETWEEN -90 AND 90 THEN ST_AsWKB(ST_Point(m.lon, m.lat)) END AS geometry
    FROM merged m LEFT JOIN item_match i ON i.item = m.qid LEFT JOIN oa o ON o.id = i.ourairports_id
    ORDER BY m.qn"""
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows written {n}; merge stats {stats}; match {mstats}")
    return {"rows": n, "stats": stats, "match": mstats}




# ---------------------------------------------------------------------------
# Part 3: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["qid", "label_en", "icao", "iata", "faa", "country_iso2", "class_group", "code_class", "status_class",
              "patronage", "patronage_year", "tile_rank", "match_class", "ourairports_id", "ourairports_ident"]


def build_tiles() -> dict:
    extra = ["--min-zoom", "0", "--feature-order", "tile_rank:asc", "--entry-zoom", "tile_rank:6=0,5=2,4=4,3=5"]
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="Wikidata airports",
                 description="Wikidata items with an ICAO, IATA or FAA airport code, with latest annual patronage",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=extra, max_zoom="10")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 4: styles (yellow-red for patronage, blues for recency; categorical palettes elsewhere)
# ---------------------------------------------------------------------------
PAT_COLORS = [(100_000, "#fed976"), (500_000, "#feb24c"), (1_000_000, "#fd8d3c"), (5_000_000, "#fc4e2a"),
              (10_000_000, "#e31a1c"), (25_000_000, "#b10026"), (50_000_000, "#67001f")]
PAT_BASE = "#ffffb2"
PAT_RADIUS = ["interpolate", ["linear"], ["zoom"],
              1, ["step", ["get", "patronage"], 1.6, 1_000_000, 2.6, 10_000_000, 4.2, 50_000_000, 5.5],
              5, ["step", ["get", "patronage"], 3.0, 1_000_000, 4.6, 10_000_000, 7.0, 50_000_000, 9.0],
              9, ["step", ["get", "patronage"], 5.0, 1_000_000, 7.0, 10_000_000, 10.0, 50_000_000, 13.0]]
CONTEXT_RADIUS = ["interpolate", ["linear"], ["zoom"], 1, 0.6, 5, 1.4, 9, 3, 13, 5]
FLAT_RADIUS = ["interpolate", ["linear"], ["zoom"], 1, 1.0, 5, 2.2, 9, 4.0, 13, 6.0]
YEAR_COLORS = [(2019, "#9ecae1"), (2020, "#6baed6"), (2022, "#4292c6"), (2023, "#2171b5"), (2024, "#08519c"), (2025, "#08306b")]
YEAR_BASE = "#d0d0d0"
CLASS_COLORS = [("airport", "#1f78b4"), ("aerodrome", "#a6cee3"), ("heliport", "#e31a1c"),
                ("commercial traffic aerodrome", "#33a02c"), ("international airport", "#6a3d9a"), ("airbase", "#8c510a"),
                ("other aerodrome subclass", "#ff7f00"), ("seaplane base", "#00acc1"), ("airstrip", "#b2df8a"),
                ("glider airfield", "#f48fb1"), (NOT_AERODROME, "#555555")]
CODE_COLORS = [("ICAO and IATA", "#00695c"), ("ICAO, no IATA", "#3949ab"), ("IATA, no ICAO", "#ef6c00"), ("FAA LID only", "#8d6e63")]
STATUS_COLORS = [("in use", "#2e7d32"), ("closed or out of use", "#c62828"), ("planned or under construction", "#1565c0"),
                 (STATUS_NONE, "#bdbdbd")]
MATCH_COLORS = [("high", "#00796b"), ("medium", "#f9a825"), ("unchecked", "#7e57c2"), ("no OurAirports match", "#c62828")]
TRANK = ["get", "tile_rank"]
PAT_SORT = ["coalesce", ["get", "patronage"], 0]


def circle(layer_id, color, *, radius=None, opacity=0.85, flt=None, sort=TRANK, minzoom=None):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius or FLAT_RADIUS, "circle-opacity": opacity},
             "layout": {"circle-sort-key": sort}}
    if flt:
        layer["filter"] = flt
    if minzoom is not None:
        layer["minzoom"] = minzoom
    return layer


STYLES = [
    {"file": "patronage.json", "default": True, "title": "Latest annual patronage (passengers)",
     "description": "Items with a stated annual patronage (P3872), stepped from pale yellow (under 100,000) through orange and red to dark maroon (50 million or more); bigger dots for bigger figures. Items without a figure are a faint grey context layer. The figure is Wikidata's most recent year-precision statement, whatever its source or counting basis; see the README before comparing airports."},
    {"file": "class.json", "default": False, "title": "Instance-of class (class_group)",
     "description": "Colour by the most specific aerodrome class among the item's `instance of` (P31) values, in this catalog's precedence order: heliport, seaplane base, glider airfield, airstrip, airbase, international airport, commercial traffic aerodrome, airport, aerodrome; other subclasses of aerodrome, and items with no aerodrome class, are separate classes."},
    {"file": "codes.json", "default": False, "title": "Which airport codes the item has",
     "description": "Teal: both ICAO (P239) and IATA (P238). Blue: ICAO only. Orange: IATA only. Brown: only an FAA identifier (P240). Shows how far each code system reaches."},
    {"file": "status.json", "default": False, "title": "Operational status (P5817)",
     "description": "Green: state of use is an in-use value. Red: decommissioned, abandoned, closed or similar. Blue: proposed, under construction or built but not yet in use. Grey: no state of use stated, which is most items."},
    {"file": "patronage-year.json", "default": False, "title": "Year of the patronage figure",
     "description": "Items with a patronage figure, coloured by the year it refers to: grey is before 2019; light to dark blue is 2019, 2020 to 2021, 2022, 2023, 2024 and 2025 or later. A figure from 2019 and one from 2024 are not comparable for traffic recovery after the pandemic."},
    {"file": "ourairports-match.json", "default": False, "title": "Match to OurAirports",
     "description": "Teal: matched to an OurAirports row within 5 km. Amber: matched with a looser test (5 to 20 km with similar names, or by position and name). Purple: matched by code but the item has no coordinates to check against. Red: no match."},
    {"file": "labelled.json", "default": False, "title": "Airports over a million passengers, labelled",
     "description": "Items with a patronage of one million or more, coloured as in the default style, labelled with the IATA code (ICAO where there is none) from zoom 3 and with the English label from zoom 6."},
]


def write_styles(f) -> None:
    s = {}
    pat_layers = [
        circle("no-patronage", "#9e9e9e", radius=CONTEXT_RADIUS, opacity=0.35, flt=["!", ["has", "patronage"]]),
        circle("patronage", step("patronage", PAT_BASE, PAT_COLORS), radius=PAT_RADIUS, flt=["has", "patronage"], sort=PAT_SORT)]
    s["patronage.json"] = style_doc(ID, PMTILES.name, "Wikidata airports by latest annual patronage", pat_layers, ATTRIBUTION)
    present_class = [(k, c) for k, c in CLASS_COLORS if k in f["class_counts"]]
    s["class.json"] = style_doc(ID, PMTILES.name, "Wikidata airports by class", [
        circle("class", match("class_group", present_class))], ATTRIBUTION)
    s["codes.json"] = style_doc(ID, PMTILES.name, "Wikidata airports by code system", [
        circle("codes", match("code_class", CODE_COLORS))], ATTRIBUTION)
    present_status = [(k, c) for k, c in STATUS_COLORS if k in f["status_counts"]]
    s["status.json"] = style_doc(ID, PMTILES.name, "Wikidata airports by operational status", [
        circle("status-none", "#bdbdbd", flt=["==", ["get", "status_class"], STATUS_NONE]),
        circle("status", match("status_class", present_status), flt=["!=", ["get", "status_class"], STATUS_NONE],
               radius=["interpolate", ["linear"], ["zoom"], 1, 2.0, 5, 3.4, 9, 5.5, 13, 8])], ATTRIBUTION)
    s["patronage-year.json"] = style_doc(ID, PMTILES.name, "Wikidata airports by year of patronage figure", [
        circle("no-patronage", "#9e9e9e", radius=CONTEXT_RADIUS, opacity=0.3, flt=["!", ["has", "patronage_year"]]),
        circle("year", step("patronage_year", YEAR_BASE, YEAR_COLORS), radius=PAT_RADIUS.copy(), flt=["has", "patronage_year"], sort=PAT_SORT)],
        ATTRIBUTION)
    present_match = [(k, c) for k, c in MATCH_COLORS if k in f["match_counts"]]
    s["ourairports-match.json"] = style_doc(ID, PMTILES.name, "Match to OurAirports", [
        circle("match", match("match_class", present_match),
               sort=["match", ["get", "match_class"], "no OurAirports match", 5, "unchecked", 4, "medium", 3, 1])], ATTRIBUTION)
    lab_layout = {"text-field": ["step", ["zoom"], ["coalesce", ["get", "iata"], ["get", "icao"], ""], 6,
                                 ["coalesce", ["get", "label_en"], ["get", "iata"], ""]],
                  "text-font": ["Noto Sans Regular"], "text-size": 11, "text-offset": [0, 1.0], "text-anchor": "top",
                  "symbol-sort-key": ["-", 0, PAT_SORT]}
    s["labelled.json"] = style_doc(ID, PMTILES.name, "Wikidata airports over one million passengers, labelled", [
        circle("patronage", step("patronage", PAT_BASE, PAT_COLORS), radius=PAT_RADIUS,
               flt=[">=", ["coalesce", ["get", "patronage"], 0], 1_000_000], sort=PAT_SORT),
        {"id": "labels", "type": "symbol", "source": ID, "source-layer": ID, "minzoom": 3,
         "filter": [">=", ["coalesce", ["get", "patronage"], 0], 1_000_000], "layout": lab_layout,
         "paint": {"text-color": "#3b0a0a", "text-halo-color": "#ffffff", "text-halo-width": 1.2}}],
        ATTRIBUTION, labels=True)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 5: facts and docs
# ---------------------------------------------------------------------------
def facts(info) -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    p = PARQUET.as_posix()
    rows = lambda sql: con.execute(sql).fetchall()
    one = lambda sql: con.execute(sql).fetchone()[0]
    f = {"stats": info["stats"], "mstats": info["match"]}
    f["n"] = one(f"SELECT count(*) FROM '{p}'")
    f["with_geom"] = one(f"SELECT count(geometry) FROM '{p}'")
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    f["class_counts"] = dict(rows(f"SELECT class_group, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["code_counts"] = dict(rows(f"SELECT code_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["status_counts"] = dict(rows(f"SELECT status_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["status_values"] = rows(f"SELECT operational_status, count(*) FROM '{p}' WHERE operational_status IS NOT NULL GROUP BY 1 ORDER BY 2 DESC")
    f["match_counts"] = dict(rows(f"SELECT match_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_rule"] = dict(rows(f"SELECT coalesce(ourairports_match_rule, 'none'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["matched"] = one(f"SELECT count(ourairports_id) FROM '{p}'")
    f["dup_oa"] = one(f"SELECT count(*) FROM (SELECT ourairports_id FROM '{p}' WHERE ourairports_id IS NOT NULL GROUP BY 1 HAVING count(*) > 1)")
    f["km"] = rows(f"SELECT max(ourairports_match_km), median(ourairports_match_km), quantile_cont(ourairports_match_km, 0.9) FROM '{p}'")[0]
    f["pat_n"] = one(f"SELECT count(patronage) FROM '{p}'")
    f["pat_pos"] = one(f"SELECT count(*) FROM '{p}' WHERE patronage > 0")
    f["pat_zero"] = one(f"SELECT count(*) FROM '{p}' WHERE patronage = 0")
    f["pat_multi"] = one(f"SELECT count(*) FROM '{p}' WHERE patronage_annual_statements > 1")
    f["pat_years"] = rows(f"SELECT patronage_year, count(*) FROM '{p}' WHERE patronage IS NOT NULL GROUP BY 1 ORDER BY 1 DESC")
    f["pat_bands"] = rows(f"""SELECT CASE WHEN patronage >= 50000000 THEN 7 WHEN patronage >= 25000000 THEN 6 WHEN patronage >= 10000000 THEN 5
        WHEN patronage >= 5000000 THEN 4 WHEN patronage >= 1000000 THEN 3 WHEN patronage >= 500000 THEN 2 WHEN patronage >= 100000 THEN 1 ELSE 0 END b,
        count(*) FROM '{p}' WHERE patronage IS NOT NULL GROUP BY 1 ORDER BY 1""")
    f["year_bands"] = rows(f"""SELECT CASE WHEN patronage_year >= 2025 THEN 6 WHEN patronage_year = 2024 THEN 5 WHEN patronage_year = 2023 THEN 4
        WHEN patronage_year = 2022 THEN 3 WHEN patronage_year >= 2020 THEN 2 WHEN patronage_year = 2019 THEN 1 ELSE 0 END b, count(*)
        FROM '{p}' WHERE patronage_year IS NOT NULL GROUP BY 1 ORDER BY 1""")
    f["pat_top"] = rows(f"SELECT label_en, iata, patronage, patronage_year FROM '{p}' WHERE patronage IS NOT NULL ORDER BY patronage DESC LIMIT 5")
    f["pat_future"] = one(f"SELECT count(*) FROM '{p}' WHERE patronage_year > {int(dt.date.today().year)}")
    f["has_operator"] = one(f"SELECT count(operator) FROM '{p}'")
    f["has_status"] = one(f"SELECT count(operational_status) FROM '{p}'")
    f["has_opening"] = one(f"SELECT count(opening_date) FROM '{p}'")
    f["has_inception"] = one(f"SELECT count(inception_date) FROM '{p}'")
    f["has_closed"] = one(f"SELECT count(closed_date) FROM '{p}'")
    f["multi_coord"] = one(f"SELECT count(*) FROM '{p}' WHERE n_coords > 1")
    f["no_country"] = one(f"SELECT count(*) FROM '{p}' WHERE country_iso2 IS NULL")
    f["other_codes"] = one(f"SELECT count(other_codes) FROM '{p}'")
    f["has_wiki"] = one(f"SELECT count(wikipedia_en) FROM '{p}'")
    f["has_icao"] = one(f"SELECT count(icao) FROM '{p}'")
    f["has_iata"] = one(f"SELECT count(iata) FROM '{p}'")
    f["has_faa"] = one(f"SELECT count(faa) FROM '{p}'")
    f["not_aero"] = one(f"SELECT count(*) FROM '{p}' WHERE NOT is_aerodrome_class")
    f["not_aero_ex"] = rows(f"SELECT qid, label_en, class_labels FROM '{p}' WHERE NOT is_aerodrome_class ORDER BY qid LIMIT 3")
    # match rates for sub-populations
    sub = lambda cond: rows(f"SELECT count(*), count(ourairports_id), count(*) FILTER (WHERE ourairports_match_confidence = 'high') FROM '{p}' WHERE {cond}")[0]
    f["sub"] = {"with ICAO": sub("icao IS NOT NULL"), "with IATA": sub("iata IS NOT NULL"),
                "with only an FAA identifier": sub("icao IS NULL AND iata IS NULL"),
                "with a patronage figure": sub("patronage IS NOT NULL"),
                "with coordinates": sub("geometry IS NOT NULL"), "without coordinates": sub("geometry IS NULL"),
                "heliports": sub("class_group = 'heliport'"), "in use": sub("status_class = 'in use'")}
    f["unmatched_pat"] = rows(f"""SELECT label_en, iata, icao, patronage, patronage_year FROM '{p}'
        WHERE patronage IS NOT NULL AND ourairports_id IS NULL ORDER BY patronage DESC LIMIT 5""")
    return f


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def description(f, release) -> str:
    return (
        f"Every item on Wikidata that carries an ICAO (P239), FAA (P240) or, for items that are aerodromes, IATA (P238) airport code: "
        f"{f['n']:,} items, queried on {release} with flat SPARQL queries against the Wikidata Query Service. "
        f"Each row has the item's coordinates (kept as a null geometry where Wikidata has none), instance-of class, country, operator, "
        f"state of use, opening dates, English label and its most recent annual patronage figure (P3872) with the year it refers to, "
        f"plus this catalog's link to the matching [OurAirports](../../ourairports/airports/README.md) row. "
        f"Wikidata is crowd-sourced: the patronage figures mix sources and counting bases, so treat them as leads, not as a statistical series; "
        f"[passenger-traffic](../passenger-traffic/README.md) holds figures from named statistical offices."
    )


def colspec(f, release):
    s = f["stats"]
    mrule = refmatch.RULE_TEXT
    return [
        ("qid", "string", "Wikidata item id, e.g. Q8678. The key of this collection (one row per item)."),
        ("wikidata_url", "string", "Derived. https://www.wikidata.org/wiki/<qid>."),
        ("label_en", "string", "The item's English label (rdfs:label with language 'en'). Null on items without one."),
        ("icao", "string", f"Value of ICAO airport code (P239): \"four-character alphanumeric identifier for designating airports (for airlines, see P230)\". Where an item has several, the alphabetically first; the rest are in `other_codes`. Null on {f['n'] - f['has_icao']:,} rows."),
        ("iata", "string", f"Value of IATA airport code (P238): \"three-letter identifier for designating airports, railway stations or cities (for airlines, see P229)\". First alphabetically when several. Null on {f['n'] - f['has_iata']:,} rows. Items that carry only a P238 and are not an aerodrome class (stations, cities) are excluded from this collection ({s['iata_only_rejected']:,} such items were dropped)."),
        ("faa", "string", f"Value of FAA airport code (P240): \"three-letter or four-letter alphanumeric code identifying United States airports\". Null on {f['n'] - f['has_faa']:,} rows."),
        ("other_codes", "string", f"Derived. Further codes where an item has more than one value for a code property, written `P239:XXXX|P238:XXX`. Non-null on {f['other_codes']:,} rows."),
        ("country_qid", "string", "Value of country (P17): \"sovereign state that this subject item is in (not to be used for human beings)\". The QID; where an item has several countries, the one with an ISO code first."),
        ("country_iso2", "string", f"ISO 3166-1 alpha-2 code (P297) of that country item. Null on {f['no_country']:,} rows (no country, or a country item without P297)."),
        ("country_name", "string", "English label of the country item."),
        ("class_qids", "list<string>", "Every `instance of` (P31) value of the item, as QIDs. P31 is \"type to which this subject corresponds/belongs\"."),
        ("class_labels", "string", "English labels of those classes, joined with ' | '."),
        ("class_group", "string", f"Derived. The most specific aerodrome class among the item's P31 values, taken in this order: heliport (Q502074), seaplane base (Q3143713), glider airfield (Q2265915), airstrip (Q3631092), airbase (Q695850), international airport (Q644371), commercial traffic aerodrome (Q94993988), airport (Q1248784), aerodrome (Q62447). `{OTHER_AERODROME}` means a P31 value that is a subclass of aerodrome (found with `wdt:P279*`) but none of the above; `{NOT_AERODROME}` means no P31 value is an aerodrome class ({f['not_aero']:,} rows, kept because they carry a P239 or P240 code). The order is this catalog's choice: an item with two classes gets the first listed."),
        ("is_aerodrome_class", "boolean", "Derived. True where at least one P31 value is aerodrome (Q62447) or one of its subclasses."),
        ("operator", "string", f"Value(s) of operator (P137): \"person, profession, organization or entity that operates the equipment, facility, or service\". English labels joined with ' | ' (a QID where there is no label). Non-null on {f['has_operator']:,} rows."),
        ("operational_status", "string", f"English label of the value of state of use (P5817), described by Wikidata as \"to indicate state of use of a building, monument, etc. ... Ex.: abandoned, in use, temporarily closed, etc.\". Non-null on {f['has_status']:,} rows. Values: " + "; ".join(f"{k} ({v:,})" for k, v in f['status_values']) + "."),
        ("status_class", "string", f"Derived. `operational_status` grouped by this catalog: in use = {', '.join(STATUS_GROUPS['in use'])}; closed or out of use = {', '.join(STATUS_GROUPS['closed or out of use'])}; planned or under construction = {', '.join(STATUS_GROUPS['planned or under construction'])}; `{STATUS_NONE}` where P5817 is empty. Grouping is this catalog's reading of the labels."),
        ("opening_date", "string", f"Earliest value of date of official opening (P1619): \"date or point in time a place, organization, or event officially opened\". ISO text (YYYY-MM-DD; Wikidata dates of lower precision appear with -01 for the missing parts, because the query returns the stored date). Non-null on {f['has_opening']:,} rows."),
        ("inception_date", "string", f"Earliest value of inception (P571): \"time when an entity begins to exist; for date of official opening use P1619\". Same format caveat. Non-null on {f['has_inception']:,} rows."),
        ("closed_date", "string", f"Latest value of dissolved, abolished or demolished (P576). Same format caveat. Non-null on {f['has_closed']:,} rows."),
        ("patronage", "int64", f"Value of patronage (P3872): \"number of passengers, patrons or visitors in specified time period\". The most recent statement with year precision that is not deprecated and has no `applies to part` (P518) qualifier. Which passengers (arrivals plus departures, boardings, with or without transit) is not stated by the property and varies by item and source; the statement's references are not carried here. Non-null on {f['pat_n']:,} rows ({f['pat_zero']:,} of them 0). See the README."),
        ("patronage_year", "int32", "Derived. Year of the point in time (P585) qualifier of the chosen patronage statement."),
        ("patronage_date", "string", "The point in time (P585) of the chosen statement, YYYY-MM-DD; a year-precision value is stored as 1 January."),
        ("patronage_annual_statements", "int32", f"Derived. How many annual-precision, non-deprecated, whole-airport patronage statements the item has; only the latest is in this row. More than one on {f['pat_multi']:,} rows. The full series is in the cached query result `patronage.csv`, listed in AGENTS.md."),
        ("wikipedia_en", "string", f"URL of the item's English Wikipedia article (sitelink), where there is one ({f['has_wiki']:,} rows)."),
        ("n_coords", "int32", f"Derived. Number of distinct coordinate (P625) values among non-deprecated statements; 0 means no coordinates and a null geometry. More than one on {f['multi_coord']:,} rows; the geometry uses the preferred-rank value, else the first by text."),
        ("code_class", "string", "Derived. 'ICAO and IATA', 'ICAO, no IATA', 'IATA, no ICAO' or 'FAA LID only' from which of `icao`, `iata` are present."),
        ("tile_rank", "int32", "Derived. Importance used by the tiles to decide which points survive at low zoom: 6 = patronage of 10 million or more, 5 = 1 million or more, 4 = any other figure, 3 = ICAO and IATA, 2 = one of them, 1 = neither."),
        ("ourairports_id", "int64", "Derived. `id` of the matching row in the [OurAirports airports collection](../../ourairports/airports/README.md), or null. Rules under `ourairports_match_rule`."),
        ("ourairports_ident", "string", "Derived. `ident` of the matched OurAirports row."),
        ("ourairports_type", "string", "Derived. `type` of the matched OurAirports row."),
        ("ourairports_match_rule", "string", f"Derived. The best rule that agreed on the match. {mrule}"),
        ("ourairports_match_rules", "string", "Derived. Every rule that pointed at the same OurAirports row, joined with '+'."),
        ("ourairports_match_confidence", "string", "Derived. 'high' (within 5 km), 'medium' (5 to 20 km with similar names, or the spatial and name fallback), 'unchecked' (matched by code but the item has no coordinates to check). Null where unmatched."),
        ("ourairports_match_km", "float64", "Derived. Great-circle distance in kilometres between the item and the matched OurAirports point (haversine, not ST_Distance_Sphere)."),
        ("ourairports_match_name_similarity", "float64", "Derived. Jaro-Winkler similarity of the normalised names (0 to 1)."),
        ("match_class", "string", "Derived. 'high', 'medium', 'unchecked' or 'no OurAirports match', for the map style."),
        ("geometry", "geometry", f"Value of coordinate location (P625): \"geocoordinates of the subject\", as a point (WKB, OGC:CRS84, longitude and latitude). Null on {f['n'] - f['with_geom']:,} rows that have no coordinates; they stay in the table."),
        ("bbox", "struct", "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax); null where the geometry is null."),
    ]


def readme_body(f, release, tiles) -> str:
    s = f["stats"]
    rules = "\n".join(f"| `{k}` | {v:,} |" for k, v in f["by_rule"].items())
    sub = "\n".join(f"| {k} | {n:,} | {pct(m, n) if n else 'n/a'} | {pct(h, n) if n else 'n/a'} |" for k, (n, m, h) in f["sub"].items())
    cls = "\n".join(f"| {k} | {v:,} |" for k, v in f["class_counts"].items())
    yrs = ", ".join(f"{y} ({n:,})" for y, n in f["pat_years"][:8])
    top = "; ".join(f"{l} ({i or 'no IATA'}): {p:,} in {y}" for l, i, p, y in f["pat_top"])
    unm = "; ".join(f"{l or 'no label'} ({i or c or 'no code'}): {p:,} in {y}" for l, i, c, p, y in f["unmatched_pat"]) or "none"
    mx, med, p90 = f["km"]
    prec = ", ".join(f"precision {k}: {v:,}" for k, v in s["pat_prec"].items())
    return f"""
{description(f, release)}

Release: Wikidata Query Service results fetched **{release}** (UTC). Wikidata changes continuously, so a later query returns other rows and figures.

## What a row is

One Wikidata item, identified by `qid`. The collection holds items that satisfy at least one of:

- the item has an ICAO airport code (P239);
- the item has an FAA airport code (P240);
- the item has an IATA airport code (P238) **and** an `instance of` (P31) value that is `aerodrome` (Q62447) or one of its subclasses. P238 is also used on railway stations and cities, so an IATA code alone is not enough.

Wikidata returned {s['raw_items']:,} items with any of the three codes; {s['iata_only_rejected']:,} had only an IATA code and no aerodrome class and were dropped, leaving **{f['n']:,}**. {f['not_aero']:,} of those carry an ICAO or FAA code but no aerodrome class in P31 (class `{NOT_AERODROME}`), and are kept because the code is the condition.
This is not a list of airports by definition: it is whatever Wikidata editors have given an airport code, including heliports, closed fields and a few oddities.

| `class_group` | Rows |
|---|---:|
{cls}

Of the rows, {f['with_geom']:,} have coordinates and **{f['n'] - f['with_geom']:,} have none** (null geometry; they are not in the tiles and not on the map).

## Patronage (P3872) and why not to rank airports with it

Wikidata describes patronage as "number of passengers, patrons or visitors in specified time period". It is used on airports, museums and stations alike. For airports the statements:

- mix counting bases (arrivals plus departures, boardings only, with or without transit), without saying which in the value;
- come from different sources and years for different airports; the year is in `patronage_year`;
- are often monthly or otherwise partial: of {s['pat_statements']:,} patronage statements on these items, only {s['pat_annual_used']:,} qualified here (year precision, not deprecated, no `applies to part` qualifier), on {s['pat_items_used']:,} of the {s['pat_items_all']:,} items that have any statement. Time precision of all statements: {prec}.

This collection carries each item's latest qualifying statement: {f['pat_n']:,} items, of which {f['pat_pos']:,} are above zero and {f['pat_zero']:,} equal 0. Years of the figures, newest first: {yrs}. Largest: {top}.
The default map style is a step on this number. For traffic by source, definition and year use [passenger-traffic](../passenger-traffic/README.md), which keeps the counting basis in a column. Do not compare a `patronage` of one airport with another unless `patronage_year` agrees, and even then the bases may differ.

## Link to OurAirports

`ourairports_id` is derived. {refmatch.RULE_TEXT}

A Wikidata item can have several codes, and each is tried; the best candidate (high before medium, more agreeing rules first, then nearest) is kept.
Result: **{f['matched']:,} of {f['n']:,}** items ({pct(f['matched'], f['n'])}) matched; by confidence {', '.join(f"{k}: {v:,}" for k, v in f['match_counts'].items())}. By winning rule:

| Rule | Rows |
|---|---:|
{rules}

Match rates in sub-populations (matched share, and the share matched with `high` confidence):

| Rows | Count | Matched | High confidence |
|---|---:|---:|---:|
{sub}

Distance between the Wikidata and OurAirports points: median {med:.2f} km, 90th percentile {p90:.2f} km, maximum {mx:.1f} km. {f['dup_oa']:,} OurAirports rows are the match of more than one item (for example duplicate items for one airport). The highest-patronage items left unmatched: {unm}.
The distance and similarity thresholds are the proposals of the research dossier; they have not been tested against a labelled set of pairs, so treat `medium` and `unchecked` as leads.

## Quirks

- Coordinates: {f['multi_coord']:,} items have more than one distinct coordinate; one is chosen (preferred rank, else first by text). Check `n_coords`.
- `icao`, `iata` and `faa` hold one value each; additional values are in `other_codes`.
- `operator` can be a QID, not a name, where the operator item has no English label.
- Dates (`opening_date`, `inception_date`, `closed_date`) are as stored, so a date known only to the year reads YYYY-01-01.
- `operational_status` is empty on most rows; absence does not mean the airport is open.
- Items with patronage only in months, or only for part of the airport, show no `patronage` here.

## Licence

Wikidata's licensing page says: "All structured data in the main, property and lexeme namespaces is made available under the Creative Commons CC0 License; text in other namespaces is made available under the Creative Commons Attribution-Sharealike License." ([Wikidata:Licensing]({LICENSING})). Everything here is structured data from the main namespace, so CC0 applies; no attribution is required. The `ourairports_*` columns are computed from public-domain OurAirports data.

## Fixing the data

Edit Wikidata itself ([WikiProject Airports](https://www.wikidata.org/wiki/Wikidata:WikiProject_Airports)); a fix reaches this catalog at the next query run. Do not file data corrections against this mirror; file problems with the OurAirports link or the class and status groupings here.

## Further reading

- [Wikidata:Licensing]({LICENSING})
- [Wikidata Query Service user manual](https://www.mediawiki.org/wiki/Wikidata_Query_Service/User_Manual) (rate limits, the reason the queries here are small and paced)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/identifiers-traffic.md), section 1
"""


def agents_md(f, release, tiles, man) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    oaurl = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    qtext = "\n\n".join(
        f"### `{n}` ({man['queries'][n]['rows']:,} rows, run {man['queries'][n]['run_at']})\n\n```sparql\n{man['queries'][n]['query'].strip()}\n```"
        for n in [*QUERIES.keys()] if n in man["queries"])
    return f"""# Agent guide: Wikidata airports

One row per Wikidata item with an ICAO, FAA or (aerodrome) IATA airport code: {f['n']:,} rows, {f['with_geom']:,} with geometry, queried {release}.
GeoParquet 1.1, WKB point geometry in OGC:CRS84 (longitude, latitude), `bbox` covering column (null where geometry is null), Hilbert-sorted, zstd. CC0.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `qid` | Wikidata item id; unique. Join to [natural-earth-airports](../natural-earth-airports/README.md) on `wikidataid`. |
| `ourairports_id` | Derived link to OurAirports `id` ({f['matched']:,} rows; see the README for rules and rates). Filter `ourairports_match_confidence = 'high'` for a conservative join. |
| `icao`, `iata`, `faa` | First value of P239, P238, P240; extras in `other_codes`. |

## Quirks a query will hit

- {f['n'] - f['with_geom']:,} rows have a null `geometry`; `bbox` is null on them too. Use `WHERE geometry IS NOT NULL` before spatial functions.
- `patronage` is not one measure: sources and counting bases differ per item (see the README). Always read it with `patronage_year`.
- `class_group` is a derived precedence, `class_qids` holds all P31 values. Filter `is_aerodrome_class` to drop {f['not_aero']:,} rows with no aerodrome class.
- Most rows have no `operational_status`.
- Latitude and longitude: the geometry is (lon, lat). DuckDB spatial's `ST_Distance_Sphere` wants (lat, lon), so flip with `ST_FlipCoordinates`.

## Recipes (all tested against this release)

Busiest items by latest figure, with the year and the OurAirports row:

```sql
SELECT w.label_en, w.iata, w.patronage, w.patronage_year, a.ident, a.type
FROM read_parquet('{url}') w
LEFT JOIN read_parquet('{oaurl}') a ON a.id = w.ourairports_id
WHERE w.patronage IS NOT NULL
ORDER BY w.patronage DESC
LIMIT 10;
```

Items by class and whether they matched OurAirports:

```sql
SELECT class_group, count(*) AS items, count(ourairports_id) AS matched
FROM read_parquet('{url}')
GROUP BY ALL ORDER BY items DESC;
```

Items that are on Wikidata with an IATA code but not in OurAirports under that code (candidates for a gap report):

```sql
SELECT qid, label_en, iata, icao, country_iso2
FROM read_parquet('{url}')
WHERE iata IS NOT NULL AND ourairports_id IS NULL AND geometry IS NOT NULL AND class_group = 'airport'
ORDER BY country_iso2, iata
LIMIT 20;
```

Airports with a figure from 2019 or later, nearest to a point (DuckDB spatial's `ST_Distance_Sphere` takes (latitude, longitude), so flip the stored geometry):

```sql
INSTALL spatial; LOAD spatial;
SELECT label_en, iata, patronage, patronage_year,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(52.31, 4.76)) / 1000, 1) AS km
FROM read_parquet('{url}')
WHERE patronage_year >= 2019 AND geometry IS NOT NULL
ORDER BY km LIMIT 5;
```

Items with no coordinates:

```sql
SELECT qid, label_en, icao, iata, country_iso2
FROM read_parquet('{url}')
WHERE geometry IS NULL
LIMIT 10;
```

## How this file was built

`tools/collections/build_wikidata-airports.py` runs the SPARQL queries below against `{wdqs.ENDPOINT}` through `tools/wdqs.py`
(User-Agent `{wdqs.USER_AGENT}`; the service allows about one request a minute for this client, so the queries are paced and a first
run takes about 15 minutes). Raw CSV results are kept in `sources/reference-wikidata/queries/` with a `manifest.json` that records each query's
text, run time, row count and checksum; the manifest date, {release}, is this collection's release. The queries are flat (one fact each) because
a single grouped query timed out. The builder merges them with DuckDB, matches to OurAirports with `tools/refmatch.py`, and runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}; the largest z0 tile is {tiles['z0_bytes']:,} bytes. Rows without geometry are not tiled.

Queries (`CODED` below stands for `{{ ?item wdt:P239 [] }} UNION {{ ?item wdt:P238 [] }} UNION {{ ?item wdt:P240 [] }}`; it is already expanded in the text). `class_labels` is a `VALUES` query over the {man['queries']['class_labels']['rows']:,} class QIDs found by `class` and is not reproduced.

{qtext}
"""


def update_registry(release: str) -> None:
    d = json.loads(REG_FILE.read_text())
    for c in d["collections"]:
        if c["id"] == ID and c.get("release") != release:
            c["release"] = release
            REG_FILE.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
            log(f"registry release set to {release}")


def thumbnail() -> None:
    import pandas as pd  # noqa: F401
    refmatch.thumbnail(coll_path(ID), where=lambda g: g["patronage"].notna(), context=lambda g: g["patronage"].isna(),
                       sort_by="patronage", window="-170,-58,190,78", size=2.0, context_size=0.2)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-run every SPARQL query (about 15 minutes) and re-download OurAirports")
    ap.add_argument("--fetch-only", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    oa.fetch(force=args.refresh)
    man = fetch(force=args.refresh)
    if args.fetch_only:
        return 0
    release = man["date"]
    update_registry(release)
    info = build_parquet(release)
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 10, "z0_bytes": 0}
    f = facts(info)
    write_styles(f)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in colspec(f, release)]
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Wikidata airports", description=description(f, release),
            keywords=["airports", "Wikidata", "patronage", "passengers", "IATA", "ICAO", "FAA", "reference", "CC0"],
            bbox=f["bbox"], temporal=(f"{release}T00:00:00Z", None),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="Wikidata airports, GeoParquet (points; null geometry where Wikidata has no coordinates)",
            pmtiles_path=PMTILES, pmtiles_title="Wikidata airports, PMTiles (layer: wikidata-airports)",
            styles=STYLES, extra_fields={"airports:wikidata_query_date": release},
        )
        if attempt == 0:
            thumbnail()
    write_readme(ID, readme_body(f, release, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, release, tiles, man))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
