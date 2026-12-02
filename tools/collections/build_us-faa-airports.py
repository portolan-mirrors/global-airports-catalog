#!/usr/bin/env python3
"""Build the `national/us-faa-airports` collection end to end.

    python tools/collections/build_us-faa-airports.py [--refresh] [--skip-tiles]

Downloads the FAA NASR APT CSV bundle for the registry's cycle, the NPIAS
2025-2029 Appendix A workbook and the FAA CY2025 enplanement workbook, and writes:

  staging/publish/national/us-faa-airports/us-faa-airports.parquet   GeoParquet 1.1
  staging/publish/national/us-faa-airports/us-faa-airports.pmtiles   tylertoo tiles
  catalog/national/us-faa-airports/{collection.json,README.md,AGENTS.md}
  catalog/national/us-faa-airports/styles/*.json

Every number quoted in the docs is computed here at build time. Facts about
the source are cited from docs/research/us-faa.md and from the data layout
PDF inside the APT CSV bundle.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import warnings
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from aircommon import (  # noqa: E402
    PUBLIC_BASE, PUBLISH, BIN, browser_url, catalog_dir, coll_path, download, entry, gpio_sort,
    log as _log, match, publish_dir, run, source_dir, step, style_doc, tmp_dir, tylertoo,
    write_collection, write_readme, write_style_files,
)
import oacommon as oa  # noqa: E402

ID = "us-faa-airports"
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
NPIAS_URL = ("https://www.faa.gov/sites/faa.gov/files/airports/planning_capacity/npias/current/"
             "ARP-NPIAS-2025-2029-AppendixA.xlsx")
ENPL_URL = ("https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger/"
            "arp-cy2025-all-enplanements.xlsx")
NPIAS_PAGE = "https://www.faa.gov/airports/planning_capacity/npias/current"
ENPL_PAGE = "https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger"
LAYOUT = "FAA NASR APT DATA LAYOUT.pdf in the APT CSV bundle"
SRCNOTE = f"Source: {LAYOUT}."


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Code lists, transcribed from APT DATA LAYOUT.pdf (APT_BASE section)
# ---------------------------------------------------------------------------
SITE_TYPE = {"A": "Airport", "B": "Balloonport", "C": "Seaplane base", "G": "Gliderport",
             "H": "Heliport", "U": "Ultralight flightpark"}
OWNERSHIP = {"PU": "Publicly owned", "PR": "Privately owned", "MA": "Air Force owned",
             "MN": "Navy owned", "MR": "Army owned", "CG": "Coast Guard owned"}
USE = {"PU": "Open to the public", "PR": "Private"}
STATUS = {"O": "Operational", "CI": "Closed indefinitely", "CP": "Closed permanently"}
REGION = {"AAL": "Alaska", "ACE": "Central", "AEA": "Eastern", "AGL": "Great Lakes",
          "ANE": "New England", "ANM": "Northwest Mountain", "ASO": "Southern",
          "ASW": "Southwest", "AWP": "Western-Pacific"}
TOWER = {"ATCT": "Air traffic control tower",
         "NON-ATCT": "No air traffic control tower on the airport",
         "ATCT-A/C": "Control tower plus approach control",
         "ATCT-RAPCON": "Control tower plus radar approach control (Air Force operates the tower, FAA the approach control)",
         "ATCT-RATCF": "Control tower plus radar approach control (Navy operates the tower, FAA the approach control)",
         "ATCT-TRACON": "Control tower plus terminal radar approach control",
         "TRACON": "Terminal radar approach control"}
CARRIER = {"S": "Receives scheduled air carrier service", "U": "Does not receive scheduled air carrier service"}
AIRSPACE = {"CONDL": "Conditional", "NOT ANALYZED": "Not analyzed", "NO OBJECTION": "No objection",
            "OBJECTIONABLE": "Objectionable"}
NASP = {"N": "National Plan of Integrated Airport Systems (NPIAS)",
        "B": "Installation of navigational facilities on privately owned airports under F&E program",
        "G": "Grant agreements under FAAP/ADAP/AIP",
        "H": "Compliance with accessibility to the handicapped",
        "P": "Surplus property agreement under Public Law 289",
        "R": "Surplus property agreement under Regulation 16-WAA",
        "S": "Conveyance under Section 16, Federal Airport Act of 1946 or Section 23, Airport and Airway Development Act of 1970",
        "V": "Advance planning agreement under FAAP",
        "X": "Obligations assumed by transfer",
        "Y": "Assurances pursuant to Title VI, Civil Rights Act of 1964",
        "Z": "Conveyance under Section 303(c), Federal Aviation Act of 1958",
        "1": "Grant agreement has expired; agreement remains in effect as long as the facility is public use",
        "2": "Section 303(c) authority has expired; agreement remains in effect as long as the facility is public use",
        "3": "AP-4 agreement under DLAND or DCLA has expired"}
FUEL = {"100": "Grade 100 gasoline", "100LL": "100LL gasoline (low lead)", "100R": "Unleaded Grade 100 gasoline",
        "A": "Jet A kerosene, without FS-II, freeze point minus 40 C",
        "A+": "Jet A kerosene, with FS-II, freeze point minus 40 C",
        "A++": "Jet A kerosene, with FS-II, CI/LI, SDA, freeze point minus 40 C",
        "A++10": "Jet A kerosene as A++ with +100 thermal stability additive",
        "A++100": "Jet A kerosene as A++ with +100 thermal stability additive",
        "A1": "Jet A-1 kerosene, without FS-II, freeze point minus 47 C",
        "A1+": "Jet A-1 kerosene, with FS-II, freeze point minus 47 C",
        "G100UL": "Unleaded Grade 100 gasoline", "G100": "Unleaded Grade 100 gasoline",
        "H": "Hydrogen", "J5": "JP-5 military kerosene with FS-II, freeze point minus 46 C",
        "JP5": "JP-5 military kerosene with FS-II, freeze point minus 46 C",
        "J8": "JP-8 military Jet A-1 kerosene with FS-II, CI/LI, SDA", "JP8": "JP-8 military Jet A-1 kerosene with FS-II, CI/LI, SDA",
        "J8+10": "JP-8 with +100 thermal stability additive", "J8+100": "JP-8 with +100 thermal stability additive",
        "J": "Jet fuel, type unknown", "MOGAS": "Automobile gasoline used as aircraft fuel",
        "UL91": "Unleaded Grade 91 gasoline", "UL94": "Unleaded Grade 94 gasoline",
        "UL100": "Unleaded Grade 100 gasoline"}
NPIAS_SVC = {"P": "Commercial service, primary", "CS": "Commercial service, nonprimary",
             "R": "Reliever", "GA": "General aviation"}
NPIAS_HUB = {"L": "Large hub", "M": "Medium hub", "S": "Small hub", "N": "Nonhub"}


def decode(col: str, mapping: dict) -> str:
    whens = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in mapping.items())
    return f"CASE {col} {whens} END"


def nasp_desc(v):
    if v is None:
        return None
    if v.strip().upper() == "NONE":
        return "No grant agreement exists"
    toks = re.findall(r"[A-Z0-9]", v.upper())
    return "; ".join(NASP.get(t, t) for t in toks)


def fuel_desc(v):
    if v is None:
        return None
    return "; ".join(FUEL.get(t.strip(), t.strip()) for t in v.split(","))


# ---------------------------------------------------------------------------
# Downloads
# ---------------------------------------------------------------------------
def fetch_sources(force=False) -> dict:
    zpath = download(APT_ZIP_URL, SRC / APT_ZIP_NAME, force=force)
    apt_dir = SRC / f"apt_{CYCLE.isoformat()}"
    if force or not (apt_dir / "APT_BASE.csv").exists():
        apt_dir.mkdir(exist_ok=True)
        with zipfile.ZipFile(zpath) as z:
            # APT_CON.csv holds personal contacts: never extract it.
            for n in z.namelist():
                if n.startswith("APT_CON") or "/" in n:
                    continue
                z.extract(n, apt_dir)
    npias = download(NPIAS_URL, SRC / "ARP-NPIAS-2025-2029-AppendixA.xlsx", force=force)
    enpl = download(ENPL_URL, SRC / "arp-cy2025-all-enplanements.xlsx", force=force)
    return {"apt_dir": apt_dir, "zip": zpath, "npias": npias, "enpl": enpl}


def load_xlsx_tables(npias_path: Path, enpl_path: Path):
    import openpyxl
    import pandas as pd
    warnings.simplefilter("ignore")
    ws = openpyxl.load_workbook(npias_path, read_only=True, data_only=True)["All NPIAS Airports"]
    rows = [r for i, r in enumerate(ws.iter_rows(values_only=True)) if i > 0 and r[3]]
    npias = pd.DataFrame({
        "locid": [str(r[3]).strip() for r in rows],
        "ownership": [r[4] or None for r in rows],
        "svc_lvl": [r[5] or None for r in rows],
        "hub": [r[6] or None for r in rows],
        "role": [r[7] or None for r in rows],
        "enplaned_cy23": [r[8] for r in rows],
        "based_aircraft": [r[9] for r in rows]})
    wb = openpyxl.load_workbook(enpl_path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    # the sheet ends with six summary rows that have no Rank; real rows always do
    rows = [r for i, r in enumerate(ws.iter_rows(values_only=True)) if i > 0 and r[0] is not None and r[3]]
    enpl = pd.DataFrame({
        "locid": [str(r[3]).strip() for r in rows],
        "cy25": [r[8] for r in rows], "cy24": [r[9] for r in rows]})
    return npias, enpl


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
COLUMNS = [
    ("site_no", "string", f"FAA landing facility site number, text such as `00103.` or `23747.31` (trailing dot, leading zeros). Unique except for one value that appears twice, once for an airport and once for a heliport: the key is `site_no` plus `site_type_code`. {SRCNOTE}"),
    ("site_type_code", "string", f"Facility type code: A airport, B balloonport, C seaplane base, G gliderport, H heliport, U ultralight flightpark. {SRCNOTE}"),
    ("site_type_desc", "string", "Derived. Plain-text expansion of site_type_code."),
    ("arpt_id", "string", f"FAA location identifier (LID), 3 or 4 alphanumeric characters, for example `LAX`, `0J0`. Not the same as the ICAO code, and not IATA. Join key to NPIAS, FAA enplanements and OurAirports `local_code`. {SRCNOTE}"),
    ("icao_id", "string", f"ICAO identifier, where the FAA records one (a minority of facilities). {SRCNOTE}"),
    ("arpt_name", "string", f"Official facility name. {SRCNOTE}"),
    ("city", "string", f"Associated city. {SRCNOTE}"),
    ("state_code", "string", f"Two-letter US Postal Service code for the state or territory. Null for non-US facilities included in NASR. {SRCNOTE}"),
    ("state_name", "string", f"Associated state name. {SRCNOTE}"),
    ("county_name", "string", f"Associated county or parish name (for non-US aerodromes it may be a territory or province). {SRCNOTE}"),
    ("country_code", "string", f"Country Post Office code where the facility is located; US territories use US. {SRCNOTE}"),
    ("region_code", "string", f"FAA region code: AAL, ACE, AEA, AGL, ANE, ANM, ASO, ASW, AWP. {SRCNOTE}"),
    ("region_desc", "string", "Derived. Region name for region_code (for example AWP = Western-Pacific)."),
    ("ownership_type_code", "string", f"Ownership: PU public, PR private, MA Air Force, MN Navy, MR Army, CG Coast Guard. Independent of facility_use_code. {SRCNOTE}"),
    ("ownership_type_desc", "string", "Derived. Plain-text expansion of ownership_type_code."),
    ("facility_use_code", "string", f"Facility use: PU open to the public, PR private. A public-use facility may be privately owned and the reverse. {SRCNOTE}"),
    ("facility_use_desc", "string", "Derived. Plain-text expansion of facility_use_code."),
    ("arpt_status", "string", f"Status: O operational, CI closed indefinitely, CP closed permanently. {SRCNOTE}"),
    ("arpt_status_desc", "string", "Derived. Plain-text expansion of arpt_status."),
    ("elev", "float64", f"Airport elevation in feet above mean sea level, to a tenth of a foot. Source column `ELEV`. {SRCNOTE}"),
    ("tpa", "int32", f"Traffic pattern altitude in feet above mean sea level; null where not published. {SRCNOTE}"),
    ("acreage", "int32", f"Airport area in acres; null where not published. {SRCNOTE}"),
    ("twr_type_code", "string", f"Air traffic control tower type: ATCT, NON-ATCT (no tower), ATCT-A/C, ATCT-RAPCON, ATCT-RATCF, ATCT-TRACON, TRACON. {SRCNOTE}"),
    ("twr_type_desc", "string", "Derived. Plain-text expansion of twr_type_code."),
    ("far_139_type_code", "string", f"Airport ARFF certification under 14 CFR Part 139: class I-IV and a letter, written with a space, such as `I B`. Letters A to E are the aircraft rescue and firefighting index of a full certificate; L is a limited certificate; null is not certificated. {SRCNOTE}"),
    ("far_139_type_desc", "string", "Derived. Plain-text reading of far_139_type_code, for example 'Class I, ARFF index B (full certificate)'."),
    ("far_139_certificate", "string", "Derived. 'Full', 'Limited' or 'None', read from the letter of far_139_type_code."),
    ("far_139_class", "string", "Derived. The Part 139 class of far_139_type_code: 'I', 'II', 'III' or 'IV'; null where not certificated."),
    ("far_139_carrier_ser_code", "string", f"Part 139 carrier service code: S scheduled air carrier service, U none. Null where not certificated. {SRCNOTE}"),
    ("far_139_carrier_ser_desc", "string", "Derived. Plain-text expansion of far_139_carrier_ser_code."),
    ("nasp_code", "string", f"NPIAS/federal agreements code: one to seven single-character codes (N NPIAS, G grant agreements, and others), or NONE. {SRCNOTE}"),
    ("nasp_desc", "string", "Derived. The meaning of every character of nasp_code, joined with '; '."),
    ("in_npias_code", "boolean", "Derived. True where nasp_code contains N (the facility is flagged as part of the National Plan of Integrated Airport Systems in NASR). Compare in_npias_list, which comes from the NPIAS Appendix A workbook."),
    ("asp_anlys_dtrm_code", "string", f"Airport airspace analysis determination: CONDL, NOT ANALYZED, NO OBJECTION, OBJECTIONABLE. {SRCNOTE}"),
    ("asp_anlys_dtrm_desc", "string", "Derived. Plain-text expansion of asp_anlys_dtrm_code."),
    ("cust_flag", "boolean", f"True where the Department of Homeland Security has designated the facility an international airport of entry for Customs. Source Y/N/blank stored as true/false/null. {SRCNOTE}"),
    ("joint_use_flag", "boolean", f"True where a military/civil joint-use agreement allows civil operations at a military airport. Source Y/N/blank stored as true/false/null. {SRCNOTE}"),
    ("mil_lndg_flag", "boolean", f"True where the airport has an agreement granting landing rights to the military. Source Y/N/blank stored as true/false/null. {SRCNOTE}"),
    ("lndg_fee_flag", "boolean", f"True where a landing fee is charged to non-commercial users. Source Y/N/blank stored as true/false/null. {SRCNOTE}"),
    ("medical_use_flag", "boolean", f"True where the facility is used for medical purposes. Source Y/N/blank stored as true/false/null. {SRCNOTE}"),
    ("fuel_types", "string", f"Fuel types available for public use, comma-separated codes such as `100LL,A`. {SRCNOTE}"),
    ("fuel_types_desc", "string", "Derived. Each code of fuel_types expanded, joined with '; '. A code not in the layout's list is left as written."),
    ("arpt_psn_source", "string", "Who supplied the airport reference point position (OWNER, 3RD PARTY SURVEY, FAA-EST IMAGERY, and so on). The layout PDF names the field but gives no code list, so the values are as published. Null for a share of facilities."),
    ("position_src_date", "date", f"Date of the position source (source text YYYY/MM/DD). {SRCNOTE}"),
    ("activation_date", "string", f"Month the facility was added to the FAA airport database, text `YYYY/MM`; only given for facilities opened since 1981. {SRCNOTE}"),
    ("eff_date", "date", f"Effective date of the NASR cycle this row comes from (source text YYYY/MM/DD). {SRCNOTE}"),
    ("in_npias_list", "boolean", f"Derived. True where arpt_id appears in the NPIAS 2025-2029 Appendix A workbook ([FAA]({NPIAS_PAGE})), joined on arpt_id = LocID. False for every other facility. See the README for the match counts."),
    ("npias_svc_lvl", "string", "From NPIAS Appendix A column 'Svc Lvl (FY25)': P commercial service primary, CS commercial service nonprimary, R reliever, GA general aviation. Null where not in the list."),
    ("npias_svc_lvl_desc", "string", "Derived. Plain-text expansion of npias_svc_lvl."),
    ("npias_hub", "string", "From NPIAS Appendix A column 'Hub (FY25)': L large, M medium, S small, N nonhub; given only for primary commercial service airports. Hub class uses CY2023 enplanements."),
    ("npias_hub_desc", "string", "Derived. Plain-text expansion of npias_hub."),
    ("npias_role", "string", "From NPIAS Appendix A column 'Role (FY25)': National, Regional, Local, Basic or Unclassified; given only for nonprimary airports."),
    ("npias_category", "string", "Derived. One label per NPIAS airport for styling: 'Large hub', 'Medium hub', 'Small hub', 'Nonhub primary', 'Nonprimary commercial service', 'Reliever', then the role (National, Regional, Local, Basic, Unclassified) for general aviation airports, and 'Not in NPIAS' for everything else."),
    ("npias_enplaned_cy23", "int64", "From NPIAS Appendix A column 'Enplaned (CY23/FY25)': passenger boardings in calendar 2023, which the plan uses to set hub class."),
    ("npias_based_aircraft", "int32", "From NPIAS Appendix A column 'Based Aircraft (FY25)'."),
    ("cy2025_enplanements", "int64", f"Passenger boardings in calendar 2025, from the FAA's [CY2025 enplanement workbook]({ENPL_PAGE}) (all airports sheet), joined on arpt_id = Locid. Null for the airports the workbook does not list."),
    ("cy2024_enplanements", "int64", "Passenger boardings in calendar 2024, same workbook and join."),
    ("ourairports_id", "int64", "Derived. The `id` of the matching row in the OurAirports airports collection, or null where no row matches. Rule: (1) OurAirports local_code = arpt_id; else (2) ident = icao_id; (3) gps_code = icao_id; (4) ident = arpt_id; every rule only where the two points lie within 1 degree of each other in both axes. Duplicates are broken by rule, then not-closed, then nearest point. See ourairports_match_rule."),
    ("ourairports_ident", "string", "Derived. The `ident` of the matched OurAirports row (the key in its web URL), null where unmatched."),
    ("ourairports_match_rule", "string", "Derived. Which rule matched: 'local_code = arpt_id', 'ident = icao_id', 'gps_code = icao_id', 'ident = arpt_id'; null where unmatched."),
    ("ourairports_dist_km", "float64", "Derived. Great-circle distance in kilometres between this point and the matched OurAirports point; a large value flags a bad match or a position that one of the two sources has wrong."),
    ("tile_rank", "int32", "Derived. Drawing priority used to build the tiles: 7 large hub, 6 medium hub, 5 small hub, 4 nonhub primary, 3 any other NPIAS airport, 2 other public-use facility, 1 everything else."),
]


def build_parquet(src: dict) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = oa.connect()
    apt = src["apt_dir"].as_posix()
    raw = f"read_csv('{apt}/APT_BASE.csv', header=true, sample_size=-1, all_varchar=true)"
    cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {raw}").fetchall()]
    con.execute("CREATE OR REPLACE TEMP VIEW base AS SELECT " + ", ".join(f'"{c}" AS {c.lower()}' for c in cols)
                + f" FROM {raw}")
    npias, enpl = load_xlsx_tables(src["npias"], src["enpl"])
    con.register("npias_df", npias)
    con.register("enpl_df", enpl)
    con.execute("CREATE OR REPLACE TEMP TABLE npias AS SELECT * FROM (SELECT *, row_number() OVER (PARTITION BY locid) rn FROM npias_df) WHERE rn = 1")
    con.execute("CREATE OR REPLACE TEMP TABLE enpl AS SELECT * FROM (SELECT *, row_number() OVER (PARTITION BY locid) rn FROM enpl_df) WHERE rn = 1")
    # decode tables for the two multi-token columns, built in Python
    nasp_vals = [r[0] for r in con.execute("SELECT DISTINCT nasp_code FROM base WHERE nasp_code IS NOT NULL").fetchall()]
    fuel_vals = [r[0] for r in con.execute("SELECT DISTINCT fuel_types FROM base WHERE fuel_types IS NOT NULL").fetchall()]
    import pandas as pd
    con.register("nasp_map", pd.DataFrame({"v": nasp_vals, "d": [nasp_desc(v) for v in nasp_vals]}))
    con.register("fuel_map", pd.DataFrame({"v": fuel_vals, "d": [fuel_desc(v) for v in fuel_vals]}))
    unknown_fuel = sorted({t.strip() for v in fuel_vals for t in v.split(",") if t.strip() not in FUEL})
    log(f"fuel tokens not in the layout list: {unknown_fuel}")

    # ---- OurAirports match
    con.execute("""CREATE OR REPLACE TEMP VIEW b0 AS SELECT site_no, site_type_code, arpt_id, icao_id,
        long_decimal::DOUBLE AS lon, lat_decimal::DOUBLE AS lat FROM base""")
    rules = [(1, "local_code = arpt_id", "a.local_code = b.arpt_id", True),
             (2, "ident = icao_id", "a.ident = b.icao_id", True),
             (3, "gps_code = icao_id", "a.gps_code = b.icao_id", True),
             (4, "ident = arpt_id", "a.ident = b.arpt_id", True)]
    parts = []
    for rk, name, cond, gate in rules:
        g = " AND abs(a.latitude_deg - b.lat) < 1 AND abs(a.longitude_deg - b.lon) < 1" if gate else ""
        parts.append(f"""SELECT b.site_no, b.site_type_code, {rk} AS rk, '{name}' AS rule, a.id, a.ident,
            (a.type = 'closed') AS is_closed,
            ST_Distance_Sphere(ST_Point(b.lat, b.lon), ST_Point(a.latitude_deg, a.longitude_deg)) / 1000.0 AS km
            FROM b0 b JOIN airports_raw a ON {cond}{g}""")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE oa_match AS
        SELECT * EXCLUDE (rn) FROM (SELECT *, row_number() OVER (PARTITION BY site_no, site_type_code
              ORDER BY rk, is_closed, km, id) rn FROM ({' UNION ALL '.join(parts)})) WHERE rn = 1""")

    tile_rank = """CASE WHEN n.hub = 'L' THEN 7 WHEN n.hub = 'M' THEN 6 WHEN n.hub = 'S' THEN 5
        WHEN n.hub = 'N' THEN 4 WHEN n.locid IS NOT NULL THEN 3 WHEN b.facility_use_code = 'PU' THEN 2 ELSE 1 END"""
    sql = f"""
    SELECT b.site_no, b.site_type_code, {decode('b.site_type_code', SITE_TYPE)} AS site_type_desc,
      b.arpt_id, b.icao_id, b.arpt_name, b.city, b.state_code, b.state_name, b.county_name, b.country_code,
      b.region_code, {decode('b.region_code', REGION)} AS region_desc,
      b.ownership_type_code, {decode('b.ownership_type_code', OWNERSHIP)} AS ownership_type_desc,
      b.facility_use_code, {decode('b.facility_use_code', USE)} AS facility_use_desc,
      b.arpt_status, {decode('b.arpt_status', STATUS)} AS arpt_status_desc,
      b.elev::DOUBLE AS elev, b.tpa::INTEGER AS tpa, b.acreage::INTEGER AS acreage,
      b.twr_type_code, {decode('b.twr_type_code', TOWER)} AS twr_type_desc,
      b.far_139_type_code,
      CASE WHEN b.far_139_type_code IS NULL THEN NULL
           WHEN b.far_139_type_code LIKE '% L' THEN 'Class ' || split_part(b.far_139_type_code, ' ', 1) || ', limited certificate'
           ELSE 'Class ' || split_part(b.far_139_type_code, ' ', 1) || ', ARFF index ' || split_part(b.far_139_type_code, ' ', 2) || ' (full certificate)' END AS far_139_type_desc,
      CASE WHEN b.far_139_type_code IS NULL THEN 'None' WHEN b.far_139_type_code LIKE '% L' THEN 'Limited' ELSE 'Full' END AS far_139_certificate,
      split_part(b.far_139_type_code, ' ', 1) AS far_139_class,
      b.far_139_carrier_ser_code, {decode('b.far_139_carrier_ser_code', CARRIER)} AS far_139_carrier_ser_desc,
      b.nasp_code, nm.d AS nasp_desc, coalesce(b.nasp_code LIKE '%N%', false) AS in_npias_code,
      b.asp_anlys_dtrm_code, {decode('b.asp_anlys_dtrm_code', AIRSPACE)} AS asp_anlys_dtrm_desc,
      (b.cust_flag = 'Y') AS cust_flag, (b.joint_use_flag = 'Y') AS joint_use_flag,
      (b.mil_lndg_flag = 'Y') AS mil_lndg_flag, (b.lndg_fee_flag = 'Y') AS lndg_fee_flag,
      (b.medical_use_flag = 'Y') AS medical_use_flag,
      b.fuel_types, fm.d AS fuel_types_desc, b.arpt_psn_source,
      try_strptime(b.position_src_date, '%Y/%m/%d')::DATE AS position_src_date,
      b.activation_date, try_strptime(b.eff_date, '%Y/%m/%d')::DATE AS eff_date,
      (n.locid IS NOT NULL) AS in_npias_list,
      n.svc_lvl AS npias_svc_lvl, {decode('n.svc_lvl', NPIAS_SVC)} AS npias_svc_lvl_desc,
      n.hub AS npias_hub, {decode('n.hub', NPIAS_HUB)} AS npias_hub_desc, n.role AS npias_role,
      CASE WHEN n.hub = 'L' THEN 'Large hub' WHEN n.hub = 'M' THEN 'Medium hub' WHEN n.hub = 'S' THEN 'Small hub'
           WHEN n.hub = 'N' THEN 'Nonhub primary' WHEN n.svc_lvl = 'CS' THEN 'Nonprimary commercial service'
           WHEN n.svc_lvl = 'R' THEN 'Reliever' WHEN n.locid IS NOT NULL THEN coalesce(n.role, 'Unclassified')
           ELSE 'Not in NPIAS' END AS npias_category,
      n.enplaned_cy23::BIGINT AS npias_enplaned_cy23, n.based_aircraft::INTEGER AS npias_based_aircraft,
      e.cy25::BIGINT AS cy2025_enplanements, e.cy24::BIGINT AS cy2024_enplanements,
      m.id::BIGINT AS ourairports_id, m.ident AS ourairports_ident, m.rule AS ourairports_match_rule,
      round(m.km, 2) AS ourairports_dist_km,
      ({tile_rank})::INTEGER AS tile_rank,
      ST_AsWKB(ST_Point(CASE WHEN b.long_decimal::DOUBLE > 180 THEN b.long_decimal::DOUBLE - 360 ELSE b.long_decimal::DOUBLE END,
                        b.lat_decimal::DOUBLE)) AS geometry
    FROM base b
    LEFT JOIN npias n ON n.locid = b.arpt_id
    LEFT JOIN enpl e ON e.locid = b.arpt_id
    LEFT JOIN nasp_map nm ON nm.v = b.nasp_code
    LEFT JOIN fuel_map fm ON fm.v = b.fuel_types
    LEFT JOIN oa_match m ON m.site_no = b.site_no AND m.site_type_code = b.site_type_code
    WHERE b.lat_decimal IS NOT NULL AND b.long_decimal IS NOT NULL
    """
    n_raw = con.execute("SELECT count(*) FROM base").fetchone()[0]
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    # facts that need the source tables, not the output
    f = {"rows_in": n_raw}
    f["npias_rows"] = con.execute("SELECT count(*) FROM npias").fetchone()[0]
    f["npias_unmatched"] = [r[0] for r in con.execute(
        "SELECT locid FROM npias WHERE locid NOT IN (SELECT arpt_id FROM base) ORDER BY 1").fetchall()]
    f["enpl_rows"] = con.execute("SELECT count(*) FROM enpl").fetchone()[0]
    f["enpl_unmatched"] = [r[0] for r in con.execute(
        "SELECT locid FROM enpl WHERE locid NOT IN (SELECT arpt_id FROM base) ORDER BY 1").fetchall()]
    f["enpl_total"] = con.execute("SELECT sum(cy25) FROM enpl").fetchone()[0]
    f["oa_rows"] = con.execute("SELECT count(*) FROM airports_raw").fetchone()[0]
    f["oa_snapshot"] = oa.snapshot_date()
    f["oa_dupe_local"] = con.execute("""SELECT count(*) FROM (SELECT local_code FROM airports_raw
        WHERE iso_country IN ('US','PR','VI','GU','AS','MP','UM') AND local_code IS NOT NULL
        GROUP BY 1 HAVING count(*) > 1)""").fetchone()[0]
    f["unknown_fuel"] = unknown_fuel
    f["gate_dropped"] = con.execute("""SELECT count(*) FROM b0 b WHERE b.arpt_id IN
        (SELECT local_code FROM airports_raw WHERE local_code IS NOT NULL)
        AND NOT EXISTS (SELECT 1 FROM oa_match m WHERE m.site_no = b.site_no AND m.site_type_code = b.site_type_code)""").fetchone()[0]
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows in csv {n_raw}, written {n}")
    f["rows"] = n
    return f


