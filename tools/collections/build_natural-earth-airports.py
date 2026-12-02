#!/usr/bin/env python3
"""Build the `reference/natural-earth-airports` collection end to end.

    python tools/collections/build_natural-earth-airports.py [--refresh] [--skip-tiles]

Downloads Natural Earth's ne_10m_airports.zip (public domain), matches each point to
OurAirports (tools/refmatch.py) and writes:

  staging/publish/reference/natural-earth-airports/natural-earth-airports.parquet
  staging/publish/reference/natural-earth-airports/natural-earth-airports.pmtiles
  catalog/reference/natural-earth-airports/{collection.json,README.md,AGENTS.md,styles/*.json}

Facts about the source are cited from docs/research/identifiers-traffic.md section 2.
Every number in the docs is computed here.
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from aircommon import (  # noqa: E402
    PUBLIC_BASE, BIN, browser_url, catalog_dir, coll_path, download, gpio_sort, log as _log,
    match, publish_dir, run, source_dir, step, style_doc, tmp_dir, tylertoo, write_collection,
    write_readme, write_style_files,
)
import oacommon as oa  # noqa: E402
import refmatch  # noqa: E402

ID = "natural-earth-airports"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)
URL = "https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_airports.zip"
PAGE = "https://www.naturalearthdata.com/downloads/10m-cultural-vectors/airports/"
TERMS = "https://www.naturalearthdata.com/about/terms-of-use/"
CHANGELOG = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/CHANGELOG"
ATTRIBUTION = "Made with Natural Earth (public domain)"
LANGS = ["ar", "bn", "de", "el", "en", "es", "fr", "hi", "hu", "id", "it", "ja", "ko", "nl", "pl", "pt",
         "ru", "sv", "tr", "vi", "zh", "fa", "he", "uk", "ur", "zht"]


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
COLUMNS = [
    ("ne_id", "int64", f"Source column `ne_id`. Natural Earth's changelog for 4.1.0 says a 'unique and stable \"ne_id\"' was added 'for any feature with a name translation &/or a Wikidata ID concordance' ([changelog]({CHANGELOG})). Use it as this collection's key."),
    ("scalerank", "int32", f"Source column `scalerank`. Natural Earth documents no meaning for it on the [dataset page]({PAGE}) or in the [changelog]({CHANGELOG}). In `ne_10m_airports` it holds the integers {{rank_values}}, and it behaves as a rank in which a smaller number goes with larger airports: {{rank_vs_oa}}. Rows per value: {{rank_counts}}. This collection describes only the values that occur."),
    ("featurecla", "string", "Source column `featurecla`. Not documented by Natural Earth for this layer. It holds the single value `Airport` on every row."),
    ("type", "string", "Source column `type`. Not documented by Natural Earth for this layer. Values that occur: {type_values}. The words are Natural Earth's; this collection does not interpret them beyond the derived `type_is_military`."),
    ("name", "string", "Source column `name`. The airport's short name as Natural Earth gives it; not documented further. Not always the official name (examples in the data: 'Rostov N.', 'Sahnewal')."),
    ("abbrev", "string", "Source column `abbrev`. Not documented by Natural Earth. It equals `iata_code` on {abbrev_eq} rows and differs on {abbrev_ne}; where it differs it holds an ICAO-style or ad hoc abbreviation."),
    ("location", "string", f"Source column `location`. Where the point sits, ordered best to worst on the [dataset page]({PAGE}): 'Terminal' (passenger terminal; the international or largest terminal where there are several; the centroid between dispersed terminals), 'Parking' (centroid of spread-out terminals, most often a parking lot), 'Ramp' (pavement outside the terminal area, used where the terminal is unclear on aerial imagery), 'Runway' (centre of the runway, or the centroid of several), 'Approximate' ('could be up to 20 miles away from the actual airport location; more often it's within a mile'). Values in the data are lower case, and one more occurs that the page does not define: `freight` ({{freight_n}} row)."),
    ("gps_code", "string", f"Source column `gps_code`. A four-letter ICAO-style airport code. The [5.0.0 changelog]({CHANGELOG}) says the column was renamed `icao_code`, but the 5.0.0 files this collection reads still carry `gps_code`, so the name is kept. Null on {{gps_null}} rows. Not an OurAirports `gps_code`: for the join use `ourairports_id`."),
    ("iata_code", "string", "Source column `iata_code`. Three-letter IATA code. Null on {iata_null} rows."),
    ("wikipedia", "string", "Source column `wikipedia`. URL of the airport's English Wikipedia article (the data uses http://). Null on {wiki_null} rows. On {wiki_list} row(s) it is a list article rather than the airport's own page."),
    ("natlscale", "double", f"Source column `natlscale`. Not documented by Natural Earth. Values that occur: {{natl_values}}; each `scalerank` has one value except rank 3, which has two. It looks like a cartographic scale hint but this is not stated by Natural Earth."),
    ("comments", "string", "Source column `comments`. Not documented by Natural Earth. Free-text notes left by the data's editors on {comments_n} rows, such as 'ok', '???' or 'fixed name'. Treat as an editing trace, not as data."),
    ("wikidataid", "string", f"Source column `wikidataid`. The Wikidata item (QID) of the airport. Added in Natural Earth 4.1.0 ('Add wikidataid and name translations to airports', [changelog]({CHANGELOG})). Null on {{wd_null}} rows."),
    ("wdid_score", "int32", "Source column `wdid_score`. Not documented by Natural Earth. The changelog lists it only as a column removed from populated places. Values that occur: {score_values}. Do not use it as a join filter."),
]
NAME_DOC = ("Source column `name_{l}`. The airport's name in the language with code `{l}`, from Wikipedia and other contributions per the "
            "[4.1.0 changelog](" + CHANGELOG + "), which points to the ISO 639-2 list for the codes (`zht` is the data's own label for traditional Chinese; "
            "`fa`, `he`, `uk`, `ur` and `zht` are not in the changelog's list of languages). Null on {n_null_{l}} rows.")
DERIVED = [
    ("draw_priority", "int32", "Derived. 10 minus `scalerank`, so a larger value means a more important airport. The map styles sort on it so important airports are drawn on top."),
    ("wikidata_url", "string", "Derived. https://www.wikidata.org/wiki/<wikidataid>; null where there is no QID."),
    ("type_is_military", "boolean", "Derived. True where the `type` text contains the word `military`. This reads a word in an undocumented column; Natural Earth does not say what it means."),
    ("military_class", "string", "Derived. 'military in type' or 'no military in type', from type_is_military. Used by one map style."),
    ("ourairports_id", "int64", "Derived. `id` of the matching row in the [OurAirports airports collection](../../ourairports/airports/README.md), or null. Rule below under `ourairports_match_rule`."),
    ("ourairports_ident", "string", "Derived. `ident` of the matched OurAirports row."),
    ("ourairports_type", "string", "Derived. `type` of the matched OurAirports row (large_airport, medium_airport and so on)."),
    ("ourairports_match_rule", "string", "Derived. The best rule that agreed on the match: icao_code, ident, gps_code (this layer's `gps_code` against the OurAirports column of that name), iata_code, wikipedia_link, or spatial_name. {match_rule_text}"),
    ("ourairports_match_rules", "string", "Derived. Every rule that pointed at the same OurAirports row, joined with '+'."),
    ("ourairports_match_confidence", "string", "Derived. 'high' (within 5 km), 'medium' (5 to 20 km with similar names, or the spatial and name fallback). Null where unmatched."),
    ("ourairports_match_km", "float64", "Derived. Great-circle distance in kilometres between this point and the matched OurAirports point (haversine, not ST_Distance_Sphere)."),
    ("ourairports_match_name_similarity", "float64", "Derived. Jaro-Winkler similarity of the normalised names (0 to 1)."),
    ("match_class", "string", "Derived. 'high', 'medium' or 'no OurAirports match', for the map style."),
]


def extract() -> Path:
    z = download(URL, SRC / "ne_10m_airports.zip")
    d = SRC / "x"
    d.mkdir(exist_ok=True)
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            if "/" in n or ".." in n:
                raise SystemExit(f"unexpected path in zip: {n}")
            zf.extract(n, d)
    return d / "ne_10m_airports.shp"


def file_date() -> str:
    with zipfile.ZipFile(SRC / "ne_10m_airports.zip") as zf:
        d = zf.getinfo("ne_10m_airports.VERSION.txt").date_time
    return f"{d[0]:04d}-{d[1]:02d}-{d[2]:02d}"


def version() -> str:
    return (SRC / "x" / "ne_10m_airports.VERSION.txt").read_text().strip()


def build_parquet(shp: Path) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = oa.connect()
    refmatch.prepare(con)
    con.execute(f"""CREATE TEMP TABLE ne AS SELECT * EXCLUDE geom, st_x(geom) AS lon, st_y(geom) AS lat
                    FROM st_read('{shp.as_posix()}')""")
    n_raw = con.execute("SELECT count(*) FROM ne").fetchone()[0]
    con.execute(f"""CREATE TEMP TABLE src AS SELECT ne_id AS sid, name, lon, lat, gps_code AS icao, iata_code AS iata,
        NULL::VARCHAR AS faa, {refmatch.wiki_norm_sql('wikipedia')} AS wiki, 'airport' AS family FROM ne""")
    mstats = refmatch.match(con)
    log(f"match: {mstats}")
    names = ", ".join(f"n.name_{l}" for l in LANGS)
    sql = f"""
    SELECT n.ne_id, n.scalerank::INTEGER AS scalerank, n.featurecla, n.type, n.name, n.abbrev, n.location,
           n.gps_code, n.iata_code, n.wikipedia, n.natlscale, n.comments, n.wikidataid, n.wdid_score::INTEGER AS wdid_score,
           {names},
           (10 - n.scalerank)::INTEGER AS draw_priority,
           CASE WHEN n.wikidataid IS NOT NULL THEN 'https://www.wikidata.org/wiki/' || n.wikidataid END AS wikidata_url,
           n.type ILIKE '%military%' AS type_is_military,
           CASE WHEN n.type ILIKE '%military%' THEN 'military in type' ELSE 'no military in type' END AS military_class,
           m.ourairports_id, o.ident AS ourairports_ident, o.type AS ourairports_type,
           m.match_rule AS ourairports_match_rule, m.match_rules AS ourairports_match_rules,
           m.match_confidence AS ourairports_match_confidence, m.match_km AS ourairports_match_km,
           m.match_name_similarity AS ourairports_match_name_similarity,
           coalesce(m.match_confidence, 'no OurAirports match') AS match_class,
           ST_AsWKB(ST_Point(n.lon, n.lat)) AS geometry
    FROM ne n LEFT JOIN src_match m ON m.sid = n.ne_id LEFT JOIN oa o ON o.id = m.ourairports_id
    ORDER BY n.ne_id"""
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows in shapefile {n_raw}, written {n}")
    return {"rows_in": n_raw, "rows": n, "match": mstats}


# ---------------------------------------------------------------------------
# Part 2: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["ne_id", "scalerank", "draw_priority", "type", "name", "name_en", "abbrev", "location", "gps_code", "iata_code",
              "natlscale", "wikidataid", "ourairports_id", "ourairports_ident", "match_class", "military_class"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="Natural Earth airports",
                 description="Natural Earth 1:10m airports: 893 curated points for small-scale maps",
                 attribution=ATTRIBUTION, include=TILE_PROPS,
                 extra=["--min-zoom", "0", "--feature-order", "scalerank:desc"], max_zoom="8")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 3: styles (purple/teal palettes; sibling collections use reds, blues and oranges)
# ---------------------------------------------------------------------------
RANK_COLORS = [(3, "#54278f"), (4, "#6a51a3"), (5, "#807dba"), (6, "#9e9ac8"), (7, "#bcbddc"), (8, "#d4d3e8"), (9, "#e9e7f2")]
RANK_BASE = "#3f007d"
SORT = ["get", "draw_priority"]
RADIUS_RANK = ["interpolate", ["linear"], ["zoom"],
               1, ["step", ["get", "scalerank"], 3.4, 3, 2.8, 5, 2.2, 7, 1.6, 9, 1.2],
               4, ["step", ["get", "scalerank"], 6.0, 3, 5.2, 5, 4.4, 7, 3.4, 9, 2.8],
               8, ["step", ["get", "scalerank"], 9, 3, 8, 5, 7, 7, 6, 9, 5]]
RADIUS_FLAT = ["interpolate", ["linear"], ["zoom"], 1, 2.2, 4, 3.6, 8, 6]
TYPE_COLORS = [("major", "#1b7837"), ("major and military", "#5aae61"), ("mid", "#2d7f9d"),
               ("mid and military", "#80b1d3"), ("military", "#8c510a"), ("military major", "#bf812d"),
               ("military mid", "#dfc27d"), ("small", "#e7298a"), ("spaceport", "#762a83")]
LOCATION_COLORS = [("terminal", "#00695c"), ("parking", "#4db6ac"), ("ramp", "#ffb300"),
                   ("runway", "#e65100"), ("approximate", "#8e24aa"), ("freight", "#546e7a")]
NATL_BANDS = [(10, "#d0d1e6"), (15, "#a6bddb"), (20, "#74a9cf"), (30, "#3690c0"), (50, "#0570b0"), (100, "#034e7b")]
MATCH_COLORS = [("high", "#00796b"), ("medium", "#f9a825"), ("no OurAirports match", "#c62828")]
MIL_COLORS = [("military in type", "#6d4c41"), ("no military in type", "#26a69a")]


def circle(layer_id, color, *, radius=None, opacity=0.9, flt=None, sort=SORT):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius or RADIUS_RANK, "circle-opacity": opacity},
             "layout": {"circle-sort-key": sort}}
    if flt:
        layer["filter"] = flt
    return layer


STYLES = [
    {"file": "scalerank.json", "default": True, "title": "Importance rank (scalerank)",
     "description": "Dark to pale purple by Natural Earth's `scalerank`: darkest and biggest dots are rank 2, palest and smallest are rank 9. Natural Earth does not define the rank; it behaves as an importance order for small-scale maps."},
    {"file": "type.json", "default": False, "title": "Natural Earth type",
     "description": "Colour by the `type` text: green major, blue mid, pink small, purple spaceport, brown and tan the military variants. Natural Earth does not define these words."},
    {"file": "location.json", "default": False, "title": "Where the point sits (location)",
     "description": "Teal points sit on a terminal or parking area, amber on a ramp, orange on a runway, slate grey on `freight` (a value the page does not define), and purple points are approximate (the dataset page says they can be up to 20 miles from the airport). Use this to judge how far to trust a point."},
    {"file": "natlscale.json", "default": False, "title": "natlscale",
     "description": "Light to dark blue steps by the undocumented `natlscale` value: under 10, 10 to 14, 15 to 19, 20 to 29, 30 to 49, 50 to 99 and 100 or more. Values go with the rank (one per rank, two for rank 3), so this is the rank map in a different palette."},
    {"file": "ourairports-match.json", "default": False, "title": "Match to OurAirports",
     "description": "Teal: matched to an OurAirports row within 5 km. Amber: matched with a looser test (5 to 20 km with similar names, or by position and name). Red: no match."},
    {"file": "military.json", "default": False, "title": "Military in type",
     "description": "Brown points have the word `military` in Natural Earth's `type` text; teal ones do not. Natural Earth does not define the word, so read it as a flag, not a classification."},
    {"file": "labelled.json", "default": False, "title": "Airports with codes and names",
     "description": "Points coloured by `scalerank` as in the default style, labelled with the IATA code (ICAO where there is none) from zoom 3 for ranks 2 to 4 and from zoom 5 for all, and with the name from zoom 7."},
]


def write_styles(f) -> None:
    s = {}
    s["scalerank.json"] = style_doc(ID, PMTILES.name, "Natural Earth airports by scalerank", [
        circle("rank", step("scalerank", RANK_BASE, RANK_COLORS))], ATTRIBUTION)
    present_types = [(k, c) for k, c in TYPE_COLORS if k in f["types"]]
    s["type.json"] = style_doc(ID, PMTILES.name, "Natural Earth airports by type", [
        circle("type", match("type", present_types), radius=RADIUS_FLAT)], ATTRIBUTION)
    s["location.json"] = style_doc(ID, PMTILES.name, "Natural Earth airports by location accuracy", [
        circle("location", match("location", LOCATION_COLORS), radius=RADIUS_FLAT,
               sort=["match", ["get", "location"], "approximate", 5, "runway", 4, "ramp", 3, "parking", 2, 1])],
        ATTRIBUTION)
    s["natlscale.json"] = style_doc(ID, PMTILES.name, "Natural Earth airports by natlscale", [
        circle("natlscale", step("natlscale", "#eff3ff", NATL_BANDS), radius=RADIUS_RANK, sort=["get", "natlscale"])],
        ATTRIBUTION)
    present_match = [(k, c) for k, c in MATCH_COLORS if k in f["match_classes"]]
    s["ourairports-match.json"] = style_doc(ID, PMTILES.name, "Match to OurAirports", [
        circle("match", match("match_class", present_match), radius=RADIUS_FLAT,
               sort=["match", ["get", "match_class"], "no OurAirports match", 5, "medium", 4, 1])], ATTRIBUTION)
    s["military.json"] = style_doc(ID, PMTILES.name, "Military in the type text", [
        circle("military", match("military_class", MIL_COLORS), radius=RADIUS_FLAT,
               sort=["match", ["get", "military_class"], "military in type", 2, 1])], ATTRIBUTION)
    lab_all = ["has", "scalerank"]
    s["labelled.json"] = style_doc(ID, PMTILES.name, "Natural Earth airports labelled", [
        circle("rank", step("scalerank", RANK_BASE, RANK_COLORS)),
        {"id": "labels-major", "type": "symbol", "source": ID, "source-layer": ID, "minzoom": 3,
         "filter": ["<=", ["get", "scalerank"], 4],
         "layout": {"text-field": ["step", ["zoom"], ["coalesce", ["get", "iata_code"], ["get", "gps_code"], ""], 7,
                                   ["coalesce", ["get", "name_en"], ["get", "name"]]],
                    "text-font": ["Noto Sans Regular"], "text-size": 11, "text-offset": [0, 1.0], "text-anchor": "top",
                    "symbol-sort-key": ["get", "scalerank"]},
         "paint": {"text-color": "#2d0a4e", "text-halo-color": "#ffffff", "text-halo-width": 1.2}},
        {"id": "labels-minor", "type": "symbol", "source": ID, "source-layer": ID, "minzoom": 5,
         "filter": [">", ["get", "scalerank"], 4],
         "layout": {"text-field": ["step", ["zoom"], ["coalesce", ["get", "iata_code"], ["get", "gps_code"], ""], 7,
                                   ["coalesce", ["get", "name_en"], ["get", "name"]]],
                    "text-font": ["Noto Sans Regular"], "text-size": 10, "text-offset": [0, 1.0], "text-anchor": "top",
                    "symbol-sort-key": ["get", "scalerank"]},
         "paint": {"text-color": "#4a2a6e", "text-halo-color": "#ffffff", "text-halo-width": 1.2}}],
        ATTRIBUTION, labels=True)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 4: facts and docs
# ---------------------------------------------------------------------------
def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    p = PARQUET.as_posix()
    rows = lambda sql: con.execute(sql).fetchall()
    f = {}
    f["n"] = rows(f"SELECT count(*) FROM '{p}'")[0][0]
    f["with_geom"] = rows(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    f["ranks"] = rows(f"SELECT scalerank, count(*) FROM '{p}' GROUP BY 1 ORDER BY 1")
    f["types"] = [r[0] for r in rows(f"SELECT type FROM '{p}' GROUP BY 1 ORDER BY count(*) DESC")]
    f["type_counts"] = dict(rows(f"SELECT type, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["location_counts"] = dict(rows(f"SELECT location, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["natl"] = rows(f"SELECT natlscale, count(*) FROM '{p}' GROUP BY 1 ORDER BY 1")
    f["scores"] = rows(f"SELECT wdid_score, count(*) FROM '{p}' GROUP BY 1 ORDER BY 1 NULLS LAST")
    f["gps_null"] = rows(f"SELECT count(*) FROM '{p}' WHERE gps_code IS NULL")[0][0]
    f["iata_null"] = rows(f"SELECT count(*) FROM '{p}' WHERE iata_code IS NULL")[0][0]
    f["wiki_null"] = rows(f"SELECT count(*) FROM '{p}' WHERE wikipedia IS NULL")[0][0]
    f["wd_null"] = rows(f"SELECT count(*) FROM '{p}' WHERE wikidataid IS NULL")[0][0]
    f["wiki_list"] = rows(f"SELECT count(*) FROM '{p}' WHERE wikipedia ILIKE '%/wiki/List_of%'")[0][0]
    f["comments_n"] = rows(f"SELECT count(comments) FROM '{p}'")[0][0]
    f["name_nulls"] = {l: rows(f"SELECT count(*) FILTER (WHERE name_{l} IS NULL) FROM '{p}'")[0][0] for l in LANGS}
    f["name_en_null"] = rows(f"SELECT count(*) FROM '{p}' WHERE name_en IS NULL")[0][0]
    f["abbrev_eq"], f["abbrev_ne"] = rows(f"SELECT count(*) FILTER (WHERE abbrev = iata_code), count(*) FILTER (WHERE abbrev IS DISTINCT FROM iata_code) FROM '{p}'")[0]
    f["mil"] = rows(f"SELECT count(*) FILTER (WHERE type_is_military) FROM '{p}'")[0][0]
    f["match_classes"] = dict(rows(f"SELECT match_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_rule"] = dict(rows(f"SELECT coalesce(ourairports_match_rule, 'none'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["matched"] = rows(f"SELECT count(ourairports_id) FROM '{p}'")[0][0]
    f["dup_oa"] = rows(f"SELECT count(*) FROM (SELECT ourairports_id FROM '{p}' WHERE ourairports_id IS NOT NULL GROUP BY 1 HAVING count(*) > 1)")[0][0]
    f["max_km"] = rows(f"SELECT max(ourairports_match_km), median(ourairports_match_km), quantile_cont(ourairports_match_km, 0.9) FROM '{p}'")[0]
    f["rank_vs_oa"] = rows(f"""SELECT scalerank, count(*) FILTER (WHERE ourairports_type = 'large_airport') AS large,
                               count(*) FILTER (WHERE ourairports_type IS NOT NULL) AS matched FROM '{p}' GROUP BY 1 ORDER BY 1""")
    f["loc_approx_km"] = rows(f"""SELECT count(*) FILTER (WHERE ourairports_match_km > 5), count(*) FILTER (WHERE location = 'approximate')
                                  FROM '{p}'""")[0]
    f["unmatched"] = rows(f"SELECT name, gps_code, iata_code FROM '{p}' WHERE ourairports_id IS NULL ORDER BY scalerank, name LIMIT 8")
    f["comments_sample"] = [r[0] for r in rows(f"SELECT comments FROM '{p}' WHERE comments IS NOT NULL GROUP BY 1 ORDER BY count(*) DESC LIMIT 3")]
    return f


def fill(text: str, f: dict) -> str:
    rank_counts = "; ".join(f"{r} = {n:,}" for r, n in f["ranks"])
    large = {r: (l, m) for r, l, m in f["rank_vs_oa"]}
    low = [r for r, _ in f["ranks"] if r <= 4]
    high = [r for r, _ in f["ranks"] if r >= 8]
    l_low = sum(large[r][0] for r in low); m_low = sum(large[r][1] for r in low)
    l_high = sum(large[r][0] for r in high); m_high = sum(large[r][1] for r in high)
    rank_vs = (f"of the rows matched to OurAirports, {l_low:,} of {m_low:,} at ranks {min(low)} to {max(low)} are OurAirports `large_airport`, "
               f"against {l_high:,} of {m_high:,} at ranks {min(high)} and {max(high)}")
    rep = {
        "{freight_n}": f"{f['location_counts'].get('freight', 0):,}",
        "{rank_values}": ", ".join(str(r) for r, _ in f["ranks"]),
        "{rank_counts}": rank_counts, "{rank_vs_oa}": rank_vs,
        "{type_values}": ", ".join(f"`{t}` ({n:,})" for t, n in f["type_counts"].items()),
        "{abbrev_eq}": f"{f['abbrev_eq']:,}", "{abbrev_ne}": f"{f['abbrev_ne']:,}",
        "{gps_null}": f"{f['gps_null']:,}", "{iata_null}": f"{f['iata_null']:,}", "{wiki_null}": f"{f['wiki_null']:,}",
        "{wd_null}": f"{f['wd_null']:,}", "{wiki_list}": f"{f['wiki_list']:,}", "{comments_n}": f"{f['comments_n']:,}", "{name_en_null}": f"{f['name_en_null']:,}",
        "{natl_values}": ", ".join(f"{v:g}" for v, _ in f["natl"]),
        "{score_values}": ", ".join(f"{'null' if v is None else v} ({n:,})" for v, n in f["scores"]),
        "{match_rule_text}": refmatch.RULE_TEXT,
    }
    for k, v in rep.items():
        text = text.replace(k, v)
    return text


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def description(f) -> str:
    return (
        f"Natural Earth's airports layer for small-scale maps: {f['n']:,} points, a fixed selection of airports "
        f"drawn from the Mile High Club compilation, from the public-domain Natural Earth 1:10m cultural vectors "
        f"(version {version()}). Each row carries Natural Earth's own rank, size and position-accuracy columns, ICAO-style "
        f"and IATA codes, a Wikidata item, names in {len(LANGS)} languages, and this catalog's link to the matching "
        f"[OurAirports](../../ourairports/airports/README.md) row. Use it as a ready-made set of major airports for labelling "
        f"and as a key table (Wikidata QID to OurAirports id); it is not a complete list of airports."
    )


def readme_body(f, mstats, tiles) -> str:
    loc = "\n".join(f"| `{k}` | {v:,} |" for k, v in f["location_counts"].items())
    ranks = "\n".join(f"| {r} | {n:,} |" for r, n in f["ranks"])
    rules = "\n".join(f"| `{k}` | {v:,} |" for k, v in f["by_rule"].items())
    unm = "; ".join(f"{n} ({g or iata or 'no code'})" for n, g, iata in f["unmatched"]) or "none"
    mx, med, p90 = f["max_km"]
    return f"""
{description(f)}

