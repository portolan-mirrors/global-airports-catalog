#!/usr/bin/env python3
"""Build the `national/ca-bc-airports` collection end to end.

    python tools/collections/build_ca-bc-airports.py [--refresh] [--skip-tiles]

Downloads BC Airports (WFS GetFeature, GeoJSON), the attribute-values
spreadsheet and the catalogue record into sources/ca-bc-airports/, decodes the
coded columns from the spreadsheet, matches rows to OurAirports and writes:

  staging/publish/national/ca-bc-airports/ca-bc-airports.{parquet,pmtiles}
  catalog/national/ca-bc-airports/{collection.json,README.md,AGENTS.md,styles/}

Facts about the source are cited from docs/research/national-americas-oceania.md
(section 3.2), the BC Data Catalogue record and BC_Airports_Attribute_Values.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from aircommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, download, entry, log as _log, match, publish_dir, source_dir,
    step, style_doc, tmp_dir, tylertoo, write_style_files,
)
import oacommon as oa  # noqa: E402
import ao_national as ao  # noqa: E402

ID = "ca-bc-airports"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
REG = entry(ID)
ATTRIBUTION = REG["attribution"]
PAGE = "https://catalogue.data.gov.bc.ca/dataset/bc-airports"
LICENCE = REG["license_url"]
DOSSIER = "https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-americas-oceania.md"
WINDOW = "-140,48,-113,60.5"
CODE_RUNGS = [("icao_code", "gps_code", "icao_code = gps_code"),
              ("icao_code", "icao_code", "icao_code = icao_code"),
              ("iata_code", "iata_code", "iata_code = iata_code"),
              ("tc_lid_code", "local_code", "tc_lid_code = local_code")]
RADIUS_KM = 1.0
NAME_RADIUS_KM = 3.0
CFS = "Canadian Flight Supplement"


def log(msg):
    _log(ID, msg)


def src_asset(key):
    return next(a["href"] for a in REG["source_assets"] if a["key"] == key)


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
def download_inputs(refresh: bool) -> dict:
    d = source_dir(ID)
    return {
        "geojson": download(src_asset("source-wfs"), d / "gsr_airports_svw.geojson", force=refresh),
        "dict": download(src_asset("source-attribute-values"), d / "bc_airports_attribute_values.xlsx", force=refresh),
        "record": download(src_asset("source-catalogue-record"), d / "bc_catalogue_record.json", force=refresh),
    }


def read_dictionary(path: Path) -> dict[str, dict[str, str]]:
    """BC_Airports_Attribute_Values.xlsx: column C names an attribute, D is a value, E its meaning."""
    import openpyxl
    out: dict[str, dict[str, str]] = {}
    attr = None
    for row in openpyxl.load_workbook(path).worksheets[0].iter_rows(values_only=True):
        _, _, c, d, e, *_ = (list(row) + [None] * 6)
        if c:
            attr = str(c).strip()
        if attr and d is not None and e is not None:
            out.setdefault(attr, {})[str(d).strip()] = str(e).strip()
    return out


def build_parquet(files: dict) -> dict:
    import pandas as pd
    con = oa.connect()
    dic = read_dictionary(files["dict"])
    for k in ("DESCRIPTION", "AERODROME_STATUS", "DATA_SOURCE"):
        if k not in dic:
            raise SystemExit(f"attribute-values spreadsheet no longer lists {k}: {sorted(dic)}")
    dd = pd.DataFrame([(a, v, m) for a, vs in dic.items() for v, m in vs.items()], columns=["attr", "val", "meaning"])
    con.register("dict_df", dd)
    con.execute(f"CREATE TABLE raw AS SELECT row_number() OVER () AS sid, * FROM st_read('{files['geojson'].as_posix()}')")
    n_raw = con.execute("SELECT count(*) FROM raw").fetchone()[0]
    con.execute("""CREATE TABLE src AS SELECT sid, ICAO_CODE AS icao_code, IATA_CODE AS iata_code,
        TC_LID_CODE AS tc_lid_code, AIRPORT_NAME AS name, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM raw""")
    m = ao.oa_match(con, "src", country="CA", code_rungs=CODE_RUNGS, radius_km=RADIUS_KM,
                    name_radius_km=NAME_RADIUS_KM)
    con.register("m", m)
    dmeaning = lambda attr: (f"(SELECT meaning FROM dict_df WHERE attr = '{attr}' AND val = ")  # noqa: E731
    sql = f"""
    SELECT r.SEQUENCE_ID AS sequence_id, r.AIRPORT_NAME AS airport_name, r.DESCRIPTION AS description,
           (SELECT meaning FROM dict_df WHERE attr = 'DESCRIPTION' AND val = r.DESCRIPTION) AS description_desc,
           r.AERODROME_STATUS AS aerodrome_status,
           (SELECT meaning FROM dict_df WHERE attr = 'AERODROME_STATUS' AND val = coalesce(lower(r.AERODROME_STATUS), 'NULL'))
              AS aerodrome_status_desc,
           CASE lower(r.AERODROME_STATUS) WHEN 'certified' THEN 'Certified' WHEN 'registered' THEN 'Registered'
                ELSE 'not certified or registered' END AS aerodrome_status_class,
           r.AIRCRAFT_ACCESS_IND AS aircraft_access_ind,
           r.DATA_SOURCE AS data_source,
           (SELECT meaning FROM dict_df WHERE attr = 'DATA_SOURCE' AND val = r.DATA_SOURCE) AS data_source_desc,
           r.DATA_SOURCE_YEAR AS data_source_year,
           (r.DATA_SOURCE = '{CFS}') AS cfs_sourced,
           CASE WHEN r.DATA_SOURCE = '{CFS}' THEN '{CFS}'
                WHEN r.DATA_SOURCE IS NULL THEN 'source not stated' ELSE 'other named source' END AS data_source_group,
           r.ELEVATION AS elevation, r.MAX_RUNWAY_LENGTH AS max_runway_length,
           r.NUMBER_OF_RUNWAYS AS number_of_runways, r.RUNWAY_SURFACE AS runway_surface,
           CASE WHEN r.RUNWAY_SURFACE IS NULL THEN 'no surface stated'
                WHEN r.RUNWAY_SURFACE LIKE '%/%' THEN 'combination'
                WHEN r.RUNWAY_SURFACE IN ('water', 'asphalt', 'concrete', 'gravel', 'turf', 'grass', 'wood') THEN r.RUNWAY_SURFACE
                ELSE 'other single word' END AS runway_surface_class,
           r.FUEL_AVAILABILITY_IND AS fuel_availability_ind, r.OIL_AVAILABILITY_IND AS oil_availability_ind,
           r.HELICOPTER_ACCESS_IND AS helicopter_access_ind, r.SEAPLANE_ACCESS_IND AS seaplane_access_ind,
           CASE WHEN r.HELICOPTER_ACCESS_IND = 'Y' AND r.SEAPLANE_ACCESS_IND = 'Y' THEN 'helicopter and seaplane'
                WHEN r.HELICOPTER_ACCESS_IND = 'Y' THEN 'helicopter only'
                WHEN r.SEAPLANE_ACCESS_IND = 'Y' THEN 'seaplane only'
                WHEN r.HELICOPTER_ACCESS_IND IS NULL OR r.SEAPLANE_ACCESS_IND IS NULL THEN 'not stated'
                ELSE 'neither' END AS access_class,
           r.IATA_CODE AS iata_code, r.ICAO_CODE AS icao_code, r.TC_LID_CODE AS tc_lid_code,
           r.LOCALITY AS locality, r.WEBSITE_URL AS website_url, r.KEYWORDS AS keywords,
           r.DATE_UPDATED AS date_updated, r.LATITUDE AS latitude, r.LONGITUDE AS longitude,
           (CASE lower(r.AERODROME_STATUS) WHEN 'certified' THEN 3 WHEN 'registered' THEN 2 ELSE 1 END)::INTEGER AS tile_rank,
           m.ourairports_id, m.ourairports_ident, m.ourairports_match,
           CASE WHEN m.ourairports_id IS NULL THEN 'not in OurAirports' ELSE 'in OurAirports' END AS ourairports_status,
           m.ourairports_distance_km,
           ST_AsWKB(r.geom) AS geometry
    FROM raw r LEFT JOIN m ON m.sid = r.sid ORDER BY r.sid"""
    n = ao.to_parquet(con, sql, PARQUET, TMP, log)
    # Units: the dictionary states none. Compare with OurAirports on matched rows.
    un = con.execute("""
        WITH mm AS (SELECT r.ELEVATION e, r.MAX_RUNWAY_LENGTH l, o.elevation_ft ef,
                           (SELECT max(length_ft) FROM runways_raw w WHERE w.airport_ref = o.id) lf
                    FROM raw r JOIN m ON m.sid = r.sid JOIN airports_raw o ON o.id = m.ourairports_id)
        SELECT count(*) FILTER (WHERE e > 0 AND ef > 100), median(e / (ef * 0.3048)) FILTER (WHERE e > 0 AND ef > 100),
               count(*) FILTER (WHERE l > 0 AND lf > 0), median(l / (lf * 0.3048)) FILTER (WHERE l > 0 AND lf > 0) FROM mm""").fetchone()
    units = {"elev_n": un[0], "elev_ratio": un[1], "len_n": un[2], "len_ratio": un[3]}
    log(f"rows in geojson {n_raw}, written {n}; units check {units}")
    return {"rows_in": n_raw, "rows": n, "dict": dic, "units": units}


# ---------------------------------------------------------------------------
# Part 2: tiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["sequence_id", "airport_name", "description", "aerodrome_status", "aerodrome_status_class",
              "data_source", "data_source_group", "elevation", "max_runway_length", "number_of_runways",
              "runway_surface", "runway_surface_class", "access_class", "iata_code", "icao_code",
              "tc_lid_code", "locality", "tile_rank", "ourairports_id", "ourairports_status"]


def build_tiles() -> dict:
    extra = ["--feature-order", "tile_rank:asc", "--min-zoom", "0", "--entry-zoom", "tile_rank:3=0,2=3"]
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="BC Airports",
                 description="Airports, aerodromes, water aerodromes, heliports and airstrips in British Columbia",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=extra, max_zoom="10")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 3: styles
# ---------------------------------------------------------------------------
RADIUS = ["interpolate", ["linear"], ["zoom"], 1, 1.8, 5, 3.2, 9, 5, 13, 7.5]
SORT = ["get", "tile_rank"]


def circle(layer_id, color, *, radius=RADIUS, opacity=0.85, flt=None, sort=SORT):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius, "circle-opacity": opacity},
             "layout": {"circle-sort-key": sort}}
    if flt:
        layer["filter"] = flt
    return layer


DESC = [("airport", "#1d3557"), ("aerodrome", "#457b9d"), ("airstrip", "#8d6e1a"), ("heliport", "#c1121f"),
        ("hospital heliport", "#f4a261"), ("helipad", "#e76f51"), ("water aerodrome", "#2a9d8f"),
        ("seaplane anchorage", "#8ecae6")]
STATUS = [("Certified", "#264653"), ("Registered", "#e9c46a"), ("not certified or registered", "#c9ced6")]
SRC = [("Canadian Flight Supplement", "#d62828"), ("other named source", "#6a994e"), ("source not stated", "#adb5bd")]
SURF = [("water", "#4cc9f0"), ("asphalt", "#3a0ca3"), ("concrete", "#7b2cbf"), ("gravel", "#9c6644"),
        ("turf", "#70a037"), ("grass", "#b5e48c"), ("wood", "#bc6c25"), ("combination", "#f72585"), ("other single word", "#ff9f1c"),
        ("no surface stated", "#d0d0d0")]
ACCESS = [("helicopter only", "#e63946"), ("seaplane only", "#2a9d8f"),
          ("neither", "#6c757d"), ("not stated", "#dee2e6")]
LEN_BANDS = [(500, "#fde0c5"), (1000, "#facba6"), (1500, "#f59e72"), (2000, "#e8604b"), (2500, "#c0303f")]
ELEV_BANDS = [(50, "#c7e9c0"), (200, "#a1d99b"), (500, "#d9c38c"), (1000, "#b5835a")]
OAM = [("in OurAirports", "#2a9d8f"), ("not in OurAirports", "#e63946")]

STYLES = [
    {"file": "description.json", "default": True, "title": "Kind of site (DESCRIPTION)",
     "description": "BC's own category: navy airports, blue aerodromes, ochre airstrips, red heliports, orange hospital heliports and helipads, teal water aerodromes and pale blue seaplane anchorages. The producer's definitions of each kind are in the README."},
    {"file": "status.json", "default": False, "title": "Certified or registered with Transport Canada",
     "description": "Dark green-black for certified airports, yellow for registered aerodromes, light grey for sites that are neither (the source's NULL status). Certified sites are drawn on top."},
    {"file": "provenance.json", "default": False, "title": "Where the row came from (DATA_SOURCE)",
     "description": "Red rows cite the Canadian Flight Supplement as their data source, green rows another named source, grey rows none. Red is the share the README flags: that source is a publication outside the province's licence."},
    {"file": "runway-surface.json", "default": False, "title": "Runway surface",
     "description": "The source's `RUNWAY_SURFACE` text: water cyan, asphalt indigo, concrete violet, gravel brown, turf green, grass light green, wood tan, any combination such as asphalt/gravel pink, any other single word (aluminum, metal, paved) orange, and grey where none is stated."},
    {"file": "runway-length.json", "default": False, "title": "Longest runway (metres)",
     "description": "Light-to-dark red steps by `MAX_RUNWAY_LENGTH` in metres (units checked against OurAirports, see the README): under 500 m, 500-999, 1,000-1,499, 1,500-1,999, 2,000-2,499 and 2,500 m or more. Sites with no runway length (0 or none) are a faint grey dot underneath."},
    {"file": "access.json", "default": False, "title": "Helicopter and seaplane access",
     "description": "Red where the source flags helicopter access only, teal seaplane only, grey neither, pale where either flag is empty. The source does not define the Y/N flags; they are read by column name."},
    {"file": "elevation.json", "default": False, "title": "Elevation (metres)",
     "description": "Green-to-brown steps by `ELEVATION` in metres: below 50 m, 50-199, 200-499, 500-999 and 1,000 m or more. Rows with elevation 0 are in the lowest step, which includes the sea-level water aerodromes."},
    {"file": "ourairports.json", "default": False, "title": "Present in OurAirports",
     "description": "Teal where the row was matched to an OurAirports airport (by code, or by position within 1 km, or within 3 km with a shared name word), red where it was not."},
]


def write_styles() -> None:
    s = {}
    s["description.json"] = style_doc(ID, PMTILES.name, "BC Airports by kind of site",
                                      [circle("description", match("description", DESC))], ATTRIBUTION)
    s["status.json"] = style_doc(ID, PMTILES.name, "BC Airports by Transport Canada status",
                                 [circle("status", match("aerodrome_status_class", STATUS))], ATTRIBUTION)
    s["provenance.json"] = style_doc(ID, PMTILES.name, "BC Airports by data source",
                                     [circle("provenance", match("data_source_group", SRC),
                                             sort=["match", ["get", "data_source_group"], CFS, 2, 1])], ATTRIBUTION)
    s["runway-surface.json"] = style_doc(ID, PMTILES.name, "BC Airports by runway surface",
                                         [circle("surface", match("runway_surface_class", SURF))], ATTRIBUTION)
    has_len = [">", ["get", "max_runway_length"], 0]
    s["runway-length.json"] = style_doc(ID, PMTILES.name, "BC Airports by longest runway",
                                        [circle("length-none", "#bdbdbd", opacity=0.45, flt=["!", has_len]),
                                         circle("length", step("max_runway_length", "#fff5eb", [(0, "#fff5eb")] + LEN_BANDS),
                                                flt=has_len, sort=["get", "max_runway_length"])], ATTRIBUTION)
    s["access.json"] = style_doc(ID, PMTILES.name, "BC Airports by helicopter and seaplane access",
                                 [circle("access", match("access_class", ACCESS))], ATTRIBUTION)
    has_elev = ["has", "elevation"]
    s["elevation.json"] = style_doc(ID, PMTILES.name, "BC Airports by elevation",
                                    [circle("elevation-none", "#bdbdbd", opacity=0.45, flt=["!", has_elev]),
                                     circle("elevation", step("elevation", "#e5f5e0", ELEV_BANDS),
                                            flt=has_elev, sort=["get", "elevation"])], ATTRIBUTION)
    s["ourairports.json"] = style_doc(ID, PMTILES.name, "BC Airports present in OurAirports",
                                      [circle("ourairports", match("ourairports_status", OAM),
                                              sort=["match", ["get", "ourairports_status"], "not in OurAirports", 2, 1])],
                                      ATTRIBUTION)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 4: facts and documents
# ---------------------------------------------------------------------------
def facts(build: dict) -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    p = PARQUET.as_posix()
    one = lambda q: con.execute(q).fetchone()  # noqa: E731
    rows = lambda q: con.execute(q).fetchall()  # noqa: E731
    f = {"units": build["units"], "dict": build["dict"]}
    f["n"] = one(f"SELECT count(*) FROM '{p}'")[0]
    f["geom"] = one(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0]
    f["bbox"] = list(one(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'"))
    f["desc"] = rows(f"SELECT coalesce(description, '(null)'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["status"] = rows(f"SELECT coalesce(aerodrome_status, '(null)'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["src"] = rows(f"SELECT coalesce(data_source, '(null)'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["cfs"] = one(f"SELECT count(*) FILTER (WHERE cfs_sourced), count(*) FILTER (WHERE data_source IS NULL) FROM '{p}'")
    f["cfs_by_desc"] = rows(f"SELECT description, count(*) FROM '{p}' WHERE cfs_sourced GROUP BY 1 ORDER BY 2 DESC, 1")
    f["cfs_water"] = one(f"SELECT count(*) FROM '{p}' WHERE cfs_sourced AND description = 'water aerodrome'")[0]
    f["cfs_year"] = rows(f"SELECT coalesce(data_source_year, '(null)'), count(*) FROM '{p}' WHERE cfs_sourced GROUP BY 1")
    f["cfs_status"] = rows(f"SELECT aerodrome_status_class, count(*) FROM '{p}' WHERE cfs_sourced GROUP BY 1 ORDER BY 2 DESC")
    f["undocumented_sources"] = [v for v, _ in f["src"] if v != "(null)" and v not in build["dict"]["DATA_SOURCE"]]
    f["updated"] = rows(f"SELECT DISTINCT date_updated FROM '{p}' ORDER BY 1")
    f["iata"], f["icao"], f["tc"] = one(f"SELECT count(iata_code), count(icao_code), count(tc_lid_code) FROM '{p}'")
    f["nocode"] = one(f"SELECT count(*) FROM '{p}' WHERE iata_code IS NULL AND icao_code IS NULL AND tc_lid_code IS NULL")[0]
    f["no_runway"] = one(f"SELECT count(*) FROM '{p}' WHERE number_of_runways = 0")[0]
    f["len_zero"] = one(f"SELECT count(*) FROM '{p}' WHERE max_runway_length = 0")[0]
    f["elev_zero"] = one(f"SELECT count(*) FROM '{p}' WHERE elevation = 0")[0]
    f["surface"] = rows(f"SELECT runway_surface_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["access"] = rows(f"SELECT access_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["dup_names"] = rows(f"SELECT airport_name, count(*) FROM '{p}' GROUP BY 1 HAVING count(*) > 1 ORDER BY 2 DESC, 1")
    f["matched"] = one(f"SELECT count(ourairports_id) FROM '{p}'")[0]
    f["by_method"] = rows(f"SELECT coalesce(ourairports_match, 'no match'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["match_med"], f["match_p95"], f["match_over5"] = one(
        f"""SELECT median(ourairports_distance_km), quantile_cont(ourairports_distance_km, 0.95),
                   count(*) FILTER (WHERE ourairports_distance_km > 5) FROM '{p}'""")
    f["unmatched_by_desc"] = rows(f"SELECT description, count(*) FROM '{p}' WHERE ourairports_id IS NULL GROUP BY 1 ORDER BY 2 DESC")
    f["cfs_matched"] = one(f"SELECT count(*) FILTER (WHERE ourairports_id IS NOT NULL) FROM '{p}' WHERE cfs_sourced")[0]
    rec = json.loads((source_dir(ID) / "bc_catalogue_record.json").read_text())["result"]
    f["data_quality"] = " ".join(rec["data_quality"].split())
    f["lineage"] = [ln.strip() for ln in rec["lineage_statement"].splitlines() if ln.strip()][1:]
    f["record_modified"] = rec["metadata_modified"][:10]
    return f


def description(f) -> str:
    cfs = f["cfs"][0]
    return (
        f"{f['n']:,} airports, aerodromes, water aerodromes, heliports, helipads and airstrips in British Columbia, "
        f"from the province's BC Airports layer (WHSE_IMAGERY_AND_BASE_MAPS.GSR_AIRPORTS_SVW), as points. "
        f"Each row has the BC kind of site, the Transport Canada status (certified, registered or neither), "
        f"codes where known, elevation and runway summary, and the source BC cites for the row. "
        f"{cfs:,} rows ({ao.pct(cfs, f['n'])}) cite the Canadian Flight Supplement as their source: read the "
        f"provenance note in the README before reusing them. Open Government Licence - British Columbia."
    )


def kv(rows_):
    return ", ".join(f"{k} {v:,}" for k, v in rows_)


def readme_body(f, tiles) -> str:
    cfs, nosrc = f["cfs"]
    dic = f["dict"]
    drows = "\n".join(f"| {v} | {'no kind stated' if v == '(null)' else dic['DESCRIPTION'].get(v, '(not in the dictionary)')} | {n:,} |"
                      for v, n in f["desc"])
    srows = "\n".join(f"| `{v}` | {'no source stated' if v == '(null)' else dic['DATA_SOURCE'].get(v, 'not listed in the dictionary')} | {n:,} |"
                      for v, n in f["src"])
    strows = "\n".join(f"| {v} | {dic['AERODROME_STATUS'].get(v.lower() if v != '(null)' else 'NULL', '')} | {n:,} |"
                       for v, n in f["status"])
    method = "\n".join(f"| {k} | {v:,} |" for k, v in f["by_method"])
    u = f["units"]
    lineage = "\n".join(f"  - `{x}`" for x in f["lineage"])
    undoc = ", ".join(f"`{x}`" for x in f["undocumented_sources"]) or "none"
    cfs_desc = kv(f["cfs_by_desc"])
    return f"""
{description(f)}