# ---------------------------------------------------------------------------
# Part 2: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["site_no", "site_type_code", "arpt_id", "icao_id", "arpt_name", "city", "state_code",
              "ownership_type_code", "facility_use_code", "arpt_status", "elev", "twr_type_code",
              "far_139_certificate", "far_139_class", "far_139_type_code", "npias_category", "npias_hub", "npias_role",
              "cy2025_enplanements", "ourairports_id", "tile_rank", "in_npias_list"]


def build_tiles() -> dict:
    extra = ["--entry-zoom", "tile_rank:7=0,6=0,5=2,4=3,3=5,2=6",
             "--feature-order", "tile_rank:asc", "--min-zoom", "0"]
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="FAA airports and landing facilities",
                 description="Every landing facility in the FAA NASR airport file: airports, heliports, seaplane bases, gliderports, ultralight parks and balloonports",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=extra, max_zoom="11")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 3: styles
# ---------------------------------------------------------------------------
SITE_COLORS = [("A", "#264653"), ("H", "#e76f51"), ("C", "#2a9d8f"), ("G", "#e9c46a"),
               ("U", "#8d6b94"), ("B", "#f4a261")]
USE_COLORS = [("PU", "#d6336c"), ("PR", "#7a9bb0")]
NPIAS_COLORS = [("Large hub", "#440154"), ("Medium hub", "#482878"), ("Small hub", "#3e4a89"),
                ("Nonhub primary", "#31688e"), ("Nonprimary commercial service", "#26828e"),
                ("Reliever", "#1f9e89"), ("National", "#35b779"), ("Regional", "#6ece58"),
                ("Local", "#b5de2b"), ("Basic", "#fde725"), ("Unclassified", "#e0b0a0"),
                ("Not in NPIAS", "#cfd4d8")]
