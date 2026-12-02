#!/usr/bin/env python3
"""Build the `reference/passenger-traffic` collection end to end.

    python tools/collections/build_passenger-traffic.py [--refresh] [--skip-tiles]

A long table, one row per (airport, source, year, metric), from four open sources:
Eurostat avia_paoa, FAA CY enplanements, Statistics Canada 23-10-0253-01 and BITRE Australia.
Each source downloads into sources/reference-traffic/. Rows are matched to OurAirports
(tools/refmatch.py for code-keyed sources, name rules here for the name-keyed ones) and the
geometry is the matched OurAirports point (derived); unmatched rows keep NULL geometry.

ANAC Brazil and UK CAA are deliberately not used: their licences are unverified (see the
registry's assessed_sources).

Writes:
  staging/publish/reference/passenger-traffic/passenger-traffic.parquet
  staging/publish/reference/passenger-traffic/passenger-traffic.pmtiles   (latest-year rows only)
  catalog/reference/passenger-traffic/{collection.json,README.md,AGENTS.md,styles/*.json}
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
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

ID = "passenger-traffic"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)
ATTRIBUTION = "Eurostat (CC BY 4.0); FAA; Statistics Canada (Open Government Licence - Canada); BITRE (CC BY 3.0 AU)"


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Sources: licences, wording, metrics. Each fact cites the producer's page.
# ---------------------------------------------------------------------------
EUROSTAT_TSV = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/avia_paoa/?format=TSV&compressed=true"
EUROSTAT_CODES = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/codelist/ESTAT/REP_AIRP/?format=TSV"
EUROSTAT_ESMS = "https://ec.europa.eu/eurostat/cache/metadata/en/avia_pa_esms.htm"
EUROSTAT_COPYRIGHT = "https://ec.europa.eu/eurostat/help/copyright-notice"
FAA_PAGE = "https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger"
FAA_PREV = FAA_PAGE + "/previous_years"
FAA_HOST = "https://www.faa.gov"
STATCAN_ZIP = "https://www150.statcan.gc.ca/n1/tbl/csv/23100253-eng.zip"
STATCAN_PAGE = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2310025301"
STATCAN_GLOSSARY = "https://www.statcan.gc.ca/en/statistical-programs/document/2701_D2_V1"
STATCAN_LICENCE = "https://www.statcan.gc.ca/en/terms-conditions/open-licence"
BITRE_PKG = "https://data.gov.au/data/dataset/airport-traffic-data"
BITRE_API = "https://data.gov.au/data/api/3/action/package_show?id=airport-traffic-data"
BITRE_YEJ = ("https://data.gov.au/data/dataset/cc5d888f-5850-47f3-815d-08289b22f5a8/resource/"
             "b90f4957-1fc7-405e-92ba-8183e7395089/download/yej_pax_web.csv")
BITRE_NOTES = ("https://data.gov.au/data/dataset/cc5d888f-5850-47f3-815d-08289b22f5a8/resource/"
               "0b22c80c-b05b-41f1-b6e5-4cd81eb5f1bf/download/annualnotes.txt")
BITRE_LICENCE = "http://creativecommons.org/licenses/by/3.0/au/"

SOURCES = {
    "eurostat_avia_paoa": {
        "label": "Eurostat avia_paoa",
        "license": "CC BY 4.0",
        "attribution": "Source: Eurostat (avia_paoa). Changes made: reshaped to one row per airport, year and metric; airports matched to OurAirports.",
        "page": "https://ec.europa.eu/eurostat/databrowser/view/avia_paoa/default/table",
    },
    "faa_enplanements": {
        "label": "FAA CY enplanements",
        "license": "Public domain (US federal government work, 17 U.S.C. 105)",
        "attribution": "Source: Federal Aviation Administration, Passenger Boarding (Enplanement) data.",
        "page": FAA_PAGE,
    },
    "statcan_23100253": {
        "label": "Statistics Canada 23-10-0253-01",
        "license": "Open Government Licence - Canada (Statistics Canada Open Licence)",
        "attribution": "Source: Statistics Canada, Table 23-10-0253-01 Air passenger traffic at Canadian airports, annual, reference year (adapted by Portolan Mirrors).",
        "page": STATCAN_PAGE,
    },
    "bitre_airport_traffic": {
        "label": "BITRE airport traffic data",
        "license": "CC BY 3.0 AU",
        "attribution": "Source: Bureau of Infrastructure and Transport Research Economics (BITRE), Airport Traffic Data, CC BY 3.0 AU. Changes made: reshaped to one row per airport, year and metric; airports matched to OurAirports.",
        "page": BITRE_PKG,
    },
}

METRICS = {
    "passengers_carried": {
        "count_basis": "arrivals plus departures",
        "text": ("Eurostat PAS_CRD, 'Passengers carried': 'All passengers on a particular flight (with one flight number) counted once "
                 "only and not repeatedly on each individual stage of that flight. All revenue and non-revenue passengers whose "
                 "journey begins or terminates at the reporting airport and transfer passengers joining or leaving the flight at "
                 "the reporting airport. Excludes direct transit passengers.' All reporting types combined (schedule TOTAL, "
                 f"traffic coverage TOTAL), arrivals and departures together. Source: [Eurostat metadata]({EUROSTAT_ESMS})."),
    },
    "enplanements": {
        "count_basis": "departures only (boardings)",
        "text": ("FAA 'CY nn Enplanements': passenger boardings at the airport in the calendar year. The FAA page is titled "
                 "'Passenger Boarding (Enplanement) and All-Cargo Data for U.S. Airports' and lists the files as 'Passenger Boardings'; it "
                 f"gives no further definition. Source: [FAA]({FAA_PAGE}). Roughly half of a two-way passenger count."),
    },
    "passengers_enplaned_deplaned": {
        "count_basis": "arrivals plus departures",
        "text": ("Statistics Canada 'Total, passengers enplaned and deplaned'. Enplaned is 'Traffic (passengers and cargo) which embarks and takes off "
                 "from an airport in Canada'; deplaned is 'Traffic (passengers and cargo) which lands and disembarks at an airport in "
                 f"Canada'. The glossary does not say whether transit or transfer passengers are included. Source: [Airport Activity Survey glossary]({STATCAN_GLOSSARY})."),
    },
    "passengers_enplaned": {
        "count_basis": "departures only (boardings)",
        "text": ("Statistics Canada 'Passengers enplaned': 'Traffic (passengers and cargo) which embarks and takes off from an airport in Canada', "
                 f"passengers only. Source: [Airport Activity Survey glossary]({STATCAN_GLOSSARY})."),
    },
    "passenger_movements_rpt": {
        "count_basis": "arrivals plus departures",
        "text": ("BITRE 'Pax_Total': 'Airport passenger movement numbers are the sum of passenger arrivals and departures at each airport for "
                 "Regular Public Transport operations only. Each domestic passenger generates two passenger movements (a departure and an arrival)... "
                 f"Each international passenger, however, generates only one passenger movement.' Regular public transport only; charter excluded. Source: [BITRE annual notes]({BITRE_NOTES})."),
    },
}

# Name-to-airport overrides for the name-keyed sources, curated by this catalog. Every code below was
# checked to exist in OurAirports at build time (the builder stops if one does not).
STATCAN_OVERRIDES: dict[str, str] = {
    "Toronto/Lester B Pearson International, Ontario": "CYYZ",
    "Halifax/Robert L Stanfield International, Nova Scotia": "CYHZ",
    "Fort St John, British Columbia": "CYXJ",
    "Victoria Harbour, British Columbia": "CYWH",
    "Kitchener/Waterloo, Ontario": "CYKF",
    "Montréal (St-Hubert)/Montréal Metropolitan, Quebec": "CYHU",
    "Bagotville, Quebec": "CYBG",
    "Moncton/Greater Moncton International, New Brunswick": "CYQM",
    "Toronto/Billy Bishop Toronto City, Ontario": "CYTZ",
    "Vancouver Harbour, British Columbia": "CYHC",
    "Havre St Pierre, Quebec": "CYGV",
    "Liverpool/South Shore Regional, Nova Scotia": "CYAU",
}
BITRE_OVERRIDES: dict[str, str] = {
    "SYDNEY": "YSSY",           # OurAirports municipality is 'Sydney (Mascot)', so the name rule cannot see it
    "KALGOORLIE": "YPKG",
    "AYERS ROCK": "YAYE",
    "NORFOLK ISLAND": "YSNF",   # not in country AU in OurAirports (NF)
    "CHRISTMAS ISLAND": "YPXM",  # CX
    "COCOS ISLAND": "YPCC",      # CC
    "MOORABBIN": "YMMB",
    "EDWARD RIVER": "YPMP",      # former name of Pormpuraaw; OurAirports IATA EDR
}
CA_PROV = {"Newfoundland and Labrador": "NL", "Prince Edward Island": "PE", "Nova Scotia": "NS", "New Brunswick": "NB",
           "Quebec": "QC", "Ontario": "ON", "Manitoba": "MB", "Saskatchewan": "SK", "Alberta": "AB",
           "British Columbia": "BC", "Yukon": "YT", "Northwest Territories": "NT", "Nunavut": "NU"}


# ---------------------------------------------------------------------------
# Part 0: downloads
# ---------------------------------------------------------------------------
def fetch(force: bool = False) -> dict:
    d = SRC
    out = {}
    out["eurostat"] = download(EUROSTAT_TSV, d / "avia_paoa.tsv.gz", force=force)
    out["eurostat_codes"] = download(EUROSTAT_CODES, d / "rep_airp.tsv", force=force)
    out["statcan"] = download(STATCAN_ZIP, d / "23100253-eng.zip", force=force)
    out["bitre"] = download(BITRE_YEJ, d / "yej_pax_web.csv", force=force)
    out["bitre_notes"] = download(BITRE_NOTES, d / "annualnotes.txt", force=force)
    out["bitre_pkg"] = download(BITRE_API, d / "bitre_package.json", force=force)
    out["faa"] = fetch_faa(force)
    return out


def faa_links(force: bool) -> dict[int, str]:
    """Calendar year -> URL of the 'all airports' enplanement workbook, found by reading the FAA pages."""
    cur = download(FAA_PAGE, SRC / "faa" / "page_current.html", force=force).read_text(errors="replace")
    prev = download(FAA_PREV, SRC / "faa" / "page_previous.html", force=force).read_text(errors="replace")
    links: dict[int, str] = {}
    for html in (prev, cur):
        for href in re.findall(r'href="([^"]+\.xlsx)"', html):
            name = href.rsplit("/", 1)[-1].lower()
            if "all" in name and "enplane" in name and "cargo" not in name:
                m = re.search(r"cy(\d{4}|\d{2})", name)
                if m:
                    y = int(m.group(1))
                    y = y + 2000 if y < 100 else y
                    links[y] = href if href.startswith("http") else FAA_HOST + href
        m = re.search(r"(?i)cy12allenplanements", html)
    # 2012 is named CY12AllEnplanements.xlsx; 2021 to 2024 sit behind per-year landing pages.
    for href in re.findall(r'href="([^"]+/CY12AllEnplanements\.xlsx)"', prev):
        links.setdefault(2012, FAA_HOST + href)
    for y in range(2021, 2025):
        if y not in links:
            page = download(f"{FAA_PAGE}/cy{y % 100}_all_enplanements", SRC / "faa" / f"page_cy{y}.html", force=force).read_text(errors="replace")
            for href in re.findall(r'href="([^"]+\.xlsx)"', page):
                if "all" in href.lower() and "enplane" in href.lower():
                    links[y] = FAA_HOST + href
    return links


def fetch_faa(force: bool) -> dict[int, Path]:
    files = {}
    for y, url in sorted(faa_links(force).items()):
        if y < 2011:
            continue
        files[y] = download(url, SRC / "faa" / f"cy{y}-all-enplanements.xlsx", force=force)
    return files


# ---------------------------------------------------------------------------
# Part 1: parse each source into one long temp table
# ---------------------------------------------------------------------------
def xlsx_sheets(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as z:
        wb = z.read("xl/workbook.xml").decode("utf-8", "replace")
    return [s.replace("&amp;", "&") for s in re.findall(r'<sheet [^>]*name="([^"]*)"', wb)]


LOAD_STATS: dict = {}


def load_faa(con, files: dict[int, Path]) -> int:
    con.execute("""CREATE OR REPLACE TEMP TABLE t_faa_raw (source VARCHAR, skey VARCHAR, sname VARCHAR, sregion VARCHAR,
        year INTEGER, period VARCHAR, metric VARCHAR, value DOUBLE, flag VARCHAR, icao VARCHAR, iata VARCHAR, faa VARCHAR, extra VARCHAR,
        rnk INTEGER)""")
    n = 0
    for y, f in sorted(files.items()):
        loaded = False
        for sheet in xlsx_sheets(f):
            cols = [r[0] for r in con.execute(
                f"DESCRIBE SELECT * FROM read_xlsx('{f.as_posix()}', sheet='{sheet}', header=true, all_varchar=true)").fetchall()]
            if "Locid" not in cols:
                continue
            ycol = next((c for c in cols if re.fullmatch(rf"CY\s*{y % 100}\s+Enplanements", c)), None)
            if ycol is None:
                continue
            sl = next((c for c in cols if c in ("S/L", "Arpt Category")), None)
            hub = next((c for c in cols if c in ("Hub", "Hub Size")), None)
            con.execute(f"""INSERT INTO t_faa_raw
                SELECT 'faa_enplanements', trim("Locid"), trim("Airport Name"), trim("ST"), {y}, 'calendar year', 'enplanements',
                       try_cast("{ycol}" AS DOUBLE), NULL, NULL, NULL, trim("Locid"),
                       {f'"{sl}"' if sl else "NULL"} || '/' || coalesce({f'"{hub}"' if hub else "NULL"}, ''),
                       try_cast("Rank" AS INTEGER)
                FROM read_xlsx('{f.as_posix()}', sheet='{sheet}', header=true, all_varchar=true)
                WHERE regexp_matches(trim("Locid"), '^[A-Z0-9]{{3,4}}$') AND try_cast("{ycol}" AS DOUBLE) IS NOT NULL""")
            loaded = True
            break
        if not loaded:
            raise SystemExit(f"no enplanement sheet found in {f}")
    # A Locid listed twice in one year's workbook is an artefact of the FAA sheet, not two airports: the series has one
    # value per airport and year. Rule: keep the row with the larger enplanement count (ties: the better, i.e. lower, Rank).
    # The kept row is the one whose prior-year column continues the previous year's published figure (checked for the
    # one case seen, EWU 2022: 1,111 continues 652; the dropped row shows 1 against 0).
    con.execute("""CREATE OR REPLACE TEMP TABLE faa_dupes AS
        SELECT skey, year, list(value ORDER BY value DESC, rnk NULLS LAST) AS vals FROM t_faa_raw GROUP BY 1, 2 HAVING count(*) > 1""")
    con.execute("""CREATE OR REPLACE TEMP TABLE t_faa AS
        SELECT * EXCLUDE (rnk, rn) FROM (SELECT *, row_number() OVER (PARTITION BY skey, year ORDER BY value DESC, rnk NULLS LAST) AS rn
                                         FROM t_faa_raw) WHERE rn = 1""")
    LOAD_STATS["faa_dupes"] = con.execute("SELECT skey, year, vals FROM faa_dupes ORDER BY 1, 2").fetchall()
    LOAD_STATS["faa_dropped"] = con.execute("SELECT (SELECT count(*) FROM t_faa_raw) - (SELECT count(*) FROM t_faa)").fetchone()[0]
    n = con.execute("SELECT count(*) FROM t_faa").fetchone()[0]
    return n


def load_eurostat(con, tsv_gz: Path, codes: Path) -> int:
    sub = TMP / "avia_paoa_pas_crd.tsv"
    keep = 0
    with gzip.open(tsv_gz, "rt", encoding="utf-8") as src, sub.open("w", encoding="utf-8") as dst:
        header = next(src)
        dst.write(header)
        for line in src:
            if line.startswith("A,PAS,PAS_CRD,") and ",TOTAL,TOTAL" in line[:60]:
                dst.write(line)
                keep += 1
    log(f"eurostat: kept {keep} annual PAS_CRD TOTAL/TOTAL series")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE es_raw AS
        SELECT * FROM read_csv('{sub.as_posix()}', delim='\t', header=true, all_varchar=true, quote='')""")
    cols = [r[0] for r in con.execute("DESCRIBE es_raw").fetchall()]
    keycol = cols[0]
    years = [c for c in cols[1:] if re.fullmatch(r"\d{4}\s*", c)]
    union = " UNION ALL ".join(
        f"""SELECT split_part("{keycol}", ',', 4) AS rep_airp, {int(c)} AS year, trim("{c}") AS cell FROM es_raw""" for c in years)
    LOAD_STATS["es_na_cells"] = con.execute(
        f"SELECT count(*) FROM ({union}) WHERE cell LIKE ':%'").fetchone()[0]
    con.execute(f"""CREATE OR REPLACE TEMP TABLE es_long AS
        SELECT rep_airp, year,
               try_cast(regexp_extract(cell, '^([0-9]+)', 1) AS DOUBLE) AS value,
               NULLIF(trim(regexp_extract(cell, '^[0-9]+\\s*(.*)$', 1)), '') AS flag
        FROM ({union}) WHERE cell <> ':' AND regexp_matches(cell, '^[0-9]')""")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE es_names AS
        SELECT column0 AS rep_airp, column1 AS label
        FROM read_csv('{codes.as_posix()}', delim='\t', header=false, all_varchar=true, quote='')""")
    con.execute("""CREATE OR REPLACE TEMP TABLE t_eurostat AS
        SELECT 'eurostat_avia_paoa' AS source, l.rep_airp AS skey, n.label AS sname, split_part(l.rep_airp, '_', 1) AS sregion,
               l.year, 'calendar year' AS period, 'passengers_carried' AS metric, l.value, l.flag,
               split_part(l.rep_airp, '_', 2) AS icao, NULL::VARCHAR AS iata, NULL::VARCHAR AS faa, NULL::VARCHAR AS extra
        FROM es_long l LEFT JOIN es_names n USING (rep_airp)
        WHERE regexp_matches(split_part(l.rep_airp, '_', 2), '^[A-Z0-9]{4}$')""")
    return con.execute("SELECT count(*) FROM t_eurostat").fetchone()[0]


def load_statcan(con, zpath: Path) -> int:
    d = SRC / "statcan"
    d.mkdir(exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():
            if n.endswith("23100253.csv"):
                (d / "23100253.csv").write_bytes(z.read(n))
    con.execute(f"""CREATE OR REPLACE TEMP TABLE t_statcan AS
        SELECT 'statcan_23100253' AS source, GEO AS skey, GEO AS sname,
               regexp_extract(GEO, ', ([^,]+)$', 1) AS sregion, CAST(REF_DATE AS INTEGER) AS year, 'calendar year' AS period,
               CASE "Air passenger traffic" WHEN 'Total, passengers enplaned and deplaned' THEN 'passengers_enplaned_deplaned'
                    ELSE 'passengers_enplaned' END AS metric,
               CAST(VALUE AS DOUBLE) AS value, NULLIF(STATUS, '') AS flag, NULL::VARCHAR AS icao, NULL::VARCHAR AS iata,
               NULL::VARCHAR AS faa, NULL::VARCHAR AS extra
        FROM read_csv('{(d / '23100253.csv').as_posix()}', header=true, all_varchar=true)
        WHERE "Air passenger traffic" IN ('Total, passengers enplaned and deplaned', 'Passengers enplaned')
          AND GEO LIKE '%, %' AND VALUE IS NOT NULL AND VALUE <> ''""")
    LOAD_STATS["sc_dropped"] = con.execute(f"""SELECT coalesce(nullif(STATUS, ''), '(blank)'), count(*)
        FROM read_csv('{(d / '23100253.csv').as_posix()}', header=true, all_varchar=true)
        WHERE "Air passenger traffic" IN ('Total, passengers enplaned and deplaned', 'Passengers enplaned')
          AND GEO LIKE '%, %' AND (VALUE IS NULL OR VALUE = '') GROUP BY 1 ORDER BY 2 DESC""").fetchall()
    return con.execute("SELECT count(*) FROM t_statcan").fetchone()[0]


def load_bitre(con, csv: Path) -> int:
    con.execute(f"""CREATE OR REPLACE TEMP TABLE t_bitre AS
        SELECT 'bitre_airport_traffic' AS source, AIRPORT AS skey, AIRPORT AS sname, NULL::VARCHAR AS sregion,
               CAST(Year_Ended_June AS INTEGER) AS year, 'year ended 30 June' AS period, 'passenger_movements_rpt' AS metric,
               CAST(Pax_Total AS DOUBLE) AS value, NULL::VARCHAR AS flag, NULL::VARCHAR AS icao, NULL::VARCHAR AS iata,
               NULL::VARCHAR AS faa, NULL::VARCHAR AS extra
        FROM read_csv('{csv.as_posix()}', header=true, all_varchar=true)
        WHERE AIRPORT <> 'TOTAL AUSTRALIA' AND try_cast(Pax_Total AS DOUBLE) IS NOT NULL""")
    return con.execute("SELECT count(*) FROM t_bitre").fetchone()[0]


# ---------------------------------------------------------------------------
# Part 2: matching to OurAirports
# ---------------------------------------------------------------------------
def name_match(con, source: str, country: str, overrides: dict[str, str], region_col: bool) -> None:
    """Match name-keyed series (one row per distinct skey) to OurAirports by name; create temp table nm_<source>."""
    tbl = {"statcan_23100253": "t_statcan", "bitre_airport_traffic": "t_bitre"}[source]
    prov_case = "CASE sregion " + " ".join(f"WHEN '{k}' THEN 'CA-{v}'" for k, v in CA_PROV.items()) + " END" if region_col else "NULL"
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE nm_keys AS
    SELECT skey, sname, sregion, {prov_case} AS iso_region,
           CASE WHEN {str(region_col).upper()} THEN trim(regexp_replace(skey, ', [^,]+$', '')) ELSE skey END AS bare, peak
    FROM (SELECT skey, any_value(sname) AS sname, any_value(sregion) AS sregion,
                 max(value) FILTER (WHERE metric IN ('passengers_enplaned_deplaned', 'passenger_movements_rpt')) AS peak
          FROM {tbl} GROUP BY skey)""")
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE nm_cand AS
    SELECT skey, id, type_rank, has_code, sched,
           CASE WHEN nb = nname THEN 1.0 WHEN nb = nmuni THEN 0.99
                WHEN length(nb) >= 8 AND contains(nname, nb) THEN 0.96
                WHEN jw >= 0.95 THEN jw END AS score,
           CASE WHEN nb = nname THEN 'name_exact' WHEN nb = nmuni THEN 'municipality_exact' ELSE 'name_similar' END AS rule
    FROM (SELECT k.skey, o.id, o.type_rank, norm_name(k.bare) AS nb, o.nname, norm_name(a.municipality) AS nmuni,
                 jaro_winkler_similarity(norm_name(k.bare), o.nname) AS jw,
                 (o.icao_code IS NOT NULL OR o.iata_code IS NOT NULL) AS has_code, coalesce(a.scheduled_service = 'yes', false) AS sched
          FROM nm_keys k
          JOIN oa o ON o.type_rank >= 4 AND o.family IN ('airport', 'seaplane')
          JOIN airports_raw a ON a.id = o.id AND a.iso_country = '{country}'
          WHERE (k.iso_region IS NULL OR a.iso_region = k.iso_region) AND norm_name(k.bare) <> '')""")
    con.execute("""
    CREATE OR REPLACE TEMP TABLE nm_best AS
    SELECT skey, id AS ourairports_id, rule AS match_rule,
           CASE WHEN rule = 'name_exact' THEN 'high' ELSE 'medium' END AS match_confidence, round(score, 3) AS score
    FROM (SELECT *, row_number() OVER (PARTITION BY skey ORDER BY score DESC, sched DESC, has_code DESC, type_rank DESC, id) rn
          FROM nm_cand WHERE score IS NOT NULL) WHERE rn = 1""")
    for name, code in overrides.items():
        row = con.execute("SELECT id FROM oa WHERE ident = ? OR icao_code = ? OR gps_code = ? ORDER BY type_rank DESC LIMIT 1",
                          [code, code, code]).fetchone()
        if not row:
            raise SystemExit(f"override {name} -> {code}: no such OurAirports row")
        con.execute("DELETE FROM nm_best WHERE skey = ?", [name])
        con.execute("INSERT INTO nm_best VALUES (?, ?, 'manual_name_table', 'medium', NULL)", [name, row[0]])
    con.execute(f"CREATE OR REPLACE TEMP TABLE nm_{source} AS SELECT * FROM nm_best")


# A value is nulled when its own flag says it is suppressed, unavailable or too unreliable to publish. The sources
# normally publish no number for such cells (Eurostat ':' and Statistics Canada 'x' and '..' have a blank value and are
# dropped at load), so this is a guard: it nulls nothing in the current release and the README reports the count.
NULL_FLAGS_SC = ("x", "..", "...", "F", "<LOD")
NULL_FLAGS_ES = ("c", "z")


def build_parquet(files: dict) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = oa.connect()
    refmatch.prepare(con)
    n_es = load_eurostat(con, files["eurostat"], files["eurostat_codes"])
    n_faa = load_faa(con, files["faa"])
    n_sc = load_statcan(con, files["statcan"])
    n_bi = load_bitre(con, files["bitre"])
    log(f"loaded rows: eurostat {n_es}, faa {n_faa}, statcan {n_sc}, bitre {n_bi}")
    con.execute("""CREATE OR REPLACE TEMP TABLE alldata AS
        SELECT * FROM t_eurostat UNION ALL SELECT * FROM t_faa UNION ALL SELECT * FROM t_statcan UNION ALL SELECT * FROM t_bitre""")
    # one sid per (source, key)
    con.execute("""CREATE OR REPLACE TEMP TABLE skeys AS
        SELECT row_number() OVER (ORDER BY source, skey) AS sid, source, skey, any_value(sname) AS sname,
               any_value(sregion) AS sregion, any_value(icao) AS icao, any_value(faa) AS faa
        FROM alldata GROUP BY source, skey""")
    # code-keyed sources through refmatch
    con.execute("""CREATE OR REPLACE TEMP TABLE src AS
        SELECT sid, sname AS name, NULL::DOUBLE AS lon, NULL::DOUBLE AS lat, icao, NULL::VARCHAR AS iata, NULL::VARCHAR AS faa,
               NULL::VARCHAR AS wiki, 'airport' AS family
        FROM skeys WHERE source = 'eurostat_avia_paoa'
        UNION ALL
        SELECT sid, sname, NULL, NULL, NULL, NULL, faa, NULL, 'airport' FROM skeys WHERE source = 'faa_enplanements'""")
    mstats = refmatch.match(con, "src", "code_match")
    # FAA: the LID must be in a US state or territory; reject matches in other countries.
    con.execute("""CREATE OR REPLACE TEMP TABLE faa_state AS
        SELECT s.sid, s.sregion,
               CASE WHEN s.sregion IN ('PR', 'GU', 'VI', 'AS', 'MP') THEN s.sregion ELSE 'US' END AS cc
        FROM skeys s WHERE s.source = 'faa_enplanements'""")
    con.execute("""DELETE FROM code_match WHERE sid IN (
        SELECT f.sid FROM faa_state f JOIN code_match m ON m.sid = f.sid JOIN airports_raw a ON a.id = m.ourairports_id
        WHERE a.iso_country <> f.cc)""")
    # name-keyed sources
    name_match(con, "statcan_23100253", "CA", STATCAN_OVERRIDES, True)
    name_match(con, "bitre_airport_traffic", "AU", BITRE_OVERRIDES, False)
    con.execute("""CREATE OR REPLACE TEMP TABLE key_match AS
        SELECT sid, ourairports_id, match_rule, match_confidence FROM code_match
        UNION ALL SELECT k.sid, n.ourairports_id, n.match_rule, n.match_confidence
                  FROM skeys k JOIN nm_statcan_23100253 n ON n.skey = k.skey WHERE k.source = 'statcan_23100253'
        UNION ALL SELECT k.sid, n.ourairports_id, n.match_rule, n.match_confidence
                  FROM skeys k JOIN nm_bitre_airport_traffic n ON n.skey = k.skey WHERE k.source = 'bitre_airport_traffic'""")
    # Two source keys can map to one OurAirports row (a renamed airport, or a code that changed). Their years may
    # not overlap, in which case they continue one series; if they overlap we keep only the larger and unlink the rest.
    groups: dict = {}
    for src_, oid, sid, skey, years, tot in con.execute("""
            SELECT k.source, m.ourairports_id, k.sid, k.skey, list(DISTINCT d.year), sum(d.value)
            FROM key_match m JOIN skeys k USING (sid) JOIN alldata d ON d.source = k.source AND d.skey = k.skey
            GROUP BY ALL""").fetchall():
        groups.setdefault((src_, oid), []).append((tot or 0, sid, skey, set(years)))
    unlinked = []
    for (src_, oid), keys in groups.items():
        if len(keys) < 2:
            continue
        kept: list = []
        for tot, sid, skey, yrs in sorted(keys, key=lambda t: -t[0]):
            if any(yrs & k[3] for k in kept):
                con.execute("DELETE FROM key_match WHERE sid = ?", [sid])
                unlinked.append((src_, skey, oid))
            else:
                kept.append((tot, sid, skey, yrs))
    log(f"unlinked {len(unlinked)} source keys whose years overlap a larger key on the same OurAirports row: {unlinked[:6]}")
    meta = {m: v for m, v in METRICS.items()}
    metric_case = "CASE d.metric " + " ".join(f"WHEN '{m}' THEN '{v['count_basis']}'" for m, v in meta.items()) + " END"
    lic_case = "CASE d.source " + " ".join(f"WHEN '{s}' THEN '{v['license']}'" for s, v in SOURCES.items()) + " END"
    att_case = "CASE d.source " + " ".join(f"WHEN '{s}' THEN '{v['attribution'].replace(chr(39), chr(39) * 2)}'" for s, v in SOURCES.items()) + " END"
    NULL_FLAGS_SC_SQL = "(" + ", ".join(f"'{x}'" for x in NULL_FLAGS_SC) + ")"
    NULL_FLAGS_ES_SQL = "(" + ", ".join(f"'{x}'" for x in NULL_FLAGS_ES) + ")"
    sql = f"""
    WITH j AS (
      SELECT d.*, k.sid, m.ourairports_id, m.match_rule, m.match_confidence
      FROM alldata d JOIN skeys k ON k.source = d.source AND k.skey = d.skey
      LEFT JOIN key_match m ON m.sid = k.sid),
    w AS (
      SELECT j.*,
             max(year) OVER (PARTITION BY source, metric, coalesce(ourairports_id, -sid)) AS series_latest_year,
             max(value) FILTER (WHERE year = 2019) OVER (PARTITION BY source, metric, coalesce(ourairports_id, -sid)) AS value_2019
      FROM j)
    SELECT row_number() OVER (ORDER BY source, skey, metric, year)::INTEGER AS row_id,
           w.source, {lic_case.replace('d.source', 'w.source')} AS source_license,
           {att_case.replace('d.source', 'w.source')} AS source_attribution,
           w.metric, {metric_case.replace('d.metric', 'w.metric')} AS count_basis,
           w.year::INTEGER AS year, w.period,
           CASE WHEN (w.source = 'statcan_23100253' AND w.flag IN {NULL_FLAGS_SC_SQL})
                  OR (w.source = 'eurostat_avia_paoa' AND w.flag IN {NULL_FLAGS_ES_SQL}) THEN NULL ELSE w.value::BIGINT END AS value,
           w.flag AS value_flag,
           w.skey AS source_airport_key, w.sname AS source_airport_name, w.sregion AS source_region,
           w.icao, w.iata, w.faa,
           w.ourairports_id, o.ident AS ourairports_ident, o.name AS ourairports_name,
           o.iata_code AS ourairports_iata_code, a.iso_country AS ourairports_iso_country,
           w.match_rule AS ourairports_match_rule, w.match_confidence AS ourairports_match_confidence,
           (w.year = w.series_latest_year) AS is_latest_year,
           w.series_latest_year::INTEGER AS series_latest_year,
           w.value_2019::BIGINT AS value_2019,
           CASE WHEN w.metric IN ('enplanements', 'passengers_enplaned') THEN 'boardings (departures only)'
                ELSE 'two-way (arrivals plus departures)' END AS basis_class,
           CASE WHEN w.value >= CASE WHEN w.metric IN ('enplanements', 'passengers_enplaned') THEN 5000000 ELSE 10000000 END THEN 3
                WHEN w.value >= CASE WHEN w.metric IN ('enplanements', 'passengers_enplaned') THEN 500000 ELSE 1000000 END THEN 2
                ELSE 1 END::INTEGER AS tile_rank,
           coalesce(o.iata_code, w.faa, nullif(w.icao, ''), left(w.sname, 24)) AS label,
           CASE WHEN w.value_2019 > 0 AND w.year > 2019 THEN round(100.0 * (w.value - w.value_2019) / w.value_2019, 1) END AS change_vs_2019_pct,
           coalesce(CASE w.source WHEN 'eurostat_avia_paoa' THEN 'Eurostat' WHEN 'faa_enplanements' THEN 'FAA'
                    WHEN 'statcan_23100253' THEN 'Statistics Canada' ELSE 'BITRE' END, '') AS source_short,
           CASE WHEN w.ourairports_id IS NOT NULL THEN ST_AsWKB(ST_Point(o.lon, o.lat)) END AS geometry
    FROM w LEFT JOIN oa o ON o.id = w.ourairports_id LEFT JOIN airports_raw a ON a.id = w.ourairports_id
    ORDER BY row_id"""
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows written {n}")
    nulled = con.execute(f"SELECT count(*) FROM '{PARQUET.as_posix()}' WHERE value IS NULL").fetchone()[0]
    log(f"values nulled because of a suppression flag: {nulled}; faa duplicate workbook rows dropped: {LOAD_STATS['faa_dropped']}")
    return {"rows": n, "match": mstats, "load": dict(LOAD_STATS), "nulled": nulled, "unlinked": unlinked, "loaded": {"eurostat": n_es, "faa": n_faa, "statcan": n_sc, "bitre": n_bi}}


# ---------------------------------------------------------------------------
# Part 3: PMTiles (latest-year rows that have a geometry)
# ---------------------------------------------------------------------------
TILE_PROPS = ["row_id", "source", "source_short", "metric", "count_basis", "basis_class", "year", "value", "label",
              "source_airport_key", "source_airport_name", "ourairports_id", "ourairports_ident", "ourairports_name",
              "ourairports_match_confidence", "value_2019", "change_vs_2019_pct", "tile_rank"]


def build_tiles() -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    sub = TMP / "latest_unsorted.parquet"
    con.execute(f"""COPY (SELECT * FROM '{PARQUET.as_posix()}' WHERE is_latest_year AND geometry IS NOT NULL ORDER BY row_id)
                    TO '{sub.as_posix()}' (FORMAT parquet, COMPRESSION zstd)""")
    latest = TMP / "latest.parquet"
    gpio_sort(sub, latest)
    sub.unlink()
    extra = ["--min-zoom", "0", "--feature-order", "tile_rank:asc", "--entry-zoom", "tile_rank:3=0,2=4"]
    t = tylertoo(latest, PMTILES, layer=ID, name="Passenger traffic, latest year",
                 description="Latest-year passenger figure per source series, drawn at the matched OurAirports point",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=extra, max_zoom="9")
    t["command"] = t["command"].replace("latest.parquet", "passenger-traffic.parquet (rows with is_latest_year and a geometry)")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 4: styles. Tiles hold latest-year rows only, so styles never need a year filter. Rows of the two
# counting bases are never put on one legend: each size/colour ramp filters on `basis_class`.
# ---------------------------------------------------------------------------
TWO_WAY = "two-way (arrivals plus departures)"
BOARD = "boardings (departures only)"
TW_COLORS = [(100_000, "#fed976"), (500_000, "#feb24c"), (1_000_000, "#fd8d3c"), (5_000_000, "#fc4e2a"),
             (10_000_000, "#e31a1c"), (25_000_000, "#b10026"), (50_000_000, "#67001f")]
TW_BASE = "#ffffb2"
BD_COLORS = [(50_000, "#c6dbef"), (250_000, "#9ecae1"), (500_000, "#6baed6"), (2_500_000, "#4292c6"),
             (5_000_000, "#2171b5"), (12_500_000, "#08519c"), (25_000_000, "#08306b")]
BD_BASE = "#eff3ff"
CHG_COLORS = [(-75, "#b2182b"), (-50, "#d6604d"), (-25, "#f4a582"), (-5, "#f7f7f7"), (5, "#92c5de"), (25, "#4393c3"), (50, "#2166ac")]
CHG_BASE = "#67001f"
YEAR_COLORS = [(2019, "#9ecae1"), (2020, "#6baed6"), (2022, "#4292c6"), (2023, "#2171b5"), (2024, "#08519c"), (2025, "#08306b")]
YEAR_BASE = "#d0d0d0"
SRC_COLORS = [("Eurostat", "#3949ab"), ("FAA", "#e65100"), ("Statistics Canada", "#c62828"), ("BITRE", "#00897b")]
BASIS_COLORS = [(TWO_WAY, "#d84315"), (BOARD, "#1565c0")]


def _radius(field, edges_small):
    a, b, c = edges_small
    return ["interpolate", ["linear"], ["zoom"],
            1, ["step", ["get", field], 1.8, a, 2.8, b, 4.4, c, 6.0],
            5, ["step", ["get", field], 3.0, a, 4.6, b, 7.0, c, 9.5],
            9, ["step", ["get", field], 5.0, a, 7.0, b, 10.0, c, 14.0]]


RAD_TW = _radius("value", (1_000_000, 10_000_000, 50_000_000))
RAD_BD = _radius("value", (500_000, 5_000_000, 25_000_000))
RAD_FLAT = ["interpolate", ["linear"], ["zoom"], 1, 2.0, 5, 3.4, 9, 5.5]
VSORT = ["get", "value"]


def circle(layer_id, color, *, radius, flt=None, opacity=0.85, sort=VSORT):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius, "circle-opacity": opacity},
             "layout": {"circle-sort-key": sort}}
    if flt:
        layer["filter"] = flt
    return layer


def basis_filter(b):
    return ["match", ["get", "basis_class"], b, True, False]


STYLES = [
    {"file": "latest-two-way.json", "default": True, "title": "Latest figure, arrivals plus departures",
     "description": "Each series' most recent year, for the sources that count passengers arriving and departing (Eurostat, Statistics Canada total, BITRE), stepped from pale yellow (under 100,000) to dark maroon (50 million or more). FAA boardings are not on this map because they are about half of a two-way count; see the 'boardings' style. Airports shown can have different latest years; see 'Year of the latest figure'."},
    {"file": "boardings.json", "default": False, "title": "Latest figure, boardings only",
     "description": "Each series' most recent year, for the sources that count passengers boarding only (FAA enplanements, Statistics Canada 'passengers enplaned'), stepped from pale to dark blue on a scale of half the two-way one: the bands are 50,000, 250,000, 500,000, 2.5 million, 5 million, 12.5 million and 25 million. Do not read a blue dot against a yellow-red dot of the two-way style."},
    {"file": "change-vs-2019.json", "default": False, "title": "Change from 2019 to the latest year",
     "description": "Percentage change of a series' latest year against its own 2019 value (same source and metric), red for falls and blue for rises: below -75%, -75 to -50, -50 to -25, -25 to -5, within 5% (white), +5 to +25, +25 to +50, +50% or more. A ratio inside one series, so it can sit on one legend across sources, but the latest year differs by source and airport."},
    {"file": "source.json", "default": False, "title": "Source",
     "description": "Colour by publisher: Eurostat (indigo), FAA (orange), Statistics Canada (red), BITRE (teal). Coverage map: the UK has only old Eurostat series, and most of Africa, Asia and South America are missing from these four sources."},
    {"file": "latest-year.json", "default": False, "title": "Year of the latest figure",
     "description": "Grey: latest figure from before 2019. Blue shades: 2019, 2020 to 2021, 2022, 2023, 2024, 2025 or later. Airports whose series ended years ago are still on the other maps with their last figure."},
    {"file": "count-basis.json", "default": False, "title": "Counting basis",
     "description": "Orange: the figure counts arrivals plus departures. Blue: the figure counts boardings only (departures). Shows which airports can be read on which of the two maps."},
    {"file": "labelled.json", "default": False, "title": "Busiest airports, labelled",
     "description": "Two-way figures coloured as in the default style; airports with 10 million or more are labelled with the IATA code (or the source's code or name) from zoom 3 and with the OurAirports name from zoom 6."},
]


def write_styles(f) -> None:
    s = {}
    s["latest-two-way.json"] = style_doc(ID, PMTILES.name, "Passenger traffic: latest year, two-way", [
        circle("two-way", step("value", TW_BASE, TW_COLORS), radius=RAD_TW, flt=basis_filter(TWO_WAY))], ATTRIBUTION)
    s["boardings.json"] = style_doc(ID, PMTILES.name, "Passenger traffic: latest year, boardings", [
        circle("boardings", step("value", BD_BASE, BD_COLORS), radius=RAD_BD, flt=basis_filter(BOARD))], ATTRIBUTION)
    s["change-vs-2019.json"] = style_doc(ID, PMTILES.name, "Passenger traffic: change from 2019", [
        circle("change", step("change_vs_2019_pct", CHG_BASE, CHG_COLORS), radius=RAD_FLAT,
               flt=["has", "change_vs_2019_pct"], sort=["abs", ["get", "change_vs_2019_pct"]])], ATTRIBUTION)
    s["source.json"] = style_doc(ID, PMTILES.name, "Passenger traffic by source", [
        circle("source", match("source_short", [(k, c) for k, c in SRC_COLORS if k in f["short_present"]]), radius=RAD_FLAT)],
        ATTRIBUTION)
    s["latest-year.json"] = style_doc(ID, PMTILES.name, "Passenger traffic: year of the latest figure", [
        circle("year", step("year", YEAR_BASE, YEAR_COLORS), radius=RAD_FLAT, sort=["get", "year"])], ATTRIBUTION)
    s["count-basis.json"] = style_doc(ID, PMTILES.name, "Passenger traffic: counting basis", [
        circle("basis", match("basis_class", BASIS_COLORS), radius=RAD_FLAT)], ATTRIBUTION)
    lab_filter = ["all", basis_filter(TWO_WAY), [">=", ["get", "value"], 10_000_000]]
    s["labelled.json"] = style_doc(ID, PMTILES.name, "Passenger traffic: busiest airports labelled", [
        circle("two-way", step("value", TW_BASE, TW_COLORS), radius=RAD_TW, flt=basis_filter(TWO_WAY)),
        {"id": "labels", "type": "symbol", "source": ID, "source-layer": ID, "minzoom": 3, "filter": lab_filter,
         "layout": {"text-field": ["step", ["zoom"], ["get", "label"], 6, ["coalesce", ["get", "ourairports_name"], ["get", "label"]]],
                    "text-font": ["Noto Sans Regular"], "text-size": 11, "text-offset": [0, 1.0], "text-anchor": "top",
                    "symbol-sort-key": ["-", 0, ["get", "value"]]},
         "paint": {"text-color": "#3b0a0a", "text-halo-color": "#ffffff", "text-halo-width": 1.2}}],
        ATTRIBUTION, labels=True)
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 5: facts and docs
# ---------------------------------------------------------------------------
def facts(info) -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial")
    p = PARQUET.as_posix()
    rows = lambda sql: con.execute(sql).fetchall()
    one = lambda sql: con.execute(sql).fetchone()[0]
    f = {"info": info}
    f["n"] = one(f"SELECT count(*) FROM '{p}'")
    f["with_geom"] = one(f"SELECT count(geometry) FROM '{p}'")
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    f["per_metric"] = rows(f"""SELECT source, metric, count(*), min(year), max(year), count(DISTINCT source_airport_key),
        count(DISTINCT source_airport_key) FILTER (WHERE ourairports_id IS NOT NULL), count(DISTINCT ourairports_id)
        FROM '{p}' GROUP BY ALL ORDER BY 1, 2""")
    f["per_source"] = rows(f"""SELECT source, count(*) AS n_rows, count(ourairports_id) AS matched_rows,
        count(DISTINCT source_airport_key) AS keys, count(DISTINCT source_airport_key) FILTER (WHERE ourairports_id IS NOT NULL) AS matched_keys,
        min(year), max(year),
        sum(value) FILTER (WHERE is_latest_year) AS latest_volume,
        sum(value) FILTER (WHERE is_latest_year AND ourairports_id IS NOT NULL) AS latest_volume_matched
        FROM '{p}' GROUP BY 1 ORDER BY 1""")
    f["key_rules"] = rows(f"""SELECT source, coalesce(ourairports_match_rule, 'none'), count(DISTINCT source_airport_key)
        FROM '{p}' GROUP BY ALL ORDER BY 1, 3 DESC""")
    f["conf"] = rows(f"""SELECT source, coalesce(ourairports_match_confidence, 'none'), count(DISTINCT source_airport_key)
        FROM '{p}' GROUP BY ALL ORDER BY 1, 3 DESC""")
    f["latest_years"] = rows(f"""SELECT source, series_latest_year, count(DISTINCT source_airport_key) FROM '{p}'
        WHERE is_latest_year GROUP BY ALL ORDER BY 1, 2 DESC""")
    f["tile_rows"] = one(f"SELECT count(*) FROM '{p}' WHERE is_latest_year AND geometry IS NOT NULL")
    f["flags"] = rows(f"SELECT source, value_flag, count(*) FROM '{p}' WHERE value_flag IS NOT NULL GROUP BY ALL ORDER BY 1, 3 DESC")
    f["uk_max"] = rows(f"SELECT count(DISTINCT source_airport_key), max(year), count(*), min(year) FROM '{p}' WHERE source = 'eurostat_avia_paoa' AND source_region = 'UK'")[0]
    f["dup_keys"] = one(f"SELECT count(*) FROM (SELECT 1 FROM '{p}' GROUP BY source, source_airport_key, metric, year HAVING count(*) > 1)")
    f["zero_by_source"] = rows(f"SELECT source, count(*), count(*) FILTER (WHERE value_flag IS NOT NULL) FROM '{p}' WHERE value = 0 GROUP BY 1 ORDER BY 2 DESC")
    f["zero_n"] = sum(r[1] for r in f["zero_by_source"])
    f["zero_flags"] = rows(f"SELECT source, value_flag, count(*) FROM '{p}' WHERE value = 0 AND value_flag IS NOT NULL GROUP BY ALL ORDER BY 1, 3 DESC")
    f["zero_drawn"] = one(f"SELECT count(*) FROM '{p}' WHERE value = 0 AND is_latest_year AND geometry IS NOT NULL")
    f["zero_latest"] = one(f"SELECT count(*) FROM '{p}' WHERE value = 0 AND is_latest_year")
    f["null_values"] = one(f"SELECT count(*) FROM '{p}' WHERE value IS NULL")
    f["code_unchecked_keys"] = one(f"SELECT count(DISTINCT source_airport_key) FROM '{p}' WHERE ourairports_match_confidence = 'unchecked'")
    f["spatial_name_keys"] = one(f"SELECT count(DISTINCT source_airport_key) FROM '{p}' WHERE ourairports_match_rule = 'spatial_name'")
    f["short_present"] = [r[0] for r in rows(f"SELECT DISTINCT source_short FROM '{p}'")]
    f["unmatched_top"] = rows(f"""SELECT source, source_airport_name, source_airport_key, max_by(year, value), max(value) FROM '{p}'
        WHERE ourairports_id IS NULL AND is_latest_year AND metric IN ('passengers_carried', 'enplanements', 'passengers_enplaned_deplaned', 'passenger_movements_rpt')
        GROUP BY ALL ORDER BY max(value) DESC LIMIT 8""")
    f["dup_oa"] = one(f"SELECT count(*) FROM (SELECT source, metric, ourairports_id, year FROM '{p}' WHERE ourairports_id IS NOT NULL GROUP BY ALL HAVING count(*) > 1)")
    f["top_two_way"] = rows(f"""SELECT coalesce(ourairports_name, source_airport_name), source_short, year, value FROM '{p}'
        WHERE is_latest_year AND basis_class LIKE 'two-way%' ORDER BY value DESC LIMIT 3""")
    f["change_n"] = one(f"SELECT count(*) FROM '{p}' WHERE is_latest_year AND geometry IS NOT NULL AND change_vs_2019_pct IS NOT NULL")
    return f


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "n/a"


def description(f) -> str:
    return (
        f"Annual passenger counts as one long table, {f['n']:,} rows, one per airport, source, year and metric, from four open sources: "
        f"Eurostat (EU and EFTA airports, avia_paoa), the US FAA (calendar-year enplanements), Statistics Canada (table 23-10-0253-01) and "
        f"Australia's BITRE. The sources count different things (arrivals plus departures, or boardings only), so every row carries a `metric` "
        f"and a `count_basis`, and the maps never put the two on one legend. Rows are matched to [OurAirports](../../ourairports/airports/README.md) "
        f"and drawn at its point; unmatched rows stay in the table without a geometry. There is no current UK data (Eurostat's UK series end in {f['uk_max'][1]}; the UK CAA's licence is unconfirmed) and Brazil is not included (licence pending)."
    )


CODE_RULES = "; ".join(f"`{r}` ({d})" for r, d in refmatch.RULES if r not in ("iata_code", "wikipedia_link"))


def colspec(f):
    es = next(r for r in f["per_source"] if r[0] == "eurostat_avia_paoa")
    return [
        ("row_id", "int32", "Derived. Sequence number of the row after sorting by source, source key, metric and year. Not stable across releases; the natural key is (`source`, `source_airport_key`, `metric`, `year`)."),
        ("source", "string", "Derived. Which publisher: `eurostat_avia_paoa`, `faa_enplanements`, `statcan_23100253` or `bitre_airport_traffic`."),
        ("source_license", "string", "The publisher's licence for this row, as this catalog records it (see the README, 'Source and license')."),
        ("source_attribution", "string", "The attribution wording to keep when reusing this row (see the README)."),
        ("metric", "string", "Derived name of what the number counts, per source: `passengers_carried` (Eurostat PAS_CRD), `enplanements` (FAA), `passengers_enplaned_deplaned` and `passengers_enplaned` (Statistics Canada), `passenger_movements_rpt` (BITRE). The exact definitions are in the README."),
        ("count_basis", "string", "Derived. 'arrivals plus departures' or 'departures only (boardings)'. Two-way counts are roughly twice boardings for the same airport; never add or compare across the two."),
        ("year", "int32", "Reference year. Calendar year for Eurostat, FAA and Statistics Canada; for BITRE the year ended 30 June (`period` says which)."),
        ("period", "string", "'calendar year' or 'year ended 30 June'."),
        ("value", "int64", "The published count of passengers for that airport, year and metric. Unrounded as published (Statistics Canada and Eurostat values are whole numbers). Zero is a published zero, not a missing value: cells the sources mark unavailable or suppressed carry no number and are not rows (see the README, 'Zeros and missing values'). Null only where the row's own flag says suppressed or unavailable (none in this release)."),
        ("value_flag", "string", f"The source's quality flag where it gives one. Eurostat: flags such as `p` (provisional) and `e` (estimated) trail the value in its TSV; Statistics Canada: its STATUS code (`E` use with caution, `F` too unreliable, `A`-`D` quality grades). Non-null on {sum(r[2] for r in f['flags']):,} rows. Not interpreted here."),
        ("source_airport_key", "string", "The key the source uses: Eurostat `REP_AIRP` code (country prefix, underscore, ICAO code, e.g. `DE_EDDF`; the prefix is Eurostat's, not ISO: `EL` Greece, `UK` United Kingdom); FAA Locid; Statistics Canada `GEO` string (name and province); BITRE `AIRPORT` name."),
        ("source_airport_name", "string", "The source's name for the airport: Eurostat's REP_AIRP label, FAA 'Airport Name', Statistics Canada GEO, BITRE AIRPORT."),
        ("source_region", "string", "Eurostat country prefix, FAA state code, or Statistics Canada province name; null for BITRE."),
        ("icao", "string", "ICAO code where the source keys on it (Eurostat); otherwise null. Not looked up from OurAirports: see `ourairports_ident`."),
        ("iata", "string", "Always null: none of the four sources publishes IATA codes. Use `ourairports_iata_code`."),
        ("faa", "string", "FAA location identifier where the source keys on it (FAA); otherwise null."),
        ("ourairports_id", "int64", "Derived. `id` of the matched row in the [OurAirports airports collection](../../ourairports/airports/README.md), or null. Code-keyed sources (Eurostat, FAA) are matched by code through tools/refmatch.py; name-keyed sources (Statistics Canada, BITRE) by name and region with a short table of manual matches. See the README for the rules and rates."),
        ("ourairports_ident", "string", "Derived. `ident` of the matched OurAirports row."),
        ("ourairports_name", "string", "Derived. `name` of the matched OurAirports row."),
        ("ourairports_iata_code", "string", "Derived. `iata_code` of the matched OurAirports row."),
        ("ourairports_iso_country", "string", "Derived. `iso_country` of the matched OurAirports row."),
        ("ourairports_match_rule", "string", f"Derived. The rule that matched the source key. Code sources: the first rule of `refmatch.RULES` that finds the candidate ({CODE_RULES}). Name sources: `name_exact` (normalised names equal), `municipality_exact`, `name_similar` (name contained in or Jaro-Winkler 0.95 or more) within the same country and, for Canada, province; or `manual_name_table` (a hand-checked entry in the builder)."),
        ("ourairports_match_confidence", "string", "Derived. For name matches: 'high' for an exact name, 'medium' otherwise and for manual entries. For code matches: always 'unchecked' - the code agrees, but the source rows carry no coordinates, so no distance or name check was run. Null where unmatched."),
        ("is_latest_year", "boolean", "Derived. True where `year` is the last year of this series, defined as the same source, metric and OurAirports airport (or the same source key where unmatched). A series that ended in 2012 has its 2012 row flagged."),
        ("series_latest_year", "int32", "Derived. The last year of the series, repeated on every row of it."),
        ("value_2019", "int64", "Derived. The same series' value for 2019, repeated on every row; null where the series has no 2019 row."),
        ("change_vs_2019_pct", "float64", "Derived. 100 * (value - value_2019) / value_2019, rounded to 0.1, for years after 2019 where the 2019 value is above zero."),
        ("basis_class", "string", "Derived. 'two-way (arrivals plus departures)' or 'boardings (departures only)', from `metric`. Used by the map styles to keep the two on separate legends."),
        ("tile_rank", "int32", "Derived. Importance used by the tiles to decide which points survive at low zoom: 3 = two-way value of 10 million or more, or boardings of 5 million or more; 2 = 1 million (two-way) or 500,000 (boardings) or more; 1 otherwise."),
        ("label", "string", "Derived. A short label for maps: OurAirports IATA code, else FAA code, else ICAO code, else the first 24 characters of the source name."),
        ("source_short", "string", "Derived. Publisher name for the source style: Eurostat, FAA, Statistics Canada or BITRE."),
        ("geometry", "geometry", "Derived. The matched OurAirports point (WKB, OGC:CRS84, longitude and latitude), not a position published by the source. Null where there is no match."),
        ("bbox", "struct", "Derived. GeoParquet 1.1 bounding-box covering column; null where the geometry is null."),
    ]


def readme_body(f, tiles) -> str:
    names = {"eurostat_avia_paoa": "Eurostat avia_paoa", "faa_enplanements": "FAA enplanements",
             "statcan_23100253": "Statistics Canada 23-10-0253-01", "bitre_airport_traffic": "BITRE"}
    src_tbl = "\n".join(
        f"| {names[s]} | {nr:,} | {k:,} | {mk:,} ({pct(mk, k)}) | {y0} to {y1} | {pct(lvm, lv)} |"
        for s, nr, mr, k, mk, y0, y1, lv, lvm in f["per_source"])
    met_tbl = "\n".join(f"| `{m}` | {METRICS[m]['count_basis']} | {n:,} | {y0} to {y1} |" for _, m, n, y0, y1, *_ in f["per_metric"])
    rule_tbl = "\n".join(f"| {names[s]} | `{r}` | {n:,} |" for s, r, n in f["key_rules"])
    unm = "; ".join(f"{names[s]}: {nm} ({k}, {y}): {int(v):,}" for s, nm, k, y, v in f["unmatched_top"])
    ly = {}
    for s, y, n in f["latest_years"]:
        ly.setdefault(s, []).append(f"{y}: {n:,}")
    ly_txt = "\n".join(f"  - {names[s]}: " + ", ".join(v[:8]) + (" ..." if len(v) > 8 else "") for s, v in ly.items())
    flags = "; ".join(f"{names[s]} `{fl}`: {n:,}" for s, fl, n in f["flags"]) or "none"
    metric_text = "\n\n".join(f"- **`{m}`** ({v['count_basis']}). {v['text']}" for m, v in METRICS.items())
    uk_keys, uk_max = f["uk_max"][0], f["uk_max"][1]
    zshort = {"eurostat_avia_paoa": "Eurostat", "faa_enplanements": "FAA", "statcan_23100253": "Statistics Canada", "bitre_airport_traffic": "BITRE"}
    zero_txt = ", ".join(f"{zshort[s]} {n:,}" for s, n, _ in f["zero_by_source"])
    zero_es_flag = next((n for s, n, fl in f["zero_by_source"] if s == "eurostat_avia_paoa"), 0)
    zero_es_flag = next((n for s, fl, n in f["zero_flags"] if s == "eurostat_avia_paoa" and fl == "u"), 0)
    u_pos = next((n for s, fl, n in f["flags"] if s == "eurostat_avia_paoa" and fl == "u"), 0) - zero_es_flag
    sc_drop = ", ".join(f"status `{k}` {n:,}" for k, n in f["info"]["load"]["sc_dropped"]) or "none"
    d = f["info"]["load"]["faa_dupes"]
    faa_dupe_txt = "; ".join(f"FAA {k} {y} listed {len(v)} times ({', '.join(f'{int(x):,}' for x in v)})" for k, y, v in d) or "no FAA duplicates"
    top = "; ".join(f"{n} ({s}, {y}): {v:,}" for n, s, y, v in f["top_two_way"])
    return f"""
{description(f)}

