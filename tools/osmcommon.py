"""OpenStreetMap aviation features via the Overture base theme.

fetch() extracts every base/infrastructure feature with subtype = 'airport'
from the Overture release named in the registry, once, to
sources/overture/airport_infrastructure_<release>.parquet. connect() returns
DuckDB with a view `osm` over it that flattens the columns both OSM builders
publish. Facts are cited in docs/research/overture-osm.md.
"""
from __future__ import annotations

import shutil

import duckdb

from aircommon import SOURCES, entry, log

AERODROME_CLASSES = ["international_airport", "regional_airport", "municipal_airport", "airport",
                     "private_airport", "military_airport", "seaplane_airport", "airstrip", "heliport"]
FEATURE_CLASSES = ["runway", "stopway", "taxiway", "taxilane", "apron", "helipad", "airport_gate", "launchpad"]


def release() -> str:
    return entry("osm-aerodromes")["overture_release"]


def cache_path():
    return SOURCES / "overture" / f"airport_infrastructure_{release()}.parquet"


def fetch() -> str:
    p = cache_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    legacy = SOURCES / "overture" / "airport_infrastructure.parquet"
    if not p.exists() and legacy.exists():
        # The research step saved the same extract without a release suffix.
        con = duckdb.connect()
        mx = con.execute(f"SELECT max(sources[1].update_time) FROM '{legacy}'").fetchone()[0]
        if mx and mx[:7] <= release()[:7]:
            shutil.copy(legacy, p)
    if not p.exists():
        log("osm", f"extracting subtype=airport from Overture {release()} (S3, anonymous)")
        con = duckdb.connect()
        con.execute("INSTALL spatial; LOAD spatial; INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';"
                    "SET memory_limit='4GB'")
        src = f"s3://overturemaps-us-west-2/release/{release()}/theme=base/type=infrastructure/*"
        tmp = p.with_suffix(".part.parquet")
        con.execute(f"""COPY (SELECT * FROM read_parquet('{src}', hive_partitioning=1)
                        WHERE subtype = 'airport') TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)""")
        tmp.rename(p)
    return release()


FLAT = """
CREATE OR REPLACE TEMP VIEW osm AS
SELECT
  id,
  CASE left(sources[1].record_id, 1) WHEN 'n' THEN 'node' WHEN 'w' THEN 'way' WHEN 'r' THEN 'relation' END AS osm_type,
  try_cast(regexp_extract(sources[1].record_id, '^[nwr](\\d+)', 1) AS BIGINT) AS osm_id,
  try_cast(regexp_extract(sources[1].record_id, '@(\\d+)$', 1) AS INTEGER) AS osm_version,
  try_cast(sources[1].update_time AS TIMESTAMP) AS osm_updated,
  class,
  names."primary" AS name,
  names.common['en'] AS name_en,
  wikidata,
  source_tags['aeroway'] AS aeroway,
  source_tags['icao'] AS icao,
  source_tags['iata'] AS iata,
  source_tags['faa'] AS faa,
  source_tags['local_ref'] AS local_ref,
  source_tags['ref'] AS ref,
  source_tags['aerodrome:type'] AS aerodrome_type,
  source_tags['aerodrome'] AS aerodrome,
  source_tags['operator'] AS operator,
  source_tags['operator:type'] AS operator_type,
  source_tags['military'] AS military,
  source_tags['access'] AS access,
  source_tags['ele'] AS ele,
  coalesce(surface, source_tags['surface']) AS surface,
  source_tags['width'] AS width,
  source_tags['length'] AS length,
  source_tags['disused'] AS disused,
  height,
  level,
  source_tags,
  geometry
FROM read_parquet('{path}')
"""


def connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    con.execute("SET memory_limit='4GB'")
    con.execute(FLAT.replace("{path}", cache_path().as_posix()))
    return con


OSM_URL_SQL = "'https://www.openstreetmap.org/' || osm_type || '/' || osm_id"

SURFACE_PAVED = ["asphalt", "concrete", "paved", "concrete_plates", "paving_stones", "concrete:plates",
                 "bitumen", "concrete:lanes", "sett", "metal", "chipseal"]
SURFACE_UNPAVED = ["grass", "unpaved", "ground", "dirt", "gravel", "compacted", "sand", "earth",
                   "fine_gravel", "mud", "salt", "ice", "snow", "pebblestone", "rock", "clay", "laterite", "coral"]


def surface_class_sql(col: str = "surface") -> str:
    """Derived paved/unpaved/water reading of the OSM surface key, per the OSM wiki Key:surface groupings."""
    p = ", ".join(f"'{v}'" for v in SURFACE_PAVED)
    u = ", ".join(f"'{v}'" for v in SURFACE_UNPAVED)
    return (f"CASE WHEN {col} IS NULL THEN 'not tagged' WHEN lower({col}) IN ({p}) THEN 'paved' "
            f"WHEN lower({col}) IN ({u}) THEN 'unpaved' WHEN lower({col}) = 'water' THEN 'water' ELSE 'other' END")