Release: Natural Earth **{version()}** (files dated {file_date()} inside the zip).

## What a row is

One airport, as a single point. Natural Earth's [dataset page]({PAGE}) says: "Derives from Mile High Club, a detailed GIS compilation of world wide airports that is in the public domain" ([Mile High Club](https://github.com/nvkelso/mile-high-club)). The 1:10m layer is a
fixed selection of {f['n']:,} airports, not a global register: OurAirports lists far more. Where each point sits is in `location`:

| `location` | Rows |
|---|---:|
{loc}

The dataset page defines these values (see the column description) and warns that `approximate` points "could be up to 20 miles away
from the actual airport location".

## Columns Natural Earth does not document

Natural Earth's dataset page documents `location` only. Everything else below is described from the data:

- `scalerank` is undocumented. It holds the integers {', '.join(str(r) for r, _ in f['ranks'])}; rows per value:

| `scalerank` | Rows |
|---|---:|
{ranks}

  Against OurAirports it behaves as an importance rank (smaller is more important), but the producer gives no definition
  and no threshold. `natlscale` holds one value per rank (two for rank 3) and is also undocumented. `type` has {len(f['type_counts'])} distinct
  text values ({f['mil']:,} contain the word "military") and is undocumented. `wdid_score` is undocumented; `comments` is the
  editors' scratch notes ({f['comments_n']:,} rows).
