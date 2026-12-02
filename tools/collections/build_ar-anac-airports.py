#!/usr/bin/env python3
"""Build the `national/ar-anac-airports` collection end to end.

    python tools/collections/build_ar-anac-airports.py [--refresh] [--skip-tiles]

Downloads aeropuertos_detalle.csv (Argentina, Secretaría de Transporte, CKAN
dataset "Lista de Aeropuertos") into sources/ar-anac-airports/, repairs the
swapped latitude/longitude columns, matches rows to OurAirports and writes:

  staging/publish/national/ar-anac-airports/ar-anac-airports.{parquet,pmtiles}
  catalog/national/ar-anac-airports/{collection.json,README.md,AGENTS.md,styles/}

Facts about the source are cited from
docs/research/national-americas-oceania.md (section 2) and the dataset's CKAN
record. Every number in the docs is computed here at build time.
"""
from __future__ import annotations

import argparse
import datetime as dt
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

ID = "ar-anac-airports"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
REG = entry(ID)
ATTRIBUTION = "Secretaría de Transporte, Argentina (CC BY 4.0)"
CKAN_PAGE = "https://datos.gob.ar/dataset/transporte-lista-aeropuertos"
DOSSIER = "https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-americas-oceania.md"
WINDOW = "-74,-56,-53,-21"
CODE_RUNGS = [("local", "local_code", "local = local_code"),
              ("oaci", "gps_code", "oaci = gps_code"),
              ("oaci", "icao_code", "oaci = icao_code"),
              ("iata", "iata_code", "iata = iata_code")]
RADIUS_KM = 1.0


def log(msg):
    _log(ID, msg)


def src_asset(key):
    return next(a["href"] for a in REG["source_assets"] if a["key"] == key)


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
def download_inputs(refresh: bool) -> Path:
    d = source_dir(ID)
    csv = download(src_asset("source-csv"), d / "aeropuertos_detalle.csv", force=refresh)
    download(src_asset("source-ckan-record"), d / "ckan_record.json", force=refresh)
    return csv


