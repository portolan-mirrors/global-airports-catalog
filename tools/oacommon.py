"""OurAirports: download the nightly CSVs and expose them as typed DuckDB views.

Every OurAirports builder (airports, runways, navaids, frequencies) and the
derived crosswalk read the CSVs through `connect()`, so typing quirks are
handled in one place:

- `continent` holds the string `NA` (North America); it must never become NULL.
- `scheduled_service` is the string yes/no; DuckDB would guess BOOLEAN.
- `regions.local_code` must stay text (`02` is not `2`).
- The data dictionary lists `closed_airport` as a type; the data uses `closed`.

Facts and their sources are in docs/research/ourairports.md.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import duckdb

from aircommon import SOURCES, checksum, download

BASE = "https://davidmegginson.github.io/ourairports-data"
FILES = ["airports", "runways", "airport-frequencies", "navaids", "countries", "regions"]
CACHE = SOURCES / "ourairports"
MANIFEST = CACHE / "manifest.json"
DICTIONARY = "https://ourairports.com/help/data-dictionary.html"
DATA_PAGE = "https://ourairports.com/data/"
HELP_PAGE = "https://ourairports.com/help/"

TYPE_ORDER = ["large_airport", "medium_airport", "small_airport", "seaplane_base",
              "heliport", "balloonport", "closed"]

# Attested: the map legend on https://ourairports.com/help/ (see the research dossier).
TYPE_DEFINITIONS = {
    "large_airport": "Land airport with scheduled major airline service with millions of passengers a year, or a major military base.",
    "medium_airport": "Land airport with scheduled regional airline service, or regular general aviation or military traffic.",
    "small_airport": "Land airport with little or no scheduled service, light general aviation traffic.",
    "heliport": "Helicopter pad(s) with no runways available for fixed-wing aircraft.",
    "seaplane_base": "Docking/fueling area for seaplanes, with no facilities for land aircraft.",
    "closed": "Any type of airport that is no longer operational.",
    "balloonport": "OurAirports publishes no definition for this type.",
}


def fetch(force: bool = False) -> dict:
    """Download the six CSVs (once per day unless force) and write a manifest."""
    CACHE.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    stale = not MANIFEST.exists() or json.loads(MANIFEST.read_text()).get("date") != today
    files = {}
    for f in FILES:
        p = CACHE / f"{f}.csv"
        download(f"{BASE}/{f}.csv", p, force=force or stale)
        files[f] = {"url": f"{BASE}/{f}.csv", "bytes": p.stat().st_size, "sha256": checksum(p)[4:]}
    if stale or force or not MANIFEST.exists():
        MANIFEST.write_text(json.dumps({"date": today, "files": files}, indent=2) + "\n")
    return json.loads(MANIFEST.read_text())


def snapshot_date() -> str:
    return json.loads(MANIFEST.read_text())["date"]


def _csv(name: str, types: dict[str, str] | None = None) -> str:
    p = (CACHE / f"{name}.csv").as_posix()
    t = ""
    if types:
        t = ", types={" + ", ".join(f"'{k}': '{v}'" for k, v in types.items()) + "}"
    return (f"read_csv('{p}', header=true, sample_size=-1, nullstr='', "
            f"auto_detect=true{t})")


# Surface classes. Derived by this catalog, not by OurAirports: the source
# `surface` column is free text ("not yet a controlled vocabulary").
# tier1 = a spelled-out word; tier2 = a short code whose meaning OurAirports
# does not define and which is read by common usage (lower confidence).
SURFACE_SQL = """
CREATE OR REPLACE TEMP VIEW runway_surface AS
WITH t AS (
  SELECT r.*, upper(trim(coalesce(surface, ''))) AS _norm,
         list_filter(regexp_split_to_array(upper(trim(coalesce(surface, ''))), '[^A-Z]+'), x -> x <> '') AS _toks
  FROM runways_raw r),
f AS (
  SELECT *,
    list_has_any(_toks, ['ASPHALT','ASPH','CONCRETE','CONC','PAVED','BITUMEN','TARMAC']) AS _p1,
    list_has_any(_toks, ['TURF','GRASS','GRVL','GRAVEL','DIRT','SAND','CLAY','EARTH','SOD','GRASSED']) AS _u1,
    list_has_any(_toks, ['WATER']) AS _w1,
    list_has_any(_toks, ['ASP','CON']) AS _p2,
    list_has_any(_toks, ['GRS','GRE','GVL','GRV']) AS _u2,
    list_has_any(_toks, ['WAT']) AS _w2
  FROM t)