## What a row is

One number: the passengers an airport handled in one year, as one source counts them. A row is identified by (`source`, `source_airport_key`, `metric`, `year`). The same airport appears once per source and metric
(Statistics Canada publishes two metrics, so a Canadian airport has two rows a year). Airports are matched to OurAirports, whose point is the row's geometry; it is **not** a position the source published.

| Source | Rows | Source airports | Matched to OurAirports | Years | Matched share of latest-year volume |
|---|---:|---:|---:|---|---:|
{src_tbl}

| `metric` | Counts | Rows | Years |
|---|---|---:|---|
{met_tbl}

## What each metric counts

These are the producers' own words wherever they give a definition, and a statement where they do not.

{metric_text}

## Comparing rows

- **Do not add or compare `enplanements` or `passengers_enplaned` with the two-way metrics.** A boarding count is about half of the arrivals plus departures for the same airport. This catalog derives no combined `passengers_comparable` column: converting boardings to a two-way figure would need an assumption that does not hold at airports with large transit or one-way flows, and none of the sources states one.
- The two-way metrics differ in detail too: Eurostat counts a passenger once per flight number and excludes direct transit; BITRE counts RPT movements only, and an international passenger is one movement (see its definition above); Statistics Canada's glossary does not say how transit is treated. They are the same order of quantity, not the same quantity.
- Years differ: BITRE is the year ended 30 June, the others are calendar years. Latest years per source (airports with that latest year):
{ly_txt}
- The default map and `is_latest_year` use each series' own last year, so an airport whose series ended in 2012 appears there with its 2012 figure; use the year style or filter `series_latest_year` for a fixed year.
- `change_vs_2019_pct` is a ratio inside one series (same source and metric), so it is the one measure that can be put across sources. It is null for airports that did not report in 2019 or have no later year ({f['change_n']:,} latest-year rows with a geometry have a value).