OWN_COLORS = [("PU", "#2b9348"), ("PR", "#b5838d"), ("MA", "#3a86ff"), ("MN", "#023e8a"),
              ("MR", "#7f5539"), ("CG", "#ef233c")]
F139_COLORS = [("I", "#ffba08"), ("II", "#f48c06"), ("III", "#dc2f02"), ("IV", "#6a040f")]
TOWER_COLORS = [("ATCT", "#6a040f"), ("ATCT-TRACON", "#d00000"), ("ATCT-A/C", "#f48c06"),
                ("ATCT-RAPCON", "#3a86ff"), ("ATCT-RATCF", "#023e8a"), ("NON-ATCT", "#c9d1d9")]
STATUS_COLORS = [("O", "#c9d1d9"), ("CI", "#f77f00"), ("CP", "#d62828")]
ENPL_BANDS = [(1, "#d0d1e6"), (10000, "#a6bddb"), (100000, "#67a9cf"), (1000000, "#3690c0"),
              (5000000, "#02818a"), (20000000, "#016450")]

STYLES = [
    {"file": "site-type.json", "default": True, "title": "Facility type",
     "description": "FAA facility type: navy airports, coral heliports, teal seaplane bases, yellow gliderports, mauve ultralight parks and orange balloonports. NPIAS airports are drawn larger and on top; closed facilities are faded."},
    {"file": "public-private-use.json", "default": False, "title": "Public or private use",
     "description": "Pink facilities are open to the public, slate-blue ones are private use. Public-use facilities are drawn on top."},
    {"file": "npias-category.json", "default": False, "title": "NPIAS role and hub size",
     "description": "Viridis ramp from purple large hubs through nonhub, reliever, National, Regional and Local to yellow Basic airports; facilities outside the National Plan of Integrated Airport Systems are pale grey."},
    {"file": "enplanements.json", "default": False, "title": "Passenger boardings, CY2025",
     "description": "Blue-to-green steps by 2025 enplanements: 1-9,999, 10,000-99,999, 100,000-999,999, 1 million to 4.99 million, 5 million to 19.99 million and 20 million or more. Facilities with no enplanements are a faint grey layer."},
    {"file": "ownership.json", "default": False, "title": "Ownership",
     "description": "Green public, mauve private, bright blue Air Force, navy Navy, brown Army and red Coast Guard ownership."},
    {"file": "part-139.json", "default": False, "title": "Part 139 certificate class",
     "description": "Airports certificated under 14 CFR Part 139 by class: amber class I, orange class II, red class III and dark maroon class IV (the larger the class, the larger the aircraft served); everything else is a small grey dot."},
    {"file": "control-tower.json", "default": False, "title": "Control tower type",
     "description": "Towered airports by type: dark red tower, red tower with TRACON, orange tower with approach control, bright blue Air Force RAPCON, navy Navy RATCF; airports without a tower are a small grey layer."},
    {"file": "status.json", "default": False, "title": "Closed facilities",
     "description": "Orange facilities are closed indefinitely and red ones closed permanently; operational facilities are a faint grey layer underneath."},
    {"file": "commercial-airports-labelled.json", "default": False, "title": "Primary airports with codes",
     "description": "Only airports with scheduled-service hub classes (large, medium, small, nonhub), coloured as in the NPIAS style and labelled with the ICAO or FAA code from zoom 4 and the name from zoom 8."},
]

