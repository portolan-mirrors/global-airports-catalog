#!/usr/bin/env python3
"""Build the `ourairports/airports` collection end to end.

    python tools/collections/build_airports.py [--refresh]

Downloads the OurAirports nightly CSVs (tools/oacommon.py), and writes:

  staging/publish/ourairports/airports/airports.parquet   GeoParquet 1.1
  staging/publish/ourairports/airports/airports.pmtiles   tylertoo tiles
  catalog/ourairports/airports/{collection.json,README.md,AGENTS.md}
  catalog/ourairports/airports/styles/*.json

Every number quoted in the docs is computed here at build time. Facts about
the source are cited from docs/research/ourairports.md.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from aircommon import (  # noqa: E402
    PUBLIC_BASE, browser_url, catalog_dir, coll_path, gpio_sort, log as _log, match,
    publish_dir, run, step, style_doc, tmp_dir, tylertoo, write_collection, write_readme,
    write_style_files, BIN,
)
import oacommon as oa  # noqa: E402

ID = "airports"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
ATTRIBUTION = "OurAirports (public domain)"


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
D = oa.DICTIONARY
COLUMNS = [
    ("id", "int64", f"OurAirports internal integer id. The data dictionary says it stays the same even if the airport's codes change, so it is the stable key: runways and frequencies join on it as `airport_ref`. Source: [data dictionary]({D})."),
    ("ident", "string", f"The text identifier in the OurAirports URL (`https://ourairports.com/airports/<ident>/`). The ICAO code where one exists, otherwise a local code, otherwise a generated code of the form `<ISO2>-<4 digits>`; it can change when codes change, so prefer `id` for joins. Navaids join on it as `associated_airport`. Source: [data dictionary]({D})."),
    ("type", "string", f"OurAirports category: large_airport, medium_airport, small_airport, heliport, seaplane_base, balloonport or closed. The data uses `closed`, although the data dictionary lists `closed_airport`. Definitions are in the [map legend]({oa.HELP_PAGE}) and in this collection's README; OurAirports publishes no traffic threshold and no definition for balloonport. Source: [data dictionary]({D})."),
    ("name", "string", f"Official name, usually including a word like 'Airport' or 'Airstrip'. Source: [data dictionary]({D})."),
    ("elevation_ft", "int32", f"Elevation above mean sea level, in feet (not metres). Null for {{elev_null}} rows. Source: [data dictionary]({D})."),
    ("continent", "string", f"Continent code: AF, AN, AS, EU, NA (North America, not null), OC, SA. OurAirports sets it per airport; {{cont_mismatch}} airports differ from their country's continent. Source: [data dictionary]({D})."),
    ("iso_country", "string", f"ISO 3166-1 alpha-2 country code; a few unofficial codes such as XK (Kosovo). Joins to OurAirports countries.csv `code`. Source: [data dictionary]({D})."),
    ("country_name", "string", "Joined from OurAirports countries.csv `name` on `iso_country`."),
    ("iso_region", "string", f"Country code, hyphen, subdivision code; ISO 3166-2 where possible, custom codes otherwise, and `<ISO2>-U-A` for airports in no region (for example offshore platforms). Source: [data dictionary]({D})."),
    ("region_name", "string", "Joined from OurAirports regions.csv `name` on `iso_region`."),
    ("municipality", "string", f"The main municipality the airport serves, which may not be where it sits. Source: [data dictionary]({D})."),
    ("scheduled_service", "boolean", f"True where the airport 'currently has scheduled airline service'. Stored as boolean; the source is the text yes/no. OurAirports does not say how or when the flag is checked. Source: [data dictionary]({D})."),
    ("icao_code", "string", f"Four-letter ICAO location indicator, if the airport has one. Source: [data dictionary]({D})."),
    ("iata_code", "string", f"Three-letter IATA code, if the airport has one. Source: [data dictionary]({D})."),
    ("gps_code", "string", f"The code aviation GPS databases typically use. Matches icao_code where one exists, but OurAirports warns it is not guaranteed to be globally unique. Source: [data dictionary]({D})."),
    ("local_code", "string", f"National code, given only when it differs from gps_code, icao_code and iata_code. Mostly the FAA location identifier of US airports, which makes it the join key to FAA NASR `ARPT_ID`. Source: [data dictionary]({D})."),
    ("home_link", "string", f"URL of the airport's own website. Source: [data dictionary]({D})."),
    ("wikipedia_link", "string", f"URL of the airport's Wikipedia article. Source: [data dictionary]({D})."),
    ("keywords", "string", f"Comma-separated extra search terms: former names, alternate codes, names in other languages, nearby destinations. Source: [data dictionary]({D})."),
]
DERIVED = [
    ("ourairports_url", "string", "Derived. The airport's page on OurAirports, `https://ourairports.com/airports/<ident>/`, where anyone can see its comments, edit it or file a problem report."),
    ("elevation_m", "float64", "Derived. elevation_ft × 0.3048, rounded to 0.1 m."),
    ("ident_is_generated", "boolean", "Derived. True where ident has the shape of an OurAirports generated code (`^[A-Z]{2}-[0-9]{4}$`), not a code used outside OurAirports."),
    ("code_class", "string", "Derived. Which public codes the airport carries: 'ICAO and IATA', 'ICAO only', 'IATA only', 'GPS or local code only' (gps_code or local_code but neither ICAO nor IATA), 'OurAirports ident only'."),
    ("runway_count", "int32", "Derived. Number of rows in the OurAirports runways collection with this airport_ref (runways, helipads and water lanes; closed ones included). 0 where OurAirports lists none."),
    ("open_runway_count", "int32", "Derived. As runway_count, excluding runways flagged closed."),
    ("longest_runway_ft", "int32", "Derived. Longest length_ft among this airport's open runways. Null where no open runway has a length."),
    ("longest_runway_m", "float64", "Derived. longest_runway_ft × 0.3048, rounded to 1 m."),
    ("best_surface", "string", "Derived. The best surface among the airport's open runways, from the runways collection's surface_class: 'paved' if any open runway is paved, else 'unpaved', else 'water', else 'other or unknown' (mixed, unmapped or blank surfaces only), else 'no runway data'. Partly inferred from undocumented surface codes: see surface_class in the runways collection."),
    ("has_lighted_runway", "boolean", "Derived. True where at least one open runway has lighted = 1. Null where the airport has no runway rows."),
    ("frequency_count", "int32", "Derived. Number of rows in the OurAirports frequencies collection for this airport_ref."),
    ("navaid_count", "int32", "Derived. Number of OurAirports navaids whose associated_airport equals this ident."),
    ("type_rank", "int32", "Derived. Drawing priority used to build the tiles: large_airport 7, medium_airport 6, small_airport 5, seaplane_base 4, heliport 3, balloonport 2, closed 1."),
]


def build_parquet() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = oa.connect()
    rank = "CASE a.type " + " ".join(
        f"WHEN '{t}' THEN {7 - i}" for i, t in enumerate(oa.TYPE_ORDER)) + " ELSE 0 END"
    sql = f"""
    WITH rw AS (
      SELECT airport_ref,
             count(*) AS runway_count,
             count(*) FILTER (WHERE coalesce(closed, 0) = 0) AS open_runway_count,
             max(length_ft) FILTER (WHERE coalesce(closed, 0) = 0) AS longest_runway_ft,
             bool_or(surface_class = 'paved') FILTER (WHERE coalesce(closed, 0) = 0) AS any_paved,
             bool_or(surface_class = 'unpaved') FILTER (WHERE coalesce(closed, 0) = 0) AS any_unpaved,
             bool_or(surface_class = 'water') FILTER (WHERE coalesce(closed, 0) = 0) AS any_water,
             bool_or(lighted = 1) FILTER (WHERE coalesce(closed, 0) = 0) AS any_lit
      FROM runway_surface GROUP BY 1),
    fq AS (SELECT airport_ref, count(*) AS n FROM frequencies_raw GROUP BY 1),
    nv AS (SELECT associated_airport, count(*) AS n FROM navaids_raw
           WHERE associated_airport IS NOT NULL GROUP BY 1)
    SELECT a.id, a.ident, a.type, a.name, a.elevation_ft, a.continent, a.iso_country,
           c.name AS country_name, a.iso_region, r.name AS region_name, a.municipality,
           (a.scheduled_service = 'yes') AS scheduled_service,
           a.icao_code, a.iata_code, a.gps_code, a.local_code, a.home_link, a.wikipedia_link, a.keywords,
           'https://ourairports.com/airports/' || a.ident || '/' AS ourairports_url,
           round(a.elevation_ft * 0.3048, 1) AS elevation_m,
           regexp_matches(a.ident, '^[A-Z]{{2}}-[0-9]{{4}}$') AS ident_is_generated,
           CASE WHEN a.icao_code IS NOT NULL AND a.iata_code IS NOT NULL THEN 'ICAO and IATA'
                WHEN a.icao_code IS NOT NULL THEN 'ICAO only'
                WHEN a.iata_code IS NOT NULL THEN 'IATA only'
                WHEN a.gps_code IS NOT NULL OR a.local_code IS NOT NULL THEN 'GPS or local code only'
                ELSE 'OurAirports ident only' END AS code_class,
           coalesce(rw.runway_count, 0)::INTEGER AS runway_count,
           coalesce(rw.open_runway_count, 0)::INTEGER AS open_runway_count,
           rw.longest_runway_ft::INTEGER AS longest_runway_ft,
           round(rw.longest_runway_ft * 0.3048)::DOUBLE AS longest_runway_m,
           CASE WHEN rw.any_paved THEN 'paved' WHEN rw.any_unpaved THEN 'unpaved'
                WHEN rw.any_water THEN 'water'
                WHEN coalesce(rw.open_runway_count, 0) > 0 THEN 'other or unknown'
                ELSE 'no runway data' END AS best_surface,
           CASE WHEN rw.airport_ref IS NULL THEN NULL ELSE coalesce(rw.any_lit, false) END AS has_lighted_runway,
           coalesce(fq.n, 0)::INTEGER AS frequency_count,
           coalesce(nv.n, 0)::INTEGER AS navaid_count,
           ({rank})::INTEGER AS type_rank,
           ST_AsWKB(ST_Point(a.longitude_deg, a.latitude_deg)) AS geometry
    FROM airports_raw a
    LEFT JOIN countries c ON c.code = a.iso_country
    LEFT JOIN regions r ON r.code = a.iso_region
    LEFT JOIN rw ON rw.airport_ref = a.id
    LEFT JOIN fq ON fq.airport_ref = a.id
    LEFT JOIN nv ON nv.associated_airport = a.ident
    WHERE a.latitude_deg BETWEEN -90 AND 90 AND a.longitude_deg BETWEEN -180 AND 180
    """
    n_raw = con.execute("SELECT count(*) FROM airports_raw").fetchone()[0]
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows in csv {n_raw}, written {n}")
    return {"rows_in": n_raw, "rows": n}


# ---------------------------------------------------------------------------
# Part 2: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["id", "ident", "type", "name", "iso_country", "municipality", "scheduled_service",
              "icao_code", "iata_code", "elevation_m", "code_class", "runway_count",
              "longest_runway_ft", "longest_runway_m", "best_surface", "has_lighted_runway",
              "frequency_count", "type_rank", "continent"]


def build_tiles() -> dict:
    extra = ["--class-rank", "type:large_airport=7,medium_airport=6,small_airport=5,seaplane_base=4,"
             "heliport=3,balloonport=2,closed=1",
             "--entry-zoom", "type_rank:7=0,6=3",
             "--feature-order", "type_rank:asc", "--min-zoom", "0"]
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="OurAirports airports",
                 description="Every airport, heliport, seaplane base, balloonport and closed field in OurAirports",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=extra, max_zoom="10")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 3: styles
# ---------------------------------------------------------------------------
TYPE_COLORS = [
    ("large_airport", "#b2182b"), ("medium_airport", "#ef8a62"), ("small_airport", "#2166ac"),
    ("seaplane_base", "#1b9e77"), ("heliport", "#7b3294"), ("balloonport", "#e6ab02"),
    ("closed", "#9e9e9e"),
]
RADIUS_BY_TYPE = ["interpolate", ["linear"], ["zoom"],
                  1, ["match", ["get", "type"], "large_airport", 3.2, "medium_airport", 2.2, 1.1],
                  5, ["match", ["get", "type"], "large_airport", 5.5, "medium_airport", 4, 2.2],
                  9, ["match", ["get", "type"], "large_airport", 8, "medium_airport", 6, 3.8],
                  13, ["match", ["get", "type"], "large_airport", 11, "medium_airport", 8.5, 6]]
RADIUS_FLAT = ["interpolate", ["linear"], ["zoom"], 1, 1.4, 5, 2.6, 9, 4.2, 13, 6.5]
SORT = ["get", "type_rank"]


def circle(layer_id, color, *, radius=None, opacity=0.85, flt=None, sort=SORT):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius or RADIUS_BY_TYPE,
                       "circle-opacity": opacity},
             "layout": {"circle-sort-key": sort}}
    if flt:
        layer["filter"] = flt
    return layer


def context(flt):
    return circle("context", "#bdbdbd", radius=["interpolate", ["linear"], ["zoom"], 1, 0.8, 6, 1.6, 10, 3],
                  opacity=0.45, flt=flt)


LEN_BANDS = [(1000, "#fde0c5"), (3000, "#facba6"), (5000, "#f59e72"), (8000, "#e8604b"),
             (10000, "#c0303f"), (12000, "#7a0c3b")]
ELEV_BANDS = [(250, "#c7e9c0"), (500, "#a1d99b"), (1000, "#d9c38c"), (2000, "#b5835a"),
              (3000, "#8c510a"), (4000, "#543005")]
SURFACE_COLORS = [("paved", "#3d3d8f"), ("unpaved", "#8c6d31"), ("water", "#2aa1d3"),
                  ("other or unknown", "#c7a3d9"), ("no runway data", "#d0d0d0")]
CODE_COLORS = [("ICAO and IATA", "#00429d"), ("ICAO only", "#4771b2"), ("IATA only", "#e0a100"),
               ("GPS or local code only", "#73a2c6"), ("OurAirports ident only", "#c9c9c9")]
CONTINENT_COLORS = [("AF", "#e41a1c"), ("AN", "#999999"), ("AS", "#ff7f00"), ("EU", "#377eb8"),
                    ("NA", "#4daf4a"), ("OC", "#984ea3"), ("SA", "#a65628")]

STYLES = [
    {"file": "airport-type.json", "default": True, "title": "Airport type",
     "description": "OurAirports' own category: red large airports, orange medium, blue small, green seaplane bases, purple heliports, yellow balloonports and grey closed fields. Large and medium airports are drawn bigger and on top."},
    {"file": "scheduled-service.json", "default": False, "title": "Scheduled airline service",
     "description": "Only the airports OurAirports flags as having scheduled airline service today, coloured by type; every other airport is a faint grey dot."},
    {"file": "longest-runway.json", "default": False, "title": "Longest open runway (feet)",
     "description": "Light-to-dark red steps by the length of each airport's longest open runway: under 3,000 ft, 3,000-4,999, 5,000-7,999, 8,000-9,999, 10,000-11,999 and 12,000 ft or more. Airports with no runway length are a small grey layer underneath."},
    {"file": "runway-surface.json", "default": False, "title": "Best runway surface",
     "description": "Indigo airports have at least one paved open runway, brown ones only unpaved strips, blue ones only water lanes; lilac airports have runways of unclassified surface and grey ones have no runway rows at all."},
    {"file": "elevation.json", "default": False, "title": "Elevation (metres)",
     "description": "Blue for airports below sea level, then green-to-brown steps by field elevation: 0-249 m, 250-499, 500-999, 1,000-1,999, 2,000-2,999, 3,000-3,999 and 4,000 m or more. Airports with no elevation are a grey layer underneath."},
    {"file": "codes.json", "default": False, "title": "Which codes an airport has",
     "description": "Dark blue airports carry both an ICAO and an IATA code, mid blue ICAO only, gold IATA only, light blue only a GPS or national code, grey only an OurAirports-generated ident."},
    {"file": "heliports-seaplanes.json", "default": False, "title": "Heliports, seaplane bases and balloonports",
     "description": "Only the non-runway landing sites: purple heliports, green seaplane bases and yellow balloonports. Closed sites and runway airports are hidden."},
    {"file": "closed.json", "default": False, "title": "Closed airports by continent",
     "description": "The fields OurAirports lists as no longer operational, coloured by continent; every open site is hidden."},
    {"file": "major-airports-labelled.json", "default": False, "title": "Large and medium airports with codes",
     "description": "Large and medium airports only, coloured by type and labelled with the IATA code (or ICAO where there is no IATA) from zoom 4 and the name from zoom 8."},
]


def write_styles() -> None:
    s = {}
    has_len = ["has", "longest_runway_ft"]
    has_elev = ["has", "elevation_m"]
    s["airport-type.json"] = style_doc(ID, PMTILES.name, "OurAirports airports by type", [
        circle("airports", match("type", TYPE_COLORS))], ATTRIBUTION)
    sched = ["==", ["get", "scheduled_service"], True]
    s["scheduled-service.json"] = style_doc(ID, PMTILES.name, "Airports with scheduled airline service", [
        circle("scheduled", match("type", [("large_airport", "#b2182b"), ("medium_airport", "#ef8a62"),
                                            ("small_airport", "#2166ac"), ("seaplane_base", "#1b9e77"),
                                            ("heliport", "#7b3294"), ("closed", "#9e9e9e")]),
               flt=sched, opacity=0.95),
        context(["!", sched])], ATTRIBUTION)
    s["longest-runway.json"] = style_doc(ID, PMTILES.name, "Longest open runway", [
        circle("runway-length", step("longest_runway_ft", "#fff5eb", LEN_BANDS[1:]),
               radius=["interpolate", ["linear"], ["zoom"], 1,
                       ["step", ["get", "longest_runway_ft"], 0.9, 8000, 2.2, 10000, 3],
                       6, ["step", ["get", "longest_runway_ft"], 2, 8000, 4, 10000, 5.5],
                       11, ["step", ["get", "longest_runway_ft"], 4, 8000, 7, 10000, 9]],
               flt=has_len, sort=["get", "longest_runway_ft"]),
        context(["!", has_len])], ATTRIBUTION)
    s["runway-surface.json"] = style_doc(ID, PMTILES.name, "Best runway surface", [
        circle("surface", match("best_surface", SURFACE_COLORS), radius=RADIUS_FLAT,
               sort=["match", ["get", "best_surface"], "paved", 4, "water", 3, "unpaved", 2, 1])],
        ATTRIBUTION)
    s["elevation.json"] = style_doc(ID, PMTILES.name, "Airport elevation", [
        circle("elevation", step("elevation_m", "#4eb3d3", [(0, "#e5f5e0")] + ELEV_BANDS),
               radius=RADIUS_FLAT, flt=has_elev, sort=["get", "elevation_m"]),
        context(["!", has_elev])], ATTRIBUTION)
    s["codes.json"] = style_doc(ID, PMTILES.name, "Airport codes", [
        circle("codes", match("code_class", CODE_COLORS), radius=RADIUS_FLAT,
               sort=["match", ["get", "code_class"], "ICAO and IATA", 5, "ICAO only", 4, "IATA only", 3,
                     "GPS or local code only", 2, 1])], ATTRIBUTION)
    nonrunway = ["match", ["get", "type"], ["heliport", "seaplane_base", "balloonport"], True, False]
    s["heliports-seaplanes.json"] = style_doc(ID, PMTILES.name, "Heliports, seaplane bases and balloonports", [
        circle("sites", match("type", [("heliport", "#7b3294"), ("seaplane_base", "#1b9e77"),
                                       ("balloonport", "#e6ab02")]),
               radius=RADIUS_FLAT, flt=nonrunway)], ATTRIBUTION)
    s["closed.json"] = style_doc(ID, PMTILES.name, "Closed airports", [
        circle("closed", match("continent", CONTINENT_COLORS), radius=RADIUS_FLAT,
               flt=["==", ["get", "type"], "closed"], opacity=0.8)], ATTRIBUTION)
    major = ["match", ["get", "type"], ["large_airport", "medium_airport"], True, False]
    s["major-airports-labelled.json"] = style_doc(ID, PMTILES.name, "Large and medium airports", [
        circle("major", match("type", [("large_airport", "#b2182b"), ("medium_airport", "#ef8a62")]),
               flt=major, opacity=0.9),
        {"id": "labels", "type": "symbol", "source": ID, "source-layer": ID, "minzoom": 4,
         "filter": major,
         "layout": {"text-field": ["step", ["zoom"],
                                   ["coalesce", ["get", "iata_code"], ["get", "icao_code"], ""], 8,
                                   ["get", "name"]],
                    "text-font": ["Noto Sans Regular"], "text-size": 11, "text-offset": [0, 1.1],
                    "text-anchor": "top", "symbol-sort-key": ["-", 10, ["get", "type_rank"]]},
         "paint": {"text-color": "#3a1a1a", "text-halo-color": "#ffffff", "text-halo-width": 1.2}}],
        ATTRIBUTION, labels=True)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 4: facts, docs
# ---------------------------------------------------------------------------
def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()

    def one(sql):
        return con.execute(sql.replace("T", f"'{p}'", 1) if sql.count(" T") else sql).fetchone()

    def rows(sql):
        return con.execute(sql).fetchall()

    f = {}
    f["n"] = con.execute(f"SELECT count(*) FROM '{p}'").fetchone()[0]
    f["by_type"] = dict(rows(f"SELECT type, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["sched"] = con.execute(f"SELECT count(*) FILTER (WHERE scheduled_service) FROM '{p}'").fetchone()[0]
    f["icao"], f["iata"], f["gen"], f["elev_null"], f["no_rwy"] = con.execute(
        f"""SELECT count(icao_code), count(iata_code), count(*) FILTER (WHERE ident_is_generated),
                   count(*) - count(elevation_ft), count(*) FILTER (WHERE runway_count = 0) FROM '{p}'""").fetchone()
    f["iata_unsched"] = con.execute(f"SELECT count(*) FROM '{p}' WHERE iata_code IS NOT NULL AND NOT scheduled_service").fetchone()[0]
    f["countries"] = con.execute(f"SELECT count(DISTINCT iso_country) FROM '{p}'").fetchone()[0]
    f["top_countries"] = rows(f"SELECT iso_country, country_name, count(*) FROM '{p}' GROUP BY 1,2 ORDER BY 3 DESC LIMIT 10")
    f["surface"] = dict(rows(f"SELECT best_surface, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["codes"] = dict(rows(f"SELECT code_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["cont_mismatch"] = rows(f"""SELECT count(*) FROM '{p}' a JOIN
        read_csv('{(oa.CACHE / 'countries.csv').as_posix()}', nullstr='', types={{'continent':'VARCHAR'}}) c
        ON c.code = a.iso_country WHERE c.continent <> a.continent""")[0][0]
    f["bbox"] = list(con.execute(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'").fetchone())
    f["len_bands"] = rows(f"""SELECT CASE WHEN longest_runway_ft IS NULL THEN 'none'
          WHEN longest_runway_ft < 3000 THEN '<3000' WHEN longest_runway_ft < 5000 THEN '3000-4999'
          WHEN longest_runway_ft < 8000 THEN '5000-7999' WHEN longest_runway_ft < 10000 THEN '8000-9999'
          WHEN longest_runway_ft < 12000 THEN '10000-11999' ELSE '12000+' END b, count(*) FROM '{p}' GROUP BY 1 ORDER BY 1""")
    f["elev_bands"] = rows(f"""SELECT CASE WHEN elevation_m IS NULL THEN 'none' WHEN elevation_m < 0 THEN '<0'
          WHEN elevation_m < 250 THEN '0-249' WHEN elevation_m < 500 THEN '250-499' WHEN elevation_m < 1000 THEN '500-999'
          WHEN elevation_m < 2000 THEN '1000-1999' WHEN elevation_m < 3000 THEN '2000-2999'
          WHEN elevation_m < 4000 THEN '3000-3999' ELSE '4000+' END, count(*) FROM '{p}' GROUP BY 1 ORDER BY 1""")
    f["closed_by_cont"] = dict(rows(f"SELECT continent, count(*) FROM '{p}' WHERE type='closed' GROUP BY 1 ORDER BY 2 DESC"))
    f["sched_by_type"] = dict(rows(f"SELECT type, count(*) FROM '{p}' WHERE scheduled_service GROUP BY 1 ORDER BY 2 DESC"))
    f["highest"] = rows(f"SELECT ident, name, iso_country, elevation_m FROM '{p}' WHERE type <> 'closed' AND elevation_m IS NOT NULL ORDER BY elevation_m DESC LIMIT 3")
    return f


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def table(d: dict, label="Value") -> str:
    out = [f"| {label} | Rows |", "|---|---:|"]
    out += [f"| {k} | {v:,} |" for k, v in d.items()]
    return "\n".join(out)


def description(f) -> str:
    return (
        f"Every place a pilot can land in [OurAirports](https://ourairports.com/): {f['n']:,} airports, private strips, "
        f"heliports, seaplane bases, balloonports and closed fields in {f['countries']} countries and territories, "
        f"as points. OurAirports is a community-edited database run by David Megginson and released to the "
        f"public domain; it is rebuilt every night. Each row carries the ICAO, IATA, GPS and national codes, "
        f"the OurAirports type, whether the airport has scheduled airline service, elevation, and the "
        f"municipality it serves. This catalog adds runway summaries from the [runways](../runways/README.md) "
        f"collection (longest open runway, best surface, lighting) and counts of [frequencies](../frequencies/README.md) "
        f"and [navaids](../navaids/README.md). The `id` column is the stable key. Read the [AGENTS.md](AGENTS.md) "
        f"guide for join keys to FAA, Wikidata and OpenStreetMap, and for the quirks of the type and code columns."
    )


def readme_body(f, tiles) -> str:
    type_rows = "\n".join(
        f"| `{t}` | {f['by_type'].get(t, 0):,} | {f['sched_by_type'].get(t, 0):,} | {oa.TYPE_DEFINITIONS[t]} |"
        for t in oa.TYPE_ORDER)
    top = "\n".join(f"| {c} | {n} | {k:,} |" for c, n, k in f["top_countries"])
    return f"""
{description(f)}