## Coverage gaps

- **United Kingdom: no current data.** Eurostat's series for UK airports (prefix `UK`) are in the table ({uk_keys:,} airports, {f['uk_max'][2]:,} rows, {f['uk_max'][3]} to {uk_max}) but end in {uk_max}. The UK CAA publishes current data, but its licence statement could not be confirmed, so it is not republished (listed as pending in the catalog's source assessment).
- **Brazil: not included.** ANAC's data is open in practice but the licence page could not be read by an automated client; the licence check is pending.
- Eurostat reports airports of the EU, EFTA and some other European countries above its reporting threshold; the FAA covers US airports with commercial service (enplanements only); Statistics Canada and BITRE cover airports in their own countries. Nothing here for Asia, Africa, the Middle East or South America except Turkey in Eurostat.
- Eurostat flags and Statistics Canada status codes are kept in `value_flag`: {flags}.
- BITRE's annual file used is the year-ended-June table; its monthly file is not included.

## Zeros and missing values

{f['zero_n']:,} rows have `value = 0` ({zero_txt}); {f['zero_latest']:,} of them are a series' latest year and {f['zero_drawn']:,} of those are drawn on the maps (they take the lowest colour band, so a pale dot can mean zero). Each source was checked for how it marks a cell with no usable number:

- **Eurostat**: `:` means not available or not disseminated, and carries no number; the builder drops those cells ({f['info']['load']['es_na_cells']:,} annual cells in the series read). A number with a flag keeps the flag. The zeros that remain are published zeros (a reporting country sent 0 passengers carried for that airport and year); {zero_es_flag} of them carry the flag `u` (low reliability), which flags {u_pos:,} non-zero values too. Eurostat's scope note says airports below 15 000 passenger units a year have no obligation to report, though some countries do; a zero is what the reporting country sent.
- **Statistics Canada**: the table's symbol legend marks unavailable (`..`) and suppressed to meet confidentiality (`x`) cells with an empty value. This catalog drops every such cell ({sc_drop}) so none becomes a zero. A `0` with an empty STATUS is a published zero (the legend has a separate symbol `0s` for a value rounded to zero, which does not occur on these rows); those are kept.
- **FAA**: rows whose count is blank or not a number are dropped at load, so they never become zeros. The zeros that remain are numeric `0` cells in the workbook (an airport listed with no boardings that year).
- **BITRE**: the file leaves out airport-years it does not report, and gives `0` with `0` arrivals and departures where it does; those are kept.

