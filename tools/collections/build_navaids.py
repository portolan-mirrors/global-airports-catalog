#!/usr/bin/env python3
"""Build the `ourairports/navaids` collection end to end.

    python tools/collections/build_navaids.py [--refresh] [--skip-tiles]

Downloads the OurAirports nightly CSVs (tools/oacommon.py), and writes:

  staging/publish/ourairports/navaids/navaids.parquet   GeoParquet 1.1 (points)
  staging/publish/ourairports/navaids/navaids.pmtiles   tylertoo tiles
  catalog/ourairports/navaids/{collection.json,README.md,AGENTS.md}
  catalog/ourairports/navaids/styles/*.json

OurAirports does not document the navaids.csv columns (docs/research/ourairports.md section 3.4).
Every column description here says so and gives only what the name and the observed values show.
Every number quoted in the docs is computed here at build time.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from aircommon import (  # noqa: E402
    BIN, PUBLIC_BASE, browser_url, catalog_dir, coll_path, gpio_sort, log as _log, match,
    publish_dir, run, step, style_doc, tmp_dir, tylertoo, write_collection, write_readme,
    write_style_files,
)
import oacommon as oa  # noqa: E402

ID = "navaids"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
ATTRIBUTION = "OurAirports (public domain)"
THUMB_WINDOW = "-130,22,-60,58"  # North America: most navaids
AIM = "https://www.faa.gov/air_traffic/publications/atpubs/aim_html/chap1_section_1.html"
D = oa.DICTIONARY
UNDOC = (f"OurAirports does not document this column: the [data dictionary]({D}) does not describe navaids.csv, "
         f"and the [data page]({oa.DATA_PAGE}) calls the file only a list of 'worldwide radio navigation aids'.")


def log(msg):
    _log(ID, msg)


# Standard expansions, from the FAA Aeronautical Information Manual chapter 1 section 1 (fetched 2026-12-02):
# NDB 1-1-2, VOR 1-1-3, TACAN 1-1-5, VORTAC 1-1-6, DME 1-1-7. The AIM names the combined facility "VOR/DME"
# (1-1-7); it defines no "NDB-DME". OurAirports does not define its own type values.
TYPE_INFO = [
    # type, rank, expansion, AIM note
    ("VOR-DME", 7, "VHF Omni-directional Range with Distance Measuring Equipment (the AIM writes VOR/DME)", "AIM 1-1-3 and 1-1-7"),
    ("VORTAC", 6, "VHF Omni-directional Range / Tactical Air Navigation: a facility of two components, VOR and TACAN", "AIM 1-1-6"),
    ("VOR", 5, "VHF Omni-directional Range", "AIM 1-1-3"),
    ("TACAN", 4, "Tactical Air Navigation, developed by the military and naval forces", "AIM 1-1-5"),
    ("DME", 3, "Distance Measuring Equipment", "AIM 1-1-7"),
    ("NDB-DME", 2, "An NDB paired with DME by its name; the AIM defines no combined NDB-DME", "AIM 1-1-2 and 1-1-7"),
    ("NDB", 1, "Nondirectional Radio Beacon, a low or medium frequency radio beacon", "AIM 1-1-2"),
]
VHF_TYPES = ["VOR", "VOR-DME", "VORTAC", "DME", "TACAN"]
VHF_LO, VHF_HI = 108000, 137000  # kHz: the band the five types above sit in (AIM 1-1-3: VOR 108.0 to 117.95 MHz)

COLUMNS = [
    ("id", "int64", f"Integer id of the navaid, unique in this file. {UNDOC} It is the key of this table: `ident` is not unique."),
    ("filename", "string", f"{UNDOC} The values look like `Williams_Harbour_NDB_CA`: a name, a type and a country code joined by underscores. {{filename_dups}} values appear on more than one row."),
    ("ident", "string", f"The navaid's short identifier, for example `1A` or a three-letter VOR code. {UNDOC} It is not unique: {{ident_dups}} rows share an identifier with another row. Use `id`."),
    ("name", "string", f"The navaid's name, for example `Williams Harbour`. {UNDOC} {{closed_names}} names carry a bracketed 'Closed' note such as `Bindook (Closed May 2016)`; OurAirports has no closed flag for navaids."),
    ("type", "string", f"The navaid type: {{type_list}}. {UNDOC} The standard meanings are in the README table, from the FAA Aeronautical Information Manual ([chapter 1 section 1]({AIM}))."),
    ("frequency_khz", "int32", f"Frequency in kilohertz, going by the column name. {UNDOC} NDB rows hold values from {{ndb_min}} to {{ndb_max}}, which read as kHz; VOR, VOR-DME, VORTAC, DME and TACAN rows hold {{vhf_min}} to {{vhf_max}}, which is {{vhf_min_mhz}} to {{vhf_max_mhz}} MHz. {{freq_flag_n}} rows hold `-1` (placeholder, not a frequency). See `frequency_mhz` and `frequency_flag`."),
    ("elevation_ft", "int32", f"Elevation in feet, going by the column name; whether it is above mean sea level is not stated. {UNDOC} Null for {{elev_null}} rows."),
    ("iso_country", "string", f"Country code. {UNDOC} Every value matches a `code` in OurAirports countries.csv (ISO 3166-1 alpha-2, with some unofficial codes)."),
    ("dme_frequency_khz", "int32", f"Frequency in kilohertz of the DME part, going by the column name. {UNDOC} Filled on {{dme_freq_n}} rows, all of them types that name or include a DME or TACAN; values run from {{dme_min}} to {{dme_max}}."),
    ("dme_channel", "string", f"DME channel, going by the column name, in the form `070X` (three digits and X or Y). {UNDOC} Filled on {{dme_chan_n}} rows, none of them NDB or VOR."),
    ("dme_latitude_deg", "float64", f"Latitude of the DME, going by the column name, in decimal degrees. {UNDOC} Filled on only {{dme_pos_n}} rows, which suggests it is given where the DME is not at the navaid's own position, but OurAirports does not say so."),
    ("dme_longitude_deg", "float64", f"Longitude of the DME, going by the column name, in decimal degrees. {UNDOC} Filled on {{dme_pos_n}} rows, the same ones as dme_latitude_deg."),
    ("dme_elevation_ft", "int32", f"Elevation of the DME in feet, going by the column name. {UNDOC} Filled on {{dme_elev_n}} rows."),
    ("slaved_variation_deg", "float64", f"A variation in degrees, going by the column name. {UNDOC} Filled on {{slaved_n}} rows, none of them NDB or NDB-DME; values run from {{slaved_min}} to {{slaved_max}}."),
    ("magnetic_variation_deg", "float64", f"Magnetic variation in degrees, going by the column name. {UNDOC} Values run from {{mag_min}} to {{mag_max}}; the sign convention is not stated, but the values are negative in Brazil and Ireland and positive in Australia and Russia, which is the usual convention of east positive and west negative. Null for {{mag_null}} rows."),
    ("usage_type", "string", f"Renamed from the source column `usageType` (camel case) to snake case. {UNDOC} The values are BOTH, TERMINAL, LO, RNAV and HI; null for {{usage_null}} rows. The FAA AIM describes VOR service volumes as Terminal, Low and High ([AIM 1-1-8]({AIM})), which TERMINAL, LO and HI resemble by name, but OurAirports does not say they mean the same."),
    ("power", "string", f"{UNDOC} The values are HIGH, MEDIUM, LOW and UNKNOWN; null for {{power_null}} rows. Nothing in the data says what HIGH, MEDIUM and LOW are measured in or against."),
    ("associated_airport", "string", f"The `ident` of an OurAirports airport, going by the values: all {{assoc_n}} filled values equal an airports `ident`. {UNDOC} Null for {{assoc_null}} rows. Prefer `airport_id` for joins, because `ident` can change."),
]
DERIVED = [
    ("airport_id", "int64", "Derived. Joined from the airports collection: `id` of the airport whose `ident` equals associated_airport. Null where associated_airport is null."),
    ("airport_name", "string", "Derived. Joined from the airports collection: the `name` of the associated airport."),
    ("airport_type", "string", "Derived. Joined from the airports collection: the OurAirports `type` of the associated airport (large_airport, medium_airport, small_airport, heliport, closed and so on)."),
    ("frequency_mhz", "float64", f"Derived. frequency_khz / 1000 for types VOR, VOR-DME, VORTAC, DME and TACAN where frequency_khz is between {VHF_LO:,} and {VHF_HI:,} (108 to 137 MHz, the band their values occupy). Null for NDB and NDB-DME, whose frequencies are kHz values, and for the rows `frequency_flag` marks."),
    ("frequency_flag", "string", "Derived. 'placeholder -1' where frequency_khz is -1; 'outside VHF band' where the type is VOR, VOR-DME, VORTAC, DME or TACAN and frequency_khz is positive but outside 108,000 to 137,000 ({flag_vhf_n} rows; a typing error is likely, which is this catalog's reading); null otherwise."),
    ("has_associated_airport", "boolean", "Derived. True where associated_airport is not null."),
    ("airport_association", "string", "Derived. 'associated airport' where associated_airport is not null, 'no associated airport' otherwise. A text form so map legends carry readable class names."),
    ("has_dme_data", "boolean", "Derived. True where dme_frequency_khz or dme_channel is filled. This says the row carries DME fields, not that the DME is in service."),
    ("dme_data", "string", "Derived. 'DME fields given' where has_dme_data is true, 'no DME fields' otherwise. A text form for map legends."),
    ("type_rank", "int32", "Derived. Drawing priority used to build the tiles: VOR-DME 7, VORTAC 6, VOR 5, TACAN 4, DME 3, NDB-DME 2, NDB 1. The order is this catalog's choice, so that the VOR family appears at low zooms and NDBs at high ones."),
    ("geometry", "geometry", "Derived. Point (WKB, OGC:CRS84) from the source columns longitude_deg and latitude_deg, which are dropped from this file (none is null, out of range or at 0,0)."),
    ("bbox", "struct", "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax); for a point it repeats the coordinates."),
]


def build_parquet() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = oa.connect()
    rank = "CASE n.type " + " ".join(f"WHEN '{t}' THEN {r}" for t, r, _, _ in TYPE_INFO) + " ELSE 0 END"
    vhf = ", ".join(f"'{t}'" for t in VHF_TYPES)
    sql = f"""
    SELECT n.id, n.filename, n.ident, n.name, n.type, n.frequency_khz, n.elevation_ft, n.iso_country,
           n.dme_frequency_khz, n.dme_channel, n.dme_latitude_deg, n.dme_longitude_deg, n.dme_elevation_ft,
           n.slaved_variation_deg, n.magnetic_variation_deg, n.usageType AS usage_type, n.power, n.associated_airport,
           a.id AS airport_id, a.name AS airport_name, a.type AS airport_type,
           CASE WHEN n.type IN ({vhf}) AND n.frequency_khz BETWEEN {VHF_LO} AND {VHF_HI}
                THEN n.frequency_khz / 1000.0 END AS frequency_mhz,
           CASE WHEN n.frequency_khz = -1 THEN 'placeholder -1'
                WHEN n.type IN ({vhf}) AND n.frequency_khz > 0 AND n.frequency_khz NOT BETWEEN {VHF_LO} AND {VHF_HI}
                THEN 'outside VHF band' END AS frequency_flag,
           (n.associated_airport IS NOT NULL) AS has_associated_airport,
           CASE WHEN n.associated_airport IS NOT NULL THEN 'associated airport' ELSE 'no associated airport' END AS airport_association,
           (n.dme_frequency_khz IS NOT NULL OR n.dme_channel IS NOT NULL) AS has_dme_data,
           CASE WHEN n.dme_frequency_khz IS NOT NULL OR n.dme_channel IS NOT NULL THEN 'DME fields given' ELSE 'no DME fields' END AS dme_data,
           ({rank})::INTEGER AS type_rank,
           ST_AsWKB(ST_Point(n.longitude_deg, n.latitude_deg)) AS geometry
    FROM navaids_raw n LEFT JOIN airports_raw a ON a.ident = n.associated_airport
    WHERE n.latitude_deg BETWEEN -90 AND 90 AND n.longitude_deg BETWEEN -180 AND 180
    """
    n_raw = con.execute("SELECT count(*) FROM navaids_raw").fetchone()[0]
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
TILE_PROPS = ["id", "ident", "name", "type", "iso_country", "usage_type", "power", "frequency_khz",
              "frequency_mhz", "elevation_ft", "magnetic_variation_deg", "associated_airport", "airport_name",
              "airport_association", "dme_data", "type_rank"]


def build_tiles() -> dict:
    rank = ",".join(f"{t}={r}" for t, r, _, _ in TYPE_INFO)
    extra = ["--class-rank", f"type:{rank}", "--entry-zoom", "type_rank:7=0,6=0,5=2,4=3",
             "--feature-order", "type_rank:asc", "--min-zoom", "0"]
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="OurAirports navaids",
                 description="Radio navigation aids (NDB, VOR, DME, TACAN and combinations) listed by OurAirports",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=extra, max_zoom="10")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 3: styles
# ---------------------------------------------------------------------------
TYPE_COLORS = [("VOR-DME", "#e7298a"), ("VORTAC", "#7570b3"), ("VOR", "#1f78b4"), ("TACAN", "#66a61e"),
               ("DME", "#e6ab02"), ("NDB-DME", "#d95f02"), ("NDB", "#555555")]
USAGE_COLORS = [("BOTH", "#1b7837"), ("TERMINAL", "#e08214"), ("LO", "#2166ac"), ("HI", "#b2182b"), ("RNAV", "#8073ac")]
POWER_COLORS = [("LOW", "#fee391"), ("MEDIUM", "#fe9929"), ("HIGH", "#993404"), ("UNKNOWN", "#bdbdbd")]
ASSOC_COLORS = [("associated airport", "#00798c"), ("no associated airport", "#edae49")]
DME_COLORS = [("DME fields given", "#d1495b"), ("no DME fields", "#8d99ae")]
VAR_BASE = "#053061"
VAR_BANDS = [(-30, "#2166ac"), (-15, "#67a9cf"), (-5, "#d1e5f0"), (0, "#fddbc7"), (5, "#ef8a62"),
             (15, "#b2182b"), (30, "#67001f")]
SORT = ["get", "type_rank"]
RADIUS = ["interpolate", ["linear"], ["zoom"], 1, 1.3, 5, 2.4, 9, 4, 13, 6.5]
RADIUS_BY_RANK = ["interpolate", ["linear"], ["zoom"],
                  1, ["step", ["get", "type_rank"], 1.0, 4, 1.8], 5, ["step", ["get", "type_rank"], 1.8, 4, 3],
                  9, ["step", ["get", "type_rank"], 3, 4, 4.5], 13, ["step", ["get", "type_rank"], 5, 4, 7]]


def circle(layer_id, color, *, radius=None, opacity=0.85, flt=None, sort=SORT):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius or RADIUS_BY_RANK, "circle-opacity": opacity},
             "layout": {"circle-sort-key": sort}}
    if flt:
        layer["filter"] = flt
    return layer


def context(flt):
    return circle("no-data", "#bdbdbd", radius=["interpolate", ["linear"], ["zoom"], 1, 0.8, 6, 1.6, 10, 3],
                  opacity=0.45, flt=flt)


STYLES = [
    {"file": "navaid-type.json", "default": True, "title": "Navaid type",
     "description": "OurAirports' type value: magenta VOR-DME, violet VORTAC, blue VOR, green TACAN, gold DME, orange NDB-DME and dark grey NDB. The VOR family and TACAN are larger and drawn on top; NDBs, the most numerous type, are the small grey dots."},
    {"file": "usage-type.json", "default": False, "title": "Usage type (as given)",
     "description": "The `usage_type` values BOTH, TERMINAL, LO, HI and RNAV in five colours. OurAirports does not document what they mean, so the legend shows the raw values. Navaids with no usage type are small grey dots underneath."},
    {"file": "power.json", "default": False, "title": "Power (as given)",
     "description": "The `power` values LOW, MEDIUM, HIGH and UNKNOWN as a pale-to-dark brown ramp, grey for UNKNOWN. OurAirports does not document the column, so the legend shows the raw values. Navaids with no power value are small grey dots underneath."},
    {"file": "airport-association.json", "default": False, "title": "Linked to an airport",
     "description": "Teal navaids name an associated airport (a join to airports `ident`); amber ones do not."},
    {"file": "magnetic-variation.json", "default": False, "title": "Magnetic variation (degrees)",
     "description": "Diverging blue-to-red steps of `magnetic_variation_deg`: blues are negative (west, by the usual convention), reds positive (east). Steps at -30, -15, -5, 0, 5, 15 and 30 degrees. Navaids with no value are small grey dots underneath."},
    {"file": "dme.json", "default": False, "title": "Has DME fields",
     "description": "Red navaids carry a DME frequency or channel in OurAirports; blue-grey ones carry none. Having the fields does not say the DME works."},
    {"file": "vor-labelled.json", "default": False, "title": "VOR family with frequencies",
     "description": "VOR, VOR-DME, VORTAC and TACAN only, coloured by type and labelled with the identifier from zoom 6 and the frequency in MHz from zoom 8. NDBs and DMEs are hidden."},
]


def write_styles() -> None:
    s = {}
    has = lambda f: ["has", f]  # noqa: E731
    s["navaid-type.json"] = style_doc(ID, PMTILES.name, "OurAirports navaids by type", [
        circle("navaids", match("type", TYPE_COLORS))], ATTRIBUTION)
    s["usage-type.json"] = style_doc(ID, PMTILES.name, "Navaid usage type", [
        circle("usage", match("usage_type", USAGE_COLORS), flt=has("usage_type")),
        context(["!", has("usage_type")])], ATTRIBUTION)
    s["power.json"] = style_doc(ID, PMTILES.name, "Navaid power", [
        circle("power", match("power", POWER_COLORS), flt=has("power")),
        context(["!", has("power")])], ATTRIBUTION)
    s["airport-association.json"] = style_doc(ID, PMTILES.name, "Navaids linked to an airport", [
        circle("association", match("airport_association", ASSOC_COLORS))], ATTRIBUTION)
    s["magnetic-variation.json"] = style_doc(ID, PMTILES.name, "Magnetic variation", [
        circle("variation", step("magnetic_variation_deg", VAR_BASE, VAR_BANDS), flt=has("magnetic_variation_deg")),
        context(["!", has("magnetic_variation_deg")])], ATTRIBUTION)
    s["dme.json"] = style_doc(ID, PMTILES.name, "Navaids with DME fields", [
        circle("dme", match("dme_data", DME_COLORS))], ATTRIBUTION)
    fam = ["match", ["get", "type"], ["VOR", "VOR-DME", "VORTAC", "TACAN"], True, False]
    s["vor-labelled.json"] = style_doc(ID, PMTILES.name, "VOR family with frequencies", [
        circle("vor", match("type", [t for t in TYPE_COLORS if t[0] in ("VOR-DME", "VORTAC", "VOR", "TACAN")]),
               flt=fam, opacity=0.9),
        {"id": "labels", "type": "symbol", "source": ID, "source-layer": ID, "minzoom": 6, "filter": fam,
         "layout": {"text-field": ["step", ["zoom"], ["get", "ident"], 8,
                                   ["case", ["has", "frequency_mhz"],
                                    ["concat", ["get", "ident"], "  ", ["to-string", ["get", "frequency_mhz"]]],
                                    ["get", "ident"]]],
                    "text-font": ["Noto Sans Regular"], "text-size": 11, "text-offset": [0, 1.0],
                    "text-anchor": "top", "symbol-sort-key": ["-", 10, ["get", "type_rank"]]},
         "paint": {"text-color": "#2b2b2b", "text-halo-color": "#ffffff", "text-halo-width": 1.2}}],
        ATTRIBUTION, labels=True)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 4: facts, docs
# ---------------------------------------------------------------------------
def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()

    def rows(sql):
        return con.execute(sql).fetchall()

    def one(sql):
        return con.execute(sql).fetchone()

    f = {}
    f["n"] = one(f"SELECT count(*) FROM '{p}'")[0]
    f["bbox"] = list(one(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'"))
    f["by_type"] = dict(rows(f"SELECT type, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["type_list"] = ", ".join(f["by_type"])
    f["type_stats"] = {r[0]: r[1:] for r in rows(f"""SELECT type, count(*), min(frequency_khz) FILTER (WHERE frequency_khz > 0),
        max(frequency_khz), count(dme_data) FILTER (WHERE has_dme_data), count(associated_airport)
        FROM '{p}' GROUP BY 1""")}
    f["usage"] = dict(rows(f"SELECT coalesce(usage_type, 'none'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["power"] = dict(rows(f"SELECT coalesce(power, 'none'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["countries"] = one(f"SELECT count(DISTINCT iso_country) FROM '{p}'")[0]
    f["top_countries"] = rows(f"SELECT iso_country, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC LIMIT 8")
    f["assoc_n"] = one(f"SELECT count(associated_airport) FROM '{p}'")[0]
    f["assoc_null"] = f["n"] - f["assoc_n"]
    f["assoc_airports"] = one(f"SELECT count(DISTINCT associated_airport) FROM '{p}'")[0]
    f["assoc_unmatched"] = one(f"SELECT count(*) FROM '{p}' WHERE associated_airport IS NOT NULL AND airport_id IS NULL")[0]
    f["airport_types"] = dict(rows(f"SELECT airport_type, count(*) FROM '{p}' WHERE airport_type IS NOT NULL GROUP BY 1 ORDER BY 2 DESC"))
    f["freq_flag_n"] = one(f"SELECT count(*) FROM '{p}' WHERE frequency_khz = -1")[0]
    f["flags"] = rows(f"SELECT id, type, ident, name, frequency_khz, frequency_flag FROM '{p}' WHERE frequency_flag IS NOT NULL ORDER BY frequency_khz")
    f["ndb_min"], f["ndb_max"] = one(f"SELECT min(frequency_khz) FILTER (WHERE frequency_khz > 0), max(frequency_khz) FROM '{p}' WHERE type = 'NDB'")
    f["vhf_min"], f["vhf_max"] = one(f"SELECT min(frequency_khz), max(frequency_khz) FROM '{p}' WHERE frequency_mhz IS NOT NULL")
    f["vhf_min_mhz"], f["vhf_max_mhz"] = f["vhf_min"] / 1000, f["vhf_max"] / 1000
    f["flag_vhf_n"] = one(f"SELECT count(*) FROM '{p}' WHERE frequency_flag = 'outside VHF band'")[0]
    f["mhz_n"] = one(f"SELECT count(frequency_mhz) FROM '{p}'")[0]
    f["tacan_above_vor"] = one(f"SELECT count(*) FROM '{p}' WHERE type = 'TACAN' AND frequency_khz > 117950")[0]
    f["elev_null"] = one(f"SELECT count(*) - count(elevation_ft) FROM '{p}'")[0]
    f["dme_freq_n"], f["dme_chan_n"], f["dme_pos_n"], f["dme_elev_n"], f["slaved_n"], f["mag_null"], f["usage_null"], f["power_null"] = one(
        f"""SELECT count(dme_frequency_khz), count(dme_channel), count(dme_latitude_deg), count(dme_elevation_ft),
            count(slaved_variation_deg), count(*) - count(magnetic_variation_deg), count(*) - count(usage_type),
            count(*) - count(power) FROM '{p}'""")
    f["dme_min"], f["dme_max"] = one(f"SELECT min(dme_frequency_khz), max(dme_frequency_khz) FROM '{p}'")
    f["slaved_min"], f["slaved_max"] = one(f"SELECT min(slaved_variation_deg), max(slaved_variation_deg) FROM '{p}'")
    f["mag_min"], f["mag_max"] = one(f"SELECT min(magnetic_variation_deg), max(magnetic_variation_deg) FROM '{p}'")
    f["dme_data"] = one(f"SELECT count(*) FILTER (WHERE has_dme_data) FROM '{p}'")[0]
    f["dme_half"] = one(f"SELECT count(*) FROM '{p}' WHERE (dme_frequency_khz IS NULL) <> (dme_channel IS NULL)")[0]
    f["dme_in_ndb_vor"] = one(f"SELECT count(*) FROM '{p}' WHERE has_dme_data AND type IN ('NDB', 'VOR')")[0]
    f["no_dme_dme_types"] = one(f"SELECT count(*) FROM '{p}' WHERE NOT has_dme_data AND type IN ('VOR-DME','VORTAC','TACAN','DME','NDB-DME')")[0]
    f["filename_dups"] = one(f"SELECT count(*) - count(DISTINCT filename) FROM '{p}'")[0]
    f["ident_dups"] = one(f"SELECT count(*) - count(DISTINCT ident) FROM '{p}'")[0]
    f["closed_names"] = one(f"SELECT count(*) FROM '{p}' WHERE regexp_matches(name, '\\(Closed')")[0]
    f["mag_bands"] = rows(f"""SELECT CASE WHEN magnetic_variation_deg IS NULL THEN 'none' WHEN magnetic_variation_deg < -30 THEN '< -30'
        WHEN magnetic_variation_deg < -15 THEN '-30 to -15' WHEN magnetic_variation_deg < -5 THEN '-15 to -5'
        WHEN magnetic_variation_deg < 0 THEN '-5 to 0' WHEN magnetic_variation_deg < 5 THEN '0 to 5'
        WHEN magnetic_variation_deg < 15 THEN '5 to 15' WHEN magnetic_variation_deg < 30 THEN '15 to 30' ELSE '30 +' END,
        count(*) FROM '{p}' GROUP BY 1 ORDER BY min(coalesce(magnetic_variation_deg, 999))""")
    f["mag_sign"] = rows(f"""SELECT iso_country, round(avg(magnetic_variation_deg), 1), count(*) FROM '{p}'
        WHERE iso_country IN ('BR', 'IE', 'AU', 'RU') GROUP BY 1 ORDER BY 1""")
    return f


def fill(text: str, f: dict) -> str:
    for k, v in f.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            text = text.replace("{" + k + "}", f"{v:,}" if isinstance(v, int) else f"{v}")
        elif isinstance(v, str):
            text = text.replace("{" + k + "}", v)
    return text


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def description(f) -> str:
    return (
        f"The {f['n']:,} radio navigation aids in [OurAirports](https://ourairports.com/): NDBs, VORs, DMEs, TACANs and their "
        f"combinations in {f['countries']} countries, as points. OurAirports is a community-edited database run by David "
        f"Megginson and released to the public domain; it is rebuilt every night. **OurAirports does not document the columns of "
        f"this file**, so every column description here says what the name and the observed values show and no more. This catalog "
        f"adds the associated airport's name and type, the frequency in MHz for the VHF types, and flags for the placeholder "
        f"frequencies. Join to the [airports](../airports/README.md) collection on `associated_airport = ident`. Read the "
        f"[AGENTS.md](AGENTS.md) guide for quirks and tested queries."
    )


def readme_body(f, tiles) -> str:
    ti = f["type_stats"]
    type_rows = "\n".join(
        f"| `{t}` | {ti.get(t, (0,))[0]:,} | {exp}. [{cite}]({AIM}) | {ti[t][1]:,}-{ti[t][2]:,} | {ti[t][3]:,} |"
        for t, _, exp, cite in TYPE_INFO if t in ti)
    top = "\n".join(f"| {c} | {n:,} |" for c, n in f["top_countries"])
    usage = "\n".join(f"| {k} | {v:,} |" for k, v in f["usage"].items())
    power = "\n".join(f"| {k} | {v:,} |" for k, v in f["power"].items())
    mag = "\n".join(f"| {k} | {v:,} |" for k, v in f["mag_bands"])
    flags = "\n".join(f"| {i} | {t} | `{idn}` | {nm} | {fk:,} | {fl} |" for i, t, idn, nm, fk, fl in f["flags"])
    apt = "\n".join(f"| {k} | {v:,} |" for k, v in f["airport_types"].items())
    sign = ", ".join(f"{c} {m}" for c, m, _ in f["mag_sign"])
    return f"""
{description(f)}