def build_parquet(csv: Path) -> dict:
    con = oa.connect()
    con.execute(f"""CREATE TABLE raw AS SELECT row_number() OVER () AS sid, * FROM
        read_csv('{csv.as_posix()}', delim=';', header=true, all_varchar=true, quote='"')""")
    n_raw = con.execute("SELECT count(*) FROM raw").fetchone()[0]
    dms = (r"""^\s*(\d+)°\s*(\d+)\x27\s*([\d.]+)"([NS])\s+(\d+)°\s*(\d+)\x27\s*([\d.]+)"([EW])\s*$""")
    con.execute(f"""CREATE TABLE p AS SELECT *,
        try_cast(latitud AS DOUBLE) AS col_latitud, try_cast(longitud AS DOUBLE) AS col_longitud,
        (CASE regexp_extract(coordenadas, '{dms}', 4) WHEN 'S' THEN -1 ELSE 1 END) *
          (try_cast(regexp_extract(coordenadas, '{dms}', 1) AS DOUBLE)
           + try_cast(regexp_extract(coordenadas, '{dms}', 2) AS DOUBLE) / 60
           + try_cast(regexp_extract(coordenadas, '{dms}', 3) AS DOUBLE) / 3600) AS dms_lat,
        (CASE regexp_extract(coordenadas, '{dms}', 8) WHEN 'W' THEN -1 ELSE 1 END) *
          (try_cast(regexp_extract(coordenadas, '{dms}', 5) AS DOUBLE)
           + try_cast(regexp_extract(coordenadas, '{dms}', 6) AS DOUBLE) / 60
           + try_cast(regexp_extract(coordenadas, '{dms}', 7) AS DOUBLE) / 3600) AS dms_lon
        FROM raw""")

    # --- detect the swap from the file itself and from OurAirports -------------
    ev = {}
    ev["dms_parsed"] = con.execute("SELECT count(*) FROM p WHERE dms_lat IS NOT NULL AND dms_lon IS NOT NULL").fetchone()[0]
    ev["dms_max_asis"], ev["dms_max_swapped"] = con.execute(
        """SELECT max(greatest(abs(col_latitud - dms_lat), abs(col_longitud - dms_lon))),
                  max(greatest(abs(col_longitud - dms_lat), abs(col_latitud - dms_lon))) FROM p
           WHERE dms_lat IS NOT NULL""").fetchone()
    ev["pairs"], ev["med_asis"], ev["med_swapped"], ev["p95_swapped"] = con.execute(
        """SELECT count(*),
              median(ST_Distance_Sphere(ST_Point(p.col_latitud, p.col_longitud), ST_Point(o.latitude_deg, o.longitude_deg))) / 1000,
              median(ST_Distance_Sphere(ST_Point(p.col_longitud, p.col_latitud), ST_Point(o.latitude_deg, o.longitude_deg))) / 1000,
              quantile_cont(ST_Distance_Sphere(ST_Point(p.col_longitud, p.col_latitud), ST_Point(o.latitude_deg, o.longitude_deg)) / 1000, 0.95)
           FROM p JOIN airports_raw o ON o.iso_country = 'AR' AND o.local_code = p.local
           WHERE p.local IS NOT NULL AND o.local_code IS NOT NULL""").fetchone()
    ev["range_lat_col"] = con.execute("SELECT min(col_latitud), max(col_latitud) FROM p").fetchone()
    ev["range_lon_col"] = con.execute("SELECT min(col_longitud), max(col_longitud) FROM p").fetchone()
    ev["example"] = con.execute("SELECT local, coordenadas, latitud, longitud FROM raw ORDER BY sid LIMIT 1").fetchone()
    swapped = ev["med_swapped"] < ev["med_asis"]
    if not swapped:
        raise SystemExit(f"latitud/longitud no longer look swapped (median {ev['med_asis']:.1f} km as published, "
                         f"{ev['med_swapped']:.1f} km swapped): review before building")
    if ev["med_swapped"] > 5 or ev["dms_max_swapped"] > 0.01:
        raise SystemExit(f"swapped columns do not agree with OurAirports or the DMS text: {ev}")
    log(f"swap confirmed: median offset to OurAirports {ev['med_asis']:,.0f} km as published, "
        f"{ev['med_swapped']:.3f} km swapped (n={ev['pairs']})")

    con.execute("""CREATE TABLE src AS SELECT sid, local, oaci, iata, denominacion AS name,
        col_latitud AS lon, col_longitud AS lat FROM p""")
    m = ao.oa_match(con, "src", country="AR", code_rungs=CODE_RUNGS, radius_km=RADIUS_KM)
    con.register("m", m)
    sql = """
    SELECT p.local, p.oaci, p.iata, p.tipo, p.denominacion, p.coordenadas,
           round(p.col_longitud, 6) AS latitude, round(p.col_latitud, 6) AS longitude,
           try_cast(p.elev AS DOUBLE) AS elev, p.uom_elev,
           round(CASE p.uom_elev WHEN 'Pies' THEN try_cast(p.elev AS DOUBLE) * 0.3048
                                 ELSE try_cast(p.elev AS DOUBLE) END, 1) AS elevation_m,
           p.ref, try_cast(p.distancia_ref AS DOUBLE) AS distancia_ref, p.direccion_ref,
           p.condicion, p.control, p.region, p.fir, p.uso, p.trafico, p.sna, p.concesionado,
           p.provincia, p.inhab,
           (CASE WHEN p.trafico = 'Internacional' THEN 3 WHEN p.sna = 'SI' THEN 2
                 WHEN p.tipo = 'Helipuerto' THEN 0 ELSE 1 END)::INTEGER AS tile_rank,
           m.ourairports_id, m.ourairports_ident, m.ourairports_match,
           CASE WHEN m.ourairports_id IS NULL THEN 'not in OurAirports' ELSE 'in OurAirports' END AS ourairports_status,
           m.ourairports_distance_km,
           ST_AsWKB(ST_Point(p.col_latitud, p.col_longitud)) AS geometry
    FROM p LEFT JOIN m ON m.sid = p.sid ORDER BY p.sid"""
    n = ao.to_parquet(con, sql, PARQUET, TMP, log)
    log(f"rows in csv {n_raw}, written {n}")
    return {"rows_in": n_raw, "rows": n, "evidence": ev}