## What a row is

One row per site in the BC Geographic Warehouse layer. The record says: "BC Airports identifies locations where
aircraft may take-off and land. No guarantee is given that an identified point will be maintained to sufficient
standards for landing and take-off of any/all aircraft. It includes airports, aerodromes, water aerodromes,
heliports, and airstrips." ([record]({PAGE})). All {f['geom']:,} rows have a point and all {f['geom']:,} reach the
tiles. `sequence_id` is unique in every row and is the row key; `airport_name` is not (it repeats for
{', '.join(f"{n} ({c})" for n, c in f['dup_names'])}).

## Provenance warning: {ao.pct(cfs, f['n'])} of rows cite the Canadian Flight Supplement

**{cfs:,} of {f['n']:,} rows ({ao.pct(cfs, f['n'])}) have `DATA_SOURCE` = "{CFS}"**
(a further {nosrc:,} rows name no source). The province publishes the layer under the Open Government Licence -
British Columbia, but the record itself says where these rows come from:

> {f['data_quality']}

The datasets named in the record's lineage statement:

{lineage}

The attribute-values spreadsheet describes the value as "{dic['DATA_SOURCE'][CFS]}". The
[NAV CANADA data-sales page](https://www.navcanada.ca/en/aeronautical-information/data-sales.aspx) lists the "Canada
Flight Supplement (CFS)" among its aeronautical information products, says NAV CANADA owns "the intellectual proprietary
rights of Canadian aeronautical data" and that "The data is protected under the Copyright Act of Canada." The
spreadsheet's "Transport Canada" and NAV CANADA's page therefore disagree about who publishes it. This catalog cannot say
whether coordinates "generated from their published coordinates" in the supplement carry the supplement's
copyright. The licence the province attaches is what it states, and it is reproduced below, but treat the
{cfs:,} supplement-sourced rows as provenance-uncertain and ask GeoBC (GeoBC Inquiries is the contact named on the
open.canada.ca copy of the record) before using them in a product. All of them carry `cfs_sourced = true` for
filtering. The supplement-sourced rows by kind: {cfs_desc}.

Two further oddities in the same source: the dictionary says the supplement "doesn't include water aerodromes",
yet {f['cfs_water']:,} water {'aerodrome cites' if f['cfs_water'] == 1 else 'aerodromes cite'} it; and the supplement-sourced rows all carry `DATA_SOURCE_YEAR`
{', '.join(f"{k} ({v:,} rows)" for k, v in f['cfs_year'])}, while every row has the same `DATE_UPDATED`
({', '.join(str(r[0]) for r in f['updated'])}), so `DATE_UPDATED` says nothing about when a site was last checked.

| `DATA_SOURCE` | Meaning (BC dictionary) | Rows |
|---|---|---:|
{srows}

Values with no entry in the dictionary: {undoc}.

## Coded columns, decoded from the producer's dictionary

The producer's [BC_Airports_Attribute_Values]({REG['source_assets'][1]['href']}) spreadsheet defines `DESCRIPTION`,
`AERODROME_STATUS` and `DATA_SOURCE`. The companion columns `description_desc`, `aerodrome_status_desc` and
`data_source_desc` carry its wording verbatim.

| `DESCRIPTION` | Meaning (BC dictionary) | Rows |
|---|---|---:|
{drows}

| `AERODROME_STATUS` | Meaning (BC dictionary) | Rows |
|---|---|---:|
{strows}

The dictionary does not define the other coded fields. `FUEL_AVAILABILITY_IND`, `OIL_AVAILABILITY_IND`,
`HELICOPTER_ACCESS_IND`, `SEAPLANE_ACCESS_IND` and `AIRCRAFT_ACCESS_IND` hold Y or N and are published as found; the
styles read them by column name. `RUNWAY_SURFACE` is free text ({kv(f['surface'])} in the derived
`runway_surface_class`), and `NUMBER_OF_RUNWAYS` is 0 for {f['no_runway']:,} rows.

**Units.** Neither the dictionary nor the record states the units of `ELEVATION` and `MAX_RUNWAY_LENGTH`. Against the
matched OurAirports rows, `ELEVATION` divided by OurAirports' elevation in metres has a median of
{u['elev_ratio']:.3f} (n = {u['elev_n']:,}) and `MAX_RUNWAY_LENGTH` divided by the longest OurAirports runway in metres
has a median of {u['len_ratio']:.3f} (n = {u['len_n']:,}), so both are read as **metres**. `ELEVATION` is 0 for
{f['elev_zero']:,} rows and `MAX_RUNWAY_LENGTH` is 0 for {f['len_zero']:,} rows; for the second, that is mostly sites
with no runway.

## Coverage and match to OurAirports

Codes: ICAO {f['icao']:,} rows, IATA {f['iata']:,}, Transport Canada location identifier (`TC_LID_CODE`) {f['tc']:,};
{f['nocode']:,} rows have none of the three.

Each row was matched to an [OurAirports](../../ourairports/airports/README.md) airport in Canada, in this order:
`icao_code` = `gps_code`, `icao_code` = `icao_code`, `iata_code` = `iata_code`, `tc_lid_code` = `local_code` (empty codes are
never compared); then the nearest unclaimed OurAirports point within {RADIUS_KM:g} km; then the nearest within
{NAME_RADIUS_KM:g} km that shares a significant word with the name. **{f['matched']:,} of {f['n']:,} rows
({ao.pct(f['matched'], f['n'])}) match** ({f['cfs_matched']:,} of the {cfs:,} supplement-sourced rows).

| `ourairports_match` | Rows |
|---|---:|
{method}

Matched pairs lie a median {f['match_med']:.3f} km apart (95th percentile {f['match_p95']:.2f} km); {f['match_over5']:,} pairs are
more than 5 km apart. The {f['n'] - f['matched']:,} unmatched rows ({kv(f['unmatched_by_desc'])}) are sites OurAirports lacks, or
holds at another position.

## Columns left out

The layer carries 41 attributes. This collection drops the ones that are administrative or personal contact details:
the WFS feature id, `CUSTODIAN_ORG_DESCRIPTION`, `BUSINESS_CATEGORY_CLASS`, `BUSINESS_CATEGORY_DESCRIPTION`,
`OCCUPANT_TYPE_DESCRIPTION`, `SOURCE_DATA_ID`, `SUPPLIED_SOURCE_ID_IND`, `SITE_GEOCODED_IND`, `SE_ANNO_CAD_DATA`, the
address and postal-code fields, and `CONTACT_PHONE`, `CONTACT_EMAIL`, `CONTACT_FAX` and `IMAGE_URL`. They are in the
original WFS download.

## Fixing the data

Corrections go to the province. The BC Data Catalogue [record]({PAGE}) names GeoBC as the custodian; the
catalogue's record was last modified {f['record_modified']}.

## Further reading

- [BC Airports in the BC Data Catalogue]({PAGE}) and its [attribute values spreadsheet]({REG['source_assets'][1]['href']})
- [Open Government Licence - British Columbia]({LICENCE})
- [NAV CANADA data sales](https://www.navcanada.ca/en/aeronautical-information/data-sales.aspx), on the supplement's copyright
- This catalog's [research dossier]({DOSSIER}), section 3
"""


def columns_doc(f) -> list[dict]:
    D = "BC_Airports_Attribute_Values"
    S = "Source column `{}`. "
    nodef = "Not defined in the BC dictionary; published as found."
    c = [
        ("sequence_id", "int32", S.format("SEQUENCE_ID") + "Unique integer per row; meaning not documented. Used here as the row key."),
        ("airport_name", "string", S.format("AIRPORT_NAME") + "Name as published; not unique."),
        ("description", "string", S.format("DESCRIPTION") + f"Kind of site; eight values defined in the {D} spreadsheet."),
        ("description_desc", "string", f"Derived. The {D} spreadsheet's wording for `description`, verbatim."),
        ("aerodrome_status", "string", S.format("AERODROME_STATUS") + "Certified or Registered; null otherwise (defined in the dictionary as all aerodromes not certified or registered by Transport Canada)."),
        ("aerodrome_status_desc", "string", f"Derived. The {D} spreadsheet's wording for `aerodrome_status`, including its NULL entry."),
        ("aerodrome_status_class", "string", "Derived. `aerodrome_status` with the NULL spelt out as 'not certified or registered', so styles can colour it."),
        ("aircraft_access_ind", "string", S.format("AIRCRAFT_ACCESS_IND") + nodef + " Y or N."),
        ("data_source", "string", S.format("DATA_SOURCE") + "Where BC took the row from; values defined in the dictionary except DRP_PUBLIC_BUILDINGS."),
        ("data_source_desc", "string", f"Derived. The {D} spreadsheet's wording for `data_source`, verbatim; null where the dictionary has no entry or `data_source` is null."),
        ("data_source_year", "string", S.format("DATA_SOURCE_YEAR") + nodef + " Text in the source."),
        ("cfs_sourced", "boolean", f"Derived. True where `data_source` is '{CFS}'; null where `data_source` is null."),
        ("data_source_group", "string", f"Derived. '{CFS}', 'other named source' or 'source not stated', from `data_source`."),
        ("elevation", "float64", S.format("ELEVATION") + "Units not stated by the producer; read as metres after comparison with OurAirports (README)."),
        ("max_runway_length", "float64", S.format("MAX_RUNWAY_LENGTH") + "Units not stated; read as metres (README). 0 where there is no runway."),
        ("number_of_runways", "int32", S.format("NUMBER_OF_RUNWAYS") + nodef),
        ("runway_surface", "string", S.format("RUNWAY_SURFACE") + "Free text such as asphalt, gravel/grass, water. " + nodef),
        ("runway_surface_class", "string", "Derived. `runway_surface` where it is one of water, asphalt, concrete, gravel, turf, grass or wood; 'combination' where it contains a slash; 'other single word' for any other single word; 'no surface stated' where null."),
        ("fuel_availability_ind", "string", S.format("FUEL_AVAILABILITY_IND") + nodef + " Y or N."),
        ("oil_availability_ind", "string", S.format("OIL_AVAILABILITY_IND") + nodef + " Y or N."),
        ("helicopter_access_ind", "string", S.format("HELICOPTER_ACCESS_IND") + nodef + " Y or N."),
        ("seaplane_access_ind", "string", S.format("SEAPLANE_ACCESS_IND") + nodef + " Y or N."),
        ("access_class", "string", "Derived. Combines `helicopter_access_ind` and `seaplane_access_ind`: 'helicopter and seaplane', 'helicopter only', 'seaplane only', 'neither', or 'not stated' where either is null."),
        ("iata_code", "string", S.format("IATA_CODE") + "IATA code."),
        ("icao_code", "string", S.format("ICAO_CODE") + "ICAO code."),
        ("tc_lid_code", "string", S.format("TC_LID_CODE") + "Transport Canada location identifier (the name suggests it; the dictionary does not define it). OurAirports stores the same codes in `local_code`."),
        ("locality", "string", S.format("LOCALITY") + "Locality name as published."),
        ("website_url", "string", S.format("WEBSITE_URL") + "Site's own web address; present for few rows."),
        ("keywords", "string", S.format("KEYWORDS") + "Semicolon-separated search words."),
        ("date_updated", "date", S.format("DATE_UPDATED") + "Identical in every row."),
        ("latitude", "float64", S.format("LATITUDE") + "Decimal degrees; equal to the geometry to 1e-7."),
        ("longitude", "float64", S.format("LONGITUDE") + "Decimal degrees; equal to the geometry to 1e-7."),
        ("tile_rank", "int32", "Derived. Drawing priority for tiles: 3 certified, 2 registered, 1 neither."),
    ]
    cols = [{"name": n, "type": t, "description": d} for n, t, d in c]
    cols += [{"name": n, "type": t, "description": d} for n, t, d in ao.OA_COLUMNS]
    cols += [{"name": "geometry", "type": "geometry", "description": "Derived. Point (WKB, OGC:CRS84) from the WFS geometry, requested in EPSG:4326 (the layer's own CRS is EPSG:3005, BC Albers, per the record's reference system information)."}]
    cols += ao.GEOM_COLUMNS
    return cols


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    oaurl = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    cfs = f["cfs"][0]
    return f"""# Agent guide: BC Airports

Points, one per row of the province's `GSR_AIRPORTS_SVW` layer ({f['n']:,} rows, all with geometry, all in the
tiles). GeoParquet 1.1, WKB point geometry in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd.
Open Government Licence - British Columbia. Required attribution: *{ATTRIBUTION}*

Data: `{url}`

## Keys and CRS

| Column | Use |
|---|---|
| `sequence_id` | Row key, unique. |
| `icao_code`, `iata_code`, `tc_lid_code` | Codes; `tc_lid_code` equals OurAirports `local_code`. {f['nocode']:,} rows have none. |
| `ourairports_id` | Derived join key to `airports.id` in the OurAirports collection ({f['matched']:,} rows). |

The source layer is EPSG:3005; this file is longitude/latitude (WFS asked for EPSG:4326).

## Quirks a query will hit

- **{cfs:,} rows ({ao.pct(cfs, f['n'])}) cite the {CFS}** (`cfs_sourced`). Filter on `NOT cfs_sourced` if you need
  rows whose provenance is not that publication. See the README for why this matters.
- `description`, `aerodrome_status` and `data_source` are decoded in `*_desc` columns from the producer's spreadsheet.
  `aerodrome_status` is null for {dict(f['status']).get('(null)', 0):,} rows by design (neither certified nor registered).
- `elevation` and `max_runway_length` have no stated unit; they were checked against OurAirports and read as metres.
  `max_runway_length` is 0, not null, where there is no runway.
- `date_updated` is the same in every row.
- `airport_name` repeats (for example 'Landing Strip'); use `sequence_id`.
- The Y/N `*_ind` fields are undefined by the producer.

## Recipes (all tested against this release)

Count by kind and status:

```sql
SELECT description, aerodrome_status_class, count(*) AS n
FROM read_parquet('{url}')
GROUP BY ALL ORDER BY n DESC;
```

How much of the layer rests on the Canadian Flight Supplement, by kind:

```sql
SELECT description, count(*) AS rows, count(*) FILTER (WHERE cfs_sourced) AS cfs_rows,
       round(100.0 * count(*) FILTER (WHERE cfs_sourced) / count(*), 1) AS pct_cfs
FROM read_parquet('{url}')
GROUP BY ALL ORDER BY rows DESC;
```

Sites not in OurAirports:

```sql
SELECT sequence_id, airport_name, description, locality, latitude, longitude
FROM read_parquet('{url}')
WHERE ourairports_id IS NULL
ORDER BY description, airport_name
LIMIT 20;
```

Compare each row with OurAirports:

```sql
SELECT a.airport_name, o.name AS ourairports_name, o.type AS ourairports_type,
       a.elevation, o.elevation_m AS ourairports_elevation_m, a.ourairports_distance_km
FROM read_parquet('{url}') a
JOIN read_parquet('{oaurl}') o ON o.id = a.ourairports_id
ORDER BY a.ourairports_distance_km DESC
LIMIT 10;
```

Water aerodromes within 50 km of Vancouver (bbox filter first):

```sql
INSTALL spatial; LOAD spatial;
SELECT airport_name, description,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(49.28, -123.12)) / 1000, 1) AS km
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN -124 AND -122 AND bbox.ymin BETWEEN 48.5 AND 50
  AND description = 'water aerodrome'
  AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(49.28, -123.12)) < 50000
ORDER BY km;
```

## How this file was built

`tools/collections/build_ca-bc-airports.py` downloads the WFS GeoJSON, the attribute-values spreadsheet and the
catalogue record with `aircommon.download`, decodes the coded columns from the spreadsheet, matches OurAirports with
`tools/collections/ao_national.py` and runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`.
Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}.
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the source files")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    oa.fetch()
    files = download_inputs(args.refresh)
    build = build_parquet(files)
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 10}
    write_styles()
    f = facts(build)
    upd = [str(r[0]) for r in f["updated"]]
    ao.finish(ID, title="British Columbia airports (BC Airports)", description=description(f),
              keywords=["airports", "aerodromes", "water aerodromes", "heliports", "airstrips", "British Columbia",
                        "Canada", "GeoBC", "Open Government Licence - British Columbia"],
              bbox=f["bbox"], temporal=(f"{upd[0]}T00:00:00Z", f"{upd[-1]}T00:00:00Z"),
              n=f["n"], columns=columns_doc(f), parquet=PARQUET, pmtiles=PMTILES,
              data_title="BC Airports, GeoParquet (points)",
              pmtiles_title="BC Airports, PMTiles (layer: ca-bc-airports)",
              styles=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
              window=WINDOW, point_size=7.0, log=log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