RANK_RADIUS = ["interpolate", ["linear"], ["zoom"],
               1, ["step", ["get", "tile_rank"], 1.1, 3, 1.8, 4, 2.6, 6, 3.4],
               5, ["step", ["get", "tile_rank"], 1.6, 3, 2.4, 4, 3.4, 6, 5],
               9, ["step", ["get", "tile_rank"], 2.6, 3, 3.6, 4, 5, 6, 7],
               13, ["step", ["get", "tile_rank"], 5, 3, 6.5, 4, 8, 6, 11]]
RADIUS_FLAT = ["interpolate", ["linear"], ["zoom"], 1, 1.4, 5, 2.4, 9, 3.8, 13, 6.5]
CONTEXT_RADIUS = ["interpolate", ["linear"], ["zoom"], 1, 0.7, 6, 1.3, 10, 2.5]
SORT = ["get", "tile_rank"]


def circle(layer_id, color, *, radius=None, opacity=0.88, flt=None, sort=SORT):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius or RANK_RADIUS,
                       "circle-opacity": opacity},
             "layout": {"circle-sort-key": sort}}
    if flt:
        layer["filter"] = flt
    return layer


def context(flt, color="#b7bec5"):
    return circle("context", color, radius=CONTEXT_RADIUS, opacity=0.5, flt=flt, sort=0)