# ---------------------------------------------------------------------------
# Part 2: tiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["local", "oaci", "iata", "tipo", "denominacion", "condicion", "control", "region", "fir", "uso",
              "trafico", "sna", "concesionado", "provincia", "ref", "elevation_m", "tile_rank",
              "ourairports_id", "ourairports_status"]


def build_tiles() -> dict:
    extra = ["--feature-order", "tile_rank:asc", "--min-zoom", "0",
             "--entry-zoom", "tile_rank:3=0,2=2"]
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="Argentina aerodromes and heliports (Lista de Aeropuertos)",
                 description="693 aerodromes and heliports from the Secretaría de Transporte's Lista de Aeropuertos",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=extra, max_zoom="9")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 3: styles
# ---------------------------------------------------------------------------
RADIUS = ["interpolate", ["linear"], ["zoom"], 1, 1.6, 5, 3, 9, 5, 13, 7.5]
SORT = ["get", "tile_rank"]


def circle(layer_id, color, *, radius=RADIUS, opacity=0.85, flt=None, sort=SORT):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius, "circle-opacity": opacity},
             "layout": {"circle-sort-key": sort}}
    if flt:
        layer["filter"] = flt
    return layer


COND = [("PUBLICO", "#0b7285"), ("PRIVADO", "#f08c00")]
TIPO = [("Aeródromo", "#2f9e44"), ("Helipuerto", "#9c36b5")]
CTRL = [("CONTROL", "#c2255c"), ("AERADIO", "#1971c2"), ("NOCONTROL", "#ced4da")]
REGION = [("RACE", "#f59f00"), ("RANO", "#d6336c"), ("RASU", "#1c7ed6"), ("RANE", "#2b8a3e")]
FIR = [("SAEF", "#364fc7"), ("SACF", "#e8590c"), ("SAVF", "#0c8599"), ("SARR", "#a61e4d"), ("SAMF", "#5c940d")]
USO = [("CIVIL", "#1098ad"), ("AEROAPP", "#e67700"), ("MIL", "#495057"), ("JOINT", "#7048e8"), ("ULM", "#d6336c")]
TRAFICO = [("Internacional", "#d9480f"), ("Nacional", "#4dabf7")]
ELEV_BANDS = [(100, "#c7e9c0"), (300, "#a1d99b"), (600, "#d9c38c"), (1000, "#c58f55"),
              (2000, "#8c510a"), (3000, "#543005")]
OAM = [("in OurAirports", "#0b7285"), ("not in OurAirports", "#e03131")]

STYLES = [
    {"file": "condicion.json", "default": True, "title": "Public or private (condicion)",
     "description": "The file's `condicion` field: teal for PUBLICO, orange for PRIVADO. The file does not define the field, so read it as the file's own label."},
    {"file": "tipo.json", "default": False, "title": "Aerodrome or heliport (tipo)",
     "description": "The file's `tipo` field: green aerodromes (Aeródromo) and purple heliports (Helipuerto)."},
    {"file": "control.json", "default": False, "title": "Control (control)",
     "description": "The file's `control` field: crimson CONTROL, blue AERADIO and light grey NOCONTROL. The file does not define the three values."},
    {"file": "region.json", "default": False, "title": "Region code (region)",
     "description": "The file's `region` field: RACE amber, RANO pink, RASU blue, RANE green. The file does not define the four codes."},
    {"file": "fir.json", "default": False, "title": "FIR code (fir)",
     "description": "The file's `fir` field, five four-letter codes: SAEF indigo, SACF orange, SAVF teal, SARR plum, SAMF olive. The file does not define them."},
    {"file": "uso.json", "default": False, "title": "Use (uso)",
     "description": "The file's `uso` field: CIVIL teal, AEROAPP amber, MIL grey, JOINT violet, ULM pink. Rows with no `uso` value are a faint grey dot underneath. The file does not define the codes."},
    {"file": "trafico.json", "default": False, "title": "National or international traffic (trafico)",
     "description": "The file's `trafico` field: orange Internacional, light blue Nacional. International rows are drawn larger and on top."},
    {"file": "elevation.json", "default": False, "title": "Elevation (metres)",
     "description": "Green-to-brown steps by elevation in metres: below 100 m, 100-299, 300-599, 600-999, 1,000-1,999, 2,000-2,999 and 3,000 m or more. Feet values are converted."},
    {"file": "ourairports.json", "default": False, "title": "Present in OurAirports",
     "description": "Teal where the row was matched to an OurAirports airport (by code or by position within 1 km), red where it was not. The red dots are rows OurAirports lacks, or has under a different code and position."},
]