Snapshot: OurAirports nightly dump downloaded **{oa.snapshot_date()}**. The CSVs carry no
per-row timestamps, so the download date is the version.

## What a row is

One row per OurAirports airport record: a location where aircraft land or once landed.
OurAirports sorts records into seven types. The definitions come from the
[OurAirports map legend]({oa.HELP_PAGE}); OurAirports publishes no traffic or size threshold behind them.

| Type | Rows | With scheduled service | OurAirports definition |
|---|---:|---:|---|
{type_rows}

The data dictionary lists the closed type as `closed_airport`; the data says `closed`. Filter on `closed`.

## Coverage and completeness

- {f['icao']:,} rows ({pct(f['icao'], f['n'])}) have an ICAO code, {f['iata']:,} ({pct(f['iata'], f['n'])}) an IATA code,
  and {f['sched']:,} ({pct(f['sched'], f['n'])}) are flagged with scheduled airline service.
- {f['gen']:,} rows ({pct(f['gen'], f['n'])}) have only an OurAirports-generated `ident` such as `KR-0234`:
  these are real places with no code that OurAirports knows of, mostly small strips, heliports and closed fields.
- {f['no_rwy']:,} rows ({pct(f['no_rwy'], f['n'])}) have no runway rows in OurAirports, so the runway summary
  columns are empty for them. Elevation is missing for {f['elev_null']:,} rows.