Nothing in this release was nulled: a guard sets `value` to null where the row's own flag says suppressed, unavailable or too unreliable to publish (Statistics Canada `x`, `..`, `...`, `F`, `<LOD`; Eurostat `c`, `z`); it nulled {f['null_values']:,} values. A zero here means the source published 0, not that the figure is unknown.

## Duplicate keys

The row key (`source`, `source_airport_key`, `metric`, `year`) is unique: {f['dup_keys']:,} duplicate keys. One was removed at load: {faa_dupe_txt}. Rule: where one FAA Locid is listed twice in a year's workbook, keep the row with the larger count (ties: the lower Rank). Checked when the rule was set: the larger row is also the one whose prior-year column agrees with the series' previous-year value in the earlier workbook, while the dropped row's prior-year column is 0. {f['info']['load']['faa_dropped']:,} workbook row(s) were dropped this way.

## Link to OurAirports

`ourairports_id` is derived. The geometry of a row is the matched OurAirports point; no source here publishes a position. Two procedures are used.

**Code-keyed sources (Eurostat by the ICAO part of `REP_AIRP`, FAA by location identifier).** Candidates are OurAirports rows found by code equality, tried as: {CODE_RULES}. The source rows carry no coordinates, so the distance and name checks of `tools/refmatch.py` (5 km, or 20 km with name similarity 0.70) cannot run, and neither can its spatial fallback. Every candidate is therefore accepted and every code match is `unchecked`: {f['code_unchecked_keys']:,} source airports, none `high` or `medium`, and {f['spatial_name_keys']:,} by `spatial_name`. Where one source key has several candidate rows, the row on which most rules agree wins, then the better rule, then the larger OurAirports type, then the lower `id`. FAA keys must also land in the right country: the matched row's `iso_country` has to be `US`, or the territory named in the FAA `ST` column (PR, GU, VI, AS, MP); candidates elsewhere are discarded, which removed a code collision (a US identifier that is also an ICAO code in Mexico). Nothing else validates a code match.