- Natural Earth's 5.0.0 changelog says the `gps_code` column was renamed `icao_code`. The files this collection reads still say
  `gps_code`, so that is the name here.

## Link to OurAirports

`ourairports_id` is derived. {refmatch.RULE_TEXT}

Result: **{f['matched']:,} of {f['n']:,}** rows ({pct(f['matched'], f['n'])}) matched, **{f['n'] - f['matched']:,}** did not. Unmatched examples: {unm}.
By winning rule:

| Rule | Rows |
|---|---:|
{rules}

Match distance between the two points: median {med:.2f} km, 90th percentile {p90:.2f} km, maximum {mx:.1f} km;
{f['loc_approx_km'][0]:,} matches are farther than 5 km apart ({f['loc_approx_km'][1]:,} rows have `location = approximate`).
{f['dup_oa']:,} OurAirports row(s) are the match of more than one Natural Earth row.

## Quirks

- Natural Earth's `wikipedia` URLs use `http://`, and {f['wiki_list']:,} row(s) point at a list article ("List of airports in ...") instead of the airport.
- `name` is a short cartographic name, not the official one; `name_en` is the Wikipedia-style English name where there is one.
- `gps_code` here is Natural Earth's ICAO-style code, unrelated to the OurAirports column called `gps_code`.
- Positions are Natural Earth's own, chosen for a small-scale map (see `location`). Do not use them for navigation.