- Coverage follows volunteer effort and the sources OurAirports has drawn on. The United States has by far
  the most records; OurAirports [credits](https://ourairports.com/about.html) the US government for "free
  airport and aviation weather data through the FAA".

| Country | Name | Rows |
|---|---|---:|
{top}

OurAirports gives "no guarantee of accuracy or fitness for use". Use the FAA and other national
collections in this catalog where you need an official record, and the
[crosswalk](../../derived/airport-crosswalk/README.md) to move between them.

## Fixing the data

OurAirports is edited by its users. Each row's `ourairports_url` opens the airport's page, where
anyone with a free account can edit it, and the problem-report button above the satellite view
handles what users cannot change themselves (duplicates, deletions, ident changes). Fixes reach
this catalog on its next rebuild. Do not file data corrections against this mirror.

## Further reading

- OurAirports {oa.source_links_markdown()}
- [OurAirports data repository on GitHub](https://github.com/davidmegginson/ourairports-data)
- [About OurAirports and its credits](https://ourairports.com/about.html)
- Chen et al., [Assessing completeness of global airport data in OSM](https://ica-adv.copernicus.org/articles/4/3/2023/) (2023), which uses OurAirports as the reference
- This catalog's [research dossier on OurAirports](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/ourairports.md), with the profiling queries behind every number here
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    rw = f"{PUBLIC_BASE}/ourairports/runways/runways.parquet"
    fq = f"{PUBLIC_BASE}/ourairports/frequencies/frequencies.parquet"
    return f"""# Agent guide: OurAirports airports

Points, one per OurAirports airport record ({f['n']:,} rows, snapshot {oa.snapshot_date()}).
GeoParquet 1.1, WKB point geometry in OGC:CRS84 (longitude, latitude), a `bbox` covering
column, Hilbert-sorted, zstd. Public domain.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `id` | Stable OurAirports key. Join runways and frequencies on `airport_ref = id`. |
| `ident` | URL key; navaids join on `associated_airport = ident`. Can change when codes change. |
| `icao_code` | ICAO location indicator. Unique where present in this snapshot. Join to Wikidata P239, OSM `icao`, national registers. |
| `iata_code` | IATA code. Unique where present. {f['iata_unsched']:,} airports have an IATA code but no scheduled service, so an IATA code is not a proxy for airline traffic. |
| `gps_code` | Usually equals `icao_code`; for many small fields it is the only code (for example US FAA LIDs with a K prefix dropped). Not guaranteed unique. |
| `local_code` | US: the FAA location identifier (NASR `ARPT_ID`). |

## Quirks a query will hit

- `type = 'closed'`, never `'closed_airport'`. Exclude closed fields with `type <> 'closed'`.
- `continent = 'NA'` is North America. Readers that treat `NA` as null will lose it; this file stores it as text.
- `scheduled_service` is boolean here (the CSV has yes/no).
- `elevation_ft` is feet; `elevation_m` is derived.
- `best_surface`, `longest_runway_*`, `has_lighted_runway` summarise OurAirports' own runway rows and are
  empty for the {f['no_rwy']:,} airports with no runway rows. `best_surface` depends on a partly inferred
  reading of free-text surface codes; see `surface_class` in the runways collection.
- Many small airports share placeholder coordinates or have only approximate positions. Do not treat
  a position as surveyed.

## Recipes (all tested against this release)

Count by type:

```sql
SELECT type, count(*) AS n
FROM read_parquet('{url}')
GROUP BY type ORDER BY n DESC;
```

Busiest-looking airports in a country with a paved runway of at least 8,000 ft:

```sql
SELECT ident, iata_code, name, longest_runway_ft
FROM read_parquet('{url}')
WHERE iso_country = 'BR' AND best_surface = 'paved' AND longest_runway_ft >= 8000
ORDER BY longest_runway_ft DESC
LIMIT 10;
```

Airports within 50 km of a point. DuckDB spatial's `ST_Distance_Sphere` takes points in (latitude, longitude) order, so flip the stored (longitude, latitude) geometry; filter on the bbox first so only nearby row groups are read:

```sql
INSTALL spatial; LOAD spatial;
SELECT ident, name, type,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(52.31, 4.76)) / 1000, 1) AS km
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN 4.0 AND 5.5 AND bbox.ymin BETWEEN 51.8 AND 52.8
  AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(52.31, 4.76)) < 50000
ORDER BY km;
```

Join runways (lines) and frequencies to their airport:

```sql
SELECT a.ident, a.name, r.le_ident || '/' || r.he_ident AS runway, r.length_ft, r.surface
FROM read_parquet('{url}') a
JOIN read_parquet('{rw}') r ON r.airport_ref = a.id
WHERE a.ident = 'EHAM';

SELECT a.ident, f.type, f.description, f.frequency_mhz
FROM read_parquet('{url}') a
JOIN read_parquet('{fq}') f ON f.airport_ref = a.id
WHERE a.ident = 'EHAM';
```

## How this file was built

`tools/collections/build_airports.py` reads the nightly CSVs with DuckDB (types forced as listed
in `tools/oacommon.py`), joins country and region names, aggregates runways, frequencies and navaids,
writes points with `ST_Point(longitude_deg, latitude_deg)`, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}. Large airports enter at z0 and medium airports at z3; small
fields, heliports and closed sites are thinned at low zooms and complete at the highest zooms.
"""


def thumbnail() -> None:
    run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(ID), "--size", "0.25"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the CSVs")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    oa.fetch(force=args.refresh)
    info = build_parquet()
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 12}
    write_styles()
    f = facts()
    cols = []
    for name, typ, desc in COLUMNS:
        cols.append({"name": name, "type": typ,
                     "description": desc.replace("{elev_null}", f"{f['elev_null']:,}").replace(
                         "{cont_mismatch}", f"{f['cont_mismatch']:,}")})
    cols += [{"name": n, "type": t, "description": d} for n, t, d in DERIVED]
    cols += [{"name": "geometry", "type": "geometry", "description": "Derived. Point (WKB, OGC:CRS84) from the source columns longitude_deg and latitude_deg, which are dropped from this file."},
             {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax); for a point it repeats the coordinates."}]
    snap = oa.snapshot_date()
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Airports (OurAirports)", description=description(f),
            keywords=["airports", "airstrips", "heliports", "seaplane bases", "aerodromes", "ICAO", "IATA",
                      "OurAirports", "aviation", "public domain"],
            bbox=f["bbox"], temporal=(f"{snap}T00:00:00Z", f"{snap}T00:00:00Z"),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="OurAirports airports, GeoParquet (points)",
            pmtiles_path=PMTILES, pmtiles_title="OurAirports airports, PMTiles (layer: airports)",
            styles=STYLES,
            extra_fields={"airports:snapshot": snap},
        )
        if attempt == 0:
            thumbnail()
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