**Name-keyed sources (Statistics Canada, BITRE).** Candidates are OurAirports airports and seaplane bases of type small airport or larger, in the same country (and, for Canada, the same province). A name scores 1.0 when the normalised names are equal (`name_exact`, confidence `high`), 0.99 when equal to the OurAirports municipality (`municipality_exact`), 0.96 when the source name (eight characters or more) is contained in the OurAirports name, and otherwise its Jaro-Winkler similarity if that is 0.95 or more (`name_similar`); the last three are `medium`. The highest score wins, then a scheduled-service airport, then one with an ICAO or IATA code, then the larger type, then the lower `id`. A short table of manual matches in the builder (`manual_name_table`, `medium`) covers names the rule cannot reach (renamed airports, names that differ from the OurAirports municipality); every entry was checked and the builder stops if a code does not exist. No distance is tested for name matches either.

The name and similarity thresholds are the research dossier's proposals from one snapshot and have not been checked against a labelled set. Normalisation lower-cases, removes accents and words such as international, airport, regional and municipal.
If two source keys land on the same OurAirports airport and their years overlap, only the larger series keeps the link (they may be one airport reported twice); {len(f['info']['unlinked'])} key(s) were unlinked this way: {', '.join(k for _, k, _ in f['info']['unlinked'])}. If the years do not overlap they continue one series (a renamed airport).

