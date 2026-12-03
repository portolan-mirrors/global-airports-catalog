#!/usr/bin/env python3
"""Build `all-airports` and `derived/source-gaps`.

    python tools/collections/build_all-airports.py

Run after every source builder. Each source collection already carries a
derived `ourairports_id` (its builder documents its own matching rule). This
builder:

1. Gathers every record of every source collection listed in SOURCES that
   exists in staging/publish, with its key, name, codes, position and the
   OurAirports id its builder found.
2. Crosswalk: one row per OurAirports airport with the records that link to
   it, plus one row per *candidate* airport, a cluster of source records that
   link to no OurAirports airport and lie within CLUSTER_KM of each other.
3. Gaps: the candidate airports (in some source, not in OurAirports), and the
   open OurAirports airports that no OpenStreetMap aerodrome links to.
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from aircommon import (  # noqa: E402
    BIN, PUBLIC_BASE, PUBLISH, browser_url, catalog_dir, coll_path, entry, gpio_sort, log as _log,
    match, publish_dir, run, step, style_doc, tmp_dir, tylertoo, write_collection, write_readme,
    write_style_files,
)

XW, GAPS = "all-airports", "source-gaps"
CLUSTER_KM = 1.0
EARTH_R_KM = 6371.0088
OA = PUBLISH / "ourairports" / "airports" / "airports.parquet"


def log(m):
    _log(XW, m)


def p(cid: str) -> Path:
    return publish_dir(cid) / f"{cid}.parquet"


# One entry per source collection: SQL expressions over its GeoParquet.
# key = the record's id within its source; lon/lat = a point for it.
SOURCES = {
    "osm-aerodromes": dict(
        label="OpenStreetMap", key="osm_type || '/' || osm_id", name="name", icao="upper(icao)", iata="upper(iata)",
        lon="centroid_lon", lat="centroid_lat", kind="class", extra={"wikidata": "wikidata"}),
    "us-faa-airports": dict(
        label="FAA NASR", key="arpt_id", name="arpt_name", icao="icao_id", iata="NULL",
        lon="ST_X(geometry)", lat="ST_Y(geometry)", kind="site_type_desc", extra={"faa_lid": "arpt_id"}),
    "fr-ign-aerodromes": dict(
        label="IGN BD TOPO", key="cleabs", name="toponyme", icao="code_icao", iata="code_iata",
        lon="point_lon", lat="point_lat", kind="nature"),
    "ch-foca-aerodromes": dict(
        label="FOCA Switzerland", key="icao", name="name", icao="icao", iata="NULL",
        lon="point_lon", lat="point_lat", kind="type_e"),
    "nl-pdok-aerodromes": dict(
        label="Kadaster TOP10NL", key="local_id", name="geographical_name", icao="NULL", iata="NULL",
        lon="point_lon", lat="point_lat", kind="'aerodrome'"),
    "ar-anac-airports": dict(
        label="Argentina Min. Transporte", key="local", name="denominacion", icao="oaci", iata="iata",
        lon="ST_X(geometry)", lat="ST_Y(geometry)", kind="tipo"),
    "ca-bc-airports": dict(
        label="GeoBC", key="CAST(sequence_id AS VARCHAR)", name="airport_name", icao="icao_code", iata="iata_code",
        lon="ST_X(geometry)", lat="ST_Y(geometry)", kind="description"),
    "au-wa-airstrips": dict(
        label="WA Dept of Transport", key="CAST(objectid AS VARCHAR)", name="aerodrome_name", icao="NULL", iata="NULL",
        lon="ST_X(geometry)", lat="ST_Y(geometry)", kind="type"),
    "humanitarian-airstrips": dict(
        label="HDX humanitarian", key="source_dataset || ':' || source_resource || ':' || source_row", name="name", icao="icao_code",
        iata="iata_code", lon="ST_X(geometry)", lat="ST_Y(geometry)", kind="facility_type"),
    "nz-linz-aerodromes": dict(
        label="LINZ NZ Topo", key="record_key", name="name", icao="NULL", iata="NULL",
        lon="point_lon", lat="point_lat", kind="feature_type"),
    "natural-earth-airports": dict(
        label="Natural Earth", key="CAST(ne_id AS VARCHAR)", name="name", icao="gps_code", iata="iata_code",
        lon="ST_X(geometry)", lat="ST_Y(geometry)", kind="type", extra={"wikidata": "wikidataid"}),
    "wikidata-airports": dict(
        label="Wikidata", key="qid", name="label_en", icao="icao", iata="iata",
        lon="ST_X(geometry)", lat="ST_Y(geometry)", kind="class_group", extra={"wikidata": "qid"}),
}


def gather(con) -> pd.DataFrame:
    frames = []
    for cid, s in SOURCES.items():
        path = p(cid)
        if not path.exists():
            log(f"skip {cid}: not built")
            continue
        cols = {r[0] for r in con.execute(f"DESCRIBE SELECT * FROM '{path}'").fetchall()}
        ex = s.get("extra", {})
        # Tolerate a renamed column in a source builder: fall back to NULL and say so.
        def col(expr):
            bare = expr.strip()
            if bare.replace("_", "").isalnum() and bare not in cols and bare != "NULL":
                log(f"  {cid}: column {bare} missing, using NULL")
                return "NULL"
            return expr
        sql = f"""SELECT '{cid}' AS source, '{s['label']}' AS source_label,
                  CAST({col(s['key'])} AS VARCHAR) AS record_key, CAST({col(s['name'])} AS VARCHAR) AS name,
                  CAST({col(s['icao'])} AS VARCHAR) AS icao, CAST({col(s['iata'])} AS VARCHAR) AS iata,
                  CAST({col(s['kind'])} AS VARCHAR) AS kind,
                  CAST({col(s['lon'])} AS DOUBLE) AS lon, CAST({col(s['lat'])} AS DOUBLE) AS lat,
                  {'ourairports_id' if 'ourairports_id' in cols else 'NULL'}::BIGINT AS ourairports_id,
                  CAST({ex.get('wikidata', 'NULL')} AS VARCHAR) AS wikidata,
                  CAST({ex.get('faa_lid', 'NULL')} AS VARCHAR) AS faa_lid
                  FROM '{path}'"""
        df = con.execute(sql).df()
        dup = df["record_key"].duplicated(keep=False)
        if dup.any():
            # A non-unique key would fan records out across entities in the merges below.
            raise SystemExit(f"{cid}: record key {s['key']!r} is not unique ({int(dup.sum())} rows); fix SOURCES")
        log(f"  {cid}: {len(df):,} records, {df['ourairports_id'].notna().sum():,} linked to OurAirports")
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def cluster(df: pd.DataFrame) -> np.ndarray:
    """Connected components of records within CLUSTER_KM of each other (union-find)."""
    n = len(df)
    parent = np.arange(n)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    xy = np.radians(df[["lat", "lon"]].to_numpy())
    tree = BallTree(xy, metric="haversine")
    for i, nbrs in enumerate(tree.query_radius(xy, r=CLUSTER_KM / EARTH_R_KM)):
        for j in nbrs:
            a, b = find(i), find(int(j))
            if a != b:
                parent[a] = b
    return np.array([find(i) for i in range(n)])


def build() -> dict:
    con = duckdb.connect()
    con.execute("LOAD spatial")
    for cid in (XW, GAPS):
        publish_dir(cid).mkdir(parents=True, exist_ok=True)
    recs = gather(con)
    recs = recs[recs["lon"].notna() & recs["lat"].notna() | recs["ourairports_id"].notna()].reset_index(drop=True)

    # ---- candidates: unlinked records clustered across sources ----
    un = recs[recs["ourairports_id"].isna() & recs["lon"].notna()].reset_index(drop=True)
    comp = cluster(un)
    _, cand_idx = np.unique(comp, return_inverse=True)
    un["candidate"] = cand_idx
    log(f"{len(un):,} unlinked records form {cand_idx.max() + 1:,} candidate airports")
    recs = recs.merge(un[["source", "record_key", "candidate"]], on=["source", "record_key"], how="left")
    recs["entity_id"] = np.where(recs["ourairports_id"].notna(),
                                 "oa:" + recs["ourairports_id"].astype("Int64").astype(str),
                                 "cand:" + recs["candidate"].astype("Int64").astype(str))
    con.register("recs", recs)
    tmp = tmp_dir(XW)

    # ---- crosswalk ----
    xw_sql = f"""
    WITH links AS (
      SELECT entity_id,
             list(struct_pack(source := source, record_key := record_key, name := name) ORDER BY source, record_key) AS records,
             list(DISTINCT source ORDER BY source) AS sources,
             list(DISTINCT record_key) FILTER (WHERE source = 'osm-aerodromes') AS osm_elements,
             list(DISTINCT upper(wikidata)) FILTER (WHERE wikidata IS NOT NULL) AS wikidata_qids,
             first(faa_lid) FILTER (WHERE faa_lid IS NOT NULL) AS faa_lid,
             first(icao) FILTER (WHERE icao IS NOT NULL) AS any_icao,
             first(iata) FILTER (WHERE iata IS NOT NULL) AS any_iata,
             mode(name) AS any_name, mode(kind) AS any_kind,
             avg(lon) AS lon, avg(lat) AS lat
      FROM recs GROUP BY entity_id),
    oa AS (SELECT id, ident, name, type, iso_country, icao_code, iata_code, local_code, scheduled_service,
                  geometry FROM '{OA}')
    SELECT coalesce('oa:' || oa.id, l.entity_id) AS entity_id,
           CASE WHEN oa.id IS NOT NULL THEN 'OurAirports airport' ELSE 'candidate (not in OurAirports)' END AS entity_kind,
           oa.id AS ourairports_id, oa.ident AS ourairports_ident,
           coalesce(oa.name, l.any_name) AS name,
           coalesce(oa.type, 'not in OurAirports') AS ourairports_type,
           oa.iso_country,
           coalesce(oa.icao_code, l.any_icao) AS icao_code,
           coalesce(oa.iata_code, l.any_iata) AS iata_code,
           coalesce(l.faa_lid, CASE WHEN oa.iso_country = 'US' THEN oa.local_code END) AS faa_lid,
           l.wikidata_qids, l.osm_elements,
           coalesce(l.sources, []) AS linked_sources,
           len(coalesce(l.sources, [])) AS linked_source_count,
           1 + len(coalesce(l.sources, [])) - CASE WHEN oa.id IS NULL THEN 1 ELSE 0 END AS source_count,
           coalesce(l.records, []) AS records,
           len(coalesce(l.records, [])) AS record_count,
           CASE WHEN oa.id IS NULL THEN l.any_kind END AS candidate_kind,
           coalesce(oa.geometry, ST_Point(l.lon, l.lat)) AS geometry
    FROM oa FULL OUTER JOIN links l ON l.entity_id = 'oa:' || oa.id
    """
    t1 = tmp / "xw.parquet"
    con.execute(f"COPY ({xw_sql}) TO '{t1}' (FORMAT parquet, COMPRESSION zstd)")
    xw_out = p(XW)
    log("gpio check: " + gpio_sort(t1, xw_out, row_group_size=32768))

    # ---- gaps ----
    gaps_sql = f"""
    SELECT 'not in OurAirports' AS gap, entity_id, name, candidate_kind AS kind, iso_country,
           icao_code, iata_code, linked_sources AS found_in, linked_source_count AS found_in_count,
           NULL::VARCHAR AS ourairports_type, NULL::BIGINT AS ourairports_id, NULL::VARCHAR AS ourairports_ident,
           records, geometry
    FROM '{xw_out}' WHERE ourairports_id IS NULL
    UNION ALL
    SELECT 'not in OpenStreetMap' AS gap, entity_id, name, ourairports_type AS kind, iso_country,
           icao_code, iata_code, linked_sources, linked_source_count,
           ourairports_type, ourairports_id, ourairports_ident, records, geometry
    FROM '{xw_out}'
    WHERE ourairports_id IS NOT NULL
      AND ourairports_type IN ('large_airport', 'medium_airport', 'small_airport', 'seaplane_base', 'heliport')
      AND NOT list_contains(linked_sources, 'osm-aerodromes')
      AND ourairports_id NOT IN (SELECT ourairports_id FROM '{p("osm-airfield-features")}' WHERE ourairports_id IS NOT NULL)
    """
    t2 = tmp / "gaps.parquet"
    con.execute(f"COPY ({gaps_sql}) TO '{t2}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(t2, p(GAPS), row_group_size=16384))
    return {"recs": len(recs), "sources": sorted(recs["source"].unique())}


# ---------------------------------------------------------------------------
def tiles_for(cid, include, extra, name, desc):
    out = publish_dir(cid) / f"{cid}.pmtiles"
    t = tylertoo(p(cid), out, layer=cid, name=name, description=desc,
                 attribution="Portolan Mirrors; contains OurAirports, © OpenStreetMap contributors (ODbL) and others",
                 include=include, extra=extra, max_zoom="10")
    _log(cid, f"pmtiles {out.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


SC_EDGES = [(2, "#c6dbef"), (3, "#6baed6"), (4, "#2171b5"), (5, "#08306b")]
KIND_COLORS = [("OurAirports airport", "#4292c6"), ("candidate (not in OurAirports)", "#e6550d")]
GAP_COLORS = [("not in OurAirports", "#d94801"), ("not in OpenStreetMap", "#6a51a3")]
FOUND_EDGES = [(2, "#fd8d3c"), (3, "#d94701"), (4, "#8c2d04")]
TYPE_COLORS = [("large_airport", "#b2182b"), ("medium_airport", "#ef8a62"), ("small_airport", "#2166ac"),
               ("seaplane_base", "#1b9e77"), ("heliport", "#7b3294")]
R = ["interpolate", ["linear"], ["zoom"], 1, 1.3, 5, 2.4, 9, 4, 12, 6]


def circ(cid, color, flt=None, radius=R, sort=None, opacity=0.85):
    layer = {"id": "points", "type": "circle", "source": cid, "source-layer": cid,
             "paint": {"circle-color": color, "circle-radius": radius, "circle-opacity": opacity}}
    if flt:
        layer["filter"] = flt
    if sort:
        layer["layout"] = {"circle-sort-key": sort}
    return layer


def ctx(cid, flt):
    return {"id": "context", "type": "circle", "source": cid, "source-layer": cid, "filter": flt,
            "paint": {"circle-color": "#bdbdbd", "circle-opacity": 0.4,
                      "circle-radius": ["interpolate", ["linear"], ["zoom"], 1, 0.7, 8, 2.5]}}


def source_flag_style(cid, pm, source, label, color):
    has = ["in", source, ["get", "linked_sources_text"]]
    return style_doc(cid, pm, f"Linked to {label}", [
        circ(cid, match("linked_to", [("linked", color), ("not linked", "#d9d9d9")]),
             sort=["match", ["get", "linked_to"], "linked", 1, 0]),
    ], "Portolan Mirrors (ODbL)"), has


XW_STYLES = [
    {"file": "source-count.json", "default": True, "title": "How many sources know this airport",
     "description": "Pale to dark blue by the number of sources that have a record for this airport, OurAirports included: 1 (grey), 2, 3, 4, 5 or more. Candidate airports missing from OurAirports count only the sources that have them."},
    {"file": "entity-kind.json", "default": False, "title": "OurAirports airport or candidate",
     "description": "Blue points are OurAirports airports; orange points are candidate airports that one or more other sources have and OurAirports does not."},
    {"file": "osm-linked.json", "default": False, "title": "Linked to an OpenStreetMap aerodrome",
     "description": "Green points have at least one OpenStreetMap aerodrome linked; grey points have none."},
    {"file": "wikidata-linked.json", "default": False, "title": "Linked to a Wikidata item",
     "description": "Purple points carry at least one Wikidata QID, from an OSM wikidata tag, Natural Earth or the Wikidata collection; grey points carry none."},
    {"file": "ourairports-type.json", "default": False, "title": "OurAirports type",
     "description": "OurAirports airports coloured by OurAirports type (large, medium, small, seaplane base, heliport); closed airports and candidates are grey context."},
]
GAP_STYLES = [
    {"file": "gap-type.json", "default": True, "title": "Which source is missing the airport",
     "description": "Orange points are airports other sources know but OurAirports does not; purple points are open OurAirports airports with no OpenStreetMap aerodrome linked."},
    {"file": "corroboration.json", "default": False, "title": "Missing from OurAirports: how many sources agree",
     "description": "Only the airports missing from OurAirports, light to dark by how many independent sources have them: 1, 2, 3, 4 or more. Several sources agreeing makes a real gap likely."},
    {"file": "missing-from-osm-by-type.json", "default": False, "title": "Missing from OpenStreetMap, by OurAirports type",
     "description": "Only the OurAirports airports with no OpenStreetMap aerodrome, coloured by OurAirports type: red large, orange medium, blue small, green seaplane base, purple heliport."},
    {"file": "missing-from-ourairports-by-source.json", "default": False, "title": "Missing from OurAirports, by first source",
     "description": "Only the airports missing from OurAirports, coloured by the first source (alphabetically) that has them."},
    {"file": "with-codes.json", "default": False, "title": "Gaps that carry an ICAO or IATA code",
     "description": "Gaps whose record carries an ICAO or IATA code, by gap type; coded airports missing from a source are the most surprising gaps. Others are grey context."},
]
SRC_COLORS = [("osm-aerodromes", "#1b9e77"), ("us-faa-airports", "#d95f02"), ("fr-ign-aerodromes", "#7570b3"),
              ("ch-foca-aerodromes", "#e7298a"), ("nl-pdok-aerodromes", "#66a61e"), ("ar-anac-airports", "#e6ab02"),
              ("ca-bc-airports", "#a6761d"), ("au-wa-airstrips", "#666666"), ("humanitarian-airstrips", "#e41a1c"),
              ("natural-earth-airports", "#377eb8"), ("wikidata-airports", "#984ea3")]


def add_tile_columns(cid, sql_extra: dict[str, str]):
    """Add style helper columns (strings MapLibre `match` can read) in place."""
    con = duckdb.connect()
    con.execute("LOAD spatial")
    path = p(cid)
    tmp = tmp_dir(cid) / "with_cols.parquet"
    extra = ", ".join(f"{v} AS {k}" for k, v in sql_extra.items())
    con.execute(f"COPY (SELECT * EXCLUDE (bbox), {extra} FROM '{path}') TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)")
    gpio_sort(tmp, path, row_group_size=32768)


def facts_xw():
    con = duckdb.connect()
    x = p(XW).as_posix()

    def d(sql):
        return dict(con.execute(sql).fetchall())

    f = {"n": con.execute(f"SELECT count(*) FROM '{x}'").fetchone()[0]}
    f["by_kind"] = d(f"SELECT entity_kind, count(*) FROM '{x}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_count"] = d(f"SELECT source_count, count(*) FROM '{x}' GROUP BY 1 ORDER BY 1")
    f["by_source"] = d(f"SELECT s, count(*) FROM (SELECT unnest(linked_sources) s FROM '{x}') GROUP BY 1 ORDER BY 2 DESC")
    f["oa_with_osm"] = con.execute(f"SELECT count(*) FROM '{x}' WHERE ourairports_id IS NOT NULL AND list_contains(linked_sources,'osm-aerodromes')").fetchone()[0]
    f["oa_open"] = con.execute(f"SELECT count(*) FROM '{x}' WHERE ourairports_type IN ('large_airport','medium_airport','small_airport','seaplane_base','heliport')").fetchone()[0]
    f["qid"] = con.execute(f"SELECT count(*) FROM '{x}' WHERE len(wikidata_qids) > 0").fetchone()[0]
    f["bbox"] = list(con.execute(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{x}'").fetchone())
    return f


def facts_gaps():
    con = duckdb.connect()
    g = p(GAPS).as_posix()

    def d(sql):
        return dict(con.execute(sql).fetchall())

    f = {"n": con.execute(f"SELECT count(*) FROM '{g}'").fetchone()[0]}
    f["by_gap"] = d(f"SELECT gap, count(*) FROM '{g}' GROUP BY 1 ORDER BY 2 DESC")
    f["corrob"] = d(f"SELECT found_in_count, count(*) FROM '{g}' WHERE gap='not in OurAirports' GROUP BY 1 ORDER BY 1")
    f["by_src"] = d(f"SELECT s, count(*) FROM (SELECT unnest(found_in) s FROM '{g}' WHERE gap='not in OurAirports') GROUP BY 1 ORDER BY 2 DESC")
    f["osm_by_type"] = d(f"SELECT ourairports_type, count(*) FROM '{g}' WHERE gap='not in OpenStreetMap' GROUP BY 1 ORDER BY 2 DESC")
    f["osm_by_country"] = con.execute(f"SELECT iso_country, count(*) FROM '{g}' WHERE gap='not in OpenStreetMap' GROUP BY 1 ORDER BY 2 DESC LIMIT 10").fetchall()
    f["coded"] = d(f"SELECT gap, count(*) FROM '{g}' WHERE icao_code IS NOT NULL OR iata_code IS NOT NULL GROUP BY 1")
    f["bbox"] = list(con.execute(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{g}'").fetchone())
    return f


def tbl(d, h):
    return f"| {h} | Rows |\n|---|---:|\n" + "\n".join(f"| {k} | {v:,} |" for k, v in d.items())


ATTRIB_MD = """Contains: OurAirports (public domain); FAA NASR (public domain); © OpenStreetMap contributors,
[ODbL](https://www.openstreetmap.org/copyright), via Overture Maps; IGN – BD TOPO® ([Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/));
Swiss FOCA (open use, source must be provided); Kadaster TOP10NL via PDOK (Public Domain Mark);
Argentina Ministerio de Transporte ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/));
Contains information licensed under the [Open Government Licence – British Columbia](https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc);
Western Australia Department of Transport ([CC BY 3.0 AU](https://creativecommons.org/licenses/by/3.0/au/));
Land Information New Zealand, NZ Topo ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/));
humanitarian datasets on [HDX](https://data.humdata.org/) (CC BY / CC0, see that collection);
Wikidata (CC0) and Natural Earth (public domain) where those collections are built."""


def sources_table(info):
    # This README sits at the catalog root, one level less deep than a collection in a group
    # subcatalog, so the link out is computed from this collection's own path.
    up = "../" * (coll_path(XW).count("/") + 1)
    rows = []
    for cid in info["sources"]:
        e = entry(cid)
        rows.append(f"| [{cid}]({up}{coll_path(cid)}/README.md) | {e['license_title']} | "
                    f"`{SOURCES[cid]['key']}` |")
    return "| Source collection | License | Record key in `records` |\n|---|---|---|\n" + "\n".join(rows)


def docs(info, fx, fg, tx, tg):
    xurl, gurl = f"{PUBLIC_BASE}/{coll_path(XW)}/{XW}.parquet", f"{PUBLIC_BASE}/{coll_path(GAPS)}/{GAPS}.parquet"
    xdesc = (
        "The one global list in this catalog, and the place to start. "
        f"One row per real-world airport across every source: {fx['by_kind'].get('OurAirports airport', 0):,} "
        f"OurAirports airports, each with the records that other sources hold for it, plus "
        f"{fx['by_kind'].get('candidate (not in OurAirports)', 0):,} candidate airports that other sources have and "
        "OurAirports does not. Each row lists its OpenStreetMap elements, Wikidata QIDs, FAA identifier, ICAO and IATA "
        "codes, and every linked source record, so you can move from any source to any other. Links come from each source "
        "collection's own documented `ourairports_id` match; unlinked records within 1 km of each other are grouped into "
        "one candidate. ODbL, because OpenStreetMap is an input. Read the [AGENTS.md](AGENTS.md) guide."
    )
    gdesc = (
        f"Where the open sources disagree: {fg['by_gap'].get('not in OurAirports', 0):,} airports that at least one "
        "source in this catalog has and OurAirports does not, and "
        f"{fg['by_gap'].get('not in OpenStreetMap', 0):,} open OurAirports airports that no OpenStreetMap aerodrome or "
        "airfield feature links to. A gap corroborated by several sources is a strong lead for an edit to "
        "[OurAirports](https://ourairports.com/) or [OpenStreetMap](https://www.openstreetmap.org/); a gap found in one "
        "source only may be a matching miss or a record that should not exist. Built from the "
        "[all-airports](../../all-airports/README.md). ODbL."
    )
    xreadme = f"""
{xdesc}

## What a row is

{tbl(fx['by_kind'], 'Entity kind')}

`source_count` counts OurAirports (for OurAirports rows) plus each other source collection with
at least one linked record:

{tbl(fx['by_count'], 'source_count')}

Records linked, by source collection:

{tbl(fx['by_source'], 'Source collection')}

{fx['oa_with_osm']:,} OurAirports airports have an OpenStreetMap aerodrome linked; {fx['qid']:,} rows carry
at least one Wikidata QID.

## How the links were made

Each source collection's builder matched its records to OurAirports and documents the rule in its own
README (codes first — ICAO, IATA, FAA or national code — then position within a stated distance).
This crosswalk does not re-match; it gathers those `ourairports_id` values. Records that matched
nothing are clustered: any two unmatched records from any sources within {CLUSTER_KM:g} km of each other
are put in the same candidate (single linkage, so a chain of near points becomes one candidate).

{sources_table(info)}

## Caveats

- A link is only as good as the source builder's match. Check `records` and the source collection's
  match columns (`ourairports_match`, distance) before you rely on a single link.
- Candidates are not verified airports. A candidate from one source may be a heliport on a hospital roof,
  a closed field, or a record with a wrong position.
- Several records of one source can link to one airport (an OSM outline and a separate OSM node, for example).

## Licence and attribution

ODbL 1.0, as a database derived from OpenStreetMap. {ATTRIB_MD}
"""
    corro = tbl(fg["corrob"], "Sources that have it")
    gtype = tbl(fg["osm_by_type"], "OurAirports type")
    gcountry = "\n".join(f"| {c} | {n:,} |" for c, n in fg["osm_by_country"])
    greadme = f"""
{gdesc}

## The two kinds of gap

{tbl(fg['by_gap'], 'Gap')}

**Not in OurAirports.** Candidate airports from the crosswalk. How many independent sources have each one:

{corro}

By source (a candidate found in several sources counts once per source):

{tbl(fg['by_src'], 'Source collection')}

**Not in OpenStreetMap.** Open OurAirports airports (large, medium, small, seaplane base, heliport) that
no OSM aerodrome links to and no OSM runway, taxiway or apron lies inside. By type:

{gtype}

Top countries:

| Country | Airports |
|---|---:|
{gcountry}

Gaps that carry an ICAO or IATA code: {', '.join(f'{k} {v:,}' for k, v in fg['coded'].items())}.

## Using it to improve the sources

- Add a missing airport to OurAirports through its [add-airport page](https://ourairports.com/) (sign in first),
  or report a problem with an existing one from its page.
- Map a missing aerodrome in OpenStreetMap following
  [Tag:aeroway=aerodrome](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Daerodrome); check imagery and the
  source licence before copying any position: positions from these sources may not be copied into OSM unless
  their licence allows it.
- Prefer gaps corroborated by two or more sources, and coded airports.

## Licence and attribution

ODbL 1.0. {ATTRIB_MD}
"""
    xagents = f"""# Agent guide: global airport crosswalk

{fx['n']:,} rows (Point geometry, CRS84; GeoParquet 1.1 with bbox). ODbL.

Data: `{xurl}`

## Keys

- `entity_id`: `oa:<OurAirports id>` for OurAirports airports, `cand:<n>` for candidates.
  Candidate numbers are **not stable** between builds.
- `ourairports_id`, `icao_code`, `iata_code`, `faa_lid`, `wikidata_qids` (list), `osm_elements`
  (list of `node/<id>`, `way/<id>`, `relation/<id>`).
- `records`: list of struct(source, record_key, name). `source` is a collection id in this catalog;
  `record_key` is that collection's key (table in the README).

## Recipes (tested)

Every source record for one airport:

```sql
SELECT entity_id, name, unnest(records, recursive := true)
FROM read_parquet('{xurl}')
WHERE icao_code = 'LFPG';
```

OurAirports airports with the most linked sources:

```sql
SELECT ourairports_ident, name, source_count, linked_sources
FROM read_parquet('{xurl}')
WHERE ourairports_id IS NOT NULL
ORDER BY source_count DESC, name
LIMIT 10;
```

From a Wikidata QID to the OSM elements:

```sql
SELECT name, osm_elements
FROM read_parquet('{xurl}')
WHERE list_contains(wikidata_qids, 'Q9694');
```

## How this file was built

`tools/collections/build_all-airports.py`. Tiles:

```
{tx['command']}
```
"""
    gagents = f"""# Agent guide: source gaps

{fg['n']:,} rows (Point geometry, CRS84). ODbL. Built from the crosswalk.

Data: `{gurl}`

## Columns that matter

- `gap`: 'not in OurAirports' or 'not in OpenStreetMap'.
- `found_in` (list of source collections) and `found_in_count`.
- `records`: the source records behind the row (struct list, as in the crosswalk).

## Recipes (tested)

Corroborated gaps in OurAirports (two or more sources):

```sql
SELECT name, kind, found_in, ST_AsText(geometry) AS wkt
FROM read_parquet('{gurl}')
WHERE gap = 'not in OurAirports' AND found_in_count >= 2
ORDER BY found_in_count DESC, name
LIMIT 20;
```

Scheduled-service-size airports missing from OpenStreetMap:

```sql
SELECT ourairports_ident, name, iso_country, ourairports_type
FROM read_parquet('{gurl}')
WHERE gap = 'not in OpenStreetMap' AND ourairports_type IN ('large_airport', 'medium_airport')
ORDER BY iso_country, name;
```

## How this file was built

`tools/collections/build_all-airports.py`. Tiles:

```
{tg['command']}
```
"""
    return xdesc, gdesc, xreadme, greadme, xagents, gagents


def main() -> int:
    info = build()
    add_tile_columns(XW, {
        "entity_kind_short": "CASE WHEN ourairports_id IS NULL THEN 'candidate' ELSE 'ourairports' END",
        "osm_linked": "CASE WHEN list_contains(linked_sources, 'osm-aerodromes') THEN 'linked' ELSE 'not linked' END",
        "wikidata_linked": "CASE WHEN len(coalesce(wikidata_qids, [])) > 0 THEN 'linked' ELSE 'not linked' END",
    })
    add_tile_columns(GAPS, {
        "first_source": "found_in[1]",
        "has_code": "CASE WHEN icao_code IS NOT NULL OR iata_code IS NOT NULL THEN 'coded' ELSE 'no code' END",
    })
    tx = tiles_for(XW, ["entity_id", "entity_kind", "name", "ourairports_ident", "ourairports_type", "icao_code",
                        "iata_code", "source_count", "osm_linked", "wikidata_linked"],
                   ["--sort-key", "source_count"], "Global airport crosswalk", "One point per airport across all sources")
    tg = tiles_for(GAPS, ["gap", "entity_id", "name", "kind", "ourairports_ident", "ourairports_type", "icao_code",
                          "iata_code", "found_in_count", "first_source", "has_code"],
                   ["--sort-key", "found_in_count"], "Airport source gaps", "Airports missing from OurAirports or OpenStreetMap")
    fx, fg = facts_xw(), facts_gaps()
    # styles
    xp, gp = f"{XW}.pmtiles", f"{GAPS}.pmtiles"
    att = "Portolan Mirrors; contains © OpenStreetMap contributors (ODbL) and others"
    write_style_files(catalog_dir(XW), {
        "source-count.json": style_doc(XW, xp, "Sources per airport", [circ(XW, step("source_count", "#d9d9d9", SC_EDGES), sort=["get", "source_count"])], att),
        "entity-kind.json": style_doc(XW, xp, "OurAirports or candidate", [circ(XW, match("entity_kind", KIND_COLORS), sort=["match", ["get", "entity_kind"], "candidate (not in OurAirports)", 1, 0])], att),
        "osm-linked.json": style_doc(XW, xp, "Linked to OSM", [circ(XW, match("osm_linked", [("linked", "#1b7837"), ("not linked", "#d9d9d9")]))], att),
        "wikidata-linked.json": style_doc(XW, xp, "Linked to Wikidata", [circ(XW, match("wikidata_linked", [("linked", "#6a51a3"), ("not linked", "#d9d9d9")]), sort=["match", ["get", "wikidata_linked"], "linked", 1, 0])], att),
        "ourairports-type.json": style_doc(XW, xp, "OurAirports type", [
            circ(XW, match("ourairports_type", TYPE_COLORS), flt=["match", ["get", "ourairports_type"], [k for k, _ in TYPE_COLORS], True, False]),
            ctx(XW, ["match", ["get", "ourairports_type"], [k for k, _ in TYPE_COLORS], False, True])], att),
    })
    miss_oa = ["==", ["get", "gap"], "not in OurAirports"]
    miss_osm = ["==", ["get", "gap"], "not in OpenStreetMap"]
    present_src = [(k, v) for k, v in SRC_COLORS if k in fg["by_src"]]
    # Only bands that occur: with few sources, 3+ agreeing sources may not exist yet.
    found_edges = [e for e in FOUND_EDGES if e[0] <= max(fg["corrob"])]
    GAP_STYLES[1]["description"] = (
        "Only the airports missing from OurAirports, light to dark by how many independent sources have them: "
        + ", ".join(["1"] + [str(e[0]) for e in found_edges]) + " or more. Several sources agreeing makes a real gap likely.")
    write_style_files(catalog_dir(GAPS), {
        "gap-type.json": style_doc(GAPS, gp, "Gap type", [circ(GAPS, match("gap", GAP_COLORS))], att),
        "corroboration.json": style_doc(GAPS, gp, "Corroboration", [circ(GAPS, step("found_in_count", "#fdd0a2", found_edges), flt=miss_oa, sort=["get", "found_in_count"])], att),
        "missing-from-osm-by-type.json": style_doc(GAPS, gp, "Missing from OSM", [circ(GAPS, match("ourairports_type", TYPE_COLORS), flt=miss_osm)], att),
        "missing-from-ourairports-by-source.json": style_doc(GAPS, gp, "Missing from OurAirports by source", [circ(GAPS, match("first_source", present_src), flt=miss_oa)], att),
        "with-codes.json": style_doc(GAPS, gp, "Coded gaps", [
            circ(GAPS, match("gap", GAP_COLORS), flt=["==", ["get", "has_code"], "coded"], radius=["interpolate", ["linear"], ["zoom"], 1, 2.5, 8, 6]),
            ctx(GAPS, ["==", ["get", "has_code"], "no code"])], att),
    })
    xdesc, gdesc, xreadme, greadme, xagents, gagents = docs(info, fx, fg, tx, tg)
    import oacommon as oa
    snap = oa.snapshot_date()
    xcols = [
        ("entity_id", "string", "Derived. `oa:<OurAirports id>` or `cand:<n>` (candidate numbers change between builds)."),
        ("entity_kind", "string", "Derived. 'OurAirports airport' or 'candidate (not in OurAirports)'."),
        ("ourairports_id", "int64", "OurAirports `id`; null for candidates."),
        ("ourairports_ident", "string", "OurAirports `ident`."),
        ("name", "string", "OurAirports name, else the most frequent name among the candidate's records."),
        ("ourairports_type", "string", "OurAirports `type`, or 'not in OurAirports'."),
        ("iso_country", "string", "OurAirports `iso_country` (null for candidates)."),
        ("icao_code", "string", "OurAirports icao_code, else the first ICAO code among linked records."),
        ("iata_code", "string", "OurAirports iata_code, else the first IATA code among linked records."),
        ("faa_lid", "string", "FAA location identifier: FAA NASR arpt_id where linked, else OurAirports local_code for US airports."),
        ("wikidata_qids", "list<string>", "Derived. Distinct Wikidata QIDs from linked OSM wikidata tags, Natural Earth and the Wikidata collection."),
        ("osm_elements", "list<string>", "Derived. Linked OpenStreetMap elements as `type/id`."),
        ("linked_sources", "list<string>", "Derived. Source collections with at least one linked record (OurAirports itself not listed)."),
        ("linked_source_count", "int64", "Derived. len(linked_sources)."),
        ("source_count", "int64", "Derived. Number of sources that have this airport, counting OurAirports for OurAirports rows."),
        ("records", "list<struct>", "Derived. Every linked source record: struct(source collection id, record_key, name)."),
        ("record_count", "int64", "Derived. len(records)."),
        ("candidate_kind", "string", "For candidates, the most frequent type/class value among the records, verbatim in the source's own vocabulary and language (for example 'Héliport', 'Helipuerto', 'ABORIGINAL AIRSTRIP'); not normalised across sources."),
        ("entity_kind_short", "string", "Derived. 'ourairports' or 'candidate' (for map styles)."),
        ("osm_linked", "string", "Derived. 'linked' or 'not linked' to an OSM aerodrome (for map styles)."),
        ("wikidata_linked", "string", "Derived. 'linked' or 'not linked' to a Wikidata QID (for map styles)."),
        ("geometry", "geometry", "OurAirports point, or for a candidate the mean position of its records."),
        ("bbox", "struct", "Derived. GeoParquet 1.1 bounding-box covering column."),
    ]
    gcols = [
        ("gap", "string", "Derived. 'not in OurAirports' or 'not in OpenStreetMap'."),
        ("entity_id", "string", "Crosswalk entity_id."),
        ("name", "string", "Name, as in the crosswalk."),
        ("kind", "string", "For 'not in OurAirports', the candidate's type verbatim in its source's vocabulary and language (not normalised: 'Héliport' and 'Heliport' are both present); for 'not in OpenStreetMap', the OurAirports type."),
        ("iso_country", "string", "OurAirports iso_country (null for candidates)."),
        ("icao_code", "string", "As in the crosswalk."), ("iata_code", "string", "As in the crosswalk."),
        ("found_in", "list<string>", "Source collections that have this airport (OurAirports not listed)."),
        ("found_in_count", "int64", "len(found_in)."),
        ("ourairports_type", "string", "OurAirports type (gap 'not in OpenStreetMap')."),
        ("ourairports_id", "int64", "OurAirports id (gap 'not in OpenStreetMap')."),
        ("ourairports_ident", "string", "OurAirports ident (gap 'not in OpenStreetMap')."),
        ("records", "list<struct>", "Source records behind the row, as in the crosswalk."),
        ("first_source", "string", "Derived. found_in[1] (for map styles)."),
        ("has_code", "string", "Derived. 'coded' if an ICAO or IATA code is present, else 'no code' (for map styles)."),
        ("geometry", "geometry", "Point, as in the crosswalk."),
        ("bbox", "struct", "Derived. GeoParquet 1.1 bounding-box covering column."),
    ]
    for cid, title, desc, f, cols, styles, rd, ag in [
        # The title names the airports, not the join: the root catalog features this collection as
        # the one global list, and a reader who wants every airport should recognise it as that.
        (XW, "Every airport, every source: one row each", xdesc, fx, xcols, XW_STYLES, xreadme, xagents),
        (GAPS, "Source gaps: airports missing from OurAirports or OpenStreetMap", gdesc, fg, gcols, GAP_STYLES, greadme, gagents),
    ]:
        for attempt in range(2):
            write_collection(
                collection_id=cid, title=title, description=desc,
                keywords=["airports", "crosswalk", "conflation", "data quality", "OurAirports", "OpenStreetMap", "derived"],
                bbox=f["bbox"], temporal=(f"{snap}T00:00:00Z", f"{snap}T00:00:00Z"), row_count=f["n"],
                columns=[{"name": n, "type": t, "description": d} for n, t, d in cols],
                data_path=p(cid), data_title=f"{title}, GeoParquet (points)",
                pmtiles_path=publish_dir(cid) / f"{cid}.pmtiles", pmtiles_title=f"{title}, PMTiles (layer: {cid})",
                styles=styles)
            if attempt == 0:
                run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(cid), "--size", "0.3"])
        write_readme(cid, rd)
        (catalog_dir(cid) / "AGENTS.md").write_text(ag)
        _log(cid, f"done: {browser_url(coll_path(cid) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