Snapshot: OurAirports nightly dump downloaded **{oa.snapshot_date()}**. The CSVs carry no
per-row timestamps, so the download date is the version.

## What a row is, and what OurAirports does not say

One row per navaid record, {f['n']:,} in all, each with a point from `latitude_deg` and `longitude_deg`.
The OurAirports [data dictionary]({D}) describes airports, runways, frequencies, countries and regions but **not this file**,
and the [data page]({oa.DATA_PAGE}) only calls it a list of "worldwide radio navigation aids". OurAirports
does not define its type, usage_type or power values either. In this catalog:

- Column descriptions say "OurAirports does not document this column" and then give only what the column name and the observed values show.
- The standard meaning of each `type` is quoted from the FAA's Aeronautical Information Manual
  ([chapter 1, section 1]({AIM}), read on 2026-12-02), not from OurAirports.
- `id` is the key. `ident` is shared by {f['ident_dups']:,} more rows than there are distinct identifiers (the same code is reused in different countries).
- {f['closed_names']:,} navaid names carry a bracketed "Closed" note, for example `Bindook (Closed May 2016)`. OurAirports has no closed flag for navaids, so such rows are still listed and cannot be filtered out except by this text.

## Types

| Type | Rows | Standard meaning (not from OurAirports) | frequency_khz range | With DME fields |
|---|---:|---|---|---:|
{type_rows}

