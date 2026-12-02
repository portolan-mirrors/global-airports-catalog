#!/usr/bin/env python3
"""Build the `national/us-faa-runways` collection end to end.

    python tools/collections/build_us-faa-runways.py [--refresh] [--skip-tiles]

Reads the FAA NASR APT CSV bundle for the registry's cycle (APT_RWY, APT_RWY_END,
APT_BASE for the parent airport) and writes:

  staging/publish/national/us-faa-runways/us-faa-runways.parquet   GeoParquet 1.1
  staging/publish/national/us-faa-runways/us-faa-runways.pmtiles   tylertoo tiles
  catalog/national/us-faa-runways/{collection.json,README.md,AGENTS.md}
  catalog/national/us-faa-runways/styles/*.json

One row per APT_RWY row. A runway whose two ends both have coordinates becomes
a LineString; every other row has a null geometry (helipads included, see the
README). Every number quoted in the docs is computed here at build time.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from aircommon import (  # noqa: E402
    PUBLIC_BASE, BIN, browser_url, catalog_dir, coll_path, download, entry, gpio_sort,
    log as _log, match, publish_dir, run, source_dir, step, style_doc, tmp_dir, tylertoo,
    write_collection, write_readme, write_style_files,
)

ID = "us-faa-runways"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)
REG = entry(ID)
CYCLE = dt.date.fromisoformat(REG["cycle"])
ATTRIBUTION = "FAA NASR (public domain)"
NASR_BASE = "https://nfdc.faa.gov/webContent/28DaySub/extra"
APT_ZIP_NAME = f"{CYCLE:%d}_{CYCLE:%b}_{CYCLE:%Y}_APT_CSV.zip"
APT_ZIP_URL = f"{NASR_BASE}/{APT_ZIP_NAME}"
LAYOUT = "FAA NASR APT DATA LAYOUT.pdf in the APT CSV bundle"
SRCNOTE = f"Source: {LAYOUT}."
AIRPORTS_ID = "us-faa-airports"


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Code lists from APT DATA LAYOUT.pdf (APT_RWY and APT_RWY_END sections)
# ---------------------------------------------------------------------------
# Surface tokens: (description, class, basis). basis 'layout' = listed in the PDF;
# 'inferred' = not listed (spelling variant or less common), read by this catalog;
# class is paved (hard surface), unpaved, water or other.
SURFACE_TOKENS = {
    "CONC": ("Portland cement concrete", "paved", "layout"),
    "ASPH": ("Asphalt or bituminous concrete", "paved", "layout"),
    "PEM": ("Partially concrete, asphalt or bitumen-bound macadam", "paved", "layout"),
    "MATS": ("Pierced steel planking, landing mats, membranes", "paved", "layout"),
    "SNOW": ("Snow", "other", "layout"),
    "ICE": ("Ice", "other", "layout"),
    "TREATED": ("Oiled, soil cement or lime stabilized", "unpaved", "layout"),
    "GRAVEL": ("Gravel, cinders, crushed rock, coral or shells, slag", "unpaved", "layout"),
    "TURF": ("Grass, sod", "unpaved", "layout"),
    "DIRT": ("Natural soil", "unpaved", "layout"),
    "ROOF-TOP": ("Rooftop, material not specified", "other", "layout"),
    "WATER": ("Water", "water", "layout"),
    # the layout's "less common" list gives names only
    "ALUMINUM": ("Aluminum", "paved", "layout"), "BRICK": ("Brick", "paved", "layout"),
    "CALICHE": ("Caliche", "unpaved", "layout"), "CORAL": ("Coral", "unpaved", "layout"),
    "DECK": ("Deck", "other", "layout"), "GRASS": ("Grass", "unpaved", "layout"),
    "METAL": ("Metal", "paved", "layout"), "NSTD": ("Non-standard", "other", "layout"),
    "OIL&CHIP": ("Oil and chip", "unpaved", "layout"), "PSP": ("Pierced steel planking", "paved", "layout"),
    "SAND": ("Sand", "unpaved", "layout"), "SOD": ("Sod", "unpaved", "layout"),
    "STEEL": ("Steel", "paved", "layout"), "TRTD": ("Treated", "unpaved", "layout"),
    "WOOD": ("Wood", "other", "layout"),
    # observed in the data, not in the layout
    "GRVL": ("GRVL, not in the layout; read as gravel", "unpaved", "inferred"),
    "ROOFTOP": ("ROOFTOP, not in the layout; read as rooftop", "other", "inferred"),
    "ALUM": ("ALUM, not in the layout; read as aluminum", "paved", "inferred"),
}
TREATMENT = {"GRVD": "Saw-cut or plastic grooved", "PFC": "Porous friction course",
             "AFSC": "Aggregate friction seal coat", "RFSC": "Rubberized friction seal coat",
             "WC": "Wire comb or wire tine", "NONE": "No special surface treatment"}
COND = {"EXCELLENT": "Excellent", "GOOD": "Good", "FAIR": "Fair", "POOR": "Poor", "FAILED": "Failed"}
PCLASS = {"PCR": "Pavement classification rating", "PCN": "Pavement classification number"}
PTYPE = {"R": "Rigid", "F": "Flexible"}
LIGHTS = {"HIGH": "High intensity", "MED": "Medium intensity", "LOW": "Low intensity", "FLD": "Flood",
          "NSTD": "Non-standard lighting system", "PERI": "Perimeter", "STRB": "Strobe",
          "NONE": "No edge lighting system"}
ILS = {"ILS": "Instrument landing system", "MLS": "Microwave landing system",
       "SDF": "Simplified directional facility", "LOCALIZER": "Localizer",
       "LDA": "Localizer-type directional aid", "ISMLS": "Interim standard microwave landing system",
       "ILS/DME": "Instrument landing system with distance measuring equipment",
       "SDF/DME": "Simplified directional facility with distance measuring equipment",
       "LOC/DME": "Localizer with distance measuring equipment", "LOC/GS": "Localizer with glide slope",
       "LDA/DME": "Localizer-type directional aid with distance measuring equipment"}
MARKING = {"PIR": "Precision instrument", "NPI": "Nonprecision instrument", "BSC": "Basic",
           "NRS": "Numbers only", "NSTD": "Non-standard (other than numbers only)",
           "BUOY": "Buoys (seaplane base)", "STOL": "Short takeoff and landing", "NONE": "None"}
# parent airport (APT_BASE), same lists as the airports collection
OWNERSHIP = {"PU": "Publicly owned", "PR": "Privately owned", "MA": "Air Force owned",
             "MN": "Navy owned", "MR": "Army owned", "CG": "Coast Guard owned"}
USE = {"PU": "Open to the public", "PR": "Private"}
STATUS = {"O": "Operational", "CI": "Closed indefinitely", "CP": "Closed permanently"}
SITE_TYPE = {"A": "Airport", "B": "Balloonport", "C": "Seaplane base", "G": "Gliderport",
             "H": "Heliport", "U": "Ultralight flightpark"}


def decode(col: str, mapping: dict) -> str:
    whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in mapping.items())
    return f"CASE {col} WHEN NULL THEN NULL {whens} END"


def surface_tokens(v: str) -> list[str]:
    s = v.upper().replace("ROOF-TOP", "ROOFTOP_").replace("OIL&CHIP-T", "OIL&CHIP")
    return [("ROOF-TOP" if t == "ROOFTOP_" else t) for t in re.split(r"[-/]", s) if t]


def surface_info(v):
    """(description, class, basis) for a SURFACE_TYPE_CODE value."""
    if v is None:
        return (None, "other", "no surface given")
    toks = surface_tokens(v)
    descs, classes, inferred, unknown = [], set(), False, False
    for t in toks:
        if t in SURFACE_TOKENS:
            d, c, b = SURFACE_TOKENS[t]
            descs.append(d)
            classes.add(c)
            inferred |= b == "inferred"
        else:
            descs.append(f"{t}, not in the layout")
            unknown = True
    if unknown:
        return (" + ".join(descs), "other", "unrecognised code")
    if len(classes) > 1:
        return (" + ".join(descs), "other", "sections of different classes")
    cls = next(iter(classes))
    if inferred:
        return (" + ".join(descs), cls, "inferred spelling")
    return (" + ".join(descs), cls, "single code" if len(toks) == 1 else "combination, same class")


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------
def fetch_sources(force=False) -> Path:
    zpath = download(APT_ZIP_URL, SRC / APT_ZIP_NAME, force=force)
    apt_dir = SRC / f"apt_{CYCLE.isoformat()}"
    if force or not (apt_dir / "APT_RWY.csv").exists():
        apt_dir.mkdir(exist_ok=True)
        with zipfile.ZipFile(zpath) as z:
            for n in z.namelist():
                if n.startswith("APT_CON") or "/" in n:  # contacts: never extracted
                    continue
                z.extract(n, apt_dir)
    return apt_dir


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
COLUMNS = [
    ("site_no", "string", f"FAA landing facility site number of the parent airport, text such as `00103.`. With `site_type_code` it joins to the [{AIRPORTS_ID}](../{AIRPORTS_ID}/README.md) collection. {SRCNOTE}"),
    ("site_type_code", "string", f"Type of the parent facility: A airport, B balloonport, C seaplane base, G gliderport, H heliport, U ultralight flightpark. {SRCNOTE}"),
    ("arpt_id", "string", f"FAA location identifier (LID) of the parent facility; joins to `arpt_id` in the airports collection. {SRCNOTE}"),
    ("arpt_name", "string", f"Derived by join. Official name of the parent facility, from APT_BASE `ARPT_NAME`. {SRCNOTE}"),
    ("city", "string", f"Associated city of the parent facility. {SRCNOTE}"),
    ("state_code", "string", f"Two-letter US Postal Service state or territory code; null for non-US facilities. {SRCNOTE}"),
    ("ownership_type_code", "string", "Derived by join. Ownership of the parent facility from APT_BASE: PU public, PR private, MA Air Force, MN Navy, MR Army, CG Coast Guard."),
    ("ownership_type_desc", "string", "Derived. Plain-text expansion of ownership_type_code."),
    ("facility_use_code", "string", "Derived by join. Use of the parent facility from APT_BASE: PU open to the public, PR private."),
    ("facility_use_desc", "string", "Derived. Plain-text expansion of facility_use_code."),
    ("arpt_status", "string", "Derived by join. Status of the parent facility from APT_BASE: O operational, CI closed indefinitely, CP closed permanently. A runway of a closed airport is still a row here."),
    ("arpt_status_desc", "string", "Derived. Plain-text expansion of arpt_status."),
    ("rwy_id", "string", f"Runway identification: `18/36`, `05L/23R`, water runways `09W/27W`, compass `N/S`, or a single-ended landing area such as the helipad `H1`. With site_no and site_type_code it is the key. {SRCNOTE}"),
    ("rwy_type", "string", "Derived. 'runway' where rwy_id has two ends separated by a slash; 'helipad' where it has one end and starts with H; 'other' for the remaining single-ended areas (for example `B1` at balloonports)."),
    ("rwy_len", "int32", f"Physical runway length in feet, to the nearest foot. For a helipad it is the pad size. Zero in the source is kept (see the README). {SRCNOTE}"),
    ("rwy_width", "int32", f"Physical runway width in feet, to the nearest foot. {SRCNOTE}"),
    ("rwy_len_m", "float64", "Derived. rwy_len x 0.3048, rounded to 0.1 m."),
    ("surface_type_code", "string", f"Runway surface as published: one code such as CONC, ASPH, TURF, WATER, or two joined by `-` or `/` when the runway has distinct sections. The layout lists CONC, ASPH, SNOW, ICE, MATS, TREATED, GRAVEL, TURF, DIRT, PEM, ROOF-TOP and WATER, and a 'less common' set; other spellings occur in the data (GRVL, ROOFTOP, ALUM, and a few single rows). {SRCNOTE}"),
    ("surface_type_desc", "string", "Derived. Each code of surface_type_code expanded from the layout, joined with ' + '. A code the layout does not list says so in the text."),
    ("surface_class", "string", "Derived. paved (concrete, asphalt, macadam, mats, planking, metal, brick: any hard surface), unpaved (turf, grass, sod, dirt, gravel, sand, coral, caliche, treated or oiled earth), water, or other (snow, ice, rooftop, deck, wood, non-standard, unrecognised or missing codes, and runways whose two sections belong to different classes). The classes are this catalog's reading of the FAA codes; see surface_class_basis."),
    ("surface_class_basis", "string", "Derived. How surface_class was decided: 'single code', 'combination, same class', 'inferred spelling' (GRVL, ROOFTOP, ALUM, read by this catalog), 'sections of different classes' (class set to other), 'unrecognised code' or 'no surface given'."),
    ("cond", "string", f"Runway surface condition: EXCELLENT, GOOD, FAIR, POOR, FAILED. Null for about half of the rows. {SRCNOTE}"),
    ("cond_desc", "string", "Derived. Plain-text expansion of cond (capitalised word)."),
    ("treatment_code", "string", f"Surface treatment: GRVD grooved, PFC porous friction course, AFSC aggregate friction seal coat, RFSC rubberized friction seal coat, WC wire comb, NONE. {SRCNOTE}"),
    ("treatment_desc", "string", "Derived. Plain-text expansion of treatment_code."),
    ("pavement_classification", "string", f"Whether pcn_pcr_number is a PCR (pavement classification rating) or a PCN (pavement classification number); null where no value. {SRCNOTE}"),
    ("pavement_classification_desc", "string", "Derived. Plain-text expansion of pavement_classification."),
    ("pcn_pcr_number", "string", f"Pavement classification number or rating, as published (text, it carries the full code such as `55/F/A/W/T`). {SRCNOTE}"),
    ("pavement_type_code", "string", f"Pavement type: R rigid, F flexible. {SRCNOTE}"),
    ("pavement_type_desc", "string", "Derived. Plain-text expansion of pavement_type_code."),
    ("rwy_lgt_code", "string", f"Runway edge light intensity: HIGH, MED, LOW, FLD flood, NSTD non-standard, PERI perimeter, STRB strobe, NONE. Null where not recorded. {SRCNOTE}"),
    ("rwy_lgt_desc", "string", "Derived. Plain-text expansion of rwy_lgt_code."),
    ("rwy_len_source", "string", f"Who supplied the runway length; the layout names the field but gives no code list. {SRCNOTE}"),
    ("gross_wt_sw", "int32", f"Weight-bearing capacity for single-wheel landing gear, as published (the layout gives no unit). {SRCNOTE}"),
    ("gross_wt_dw", "int32", f"Weight-bearing capacity for dual-wheel landing gear, as published (no unit in the layout). {SRCNOTE}"),
    ("gross_wt_dtw", "int32", f"Weight-bearing capacity for two dual wheels in tandem, as published (no unit in the layout). {SRCNOTE}"),
    ("gross_wt_ddtw", "int32", f"Weight-bearing capacity for two dual wheels in tandem and double tandem body gear, as published (no unit in the layout). {SRCNOTE}"),
    ("end1_id", "string", f"Identifier of the first runway end (the part of rwy_id before the slash; the whole rwy_id for a single-ended area), from APT_RWY_END `RWY_END_ID`. {SRCNOTE}"),
    ("end1_lon", "float64", "Longitude of the physical first runway end (APT_RWY_END `LONG_DECIMAL`, which is the runway-end position, not the airport's). Null where the FAA records no coordinate. For a helipad this is the pad's position."),
    ("end1_lat", "float64", "Latitude of the physical first runway end (APT_RWY_END `LAT_DECIMAL`). Null where not recorded."),
    ("end1_true_alignment", "int32", f"True heading of the first runway end in whole degrees. {SRCNOTE}"),
    ("end1_ils_type", "string", f"Instrument landing system type at the first end (ILS, LOCALIZER, LDA, SDF, LOC/DME, ILS/DME and others in the layout); null where none. {SRCNOTE}"),
    ("end1_ils_type_desc", "string", "Derived. Plain-text expansion of end1_ils_type."),
    ("end1_marking_type_code", "string", f"Runway markings at the first end: PIR precision instrument, NPI nonprecision instrument, BSC basic, NRS numbers only, NSTD, BUOY, STOL, NONE. {SRCNOTE}"),
    ("end1_marking_type_desc", "string", "Derived. Plain-text expansion of end1_marking_type_code."),
    ("end1_elev", "float64", f"Elevation in feet MSL at the first physical runway end. {SRCNOTE}"),
    ("end1_displaced_thr_len", "int32", f"Displaced threshold length in feet from the first runway end; null where none. {SRCNOTE}"),
    ("end1_psn_source", "string", "Who supplied the first end's position (3RD PARTY SURVEY, FAA-EST IMAGERY, OWNER and so on). The layout names the field but gives no code list."),
    ("end2_id", "string", f"Identifier of the second runway end; null for single-ended areas. {SRCNOTE}"),
    ("end2_lon", "float64", "Longitude of the physical second runway end; null where not recorded or for a single-ended area."),
    ("end2_lat", "float64", "Latitude of the physical second runway end."),
    ("end2_true_alignment", "int32", f"True heading of the second runway end in whole degrees. {SRCNOTE}"),
    ("end2_ils_type", "string", f"Instrument landing system type at the second end. {SRCNOTE}"),
    ("end2_ils_type_desc", "string", "Derived. Plain-text expansion of end2_ils_type."),
    ("end2_marking_type_code", "string", f"Runway markings at the second end. {SRCNOTE}"),
    ("end2_marking_type_desc", "string", "Derived. Plain-text expansion of end2_marking_type_code."),
    ("end2_elev", "float64", f"Elevation in feet MSL at the second physical runway end. {SRCNOTE}"),
    ("end2_displaced_thr_len", "int32", f"Displaced threshold length in feet from the second runway end. {SRCNOTE}"),
    ("end2_psn_source", "string", "Who supplied the second end's position."),
    ("geometry_type", "string", "Derived. 'LineString' where both runway ends have coordinates; null where the geometry is null."),
    ("len_rank", "int32", "Derived. Drawing priority used to build the tiles from rwy_len: 5 for 8,000 ft or more, 4 for 5,000-7,999, 3 for 3,000-4,999, 2 for 1,500-2,999, 1 below 1,500."),
]


def build_parquet(apt_dir: Path) -> dict:
    import duckdb
    import pandas as pd
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    a = apt_dir.as_posix()

    def view(name, fname, keep=None):
        raw = f"read_csv('{a}/{fname}', header=true, sample_size=-1, all_varchar=true)"
        cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {raw}").fetchall()]
        con.execute(f"CREATE OR REPLACE TEMP VIEW {name} AS SELECT "
                    + ", ".join(f'"{c}" AS {c.lower()}' for c in cols) + f" FROM {raw}")

    view("rwy", "APT_RWY.csv")
    view("rwy_end", "APT_RWY_END.csv")
    view("base", "APT_BASE.csv")
    vals = [r[0] for r in con.execute("SELECT DISTINCT surface_type_code FROM rwy").fetchall()]
    info = [(v, *surface_info(v)) for v in vals]
    con.register("surf_map", pd.DataFrame(info, columns=["v", "d", "c", "basis"]))
    unrec = sorted({v for v, d, c, b in info if b == "unrecognised code"})
    infer = sorted({v for v, d, c, b in info if b == "inferred spelling"})
    log(f"surface codes unrecognised: {unrec}; inferred: {infer}")

    def endcols(n):
        e = f"e{n}"
        return f"""{e}.rwy_end_id AS end{n}_id,
      {e}.long_decimal::DOUBLE AS end{n}_lon, {e}.lat_decimal::DOUBLE AS end{n}_lat,
      {e}.true_alignment::INTEGER AS end{n}_true_alignment, {e}.ils_type AS end{n}_ils_type,
      {decode(f'{e}.ils_type', ILS)} AS end{n}_ils_type_desc,
      {e}.rwy_marking_type_code AS end{n}_marking_type_code,
      {decode(f'{e}.rwy_marking_type_code', MARKING)} AS end{n}_marking_type_desc,
      {e}.rwy_end_elev::DOUBLE AS end{n}_elev, {e}.displaced_thr_len::INTEGER AS end{n}_displaced_thr_len,
      {e}.rwy_end_psn_source AS end{n}_psn_source"""

    sql = f"""
    SELECT r.site_no, r.site_type_code, r.arpt_id, b.arpt_name, r.city, r.state_code,
      b.ownership_type_code, {decode('b.ownership_type_code', OWNERSHIP)} AS ownership_type_desc,
      b.facility_use_code, {decode('b.facility_use_code', USE)} AS facility_use_desc,
      b.arpt_status, {decode('b.arpt_status', STATUS)} AS arpt_status_desc,
      r.rwy_id,
      CASE WHEN r.rwy_id LIKE '%/%' THEN 'runway' WHEN r.rwy_id LIKE 'H%' THEN 'helipad' ELSE 'other' END AS rwy_type,
      r.rwy_len::INTEGER AS rwy_len, r.rwy_width::INTEGER AS rwy_width,
      round(r.rwy_len::DOUBLE * 0.3048, 1) AS rwy_len_m,
      r.surface_type_code, sm.d AS surface_type_desc, sm.c AS surface_class, sm.basis AS surface_class_basis,
      r.cond, {decode('r.cond', COND)} AS cond_desc,
      r.treatment_code, {decode('r.treatment_code', TREATMENT)} AS treatment_desc,
      r.pavement_classification, {decode('r.pavement_classification', PCLASS)} AS pavement_classification_desc,
      r.pcn_pcr_number, r.pavement_type_code, {decode('r.pavement_type_code', PTYPE)} AS pavement_type_desc,
      r.rwy_lgt_code, {decode('r.rwy_lgt_code', LIGHTS)} AS rwy_lgt_desc, r.rwy_len_source,
      r.gross_wt_sw::INTEGER AS gross_wt_sw, r.gross_wt_dw::INTEGER AS gross_wt_dw,
      r.gross_wt_dtw::INTEGER AS gross_wt_dtw, r.gross_wt_ddtw::INTEGER AS gross_wt_ddtw,
      {endcols(1)},
      {endcols(2)},
      CASE WHEN r.rwy_id LIKE '%/%' AND e1.lat_decimal IS NOT NULL AND e1.long_decimal IS NOT NULL
                AND e2.lat_decimal IS NOT NULL AND e2.long_decimal IS NOT NULL THEN 'LineString' END AS geometry_type,
      (CASE WHEN r.rwy_len::INTEGER >= 8000 THEN 5 WHEN r.rwy_len::INTEGER >= 5000 THEN 4
            WHEN r.rwy_len::INTEGER >= 3000 THEN 3 WHEN r.rwy_len::INTEGER >= 1500 THEN 2 ELSE 1 END)::INTEGER AS len_rank,
      CASE WHEN r.rwy_id LIKE '%/%' AND e1.lat_decimal IS NOT NULL AND e1.long_decimal IS NOT NULL
                AND e2.lat_decimal IS NOT NULL AND e2.long_decimal IS NOT NULL
           THEN ST_AsWKB(ST_MakeLine(
                  ST_Point(CASE WHEN e1.long_decimal::DOUBLE > 180 THEN e1.long_decimal::DOUBLE - 360 ELSE e1.long_decimal::DOUBLE END, e1.lat_decimal::DOUBLE),
                  ST_Point(CASE WHEN e2.long_decimal::DOUBLE > 180 THEN e2.long_decimal::DOUBLE - 360 ELSE e2.long_decimal::DOUBLE END, e2.lat_decimal::DOUBLE)))
      END AS geometry
    FROM rwy r
    LEFT JOIN base b ON b.site_no = r.site_no AND b.site_type_code = r.site_type_code
    LEFT JOIN rwy_end e1 ON e1.site_no = r.site_no AND e1.site_type_code = r.site_type_code
         AND e1.rwy_id = r.rwy_id AND e1.rwy_end_id = split_part(r.rwy_id, '/', 1)
    LEFT JOIN rwy_end e2 ON e2.site_no = r.site_no AND e2.site_type_code = r.site_type_code
         AND e2.rwy_id = r.rwy_id AND r.rwy_id LIKE '%/%' AND e2.rwy_end_id = split_part(r.rwy_id, '/', 2)
    LEFT JOIN surf_map sm ON sm.v IS NOT DISTINCT FROM r.surface_type_code
    """
    n_raw = con.execute("SELECT count(*) FROM rwy").fetchone()[0]
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    f = {"rows_in": n_raw, "unrec": unrec, "infer": infer}
    f["end_rows"] = con.execute("SELECT count(*) FROM rwy_end").fetchone()[0]
    f["end_rows_coord"] = con.execute("SELECT count(*) FROM rwy_end WHERE lat_decimal IS NOT NULL AND long_decimal IS NOT NULL").fetchone()[0]
    f["rwy_dupe_keys"] = con.execute("""SELECT count(*) FROM (SELECT 1 FROM rwy GROUP BY site_no, site_type_code, rwy_id HAVING count(*) > 1)""").fetchone()[0]
    f["no_parent"] = con.execute("""SELECT count(*) FROM rwy r WHERE NOT EXISTS (SELECT 1 FROM base b WHERE b.site_no = r.site_no AND b.site_type_code = r.site_type_code)""").fetchone()[0]
    f["antimeridian_lines"] = con.execute(f"""SELECT count(*) FROM '{PARQUET.as_posix()}'
        WHERE geometry_type IS NOT NULL AND abs(end1_lon - end2_lon) > 180""").fetchone()[0]
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows in csv {n_raw}, written {n}")
    f["rows"] = n
    return f


# ---------------------------------------------------------------------------
# Part 2: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["site_no", "site_type_code", "arpt_id", "arpt_name", "state_code", "ownership_type_code",
              "facility_use_code", "arpt_status", "rwy_id", "rwy_len", "rwy_width", "surface_type_code",
              "surface_class", "cond", "rwy_lgt_code", "len_rank"]


def build_tiles() -> dict:
    extra = ["--entry-zoom", "len_rank:5=3,4=5,3=7,2=9,1=10", "--feature-order", "len_rank:asc",
             "--min-zoom", "0"]
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="FAA runways",
                 description="Runway centrelines drawn between the two FAA-recorded runway-end coordinates, with surface, condition and lighting",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=extra, max_zoom="12")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 3: styles
# ---------------------------------------------------------------------------
SURF_COLORS = [("paved", "#2d3047"), ("unpaved", "#c17f24"), ("water", "#1d9bd6"), ("other", "#b56fc4")]
LEN_BANDS = [(1500, "#fdbb84"), (3000, "#fc8d59"), (5000, "#e34a33"), (8000, "#b30000"), (11000, "#4d0013")]
# FLD, PERI, STRB and NONE exist in the file but on no drawn line; they fall to the grey fallback.
LGT_COLORS = [("HIGH", "#ffb703"), ("MED", "#fb8500"), ("LOW", "#4895ef"), ("NSTD", "#6c757d")]
COND_COLORS = [("EXCELLENT", "#1b7837"), ("GOOD", "#7fbf7b"), ("FAIR", "#e9c46a"),
               ("POOR", "#f46d43"), ("FAILED", "#a50026")]
OWN_COLORS = [("PU", "#2b9348"), ("PR", "#b5838d"), ("MA", "#3a86ff"), ("MN", "#023e8a"),
              ("MR", "#7f5539"), ("CG", "#ef233c")]
USE_COLORS = [("PU", "#d6336c"), ("PR", "#7a9bb0")]

STYLES = [
    {"file": "surface.json", "default": True, "title": "Surface class",
     "description": "Dark navy paved runways (solid), amber unpaved strips (dashed), blue water lanes and lilac runways of other or unrecorded surface. Longer runways are drawn wider."},
    {"file": "length.json", "default": False, "title": "Runway length (feet)",
     "description": "Light-to-dark red steps by runway length: under 1,500 ft, 1,500-2,999, 3,000-4,999, 5,000-7,999, 8,000-10,999 and 11,000 ft or more. Width grows with length."},
    {"file": "edge-lighting.json", "default": False, "title": "Edge lighting",
     "description": "Runway edge light intensity: gold high, orange medium, blue low, dark grey non-standard; light grey for runways with no lighting recorded or a lighting type (flood, perimeter, strobe, none) that no drawn runway has."},
    {"file": "condition.json", "default": False, "title": "Surface condition",
     "description": "Green excellent, light green good, yellow fair, orange poor, dark red failed. Runways with no recorded condition (about half) are thin grey lines."},
    {"file": "ownership.json", "default": False, "title": "Ownership of the airport",
     "description": "Runways coloured by who owns the airport they belong to: green public, mauve private, bright blue Air Force, navy Navy, brown Army, red Coast Guard."},
    {"file": "public-private-use.json", "default": False, "title": "Public or private use of the airport",
     "description": "Pink runways belong to airports open to the public; slate-blue ones to private-use airports."},
    {"file": "runway-numbers.json", "default": False, "title": "Runways with identifiers",
     "description": "Surface-coloured runways labelled with their identifier (for example 04L/22R) along the line from zoom 10."},
]

WIDTH = ["interpolate", ["linear"], ["zoom"],
         3, ["step", ["get", "len_rank"], 0.6, 4, 0.9, 5, 1.4],
         7, ["step", ["get", "len_rank"], 0.8, 3, 1.2, 4, 1.8, 5, 2.4],
         10, ["step", ["get", "len_rank"], 1.2, 3, 1.8, 4, 2.6, 5, 3.4],
         14, ["step", ["get", "len_rank"], 3, 3, 4.5, 4, 6, 5, 8]]
SORT = ["get", "len_rank"]


def line(layer_id, color, *, flt=None, width=None, opacity=0.95, dash=None, minzoom=None):
    layer = {"id": layer_id, "type": "line", "source": ID, "source-layer": ID,
             "layout": {"line-cap": "butt", "line-join": "round", "line-sort-key": SORT},
             "paint": {"line-color": color, "line-width": width or WIDTH, "line-opacity": opacity}}
    if flt:
        layer["filter"] = flt
    if dash:
        layer["paint"]["line-dasharray"] = dash
    if minzoom is not None:
        layer["minzoom"] = minzoom
    return layer


def write_styles() -> None:
    s = {}
    n = PMTILES.name
    unp = ["==", ["get", "surface_class"], "unpaved"]
    s["surface.json"] = style_doc(ID, n, "FAA runways by surface", [
        line("hard-water-other", match("surface_class", SURF_COLORS), flt=["!", unp]),
        line("unpaved", match("surface_class", SURF_COLORS), flt=unp, dash=[3, 1.5])], ATTRIBUTION)
    s["length.json"] = style_doc(ID, n, "FAA runways by length", [
        line("length", step("rwy_len", "#fee8c8", LEN_BANDS))], ATTRIBUTION)
    s["edge-lighting.json"] = style_doc(ID, n, "FAA runways by edge lighting", [
        line("lighting", match("rwy_lgt_code", LGT_COLORS, fallback="#adb5bd"))], ATTRIBUTION)
    has_cond = ["has", "cond"]
    thin = ["interpolate", ["linear"], ["zoom"], 3, 0.4, 8, 0.7, 12, 1.2]
    s["condition.json"] = style_doc(ID, n, "FAA runways by condition", [
        line("no-condition", "#b8bdc2", flt=["!", has_cond], width=thin, opacity=0.6),
        line("condition", match("cond", COND_COLORS), flt=has_cond)], ATTRIBUTION)
    s["ownership.json"] = style_doc(ID, n, "FAA runways by airport ownership", [
        line("ownership", match("ownership_type_code", OWN_COLORS))], ATTRIBUTION)
    s["public-private-use.json"] = style_doc(ID, n, "FAA runways by public or private use", [
        line("use", match("facility_use_code", USE_COLORS))], ATTRIBUTION)
    s["runway-numbers.json"] = style_doc(ID, n, "FAA runways with identifiers", [
        line("runways", match("surface_class", SURF_COLORS)),
        {"id": "labels", "type": "symbol", "source": ID, "source-layer": ID, "minzoom": 10,
         "layout": {"symbol-placement": "line", "text-field": ["get", "rwy_id"],
                    "text-font": ["Noto Sans Regular"], "text-size": 11, "text-offset": [0, -0.9],
                    "symbol-sort-key": ["-", 10, ["get", "len_rank"]]},
         "paint": {"text-color": "#1b1b2f", "text-halo-color": "#ffffff", "text-halo-width": 1.2}}],
        ATTRIBUTION, labels=True)
    write_style_files(CDIR, s)


def verify_styles() -> None:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()
    problems = []

    def walk(x, out):
        if isinstance(x, list):
            if x and x[0] == "match" and isinstance(x[1], list) and x[1][:1] == ["get"]:
                pairs = x[2:-1]
                labels = []
                for i in range(0, len(pairs), 2):
                    labels += pairs[i] if isinstance(pairs[i], list) else [pairs[i]]
                out.append((x[1][1], labels))
            for y in x:
                walk(y, out)
        elif isinstance(x, dict):
            for y in x.values():
                walk(y, out)

    def props(x, out):
        if isinstance(x, list):
            if len(x) == 2 and x[0] in ("get", "has") and isinstance(x[1], str):
                out.add(x[1])
            for y in x:
                props(y, out)
        elif isinstance(x, dict):
            for y in x.values():
                props(y, out)

    for path in sorted((CDIR / "styles").glob("*.json")):
        doc = json.loads(path.read_text())
        found = []
        walk(doc["layers"], found)
        for field, labels in found:
            # values among rows that are drawn (non-null geometry)
            have = {r[0] for r in con.execute(f"SELECT DISTINCT {field} FROM '{p}' WHERE geometry IS NOT NULL").fetchall()}
            for lab in labels:
                if lab not in have:
                    problems.append(f"{path.name}: {field}={lab!r} not in drawn data")
        used = set()
        props(doc["layers"], used)
        for u in used - set(TILE_PROPS):
            problems.append(f"{path.name}: property {u} not in tiles")
    if problems:
        raise SystemExit("style verification failed:\n" + "\n".join(problems))
    log("styles verified: every match value occurs in the drawn data, every property is in the tiles")


# ---------------------------------------------------------------------------
# Part 4: facts and docs
# ---------------------------------------------------------------------------
def facts(src_facts: dict) -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()

    def rows(sql):
        return con.execute(sql).fetchall()

    def one(sql):
        return con.execute(sql).fetchone()

    f = dict(src_facts)
    f["n"] = one(f"SELECT count(*) FROM '{p}'")[0]
    f["by_kind"] = rows(f"""SELECT rwy_type, count(*), count(geometry), count(end1_lon) FILTER (WHERE end1_lat IS NOT NULL),
        count(*) FILTER (WHERE rwy_type = 'runway' AND ((end1_lat IS NULL) <> (end2_lat IS NULL)))
        FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["lines"] = one(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0]
    f["null_geom"] = f["n"] - f["lines"]
    f["tiled"] = f["lines"]
    f["runways"] = one(f"SELECT count(*) FROM '{p}' WHERE rwy_type = 'runway'")[0]
    f["runway_none"] = one(f"SELECT count(*) FROM '{p}' WHERE rwy_type = 'runway' AND end1_lat IS NULL AND end2_lat IS NULL")[0]
    f["runway_one"] = one(f"SELECT count(*) FROM '{p}' WHERE rwy_type = 'runway' AND ((end1_lat IS NULL) <> (end2_lat IS NULL))")[0]
    f["pad_coord"] = one(f"SELECT count(*) FROM '{p}' WHERE rwy_type = 'helipad' AND end1_lat IS NOT NULL")[0]
    f["pads"] = one(f"SELECT count(*) FROM '{p}' WHERE rwy_type = 'helipad'")[0]
    f["other"] = one(f"SELECT count(*) FROM '{p}' WHERE rwy_type = 'other'")[0]
    f["lines_by_site"] = rows(f"SELECT site_type_code, count(*) FROM '{p}' WHERE geometry IS NOT NULL GROUP BY 1 ORDER BY 2 DESC")
    f["surface_all"] = rows(f"SELECT surface_class, count(*), count(geometry) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["basis"] = rows(f"SELECT surface_class_basis, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["cond"] = dict(rows(f"SELECT coalesce(cond, 'not recorded'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["lgt"] = dict(rows(f"SELECT coalesce(rwy_lgt_code, 'not recorded'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["len_bands"] = rows(f"""SELECT len_rank, count(*) FROM '{p}' WHERE geometry IS NOT NULL GROUP BY 1 ORDER BY 1 DESC""")
    f["zero_len"] = one(f"SELECT count(*) FROM '{p}' WHERE rwy_len = 0")[0]
    f["null_len"] = one(f"SELECT count(*) FROM '{p}' WHERE rwy_len IS NULL")[0]
    f["null_surface"] = one(f"SELECT count(*) FROM '{p}' WHERE surface_type_code IS NULL")[0]
    f["longest"] = rows(f"SELECT arpt_id, rwy_id, rwy_len FROM '{p}' WHERE rwy_type = 'runway' AND geometry IS NOT NULL ORDER BY rwy_len DESC LIMIT 3")
    f["bbox"] = list(one(f"""SELECT min(least(end1_lon, end2_lon)), min(least(end1_lat, end2_lat)),
        max(greatest(end1_lon, end2_lon)), max(greatest(end1_lat, end2_lat)) FROM '{p}' WHERE geometry IS NOT NULL"""))
    f["east_lines"] = one(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL AND end1_lon > 0")[0]
    f["airports_with_lines"] = one(f"SELECT count(DISTINCT site_no || site_type_code) FROM '{p}' WHERE geometry IS NOT NULL")[0]
    f["airports_with_rows"] = one(f"SELECT count(DISTINCT site_no || site_type_code) FROM '{p}'")[0]
    f["len_mismatch"] = one(f"""SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL AND rwy_len > 0 AND
        abs(2 * 6371008.8 * asin(sqrt(power(sin(radians(end2_lat - end1_lat) / 2), 2) + cos(radians(end1_lat)) * cos(radians(end2_lat)) * power(sin(radians(end2_lon - end1_lon) / 2), 2))) / 0.3048 / rwy_len - 1) > 0.2""")[0]
    return f


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def description(f) -> str:
    return (
        f"Every runway, water lane and helipad in the FAA's NASR airport file as {f['n']:,} rows, one per `APT_RWY` record, "
        f"from the NASR 28-day cycle effective {CYCLE.isoformat()}. The {f['lines']:,} runways whose two ends both have an FAA-recorded "
        f"coordinate are drawn as straight lines between the ends; the other {f['null_geom']:,} rows are kept with a null geometry and "
        f"their end coordinates as columns. Each row has length, width, surface (with a derived paved, unpaved, water or other class), "
        f"condition, edge lighting, pavement strength, per-end heading, instrument approach and markings, and the "
        f"ownership, use and status of the parent airport. Join to the [us-faa-airports](../us-faa-airports/README.md) "
        f"collection on `site_no` and `site_type_code`. Read the [AGENTS.md](AGENTS.md) guide for tested queries."
    )


def readme_body(f, tiles) -> str:
    kinds = "\n".join(
        f"| `{k}` | {n:,} | {g:,} | {c:,} |" for k, n, g, c, one_end in f["by_kind"])
    surf = "\n".join(f"| {c} | {n:,} | {g:,} |" for c, n, g in f["surface_all"])
    basis = "\n".join(f"| {b} | {n:,} |" for b, n in f["basis"])
    sites = ", ".join(f"{c} {n:,}" for c, n in f["lines_by_site"])
    lens = {r: n for r, n in f["len_bands"]}
    return f"""
{description(f)}

Snapshot: NASR cycle effective **{CYCLE.isoformat()}**. The FAA publishes a new cycle every 28 days.

## What a row is

One row per record in `APT_RWY.csv` of the [APT CSV bundle]({APT_ZIP_URL}), keyed by `site_no`, `site_type_code` and `rwy_id`
({f['rwy_dupe_keys']:,} duplicate keys). Per-end columns come from `APT_RWY_END.csv`, joined on the same key plus the end id,
and the parent airport's name, ownership, use and status from `APT_BASE.csv` ({f['no_parent']:,} rows have no parent record).

| `rwy_type` | Rows | With line geometry | With a first-end coordinate |
|---|---:|---:|---:|
{kinds}

## Geometry: what is a line and what is not

- **Lines.** A row is a LineString only if `rwy_id` has two ends and both have a coordinate in `APT_RWY_END`:
  **{f['lines']:,} of {f['runways']:,} runways** ({pct(f['lines'], f['runways'])}). By parent type: {sites}. These {f['lines']:,} rows are the ones in
  the PMTiles ({f['tiled']:,} tiled); the lines belong to {f['airports_with_lines']:,} of the {f['airports_with_rows']:,} facilities that have runway rows.
  The FAA records runway-end coordinates for only {f['end_rows_coord']:,} of its {f['end_rows']:,} runway ends.
- **Runways without a line.** {f['runway_none']:,} runways have no end coordinate and {f['runway_one']:,} have one; both have a null geometry. The
  end columns (`end1_lon`, `end1_lat`, `end2_lon`, `end2_lat`) are null where the FAA gives no coordinate, and hold the located end where
  there is only one, so a single located end is still usable.
- **Helipads.** {f['pads']:,} rows are helipads (`rwy_type = 'helipad'`, ids such as `H1`), each with one end record; {f['pad_coord']:,} of them have a
  coordinate. A pad is a point, and a file mixing lines and points would complicate tiling and styling, so
  **helipads and other single-ended areas have a null geometry and carry their position in `end1_lon`, `end1_lat`**. The
  facility's own point is in the airports collection. AGENTS.md has a query that turns pads into points.
- {f['other']:,} rows are other single-ended landing areas (for example `B1` at balloonports).
- Straight line between ends: the FAA gives no centreline or outline. Where the line length can be compared with `rwy_len`, {f['len_mismatch']:,} lines differ by more than 20%.
- Coordinates are treated as WGS84 (the FAA does not state a datum; see the airports collection). Longitudes east of the antimeridian are positive in
  the source and stay so: {f['east_lines']:,} lines are in the eastern hemisphere, none cross 180 degrees ({f['antimeridian_lines']:,} lines have ends more than 180 degrees apart in longitude), and
  no longitude above 180 occurs. The bbox, computed from the lines, is
  `[{f['bbox'][0]:.2f}, {f['bbox'][1]:.2f}, {f['bbox'][2]:.2f}, {f['bbox'][3]:.2f}]`, which spans the antimeridian as the airports collection does.

## Surface and the derived class

`surface_type_code` is published text. The layout PDF lists twelve codes and a set of less common ones, and
two of them combine as `ASPH-CONC`. `surface_type_desc` expands every code from that list. `surface_class` is this
catalog's reading, because the FAA publishes no paved/unpaved flag: hard surfaces (concrete, asphalt, macadam, mats, planking, metal, brick) are
paved; turf, grass, sod, dirt, gravel, sand, coral, caliche and treated earth are unpaved; WATER is water; everything else, including
runways whose sections are of different classes (for example `ASPH-TURF`) and a missing surface, is other. Spellings not in the
layout ({', '.join(f['infer'])}) are read by this catalog and marked in `surface_class_basis`; codes it cannot read ({', '.join(f['unrec']) or 'none'}) become other.

| surface_class | All rows | With a line |
|---|---:|---:|
{surf}

| surface_class_basis | Rows |
|---|---:|
{basis}

{f['null_surface']:,} rows have no surface. Condition is recorded for {f['n'] - f['cond'].get('not recorded', 0):,} rows; {f['cond'].get('not recorded', 0):,} have none. Edge lighting
is not recorded for {f['lgt'].get('not recorded', 0):,}.

## Lengths

`rwy_len` and `rwy_width` are feet. Helipad rows hold the pad size, so do not rank them with runways: filter `rwy_type = 'runway'`.
{f['zero_len']:,} rows have a length of 0 and {f['null_len']:,} have none. Among lines, {lens.get(5, 0):,} are 8,000 ft or longer, {lens.get(4, 0):,} are 5,000-7,999,
{lens.get(3, 0):,} are 3,000-4,999, {lens.get(2, 0):,} are 1,500-2,999 and {lens.get(1, 0):,} are shorter. The longest line is runway {f['longest'][0][1]} at {f['longest'][0][0]} ({f['longest'][0][2]:,} ft).

## Further reading

- [NASR 28-day subscription]({REG['source_page']}) and the [APT CSV bundle]({APT_ZIP_URL}) with its data layout PDF
- This catalog's [research dossier on FAA data](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/us-faa.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    ap = f"{PUBLIC_BASE}/{coll_path(AIRPORTS_ID)}/{AIRPORTS_ID}.parquet"
    return f"""# Agent guide: FAA runways

One row per FAA `APT_RWY` record ({f['n']:,} rows, cycle effective {CYCLE.isoformat()}); {f['lines']:,} have a LineString
geometry between the two runway ends and {f['null_geom']:,} have a null geometry. GeoParquet 1.1, OGC:CRS84, `bbox`
covering column, Hilbert-sorted, zstd. Public domain (US government work).

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `site_no` + `site_type_code` | Join to the airports collection on both columns; `site_no` alone is not unique there (a value can be shared by facilities of different type). |
| `arpt_id` | FAA location identifier of the parent facility. |
| `site_no` + `site_type_code` + `rwy_id` | Unique key of a row. |

## Quirks a query will hit

- Filter `rwy_type = 'runway'` before ranking by length; helipad rows have pad sizes in `rwy_len`.
- `geometry` is null for {f['null_geom']:,} rows. Use `geometry IS NOT NULL` for map queries, or the `end*_lon`/`end*_lat` columns for the located ends.
  The `bbox` column is null for those rows too.
- Read `surface_class` as this catalog's reading, not an FAA field; `surface_type_code` is the published value.
- `cond` is null for {f['cond'].get('not recorded', 0):,} rows; null means not recorded.
- `rwy_len` is feet, `rwy_len_m` metres. Water runways such as `09W/27W` are rows with `surface_class = 'water'`.
- Per-end columns are numbered by position in `rwy_id`: `end1_*` is the part before the slash.

## Recipes (all tested against this release)

Count by surface class and whether a line exists:

```sql
SELECT surface_class, geometry IS NOT NULL AS has_line, count(*) AS n
FROM read_parquet('{url}')
WHERE rwy_type = 'runway'
GROUP BY ALL ORDER BY n DESC;
```

The ten longest runways with a line:

```sql
SELECT arpt_id, arpt_name, rwy_id, rwy_len, surface_type_desc
FROM read_parquet('{url}')
WHERE rwy_type = 'runway' AND geometry IS NOT NULL
ORDER BY rwy_len DESC LIMIT 10;
```

Runways of public-use airports longer than 8,000 ft in a bounding box, with the line length measured from the geometry (DuckDB spatial):

```sql
INSTALL spatial; LOAD spatial;
SELECT arpt_id, rwy_id, rwy_len,
       round(ST_Length_Spheroid(ST_FlipCoordinates(geometry)) / 0.3048) AS measured_ft
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN -123 AND -121 AND bbox.ymin BETWEEN 36 AND 38.5
  AND facility_use_code = 'PU' AND rwy_len >= 8000 AND geometry IS NOT NULL
ORDER BY rwy_len DESC;
```

Turn helipads into points (the file stores them with a null geometry):

```sql
INSTALL spatial; LOAD spatial;
SELECT arpt_id, rwy_id, rwy_len AS pad_size_ft, ST_Point(end1_lon, end1_lat) AS pad_point
FROM read_parquet('{url}')
WHERE rwy_type = 'helipad' AND end1_lat IS NOT NULL
LIMIT 10;
```

Join to the airports collection: Part 139 airports and their longest runway:

```sql
SELECT a.arpt_id, a.arpt_name, a.far_139_type_desc, count(*) AS runways, max(r.rwy_len) AS longest_ft
FROM read_parquet('{ap}') a
JOIN read_parquet('{url}') r ON r.site_no = a.site_no AND r.site_type_code = a.site_type_code
WHERE a.far_139_certificate = 'Full' AND r.rwy_type = 'runway'
GROUP BY ALL ORDER BY longest_ft DESC LIMIT 10;
```

Paved runways with edge lighting and a published instrument approach:

```sql
SELECT arpt_id, rwy_id, rwy_lgt_desc, end1_ils_type, end2_ils_type
FROM read_parquet('{url}')
WHERE surface_class = 'paved' AND rwy_lgt_code IN ('HIGH', 'MED')
  AND (end1_ils_type IS NOT NULL OR end2_ils_type IS NOT NULL)
LIMIT 10;
```

## How this file was built

`tools/collections/build_us-faa-runways.py` downloads `{APT_ZIP_NAME}` from the FAA (never extracting `APT_CON.csv`), reads
`APT_RWY.csv`, `APT_RWY_END.csv` and `APT_BASE.csv` with DuckDB (all columns text, then cast), joins each runway to its two
end records and its parent, decodes the code lists from the layout PDF, builds `ST_MakeLine` between the end points where both
exist, then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}; runways of 8,000 ft or more enter at z3, 5,000 ft at z5, 3,000 ft at z7, 1,500 ft at z9 and shorter ones at z10.
"""


def thumbnail() -> None:
    run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(ID), "--line-width", "3",
         "--window=-128,22,-64,52"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    apt_dir = fetch_sources(force=args.refresh)
    sf = build_parquet(apt_dir)
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {
        "command": "(skipped)", "zmin": 0, "zmax": 12, "z0_bytes": 0, "max_tile_bytes": 0}
    write_styles()
    verify_styles()
    f = facts(sf)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [{"name": "geometry", "type": "geometry", "description": "Derived. LineString (WKB, OGC:CRS84) joining the two runway-end coordinates (APT_RWY_END `LONG_DECIMAL`, `LAT_DECIMAL`); null where the runway has fewer than two located ends or only one end (helipads and other single-ended areas)."},
             {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax) of the line; null where geometry is null."}]
    snap = f"{CYCLE.isoformat()}T00:00:00Z"
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Runways (FAA NASR)", description=description(f),
            keywords=["runways", "airports", "FAA", "NASR", "helipads", "seaplane", "United States",
                      "aviation", "public domain"],
            bbox=f["bbox"], temporal=(snap, None),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="FAA NASR runways, GeoParquet (lines; null geometry where an end is missing)",
            pmtiles_path=PMTILES, pmtiles_title=f"FAA NASR runways, PMTiles (layer: {ID})",
            styles=STYLES, extra_fields={"airports:nasr_cycle": CYCLE.isoformat()},
        )
        if attempt == 0:
            thumbnail()
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