| Source | Rule | Source airports |
|---|---|---:|
{rule_tbl}

The largest latest-year figures left unmatched: {unm}. Most unmatched Eurostat keys are old, closed or aggregate codes.
Largest latest-year two-way figures: {top}.

## Source and license

Each row carries its own `source_license` and `source_attribution`. The collection licence is `other` because four licences apply; reusing rows means keeping the attribution of each source you use.

- **Eurostat avia_paoa**: Eurostat's [copyright notice](https://ec.europa.eu/eurostat/help/copyright-notice) says the content "is licensed under the Creative Commons Attribution 4.0 International licence", that reuse "for commercial or non-commercial purposes is authorised provided the source is acknowledged" and that "you can re-use the content provided you acknowledge the source and indicate any changes you have made." Attribution used here: "{SOURCES['eurostat_avia_paoa']['attribution']}"
- **FAA**: the [FAA page]({FAA_PAGE}) carries no licence statement. Under 17 U.S.C. 105(a), "Copyright protection under this title is not available for any work of the United States Government", so this catalog treats the data as public domain. That is this catalog's reading, not an FAA statement. Credit used: "{SOURCES['faa_enplanements']['attribution']}"
- **Statistics Canada**: the [Statistics Canada Open Licence]({STATCAN_LICENCE}) grants "a worldwide, royalty-free, non-exclusive licence to: use, reproduce, publish, freely distribute, or sell the Information", and asks for the wording "Source: Statistics Canada, name of product, reference date." Attribution used here: "{SOURCES['statcan_23100253']['attribution']}" The Open Licence is the Open Government Licence - Canada.
- **BITRE**: the data.gov.au catalogue record for [Airport Traffic Data]({BITRE_PKG}) states `license_title` "Creative Commons Attribution 3.0 Australia" with licence URL {BITRE_LICENCE}. Attribution used here: "{SOURCES['bitre_airport_traffic']['attribution']}"