def write_styles() -> None:
    s = {}
    n = PMTILES.name
    faded = ["case", ["==", ["get", "arpt_status"], "O"], 0.88, 0.3]
    s["site-type.json"] = style_doc(ID, n, "FAA facilities by type", [
        circle("facilities", match("site_type_code", SITE_COLORS), opacity=faded)], ATTRIBUTION)
    s["public-private-use.json"] = style_doc(ID, n, "Public or private use", [
        circle("use", match("facility_use_code", USE_COLORS), radius=RADIUS_FLAT,
               sort=["match", ["get", "facility_use_code"], "PU", 2, 1])], ATTRIBUTION)
    s["npias-category.json"] = style_doc(ID, n, "NPIAS role and hub size", [
        circle("npias", match("npias_category", NPIAS_COLORS),
               sort=["match", ["get", "npias_category"], "Not in NPIAS", 0, 1])], ATTRIBUTION)
    has_enpl = ["has", "cy2025_enplanements"]
    s["enplanements.json"] = style_doc(ID, n, "Passenger boardings, CY2025", [
        context(["!", has_enpl]),
        circle("enplanements", step("cy2025_enplanements", "#f1eef6", ENPL_BANDS),
               radius=["interpolate", ["linear"], ["zoom"],
                       1, ["step", ["get", "cy2025_enplanements"], 1.2, 1000000, 2.4, 5000000, 3.5, 20000000, 4.5],
                       6, ["step", ["get", "cy2025_enplanements"], 2, 1000000, 4, 5000000, 6, 20000000, 8],
                       11, ["step", ["get", "cy2025_enplanements"], 4, 1000000, 7, 5000000, 10, 20000000, 14]],
               flt=has_enpl, sort=["get", "cy2025_enplanements"])], ATTRIBUTION)
    s["ownership.json"] = style_doc(ID, n, "Ownership", [
        circle("ownership", match("ownership_type_code", OWN_COLORS), radius=RADIUS_FLAT,
               sort=["match", ["get", "ownership_type_code"], "PU", 1, "PR", 0, 2])], ATTRIBUTION)
    p139 = ["!=", ["get", "far_139_certificate"], "None"]
    s["part-139.json"] = style_doc(ID, n, "Part 139 certification", [
        context(["!", p139]),
        circle("part139", match("far_139_class", F139_COLORS), radius=RANK_RADIUS, flt=p139,
               opacity=0.92)], ATTRIBUTION)
    tow = ["!=", ["get", "twr_type_code"], "NON-ATCT"]
    s["control-tower.json"] = style_doc(ID, n, "Control tower type", [
        context(["!", tow]),
        circle("towers", match("twr_type_code", TOWER_COLORS), radius=RANK_RADIUS, flt=tow,
               opacity=0.92)], ATTRIBUTION)
    closed = ["!=", ["get", "arpt_status"], "O"]
    s["status.json"] = style_doc(ID, n, "Closed facilities", [
        context(["!", closed]),
        circle("closed", match("arpt_status", STATUS_COLORS), radius=RADIUS_FLAT, flt=closed,
               opacity=0.9)], ATTRIBUTION)
    prim = [">=", ["get", "tile_rank"], 4]
    s["commercial-airports-labelled.json"] = style_doc(ID, n, "Primary airports with codes", [
        circle("primary", match("npias_category", NPIAS_COLORS), flt=prim, opacity=0.92),
        {"id": "labels", "type": "symbol", "source": ID, "source-layer": ID, "minzoom": 4,
         "filter": prim,
         "layout": {"text-field": ["step", ["zoom"], ["coalesce", ["get", "icao_id"], ["get", "arpt_id"]],
                                   8, ["get", "arpt_name"]],
                    "text-font": ["Noto Sans Regular"], "text-size": 11, "text-offset": [0, 1.1],
                    "text-anchor": "top", "symbol-sort-key": ["-", 10, ["get", "tile_rank"]]},
         "paint": {"text-color": "#1b1b2f", "text-halo-color": "#ffffff", "text-halo-width": 1.2}}],
        ATTRIBUTION, labels=True)
    write_style_files(CDIR, s)