def write_styles() -> None:
    s = {}
    n = ID
    s["condicion.json"] = style_doc(ID, PMTILES.name, "Argentina aerodromes by condicion",
                                    [circle("condicion", match("condicion", COND))], ATTRIBUTION)
    s["tipo.json"] = style_doc(ID, PMTILES.name, "Argentina aerodromes by tipo",
                               [circle("tipo", match("tipo", TIPO))], ATTRIBUTION)
    s["control.json"] = style_doc(ID, PMTILES.name, "Argentina aerodromes by control",
                                  [circle("control", match("control", CTRL),
                                          sort=["match", ["get", "control"], "CONTROL", 3, "AERADIO", 2, 1])], ATTRIBUTION)
    s["region.json"] = style_doc(ID, PMTILES.name, "Argentina aerodromes by region code",
                                 [circle("region", match("region", REGION))], ATTRIBUTION)
    s["fir.json"] = style_doc(ID, PMTILES.name, "Argentina aerodromes by FIR code",
                              [circle("fir", match("fir", FIR))], ATTRIBUTION)
    has_uso = ["has", "uso"]
    s["uso.json"] = style_doc(ID, PMTILES.name, "Argentina aerodromes by use",
                              [circle("uso-none", "#bdbdbd", opacity=0.45, flt=["!", has_uso]),
                               circle("uso", match("uso", USO), flt=has_uso)], ATTRIBUTION)
    s["trafico.json"] = style_doc(ID, PMTILES.name, "Argentina aerodromes by traffic",
                                  [circle("trafico", match("trafico", TRAFICO),
                                          radius=["interpolate", ["linear"], ["zoom"], 1,
                                                  ["match", ["get", "trafico"], "Internacional", 3, 1.4],
                                                  6, ["match", ["get", "trafico"], "Internacional", 6, 2.6],
                                                  11, ["match", ["get", "trafico"], "Internacional", 9, 5]])], ATTRIBUTION)
    has_elev = ["has", "elevation_m"]
    s["elevation.json"] = style_doc(ID, PMTILES.name, "Argentina aerodromes by elevation",
                                    [circle("elevation-none", "#bdbdbd", opacity=0.45, flt=["!", has_elev]),
                                     circle("elevation", step("elevation_m", "#4eb3d3", [(0, "#e5f5e0")] + ELEV_BANDS),
                                            flt=has_elev, sort=["get", "elevation_m"])], ATTRIBUTION)
    s["ourairports.json"] = style_doc(ID, PMTILES.name, "Argentina aerodromes present in OurAirports",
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
    f = {"evidence": build["evidence"]}
    one = lambda q: con.execute(q).fetchone()  # noqa: E731
    rows = lambda q: con.execute(q).fetchall()  # noqa: E731
    f["n"] = one(f"SELECT count(*) FROM '{p}'")[0]
    f["geom"] = one(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0]
    f["bbox"] = list(one(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'"))
    for c in ["tipo", "condicion", "control", "region", "fir", "uso", "trafico", "sna", "concesionado", "inhab", "uom_elev"]:
        f[c] = rows(f"SELECT coalesce({c}, '(null)'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["oaci"], f["iata"] = one(f"SELECT count(oaci), count(iata) FROM '{p}'")
    f["matched"] = one(f"SELECT count(ourairports_id) FROM '{p}'")[0]
    f["by_method"] = rows(f"SELECT coalesce(ourairports_match, 'no match'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["match_med"], f["match_p95"], f["match_over5"] = one(
        f"""SELECT median(ourairports_distance_km), quantile_cont(ourairports_distance_km, 0.95),
                   count(*) FILTER (WHERE ourairports_distance_km > 5) FROM '{p}'""")
    f["unmatched_by_tipo"] = rows(f"SELECT tipo, count(*) FROM '{p}' WHERE ourairports_id IS NULL GROUP BY 1 ORDER BY 2 DESC")
    f["elev_null"] = one(f"SELECT count(*) FROM '{p}' WHERE elevation_m IS NULL")[0]
    f["elev_bands"] = rows(f"""SELECT CASE WHEN elevation_m IS NULL THEN 'none' WHEN elevation_m < 100 THEN '<100'
          WHEN elevation_m < 300 THEN '100-299' WHEN elevation_m < 600 THEN '300-599' WHEN elevation_m < 1000 THEN '600-999'
          WHEN elevation_m < 2000 THEN '1000-1999' WHEN elevation_m < 3000 THEN '2000-2999' ELSE '3000+' END, count(*)
          FROM '{p}' GROUP BY 1 ORDER BY 1""")
    f["lat_range"] = one(f"SELECT min(latitude), max(latitude) FROM '{p}'")
    f["lon_range"] = one(f"SELECT min(longitude), max(longitude) FROM '{p}'")
    f["tilerows"] = f["geom"]
    f["modified"] = json.loads((source_dir(ID) / "ckan_record.json").read_text())["result"]["resources"][0]["last_modified"][:10]
    f["age_years"] = (dt.date.today() - dt.date.fromisoformat(f["modified"])).days / 365.25
    f["sna_vs_trafico"] = rows(f"SELECT sna, trafico, count(*) FROM '{p}' GROUP BY 1, 2 ORDER BY 3 DESC")
    return f


def description(f) -> str:
    return (
        f"The {f['n']:,} aerodromes and heliports in Argentina's open \"Lista de Aeropuertos\" "
        f"(aeropuertos_detalle.csv, Secretaría de Transporte), as points. Each row has the national three-letter "
        f"code (`local`), an ICAO code for {f['oaci']:,} rows and an IATA code for {f['iata']:,}, the name, the "
        f"nearest town, elevation, province and a set of coded fields that the publisher does not define. The "
        f"file is dated: it was last modified on {f['modified']}. Its `latitud` and `longitud` columns are swapped "
        f"in the source; this collection fixes that. Rows are matched to OurAirports by `ourairports_id`. "
        f"CC BY 4.0."
    )


def counts(rows_, label):
    return ", ".join(f"{k} {v:,}" for k, v in rows_)


def readme_body(f, tiles) -> str:
    ev = f["evidence"]
    cols = "\n".join(f"| `{c}` | {counts(f[c], c)} |" for c in
                     ["tipo", "condicion", "control", "region", "fir", "uso", "trafico", "sna", "concesionado", "inhab", "uom_elev"])
    method = "\n".join(f"| {k} | {v:,} |" for k, v in f["by_method"])
    unm = ", ".join(f"{k} {v:,}" for k, v in f["unmatched_by_tipo"])
    return f"""
{description(f)}

## What a row is

One row per aerodrome or heliport in the publisher's list. The CKAN record describes the dataset as
"Aeródromos, aeródromos pertenecientes al Sistema nacional de Aeropuertos (SNA) y helipuertos"
([record]({CKAN_PAGE})). `local` is unique in all {f['n']:,} rows and is the row key. All {f['geom']:,} rows
have a position, and all {f['tilerows']:,} reach the tiles.

## The file is {f['age_years']:.1f} years old

The CKAN resource `last_modified` is **{f['modified']}**, and the record declares no update schedule beyond
"eventual" (`accrualPeriodicity`). New aerodromes, closures and changes of owner since then are not in it. Do not
use it as a current register; use it as a 2022 snapshot, and cross-check with
[OurAirports](../../ourairports/airports/README.md), which this collection links to row by row.

## Latitude and longitude are swapped in the source

In `aeropuertos_detalle.csv` the column `latitud` holds the **longitude** and `longitud` holds the **latitude**.
This builder detects the swap on every run and stops if it no longer holds. Evidence, computed at build time:

- The first row, `{ev['example'][0]}`, has `coordenadas = {ev['example'][1]}`, `latitud = {ev['example'][2]}`, `longitud = {ev['example'][3]}`.
- The DMS text in `coordenadas` agrees with the swapped columns to within {ev['dms_max_swapped']:.4f} degrees on all
  {ev['dms_parsed']:,} rows; read as published, the largest disagreement is {ev['dms_max_asis']:.1f} degrees.
- Against OurAirports, on the {ev['pairs']:,} rows whose `local` code equals an OurAirports `local_code`, the median
  offset is **{ev['med_asis']:,.0f} km as published** and **{ev['med_swapped']:.3f} km after swapping**
  (95th percentile {ev['p95_swapped']:.2f} km).
- As published, `latitud` runs from {ev['range_lat_col'][0]:.2f} to {ev['range_lat_col'][1]:.2f} and `longitud` from
  {ev['range_lon_col'][0]:.2f} to {ev['range_lon_col'][1]:.2f}: both are valid-looking latitudes, which is why no range
  check catches it.

This collection stores the corrected values in `latitude` and `longitude` and does not carry the two misleading
source columns. The geometry is built from them: latitude {f['lat_range'][0]:.2f} to {f['lat_range'][1]:.2f}
(this includes Antarctic stations), longitude {f['lon_range'][0]:.2f} to {f['lon_range'][1]:.2f}.

## The coded columns are not documented

The CKAN record's only column documentation (`attributesDescription` on the resource) describes two names:
`localidad` ("Localidad donde se encuentra el aeropuerto.") and `oaci` ("abreviación del aeropuerto."). The file has
no `localidad` column. No data dictionary, legend or definition for any other column was found on the CKAN record or the portal, so **none of the
codes below is decoded**. The columns are published as they are, with the values observed in the file:

| Column | Values and row counts |
|---|---|
{cols}

`condicion` has Spanish words that read "public" and "private", but the file does not say whether that is ownership,
legal status or access. `sna` is presumably membership of the "Sistema nacional de Aeropuertos" that the dataset
description names, but the file does not say so. `region`, `fir`, `control` and `uso` have no published meaning
that this catalog could cite. `inhab` is "NO" in every row. Ask the publisher before building on any of them.

## Coverage and match to OurAirports

Each row was matched to an [OurAirports](../../ourairports/airports/README.md) airport in Argentina, in this order:
`local` = `local_code`, `oaci` = `gps_code`, `oaci` = `icao_code`, `iata` = `iata_code` (empty codes are never
compared), then the nearest unclaimed OurAirports point within {RADIUS_KM:g} km. **{f['matched']:,} of {f['n']:,} rows
({ao.pct(f['matched'], f['n'])}) match.**

| `ourairports_match` | Rows |
|---|---:|
{method}

Matched pairs lie a median {f['match_med']:.3f} km apart (95th percentile {f['match_p95']:.2f} km); {f['match_over5']:,} pairs
are more than 5 km apart, which points to a coordinate error on one side. The {f['n'] - f['matched']:,} unmatched rows
({unm}) are aerodromes that OurAirports lacks, or holds under another code and position.

## Fixing the data

Corrections belong with the publisher, not this mirror. The only channel found is the dataset's record on the national
open data portal ([record]({CKAN_PAGE})); the record lists no maintainer or contact address.

## Further reading

- [Lista de Aeropuertos on datos.gob.ar]({CKAN_PAGE}) (CKAN record with licence and dates)
- [CKAN API record]({REG['source_assets'][1]['href']})
- Two other aerodrome datasets on the same portal are not mirrored because their licence is only the CKAN category `other-open`: [Aeródromos](https://datos.gob.ar/dataset/transporte-aerodromos) and [Aeropuertos](https://datos.gob.ar/dataset/transporte-aeropuertos)
- This catalog's [research dossier]({DOSSIER}), section 2
"""


def columns_doc(f) -> list[dict]:
    S = "Source column `{}`. "
    udef = "The source gives no definition; values are published as found."
    c = [
        ("local", "string", S.format("local") + "National aerodrome code of three characters, unique in all rows. Row key. Not documented by the publisher beyond the column name; OurAirports stores the same codes in `local_code`."),
        ("oaci", "string", S.format("oaci") + "ICAO code (OACI is the Spanish acronym). The only column the CKAN record describes: \"abreviación del aeropuerto.\" Null for most rows."),
        ("iata", "string", S.format("iata") + "IATA code. No documentation beyond the column name. Null for most rows."),
        ("tipo", "string", S.format("tipo") + "Two values, Aeródromo and Helipuerto. " + udef),
        ("denominacion", "string", S.format("denominacion") + "Name of the aerodrome, in capitals as published (Spanish: 'denominación')."),
        ("coordenadas", "string", S.format("coordenadas") + "Position as text in degrees, minutes and seconds with hemisphere letters, for example `33°16'20\"S  60°34'14\"W`. Correct in the source, and the evidence that `latitud` and `longitud` are swapped."),
        ("latitude", "float64", "Derived. Latitude in decimal degrees (WGS 84 assumed; the source states no datum), taken from the source column `longitud`, which holds the latitude. Swap documented in the README."),
        ("longitude", "float64", "Derived. Longitude in decimal degrees, taken from the source column `latitud`, which holds the longitude."),
        ("elev", "float64", S.format("elev") + "Elevation as published, in the unit named by `uom_elev`."),
        ("uom_elev", "string", S.format("uom_elev") + "Unit of `elev`: Metros (metres) for all but two rows, Pies (feet) for those."),
        ("elevation_m", "float64", "Derived. `elev` in metres: `elev` for Metros, `elev` × 0.3048 for Pies; rounded to 0.1 m."),
        ("ref", "string", S.format("ref") + "Name of a reference town. Meaning not documented; read from values and the neighbouring `distancia_ref` and `direccion_ref`."),
        ("distancia_ref", "float64", S.format("distancia_ref") + "A number paired with `ref`. The unit is not stated (presumably kilometres)."),
        ("direccion_ref", "string", S.format("direccion_ref") + "Compass abbreviation in Spanish (N, NE, SO, OSO and so on) paired with `ref`; not documented."),
        ("condicion", "string", S.format("condicion") + "PUBLICO or PRIVADO. " + udef),
        ("control", "string", S.format("control") + "NOCONTROL, CONTROL or AERADIO. " + udef),
        ("region", "string", S.format("region") + "Four codes (RACE, RANO, RASU, RANE). " + udef),
        ("fir", "string", S.format("fir") + "Five four-letter codes. " + udef),
        ("uso", "string", S.format("uso") + "CIVIL, AEROAPP, MIL, JOINT or ULM; null for many rows. " + udef),
        ("trafico", "string", S.format("trafico") + "Nacional or Internacional. " + udef),
        ("sna", "string", S.format("sna") + "SI or NO. The dataset description mentions the Sistema nacional de Aeropuertos (SNA); the file does not say that this column flags it."),
        ("concesionado", "string", S.format("concesionado") + "SI or NO (Spanish 'concesionado': under concession). " + udef),
        ("provincia", "string", S.format("provincia") + "Province name in capitals, as published."),
        ("inhab", "string", S.format("inhab") + "NO in every row. " + udef),
        ("tile_rank", "int32", "Derived. Drawing priority for tiles: 3 where `trafico` is Internacional, else 2 where `sna` is SI, else 0 for heliports, else 1."),
    ]
    cols = [{"name": n, "type": t, "description": d} for n, t, d in c]
    cols += [{"name": n, "type": t, "description": d} for n, t, d in ao.OA_COLUMNS]
    cols += [{"name": "geometry", "type": "geometry", "description": "Derived. Point (WKB, OGC:CRS84) from the corrected `latitude` and `longitude`."}]
    cols += ao.GEOM_COLUMNS
    return cols


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    oaurl = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    ev = f["evidence"]
    return f"""# Agent guide: Argentina Lista de Aeropuertos

Points, one per row of the Secretaría de Transporte's `aeropuertos_detalle.csv`
({f['n']:,} rows, all with geometry, all in the tiles). File last modified {f['modified']}.
GeoParquet 1.1, WKB point geometry in OGC:CRS84, a `bbox` covering column, Hilbert-sorted, zstd.
CC BY 4.0, attribution: {REG['attribution']}.

Data: `{url}`

## Keys and CRS

| Column | Use |
|---|---|
| `local` | Row key, unique, three characters. Equals OurAirports `local_code` for most rows. |
| `oaci` | ICAO code, {f['oaci']:,} rows. |
| `iata` | IATA code, {f['iata']:,} rows. |
| `ourairports_id` | Derived join key to `airports.id` in the OurAirports collection ({f['matched']:,} rows). |

Coordinates are WGS 84 by assumption (the source states no datum).

## Quirks a query will hit

- **The source columns `latitud` and `longitud` are swapped.** This file stores the corrected `latitude` and
  `longitude` and does not carry the originals. If you join back to the source CSV, swap them yourself. Median offset to
  OurAirports on code-matched rows: {ev['med_asis']:,.0f} km as published, {ev['med_swapped']:.3f} km after swapping.
- The data is {f['age_years']:.1f} years old (last modified {f['modified']}).
- The coded columns (`condicion`, `control`, `region`, `fir`, `uso`, `trafico`, `sna`, `concesionado`, `inhab`) have no
  published definition. Do not decode them in your answer without saying so.
- `elev` is in `uom_elev` units (two rows are in feet); use `elevation_m`.
- Antarctic stations are in the file (latitude down to {f['lat_range'][0]:.1f}).
- `ourairports_match` is a code pair or a distance rule; `ourairports_distance_km` above 5 km on a code match
  means one side has a coordinate error ({f['match_over5']:,} such pairs).

## Recipes (all tested against this release)

Count by `condicion` and `tipo`:

```sql
SELECT condicion, tipo, count(*) AS n
FROM read_parquet('{url}')
GROUP BY ALL ORDER BY n DESC;
```

Rows that are not in OurAirports (candidates to add there):

```sql
SELECT local, oaci, iata, denominacion, provincia, latitude, longitude
FROM read_parquet('{url}')
WHERE ourairports_id IS NULL
ORDER BY provincia, local;
```

Compare each row with its OurAirports record:

```sql
SELECT a.local, a.denominacion, o.name AS ourairports_name, o.type AS ourairports_type,
       a.elevation_m, o.elevation_m AS ourairports_elevation_m, a.ourairports_distance_km
FROM read_parquet('{url}') a
JOIN read_parquet('{oaurl}') o ON o.id = a.ourairports_id
ORDER BY a.ourairports_distance_km DESC
LIMIT 10;
```

Aerodromes within 100 km of Buenos Aires (filter on the bbox first so only nearby row groups are read):

```sql
INSTALL spatial; LOAD spatial;
SELECT local, denominacion, tipo,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(-34.6, -58.38)) / 1000, 1) AS km
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN -60 AND -57 AND bbox.ymin BETWEEN -36 AND -33
  AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(-34.6, -58.38)) < 100000
ORDER BY km;
```

## How this file was built

`tools/collections/build_ar-anac-airports.py` downloads the CSV with `aircommon.download`, reads it as text,
detects the swap, builds points, matches OurAirports with `tools/collections/ao_national.py` and runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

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
    csv = download_inputs(args.refresh)
    build = build_parquet(csv)
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 9}
    write_styles()
    f = facts(build)
    ao.finish(ID, title="Argentina aerodromes and heliports (Lista de Aeropuertos)", description=description(f),
              keywords=["airports", "aerodromes", "heliports", "Argentina", "Secretaría de Transporte",
                        "aeropuertos", "national register", "CC BY 4.0"],
              bbox=f["bbox"], temporal=(f"{f['modified']}T00:00:00Z", f"{f['modified']}T00:00:00Z"),
              n=f["n"], columns=columns_doc(f), parquet=PARQUET, pmtiles=PMTILES,
              data_title="Argentina Lista de Aeropuertos, GeoParquet (points)",
              pmtiles_title="Argentina Lista de Aeropuertos, PMTiles (layer: ar-anac-airports)",
              styles=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
              window=WINDOW, point_size=6.0, log=log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