All four are reshaped here (one row per airport, year and metric; airports matched to OurAirports), which the Eurostat and BITRE licences ask to be indicated. OurAirports data used for matching and geometry is public domain.

## Fixing the data

Report a wrong figure to the publisher; a correction arrives with its next release and this catalog's next build. Wrong matches to OurAirports can be reported against this collection (give the source, key and the OurAirports ident you expect).

## Further reading

- [Eurostat avia_paoa metadata]({EUROSTAT_ESMS}); [FAA passenger boarding data]({FAA_PAGE}); [Statistics Canada table 23-10-0253-01]({STATCAN_PAGE}); [BITRE airport traffic data]({BITRE_PKG})
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/identifiers-traffic.md), sections 4 and 5
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: passenger traffic

A long table: {f['n']:,} rows, one per (source, airport, metric, year); {f['with_geom']:,} rows have a geometry (the matched OurAirports point).
Sources: Eurostat avia_paoa, FAA CY enplanements, Statistics Canada 23-10-0253-01, BITRE Australia. GeoParquet 1.1, WKB point geometry in OGC:CRS84
(longitude, latitude), `bbox` covering column (null where the geometry is null), Hilbert-sorted, zstd. The tiles hold only rows with `is_latest_year` and a geometry ({f['tile_rows']:,} rows).