def verify_styles() -> None:
    """Every match label must occur in the data and every property used must be in the tiles."""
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
            if len(x) == 2 and x[0] == "get" and isinstance(x[1], str):
                out.add(x[1])
            if len(x) == 2 and x[0] == "has" and isinstance(x[1], str):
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
            have = {r[0] for r in con.execute(f"SELECT DISTINCT {field} FROM '{p}'").fetchall()}
            for lab in labels:
                if lab not in have:
                    problems.append(f"{path.name}: {field}={lab!r} not in data")
        used = set()
        props(doc["layers"], used)
        for u in used - set(TILE_PROPS):
            problems.append(f"{path.name}: property {u} not in tiles")
    if problems:
        raise SystemExit("style verification failed:\n" + "\n".join(problems))
    log("styles verified: every match value occurs in the data, every property is in the tiles")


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
    f["by_type"] = rows(f"SELECT site_type_code, site_type_desc, count(*) FROM '{p}' GROUP BY 1,2 ORDER BY 3 DESC")
    f["by_use"] = dict(rows(f"SELECT facility_use_code, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_status"] = dict(rows(f"SELECT arpt_status, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_own"] = dict(rows(f"SELECT ownership_type_code, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_cat"] = rows(f"SELECT npias_category, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_tower"] = dict(rows(f"SELECT twr_type_code, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["by_139"] = dict(rows(f"SELECT far_139_certificate, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))
    f["open_public_airports"] = one(f"SELECT count(*) FROM '{p}' WHERE arpt_status='O' AND facility_use_code='PU' AND site_type_code='A'")[0]
    f["icao"] = one(f"SELECT count(icao_id) FROM '{p}'")[0]
    f["npias_matched"] = one(f"SELECT count(*) FROM '{p}' WHERE in_npias_list")[0]
    f["npias_flag"] = one(f"SELECT count(*) FROM '{p}' WHERE in_npias_code")[0]
    f["npias_flag_and_list"] = one(f"SELECT count(*) FROM '{p}' WHERE in_npias_code AND in_npias_list")[0]
    f["npias_list_not_flag"] = one(f"SELECT count(*) FROM '{p}' WHERE in_npias_list AND NOT in_npias_code")[0]
    f["pair_unique"] = one(f"SELECT count(*) = count(DISTINCT (site_no, site_type_code)) FROM '{p}'")[0]
    f["site_no_dupes"] = one(f"SELECT count(*) FROM (SELECT site_no FROM '{p}' GROUP BY 1 HAVING count(*) > 1)")[0]
    f["site_no_dupe_ex"] = one(f"SELECT site_no, string_agg(arpt_id || ' (' || site_type_code || ', ' || coalesce(state_code, '-') || ')', ' and ' ORDER BY arpt_id) FROM '{p}' GROUP BY 1 HAVING count(*) > 1 ORDER BY 1 LIMIT 1")
    f["non_us_by_country"] = rows(f"SELECT country_code, count(*) FROM '{p}' WHERE country_code <> 'US' GROUP BY 1 ORDER BY 2 DESC, 1")
    f["non_us_no_state"] = one(f"SELECT count(*) FROM '{p}' WHERE country_code <> 'US' AND state_code IS NULL")[0]
    f["us_n"] = one(f"SELECT count(*) FROM '{p}' WHERE country_code = 'US'")[0]
    f["us_states"] = one(f"SELECT count(DISTINCT state_code) FROM '{p}' WHERE country_code = 'US'")[0]
    f["npias_flag_not_list"] = one(f"SELECT count(*) FROM '{p}' WHERE in_npias_code AND NOT in_npias_list")[0]
    f["enpl_matched"] = one(f"SELECT count(cy2025_enplanements) FROM '{p}'")[0]
    f["enpl_sum_matched"] = one(f"SELECT sum(cy2025_enplanements) FROM '{p}'")[0]
    f["towered"] = one(f"SELECT count(*) FROM '{p}' WHERE twr_type_code <> 'NON-ATCT'")[0]
    f["non_us"] = one(f"SELECT count(*) FROM '{p}' WHERE country_code <> 'US'")[0]
    f["no_state"] = one(f"SELECT count(*) FROM '{p}' WHERE state_code IS NULL")[0]
    f["oa_matched"] = one(f"SELECT count(ourairports_id) FROM '{p}'")[0]
    f["oa_by_rule"] = rows(f"SELECT ourairports_match_rule, count(*) FROM '{p}' WHERE ourairports_id IS NOT NULL GROUP BY 1 ORDER BY min(CASE ourairports_match_rule WHEN 'local_code = arpt_id' THEN 1 WHEN 'ident = icao_id' THEN 2 WHEN 'gps_code = icao_id' THEN 3 ELSE 4 END)")
    f["oa_distinct"] = one(f"SELECT count(DISTINCT ourairports_id) FROM '{p}'")[0]
    f["oa_far"] = one(f"SELECT count(*) FROM '{p}' WHERE ourairports_dist_km > 5")[0]
    f["oa_open_pub"] = one(f"SELECT count(*), count(ourairports_id) FROM '{p}' WHERE arpt_status='O' AND facility_use_code='PU' AND site_type_code='A'")
    f["oa_unmatched_open"] = one(f"SELECT count(*) FROM '{p}' WHERE ourairports_id IS NULL AND arpt_status='O'")[0]
    f["bbox"] = list(one(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'"))
    f["lon_gt_180"] = one(f"SELECT count(*) FROM '{p}' WHERE bbox.xmin > 180")[0]
    f["east_lon"] = one(f"SELECT count(*) FROM '{p}' WHERE bbox.xmin > 0")[0]
    f["west_lon"] = f["n"] - f["east_lon"]
    f["east_sample"] = rows(f"SELECT arpt_id, state_code, round(bbox.xmin, 2) FROM '{p}' WHERE bbox.xmin > 0 AND state_code IS NOT NULL ORDER BY bbox.xmin DESC LIMIT 3")
    f["west_max"] = one(f"SELECT max(bbox.xmax) FILTER (WHERE bbox.xmin < 0) FROM '{p}'")[0]
    f["east_min"] = one(f"SELECT min(bbox.xmin) FILTER (WHERE bbox.xmin > 0) FROM '{p}'")[0]
    f["conus_n"] = one(f"SELECT count(*) FROM '{p}' WHERE bbox.xmin BETWEEN -125 AND -66 AND bbox.ymin BETWEEN 24 AND 50")[0]
    f["top_enpl"] = rows(f"SELECT arpt_id, arpt_name, cy2025_enplanements FROM '{p}' ORDER BY cy2025_enplanements DESC NULLS LAST LIMIT 3")
    f["eff"] = one(f"SELECT min(eff_date), max(eff_date) FROM '{p}'")
    return f


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def table(pairs, label="Value") -> str:
    out = [f"| {label} | Rows |", "|---|---:|"]
    out += [f"| {k} | {v:,} |" for k, v in pairs]
    return "\n".join(out)


def description(f) -> str:
    f = dict(f)
    f["non_us_top"] = ", ".join(f"{c} {n:,}" for c, n in f["non_us_by_country"][:3])
    return (
        f"The FAA's official register of US landing facilities as points: {f['n']:,} airports, heliports, seaplane bases, "
        f"gliderports, ultralight parks and balloonports (US states and territories: {f['us_n']:,}; outside the US: {f['non_us']:,}, mostly {f['non_us_top']}, included by the FAA for border-region cartography), read from the "
        f"[NASR 28-day subscription](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/) "
        f"cycle effective {CYCLE.isoformat()}. Each row is one FAA Form 5010 airport master record: location identifier, "
        f"ownership, public or private use, status, elevation, control tower, Part 139 certification and federal "
        f"agreements, with every coded column expanded into a plain-text companion column. Joined from other FAA "
        f"files: the airport's role and hub size in the National Plan of Integrated Airport Systems (NPIAS 2025-2029) "
        f"and its 2025 passenger boardings; and a derived `ourairports_id` that links to the "
        f"[OurAirports collection](../../ourairports/airports/README.md). Runways are in the "
        f"[us-faa-runways](../us-faa-runways/README.md) collection, joined on `site_no` and `site_type_code` together. Phone numbers and contacts are not "
        f"included. Read the [AGENTS.md](AGENTS.md) guide for join keys and tested queries."
    )


def readme_body(f, tiles) -> str:
    types = "\n".join(f"| `{c}` | {d} | {n:,} |" for c, d, n in f["by_type"])
    cats = "\n".join(f"| {c} | {n:,} |" for c, n in f["by_cat"])
    rules = "\n".join(f"| `{r}` | {n:,} |" for r, n in f["oa_by_rule"])
    pubs = f["oa_open_pub"]
    es = ", ".join(f"{a} ({s}, {x})" for a, s, x in f["east_sample"])
    return f"""
{description(f)}

Snapshot: NASR cycle effective **{CYCLE.isoformat()}** (rows carry `eff_date`). The FAA publishes a new cycle every
28 days; NPIAS 2025-2029 and the CY2025 enplanements are fixed releases.

## What a row is

One row per landing facility in `APT_BASE.csv` of the [APT CSV bundle]({APT_ZIP_URL}). The facility types are:

| Code | Type | Rows |
|---|---|---:|
{types}

Ownership and use are separate: {f['by_use'].get('PU', 0):,} facilities are open to the public (`facility_use_code = 'PU'`),
and {f['open_public_airports']:,} of them are operational airports (`site_type_code = 'A'`). A private owner can open a facility to the public and a public owner can restrict it.
{f['by_status'].get('CI', 0):,} facilities are closed indefinitely and {f['by_status'].get('CP', 0):,} closed permanently; they stay in the file with `arpt_status` set.

Every coded column keeps its code and has a `*_desc` companion with the meaning, taken from the FAA's data dictionary,
the APT DATA LAYOUT.pdf in the APT CSV bundle. Columns the layout gives no code list for (`arpt_psn_source`) are
as published. `Y`/`N` flags are stored as booleans (`Y` true, `N` false, blank null).

## Coordinates

Points are the airport reference point from `LONG_DECIMAL` and `LAT_DECIMAL`, stored as OGC:CRS84 longitude, latitude. The
layout does not state the datum; ADDS declares NAD83 for the same positions, and the difference from WGS84 is
metres, so this catalog treats them as WGS84. The research dossier checked the decimal values against the degrees-minutes-seconds columns and found no disagreement.

The FAA writes longitudes east of the antimeridian as positive numbers, so the file has {f['west_lon']:,} facilities in the
western hemisphere and {f['east_lon']:,} in the eastern (Guam, the Northern Mariana Islands, Wake, and the Pacific islands
that straddle 180 degrees; for example {es}). {f['lon_gt_180']:,} points have a longitude above 180; the builder would
subtract 360 if any did. The data therefore spans the antimeridian and the STAC bbox
`[{f['bbox'][0]:.2f}, {f['bbox'][1]:.2f}, {f['bbox'][2]:.2f}, {f['bbox'][3]:.2f}]` (computed from the data) is nearly worldwide although
{f['conus_n']:,} of the points lie in the box 125 W to 66 W, 24 N to 50 N (the conterminous US). A tighter box would need west greater than east. Query a region with the
`bbox` column, not the collection extent.

## Joins to other FAA data

**NPIAS 2025-2029 Appendix A** ([FAA]({NPIAS_PAGE}), sheet "All NPIAS Airports", {f['npias_rows']:,} rows) joins on `arpt_id` = `LocID`.
{f['npias_matched']:,} of {f['npias_rows']:,} rows match a NASR facility and set `in_npias_list`.
The {len(f['npias_unmatched'])} that do not ({', '.join(f['npias_unmatched'])}) are absent from the NASR file for this cycle and are not in this collection.
This gives `npias_svc_lvl`, `npias_hub`, `npias_role` and the derived `npias_category`:

| npias_category | Rows |
|---|---:|
{cats}

NASR's own `nasp_code` flags {f['npias_flag']:,} facilities with `N`; `in_npias_code` reports that flag. Of those,
{f['npias_flag_and_list']:,} are in the Appendix A list and {f['npias_flag_not_list']:,} are flagged but not in the list (`in_npias_code AND NOT in_npias_list`).
The other {f['npias_list_not_flag']:,} of the {f['npias_matched']:,} list matches (`in_npias_list AND NOT in_npias_code`) are in the list but not flagged `N` in NASR.
Use `in_npias_list` for plan membership; `in_npias_code` is NASR's own, older flag.

**FAA CY2025 enplanements** ([FAA]({ENPL_PAGE}), the all-airports workbook) joins on `arpt_id` = `Locid`: {f['enpl_matched']:,} of the
{f['enpl_rows']:,} airport rows match (the sheet's six trailing summary rows are dropped; those with no rank). {f['enpl_matched']:,} matched airports carry
{f['enpl_sum_matched']:,} boardings in total. The largest are {', '.join(f"{a} ({n:,})" for a, _, n in f['top_enpl'])}.
Facilities not in the workbook have null enplanements; null does not mean zero traffic.

## Link to OurAirports

`ourairports_id` is derived by this catalog, not published by either source. Rules, in order, per NASR facility
against the OurAirports airports snapshot of {f['oa_snapshot']} ({f['oa_rows']:,} rows): (1) `local_code` = `arpt_id`; otherwise
(2) `ident` = `icao_id`; (3) `gps_code` = `icao_id`; (4) `ident` = `arpt_id`; every rule only where the two points are
within 1 degree in both axes. The gate removes {f['gate_dropped']:,} facilities whose `local_code` matches an OurAirports row that lies farther away (probably a reused code, not the same place) and which no other rule rescues. Where several OurAirports rows qualify, the lowest rule, then a row that is not `closed`,
then the nearest point wins.

| Rule | Facilities matched |
|---|---:|
{rules}

**{f['oa_matched']:,} of {f['n']:,} facilities ({pct(f['oa_matched'], f['n'])}) have an `ourairports_id`**, pointing at {f['oa_distinct']:,} different OurAirports rows.
Among operational public-use airports the rate is {pubs[1]:,} of {pubs[0]:,} ({pct(pubs[1], pubs[0])}). {f['oa_unmatched_open']:,} operational facilities have no match.
{f['oa_far']:,} matches are more than 5 km apart (`ourairports_dist_km`); check those before trusting a link.
{f['oa_dupe_local']:,} US `local_code` values occur in more than one OurAirports row, so `local_code` is not a unique key there.

## Coverage and limits

- NASR is the FAA's register, so it has the most complete US coverage of any open source here, including private
  strips and {f['by_type'][1][2]:,} heliports; it is not a list of every place a pilot has landed.
- {f['non_us']:,} rows have `country_code` other than `US` ({', '.join(f"{c} {n:,}" for c, n in f['non_us_by_country'])}) and
  {f['no_state']:,} rows have no `state_code` ({f['non_us_no_state']:,} of them the non-US rows). The other {f['us_n']:,} rows carry {f['us_states']} distinct `state_code` values (states, the District of Columbia and territories; `country_code` `US`). Filter `country_code = 'US'` for US-only analysis.
- `site_no` is not unique on its own: {f['site_no_dupes']:,} value(s) repeat{f"; for example `{f['site_no_dupe_ex'][0]}` is shared by {f['site_no_dupe_ex'][1]}" if f['site_no_dupe_ex'] else ''}. {('The pair (`site_no`, `site_type_code`) is unique across all ' + format(f['n'], ',') + ' rows; join and key on the pair.') if f['pair_unique'] else 'The pair (`site_no`, `site_type_code`) is also not unique; check before joining.'}
- {f['icao']:,} rows ({pct(f['icao'], f['n'])}) have an `icao_id`. There is no IATA code in NASR; use `ourairports_id` to reach one.
- {f['towered']:,} facilities have a control tower (`twr_type_code` other than NON-ATCT); {f['by_139'].get('Full', 0):,} hold a full and
  {f['by_139'].get('Limited', 0):,} a limited Part 139 certificate.
- Phone numbers (`PHONE_NO`, `TOLL_FREE_NO`) and the `APT_CON` contact file are deliberately not republished.
- Fuel codes missing from the layout's list are left as written; in this cycle: {', '.join(f['unknown_fuel']) or 'none'}.

## Licence scope

The public-domain reading (17 U.S.C. 105, works of the US government) applies to data the FAA authored. The FAA's own
layer notice says the non-US facilities, "in particular the Canadian facilities, are included to facilitate cartographic
requirements in border regions" and "should not be considered official source for non-US facilities" (see the
[research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/us-faa.md)). The {f['non_us']:,} rows with
`country_code` other than `US` are therefore included for convenience, are not guaranteed complete or official, and
should not be treated as FAA-authored authoritative data.

## Further reading

- [NASR 28-day subscription]({REG['source_page']}) and the [APT CSV bundle]({APT_ZIP_URL}) with its data layout PDF
- [NPIAS 2025-2029]({NPIAS_PAGE}) and [FAA passenger boarding data]({ENPL_PAGE})
- This catalog's [research dossier on FAA data](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/us-faa.md)
"""


def agents_md(f, tiles) -> str:
    base = f"{PUBLIC_BASE}/{coll_path(ID)}"
    url = f"{base}/{PARQUET.name}"
    rw = f"{PUBLIC_BASE}/national/us-faa-runways/us-faa-runways.parquet"
    oap = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    return f"""# Agent guide: FAA airports and landing facilities

Points, one per FAA NASR landing facility ({f['n']:,} rows, cycle effective {CYCLE.isoformat()}).
GeoParquet 1.1, WKB point geometry in OGC:CRS84 (longitude, latitude), a `bbox` covering
column, Hilbert-sorted, zstd. Public domain (US government work, 17 U.S.C. 105) for FAA-authored data; the {f['non_us']:,} non-US facilities are included by the FAA for cartography and are not official (filter `country_code = 'US'`).

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `site_no` + `site_type_code` | {'Unique key (checked across all rows).' if f['pair_unique'] else 'Key; not unique, check.'} `site_no` alone repeats for {f['site_no_dupes']:,} value(s){(' (' + f['site_no_dupe_ex'][0] + ': ' + f['site_no_dupe_ex'][1] + ')') if f['site_no_dupe_ex'] else ''}, so always join on both columns. Runways join on `site_no` and `site_type_code`. |
| `arpt_id` | FAA location identifier (LID), text. Unique in this file. Joins NPIAS, enplanements, OurAirports `local_code`. Not IATA, not ICAO. |
| `icao_id` | ICAO code where the FAA has one ({pct(f['icao'], f['n'])} of rows). |
| `ourairports_id` | Derived link to `id` in the OurAirports airports collection ({pct(f['oa_matched'], f['n'])} matched). Check `ourairports_match_rule` and `ourairports_dist_km`. |

## Quirks a query will hit

- Read `site_no` and `arpt_id` as text; they have leading zeros and many are not numbers.
- Public use is `facility_use_code = 'PU'`, not ownership. Filter operational airports with `arpt_status = 'O'`.
  The file keeps closed facilities.
- `far_139_type_code` has a space (`I B`). `far_139_certificate` is the easy filter.
- Flags are booleans: `cust_flag`, `joint_use_flag`, `mil_lndg_flag`, `lndg_fee_flag`, `medical_use_flag`; null means the FAA left it blank.
- `cy2025_enplanements` is null, not 0, outside the FAA workbook.
- `npias_*` come from NPIAS 2025-2029 and are null for {f['n'] - f['npias_matched']:,} facilities. `npias_hub` and `npias_role` are mutually exclusive.
- Longitude: {f['east_lon']:,} points have a positive longitude east of the antimeridian (Guam and others) and the rest negative. The STAC bbox is nearly worldwide; use the `bbox` column to filter a region.
- `elev` is feet.

## Recipes (all tested against this release)

Count by type and use:

```sql
SELECT site_type_desc, facility_use_desc, count(*) AS n
FROM read_parquet('{url}')
WHERE arpt_status = 'O'
GROUP BY ALL ORDER BY n DESC;
```

Ten busiest airports of 2025:

```sql
SELECT arpt_id, arpt_name, city, state_code, cy2025_enplanements, npias_category
FROM read_parquet('{url}')
WHERE cy2025_enplanements IS NOT NULL
ORDER BY cy2025_enplanements DESC
LIMIT 10;
```

Public-use airports within 50 km of a point (DuckDB spatial; filter on the bbox first so only nearby row groups are read):

```sql
INSTALL spatial; LOAD spatial;
SELECT arpt_id, arpt_name, site_type_desc,
       round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(37.62, -122.38)) / 1000, 1) AS km
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN -123.5 AND -121.2 AND bbox.ymin BETWEEN 36.9 AND 38.3
  AND facility_use_code = 'PU' AND arpt_status = 'O'
  AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(37.62, -122.38)) < 50000
ORDER BY km;
```

Pacific facilities east of the antimeridian:

```sql
SELECT arpt_id, arpt_name, state_code, round(bbox.xmin, 2) AS lon
FROM read_parquet('{url}')
WHERE bbox.xmin > 0 AND state_code IS NOT NULL
ORDER BY lon DESC;
```

Part 139 airports with the number of runways and the longest one (runways collection):

```sql
SELECT a.arpt_id, a.arpt_name, a.far_139_type_desc, count(r.rwy_id) AS runways, max(r.rwy_len) AS longest_ft
FROM read_parquet('{url}') a
JOIN read_parquet('{rw}') r ON r.site_no = a.site_no AND r.site_type_code = a.site_type_code
WHERE a.far_139_certificate = 'Full' AND r.rwy_id LIKE '%/%'
GROUP BY ALL ORDER BY longest_ft DESC
LIMIT 10;
```

Add the IATA code and wikipedia link from OurAirports:

```sql
SELECT f.arpt_id, f.arpt_name, o.iata_code, o.wikipedia_link, f.ourairports_dist_km
FROM read_parquet('{url}') f
JOIN read_parquet('{oap}') o ON o.id = f.ourairports_id
WHERE f.cy2025_enplanements > 20000000
ORDER BY f.cy2025_enplanements DESC;
```

Check links that look wrong:

```sql
SELECT arpt_id, ourairports_ident, ourairports_match_rule, ourairports_dist_km
FROM read_parquet('{url}')
WHERE ourairports_dist_km > 5 AND arpt_status = 'O'
ORDER BY ourairports_dist_km DESC LIMIT 10;
```

## How this file was built

`tools/collections/build_us-faa-airports.py` downloads `{APT_ZIP_NAME}` from the FAA, extracts everything
except `APT_CON.csv`, reads `APT_BASE.csv` with DuckDB (all columns text, then cast), decodes each code from the layout PDF,
joins the NPIAS and enplanement workbooks and the OurAirports snapshot, writes points with
`ST_Point(long_decimal, lat_decimal)`, then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`.
Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}. Large and medium hubs enter at z0, small hubs at z2, nonhub primaries at z3, other NPIAS airports at z5
and other public-use facilities at z6; the rest complete at the highest zoom.
"""


def thumbnail() -> None:
    run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(ID), "--size", "0.7",
         "--window=-128,22,-64,52"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the sources")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    oa.fetch(force=args.refresh)
    src = fetch_sources(force=args.refresh)
    sf = build_parquet(src)
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {
        "command": "(skipped)", "zmin": 0, "zmax": 11, "z0_bytes": 0, "max_tile_bytes": 0}
    write_styles()
    verify_styles()
    f = facts(sf)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [{"name": "geometry", "type": "geometry", "description": "Derived. Point (WKB, OGC:CRS84) from the source columns LONG_DECIMAL and LAT_DECIMAL (longitudes above 180, if any, would be shifted by -360), which are dropped from this file."},
             {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax); for a point it repeats the coordinates."}]
    extra_assets = {
        "source-npias-xlsx": {"href": NPIAS_URL, "type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                              "title": "NPIAS 2025-2029 Appendix A workbook (original, joined on arpt_id = LocID)", "roles": ["source"]},
        "source-enplanements-xlsx": {"href": ENPL_URL, "type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                     "title": "FAA CY2025 all-airport enplanements workbook (original, joined on arpt_id = Locid)", "roles": ["source"]},
    }
    snap = f"{CYCLE.isoformat()}T00:00:00Z"
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Airports and landing facilities (FAA NASR)", description=description(f),
            keywords=["airports", "heliports", "seaplane bases", "FAA", "NASR", "NPIAS", "enplanements",
                      "United States", "aviation", "public domain"],
            bbox=f["bbox"], temporal=(snap, None),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="FAA NASR landing facilities, GeoParquet (points)",
            pmtiles_path=PMTILES, pmtiles_title=f"FAA NASR landing facilities, PMTiles (layer: {ID})",
            styles=STYLES, extra_assets=extra_assets,
            extra_fields={"airports:nasr_cycle": CYCLE.isoformat()},
        )
        if attempt == 0:
            thumbnail()
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