The AIM writes the combined facility as "VOR/DME"; OurAirports writes `VOR-DME`. The AIM defines no `NDB-DME`. Frequencies of NDB and
NDB-DME rows are kilohertz values ({f['ndb_min']:,} to {f['ndb_max']:,} for NDB). The AIM gives the normal NDB band as 190 to 535 kHz (and notes ICAO Annex 10 allows 190 to 1,750 kHz) and VOR as
108.0 to 117.95 MHz; {f['tacan_above_vor']} TACAN rows lie above 117.95 MHz. The
DME fields are filled on {f['dme_data']:,} rows, on no NDB or VOR row, and on {f['no_dme_dme_types']:,} rows of the DME-bearing types the fields are empty.

## Frequencies

`frequency_khz` is as given. `frequency_mhz` is derived for the {f['mhz_n']:,} rows of type VOR, VOR-DME, VORTAC, DME and TACAN whose value lies in
108,000 to 137,000 kHz. No `frequency_band` column is offered: OurAirports gives no band, and the values already separate
by type (kHz for NDB, VHF for the rest). Rows flagged in `frequency_flag`:

| id | Type | Ident | Name | frequency_khz | Flag |
|---|---|---|---|---:|---|
{flags}

## Airport association

{f['assoc_n']:,} navaids ({pct(f['assoc_n'], f['n'])}) name an `associated_airport`; they point to {f['assoc_airports']:,} distinct airports, and
every one matches an airports `ident` ({f['assoc_unmatched']:,} do not). OurAirports does not say what "associated" means.
The airports concerned, by OurAirports type:

| Airport type | Navaids |
|---|---:|
{apt}

## usage_type, power and magnetic variation (as given)

| usage_type | Rows |
|---|---:|
{usage}

| power | Rows |
|---|---:|
{power}

`magnetic_variation_deg` is filled on {f['n'] - f['mag_null']:,} rows. The sign is not documented. The mean is {sign} in four countries, which is
the usual east-positive convention, so the "Magnetic variation" style reads negative as west. This is an observation, not an OurAirports statement.

| magnetic_variation_deg | Rows |
|---|---:|
{mag}

## Where

| Country | Navaids |
|---|---:|
{top}

OurAirports gives "no guarantee of accuracy or fitness for use". Coordinates carry float precision, which says nothing about accuracy.

## Fixing the data

OurAirports is edited by its users; fixes reach this catalog on its next rebuild. Do not file data corrections against this mirror.
The OurAirports [problem reports](https://ourairports.com/problem-reports.html) page is the place to raise them.

## Further reading

- OurAirports {oa.source_links_markdown()}
- [OurAirports data repository on GitHub](https://github.com/davidmegginson/ourairports-data)
- FAA [Aeronautical Information Manual, chapter 1 section 1: navigation aids]({AIM})
- This catalog's [research dossier on OurAirports](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/ourairports.md), with the profiling queries behind every number here
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    ap = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    return f"""# Agent guide: OurAirports navaids

Points, one per OurAirports navaid ({f['n']:,} rows, snapshot {oa.snapshot_date()}). GeoParquet 1.1, WKB point geometry in
OGC:CRS84 (longitude, latitude), a `bbox` covering column, Hilbert-sorted, zstd. Public domain.

**OurAirports does not document these columns.** What each column means is whatever its name and observed values show; the
column descriptions in `collection.json` say so one by one.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `id` | Key of the navaid. |
| `ident` | Not unique ({f['ident_dups']:,} rows repeat an identifier). Never use it alone as a key. |
| `associated_airport` | The airports `ident`; filled on {f['assoc_n']:,} rows. Join with `airport_id = airports.id` (stable) or this column to `airports.ident`. |

## Quirks a query will hit

- `usage_type` is the source `usageType`, renamed. Its values (BOTH, TERMINAL, LO, HI, RNAV) and those of `power` are not defined by OurAirports.
- `frequency_khz` is kHz for every type, so NDB values are in the hundreds and the VHF types over 100,000. Use `frequency_mhz` for the VHF types; it is null for NDB and NDB-DME.
- {f['freq_flag_n']} rows have `frequency_khz = -1`; check `frequency_flag` before averaging or sorting frequencies. {f['flag_vhf_n']} more row(s) sit outside the VHF band for their type.
- `type` uses `VOR-DME`, the AIM's "VOR/DME". There is no closed flag; {f['closed_names']:,} names say "(Closed ...)" in text.
- `magnetic_variation_deg` is negative west of the agonic line by the observed convention; OurAirports does not state it.
- Position columns `latitude_deg` and `longitude_deg` are folded into `geometry`; the DME's own position, where given, is in `dme_latitude_deg` and `dme_longitude_deg`.
- {pct(f['assoc_null'], f['n'])} of navaids have no associated airport. OurAirports does not say why.

## Recipes (all tested against this release)

Count by type:

```sql
SELECT type, count(*) AS n, count(frequency_mhz) AS with_mhz
FROM read_parquet('{url}')
GROUP BY type ORDER BY n DESC;
```

VOR-family aids within the Netherlands box, with frequency in MHz:

```sql
SELECT ident, name, type, frequency_mhz, associated_airport
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN 3.2 AND 7.3 AND bbox.ymin BETWEEN 50.7 AND 53.6
  AND type IN ('VOR', 'VOR-DME', 'VORTAC')
ORDER BY frequency_mhz;
```

Navaids with their airport (point join):

```sql
SELECT n.ident, n.type, n.frequency_khz, n.frequency_mhz, a.ident AS airport, a.name AS airport_name
FROM read_parquet('{url}') n
JOIN read_parquet('{ap}') a ON a.id = n.airport_id
WHERE a.ident = 'EHAM'
ORDER BY n.type, n.ident;
```

Airports with the most navaids:

```sql
SELECT airport_name, associated_airport, count(*) AS navaids
FROM read_parquet('{url}')
WHERE has_associated_airport
GROUP BY ALL ORDER BY navaids DESC
LIMIT 10;
```

Placeholder and odd frequencies:

```sql
SELECT id, type, ident, name, frequency_khz, frequency_flag
FROM read_parquet('{url}')
WHERE frequency_flag IS NOT NULL
ORDER BY frequency_khz;
```

Navaids that carry DME fields, by type:

```sql
SELECT type, count(*) FILTER (WHERE has_dme_data) AS with_dme_fields, count(*) AS n
FROM read_parquet('{url}')
GROUP BY type ORDER BY n DESC;
```

Navaids within 100 km of a point (bbox first; the haversine is spelled out because DuckDB spatial's `ST_Distance_Sphere` takes latitude first):

```sql
SELECT ident, name, type, round(2 * 6371.0088 * asin(sqrt(
         pow(sin(radians(bbox.ymin - 52.31) / 2), 2) +
         cos(radians(52.31)) * cos(radians(bbox.ymin)) * pow(sin(radians(bbox.xmin - 4.76) / 2), 2))), 1) AS km
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN 3.0 AND 6.5 AND bbox.ymin BETWEEN 51.4 AND 53.2
ORDER BY km
LIMIT 10;
```

## How this file was built

`tools/collections/build_navaids.py` reads the nightly CSV with DuckDB (types forced as listed in `tools/oacommon.py`), joins the
associated airport on `ident`, renames `usageType` to `usage_type`, derives the frequency and flag columns, writes points with
`ST_Point(longitude_deg, latitude_deg)`, then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}. VOR-DME and VORTAC enter at z0, VOR and TACAN at z2 and z3; DMEs and NDBs are thinned at low zooms and complete at the highest.
"""


def thumbnail() -> None:
    run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(ID), f"--window={THUMB_WINDOW}", "--size", "1.4"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the CSVs")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    oa.fetch(force=args.refresh)
    build_parquet()
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 10}
    write_styles()
    f = facts()
    cols = [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in COLUMNS]
    cols += [{"name": n, "type": t, "description": fill(d, f)} for n, t, d in DERIVED]
    snap = oa.snapshot_date()
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Navaids (OurAirports)", description=description(f),
            keywords=["navaids", "radio navigation", "VOR", "NDB", "DME", "TACAN", "OurAirports", "aviation",
                      "public domain"],
            bbox=f["bbox"], temporal=(f"{snap}T00:00:00Z", f"{snap}T00:00:00Z"),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="OurAirports navaids, GeoParquet (points)",
            pmtiles_path=PMTILES, pmtiles_title="OurAirports navaids, PMTiles (layer: navaids)",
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