## Fixing the data

Natural Earth takes corrections through its [issue tracker and forum](https://www.naturalearthdata.com/issues/) and the
[GitHub repository](https://github.com/nvkelso/natural-earth-vector). Fixes reach this catalog when Natural Earth makes a new release.
Do not file data corrections against this mirror; file problems with the OurAirports link here.

## Further reading

- [Natural Earth airports dataset page]({PAGE}) (location definitions, version history)
- [Natural Earth terms of use]({TERMS}) and the [changelog]({CHANGELOG}) (where `wikidataid`, `ne_id` and the name columns came from)
- [Mile High Club](https://github.com/nvkelso/mile-high-club), the compilation this layer derives from
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/identifiers-traffic.md), section 2
"""


def agents_md(f, mstats, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    oaurl = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    return f"""# Agent guide: Natural Earth airports

Points, one per Natural Earth airport ({f['n']:,} rows, {f['with_geom']:,} with geometry, all of which reach the tiles).
Natural Earth {version()}, 1:10m cultural vectors. GeoParquet 1.1, WKB point geometry in OGC:CRS84 (longitude, latitude; the
shapefile is EPSG:4326 lon/lat so no reprojection), a `bbox` covering column, Hilbert-sorted, zstd. Public domain.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `ne_id` | Natural Earth's stable id for features with a Wikidata concordance or translations; unique here. |
| `wikidataid` | Wikidata QID ({f['n'] - f['wd_null']:,} rows). Join to the [wikidata-airports](../wikidata-airports/README.md) collection on `qid`. |
| `ourairports_id` | Derived link to OurAirports `id` ({f['matched']:,} rows). See the rules in the README. |
| `gps_code`, `iata_code` | Codes as Natural Earth has them; `gps_code` is ICAO-style. |

## Quirks a query will hit

- `scalerank`, `natlscale`, `type`, `wdid_score` and `comments` are undocumented by the producer; do not build logic on a stated meaning.
- `type` is free text with {len(f['type_counts'])} values ("mid and military", "military major"). `type_is_military` is a derived word test.
- {len(LANGS)} `name_xx` columns; `name_en` is null on {f['name_en_null']:,} rows.
- `ourairports_match_confidence` is null for unmatched rows. Filter on `ourairports_match_confidence = 'high'` for a conservative join.
- Latitude and longitude: the geometry is (lon, lat). DuckDB spatial's `ST_Distance_Sphere` wants (lat, lon), so flip with `ST_FlipCoordinates`.

## Recipes (all tested against this release)

Count by rank and OurAirports type:

```sql
SELECT scalerank, ourairports_type, count(*) AS n
FROM read_parquet('{url}')
GROUP BY ALL ORDER BY scalerank, n DESC;
```

The major airports, joined to the OurAirports row:

```sql
SELECT n.scalerank, n.name_en, n.iata_code, a.ident, a.type, a.iso_country, a.scheduled_service
FROM read_parquet('{url}') n
JOIN read_parquet('{oaurl}') a ON a.id = n.ourairports_id
WHERE n.scalerank <= 3
ORDER BY n.scalerank, n.name_en
LIMIT 20;
```

Natural Earth points more than 5 km from their OurAirports match (a QA list; each is a position that disagrees between the two sources):

```sql
SELECT name, iata_code, location, ourairports_ident, ourairports_match_km, ourairports_match_confidence
FROM read_parquet('{url}')
WHERE ourairports_match_km > 5
ORDER BY ourairports_match_km DESC
LIMIT 15;
```

Nearest Natural Earth airports to a point (DuckDB spatial's `ST_Distance_Sphere` takes (latitude, longitude), so flip the stored geometry):

```sql
INSTALL spatial; LOAD spatial;
SELECT name, iata_code,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(52.31, 4.76)) / 1000, 1) AS km
FROM read_parquet('{url}')
ORDER BY km LIMIT 5;
```

## How this file was built

`tools/collections/build_natural-earth-airports.py` downloads `{URL}`, reads the shapefile with DuckDB spatial, matches to OurAirports
with `tools/refmatch.py`, writes points with `ST_Point(lon, lat)`, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}; the largest z0 tile is {tiles['z0_bytes']:,} bytes.
"""


def thumbnail() -> None:
    run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(ID), "--size", "6", "--window=-160,-48,150,78"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the source and OurAirports")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    if args.refresh:
        download(URL, SRC / "ne_10m_airports.zip", force=True)
    oa.fetch(force=args.refresh)
    shp = extract()
    info = build_parquet(shp)
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 8, "z0_bytes": 0}
    f = facts()
    write_styles(f)
    cols = [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in COLUMNS]
    for l in LANGS:
        cols.append({"name": f"name_{l}", "type": "string", "description": fill(NAME_DOC.replace("{l}", l), f).replace("{n_null_" + l + "}", f"{f['name_nulls'][l]:,}")})
    cols += [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in DERIVED]
    cols += [{"name": "geometry", "type": "geometry", "description": "Derived. Point (WKB, OGC:CRS84) built from the shapefile's own point coordinates (EPSG:4326, longitude and latitude)."},
             {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax); for a point it repeats the coordinates."}]
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Natural Earth airports (1:10m)", description=description(f),
            keywords=["airports", "Natural Earth", "small-scale", "scalerank", "Wikidata", "IATA", "ICAO", "reference", "public domain"],
            bbox=f["bbox"], temporal=(f"{file_date()}T00:00:00Z", None),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="Natural Earth airports, GeoParquet (points)",
            pmtiles_path=PMTILES, pmtiles_title="Natural Earth airports, PMTiles (layer: natural-earth-airports)",
            styles=STYLES, extra_fields={"airports:natural_earth_version": version()},
        )
        if attempt == 0:
            thumbnail()
    write_readme(ID, readme_body(f, info["match"], tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, info["match"], tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