Data: `{url}`

## The rule that matters

**`value` is not one measure.** Always filter or group on `metric` (or `count_basis`). `enplanements` and `passengers_enplaned` are boardings (about half of a two-way count); `passengers_carried`, `passengers_enplaned_deplaned` and `passenger_movements_rpt` are arrivals plus departures (with differences listed in the README). No column adds or converts between them.

## Keys

| Column | Use |
|---|---|
| `source`, `source_airport_key`, `metric`, `year` | Natural key of a row. |
| `ourairports_id` | Derived link to OurAirports `id`; null on unmatched rows. Join to [airports](../../ourairports/airports/README.md). |
| `icao`, `faa` | Code as the source gives it (Eurostat, FAA); `iata` is always null. |
| `source_license`, `source_attribution` | Keep the attribution of every source whose rows you reuse. |

## Quirks a query will hit

- Series have different latest years: filter on `is_latest_year` for each series' last year, or on `year` for a fixed one.
- BITRE `year` is the year ended 30 June; the rest are calendar years (`period`).
- Geometry is the OurAirports point, so unmatched rows (`ourairports_id IS NULL`) have a null geometry and null `bbox`.
- `ourairports_match_confidence = 'unchecked'` marks code matches (no coordinates in the source to test).
- Two source keys can describe one airport (Eurostat lists EuroAirport Basel-Mulhouse under both `CH_LFSB` and `FR_LFSB` with the same name; Eurostat's documentation read here does not say whether the two are disjoint, so do not add them); where years overlap only the larger key is linked.
- There is no current UK data: Eurostat's UK series end in {f['uk_max'][1]} (see the README).
- Latitude and longitude: the geometry is (lon, lat). DuckDB spatial's `ST_Distance_Sphere` wants (lat, lon), so flip with `ST_FlipCoordinates`.

## Recipes (all tested against this release)

Largest latest-year two-way figures, with the airport from OurAirports:

```sql
SELECT coalesce(ourairports_name, source_airport_name) AS airport, source_short, year, metric, value
FROM read_parquet('{url}')
WHERE is_latest_year AND count_basis = 'arrivals plus departures'
ORDER BY value DESC LIMIT 10;
```

One airport's series across sources (Frankfurt appears once, under Eurostat):

```sql
SELECT source, metric, year, value
FROM read_parquet('{url}')
WHERE ourairports_ident = 'EDDF'
ORDER BY metric, year;
```

Recovery against 2019 for two-way series, with the airport's OurAirports row:

```sql
SELECT t.label, t.source_short, t.year, t.value, t.value_2019, t.change_vs_2019_pct, a.iso_country
FROM read_parquet('{url}') t
JOIN read_parquet('{PUBLIC_BASE}/ourairports/airports/airports.parquet') a ON a.id = t.ourairports_id
WHERE t.is_latest_year AND t.count_basis = 'arrivals plus departures' AND t.value_2019 >= 5000000
ORDER BY t.change_vs_2019_pct
LIMIT 10;
```

Match rate by source (airports and rows):

```sql
SELECT source, count(DISTINCT source_airport_key) AS airports,
       count(DISTINCT source_airport_key) FILTER (WHERE ourairports_id IS NOT NULL) AS matched
FROM read_parquet('{url}')
GROUP BY ALL ORDER BY source;
```

Boardings and two-way figures side by side for one Canadian airport (Statistics Canada publishes both):

```sql
SELECT year,
       max(value) FILTER (WHERE metric = 'passengers_enplaned') AS enplaned,
       max(value) FILTER (WHERE metric = 'passengers_enplaned_deplaned') AS enplaned_and_deplaned
FROM read_parquet('{url}')
WHERE ourairports_ident = 'CYYZ' AND year >= 2018
GROUP BY year ORDER BY year;
```

## How this file was built

`tools/collections/build_passenger-traffic.py` downloads each input into `sources/reference-traffic/`: Eurostat's avia_paoa bulk TSV and REP_AIRP code list (SDMX dissemination API), the FAA workbooks (links read from the FAA pages, years {min(r[3] for r in f['per_metric'] if r[0]=='faa_enplanements')} to {max(r[4] for r in f['per_metric'] if r[0]=='faa_enplanements')}), Statistics Canada's full-table CSV zip, and BITRE's `yej_pax_web.csv` plus its annual notes (CKAN package `airport-traffic-data` on data.gov.au).
Eurostat rows kept: annual (`freq A`), unit `PAS` (passengers), `PAS_CRD` (passengers carried), schedule `TOTAL`, traffic coverage `TOTAL`. Statistics Canada rows kept: the two metrics named above for airports (a GEO with a province). BITRE rows kept: `Pax_Total`, excluding the national total row.
Matching is described in the README. The result is written with DuckDB, then `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles (latest-year rows with a geometry):

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}; the largest z0 tile is {tiles['z0_bytes']:,} bytes.
"""


def update_registry(release: str) -> None:
    d = json.loads((ROOT / "tools" / "sources.d" / "reference.json").read_text())
    for c in d["collections"]:
        if c["id"] == ID and c.get("release") != release:
            c["release"] = release
            (ROOT / "tools" / "sources.d" / "reference.json").write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")


def thumbnail() -> None:
    refmatch.thumbnail(coll_path(ID), where=lambda g: g["is_latest_year"] & g["basis_class"].str.startswith("two-way"),
                       context=lambda g: g["is_latest_year"] & g["basis_class"].str.startswith("boardings"),
                       sort_by="value", window="-170,-58,190,78", size=2.0, context_size=0.4, context_color="#9ecae1")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download every source and OurAirports")
    ap.add_argument("--skip-tiles", action="store_true")
    args = ap.parse_args()
    oa.fetch(force=args.refresh)
    files = fetch(force=args.refresh)
    info = build_parquet(files)
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 9, "z0_bytes": 0}
    f = facts(info)
    names_short = {"eurostat_avia_paoa": "Eurostat", "faa_enplanements": "FAA", "statcan_23100253": "Statistics Canada", "bitre_airport_traffic": "BITRE"}
    release = "; ".join(f"{names_short[s]} to {y1}" for s, *_, y1, _lv, _lvm in [(r[0], r[6], r[7], r[8]) for r in f["per_source"]])
    update_registry(release)
    write_styles(f)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in colspec(f)]
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Airport passenger traffic (Eurostat, FAA, Statistics Canada, BITRE)", description=description(f),
            keywords=["airports", "passengers", "traffic", "enplanements", "Eurostat", "FAA", "Statistics Canada", "BITRE", "reference"],
            bbox=f["bbox"], temporal=(f"{min(r[5] for r in f['per_source'])}-01-01T00:00:00Z", None),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="Passenger traffic, GeoParquet (long table; geometry is the matched OurAirports point, null if unmatched)",
            pmtiles_path=PMTILES, pmtiles_title="Passenger traffic, PMTiles (latest-year rows with a geometry; layer: passenger-traffic)",
            styles=STYLES,
            extra_fields={"airports:assessed_pending": ["ANAC Brazil", "UK CAA"]},
        )
        if attempt == 0:
            thumbnail()
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