SELECT * EXCLUDE (_norm, _toks, _p1, _u1, _w1, _p2, _u2, _w2),
  CASE
    WHEN _norm = '' THEN 'unknown'
    WHEN _p1 OR _u1 OR _w1 THEN CASE
      WHEN _w1 AND NOT (_p1 OR _u1) THEN 'water'
      WHEN _p1 AND _u1 THEN 'mixed'
      WHEN _p1 AND NOT _w1 THEN 'paved'
      WHEN _u1 AND NOT _w1 THEN 'unpaved'
      ELSE 'mixed' END
    WHEN _p2 OR _u2 OR _w2 THEN CASE
      WHEN _w2 AND NOT (_p2 OR _u2) THEN 'water'
      WHEN _p2 AND _u2 THEN 'mixed'
      WHEN _p2 THEN 'paved'
      WHEN _u2 THEN 'unpaved'
      ELSE 'mixed' END
    ELSE 'unmapped' END AS surface_class,
  CASE WHEN _norm = '' THEN 'no surface given'
       WHEN _p1 OR _u1 OR _w1 THEN 'spelled-out word'
       WHEN _p2 OR _u2 OR _w2 THEN 'inferred abbreviation'
       ELSE 'not classified' END AS surface_class_basis
FROM f
"""

SURFACE_DOC = (
    "Derived. A normalised reading of the free-text `surface` column, which OurAirports says is "
    "'not yet a controlled vocabulary'. The text is upper-cased and split into letter tokens; "
    "condition suffixes such as -G/-F/-P are ignored. Spelled-out words decide first: ASPHALT, ASPH, "
    "CONCRETE, CONC, PAVED, BITUMEN, TARMAC = paved; TURF, GRASS, GRVL, GRAVEL, DIRT, SAND, CLAY, "
    "EARTH, SOD = unpaved; WATER = water. Otherwise the short codes ASP and CON = paved, GRS, GRE, "
    "GVL, GRV = unpaved, WAT = water; OurAirports does not define these codes, so rows classified "
    "from them are lower confidence (see surface_class_basis). Both paved and unpaved tokens = mixed. "
    "Empty = unknown. Anything else (single letters, UNK, PEM, BIT, MATS and so on) = unmapped, "
    "because no published definition exists. Values: paved, unpaved, water, mixed, unknown, unmapped."
)
SURFACE_BASIS_DOC = (
    "Derived. How surface_class was decided: 'spelled-out word', 'inferred abbreviation' "
    "(ASP, CON, GRS, GRE, GVL, GRV, WAT; lower confidence), 'no surface given' or 'not classified'."
)


def connect() -> duckdb.DuckDBPyConnection:
    """DuckDB with spatial loaded and typed views over the cached CSVs."""
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    con.execute("SET memory_limit='3GB'")
    con.execute(f"""CREATE OR REPLACE TEMP VIEW airports_raw AS SELECT * FROM {_csv('airports', {
        'continent': 'VARCHAR', 'scheduled_service': 'VARCHAR', 'local_code': 'VARCHAR',
        'gps_code': 'VARCHAR', 'iata_code': 'VARCHAR', 'icao_code': 'VARCHAR', 'ident': 'VARCHAR',
        'elevation_ft': 'INTEGER'})}""")
    con.execute(f"""CREATE OR REPLACE TEMP VIEW runways_raw AS SELECT * FROM {_csv('runways', {
        'le_ident': 'VARCHAR', 'he_ident': 'VARCHAR', 'surface': 'VARCHAR', 'airport_ident': 'VARCHAR',
        'length_ft': 'INTEGER', 'width_ft': 'INTEGER', 'le_elevation_ft': 'INTEGER',
        'he_elevation_ft': 'INTEGER', 'le_displaced_threshold_ft': 'INTEGER',
        'he_displaced_threshold_ft': 'INTEGER', 'lighted': 'INTEGER', 'closed': 'INTEGER',
        'le_heading_degT': 'DOUBLE', 'he_heading_degT': 'DOUBLE'})}""")
    con.execute(f"""CREATE OR REPLACE TEMP VIEW frequencies_raw AS SELECT * FROM {_csv('airport-frequencies', {
        'airport_ident': 'VARCHAR', 'type': 'VARCHAR', 'description': 'VARCHAR', 'frequency_mhz': 'DOUBLE'})}""")
    con.execute(f"""CREATE OR REPLACE TEMP VIEW navaids_raw AS SELECT * FROM {_csv('navaids', {
        'ident': 'VARCHAR', 'associated_airport': 'VARCHAR', 'dme_channel': 'VARCHAR',
        'usageType': 'VARCHAR', 'power': 'VARCHAR', 'elevation_ft': 'INTEGER',
        'dme_elevation_ft': 'INTEGER'})}""")
    con.execute(f"""CREATE OR REPLACE TEMP VIEW countries AS SELECT * FROM {_csv('countries', {
        'code': 'VARCHAR', 'continent': 'VARCHAR'})}""")
    con.execute(f"""CREATE OR REPLACE TEMP VIEW regions AS SELECT * FROM {_csv('regions', {
        'code': 'VARCHAR', 'local_code': 'VARCHAR', 'continent': 'VARCHAR', 'iso_country': 'VARCHAR'})}""")
    con.execute(SURFACE_SQL)
    return con


def source_links_markdown() -> str:
    return (f"[data downloads page]({DATA_PAGE}), [data dictionary]({DICTIONARY}), "
            f"[map legend and help]({HELP_PAGE})")
