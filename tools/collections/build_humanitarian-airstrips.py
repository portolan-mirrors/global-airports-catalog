#!/usr/bin/env python3
"""Build the `national/humanitarian-airstrips` collection end to end.

    python tools/collections/build_humanitarian-airstrips.py [--refresh] [--skip-tiles]
                                                              [--thumb-window=xmin,ymin,xmax,ymax]

A unified point collection of the independently produced humanitarian airstrip
datasets on the Humanitarian Data Exchange (HDX) that carry an open licence.
Every input is downloaded here from its HDX resource URL into
sources/<source_cache>/ (aircommon.download). Each dataset's licence and
publisher are re-read from the HDX API (`package_show`) on every build and the
build stops if a licence is no longer one of ALLOWED_LICENSES.

Writes:
  staging/publish/national/humanitarian-airstrips/humanitarian-airstrips.parquet   GeoParquet 1.1
  staging/publish/national/humanitarian-airstrips/humanitarian-airstrips.pmtiles   tylertoo tiles
  catalog/national/humanitarian-airstrips/{collection.json,README.md,AGENTS.md,styles/*.json}

Facts about the sources are cited from docs/research/national-europe-asia-africa.md
section 8 and from the HDX pages named in each dataset's `hdx_url`. Every number
quoted in the docs is computed here. The registry entry (licences, providers,
assessed HDX datasets that were NOT used and why) is tools/sources.d/humanitarian.json.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from aircommon import (  # noqa: E402
    PUBLIC_BASE, BIN, browser_url, catalog_dir, coll_path, download, gpio_sort, log as _log,
    match, publish_dir, run, source_dir, step, style_doc, tmp_dir, tylertoo, write_collection,
    write_readme, write_style_files,
)
import oacommon as oa  # noqa: E402

ID = "humanitarian-airstrips"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
SRC = source_dir(ID)
ATTRIBUTION = "Humanitarian Data Exchange: MAF, WFP, UNHAS, Logistics Cluster and partners (CC BY / CC0)"
MATCH_KM = 2.0            # nearest OurAirports record within this radius counts as a location match
FAR_KM = 10.0             # a code match farther than this from the OurAirports point is reported as suspect
HDX = "https://data.humdata.org"
ALLOWED_LICENSES = {"cc-by", "cc-by-igo", "other-pd-nr"}   # HDX licence ids: CC BY, CC BY-IGO, Public Domain / CC0
RESEARCH = "https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-europe-asia-africa.md"


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Part 0: the datasets and their resources
# ---------------------------------------------------------------------------
# One entry per HDX dataset used. `resources` lists the files read; the URLs are the
# HDX download URLs (the `url` of each resource in `package_show`), checked against the
# live package_show on every build. `iso3` is the country the HDX dataset covers (its HDX
# `groups`), used only where a row carries no country of its own.
DATASETS = [
    {"name": "papua-new-guinea-airports", "iso3": "PNG", "iso2": "PG", "schema": "maf",
     "resources": [{"key": "geojson", "file": "maf_png_rural_airstrip_status_20222.geojson",
                    "url": f"{HDX}/dataset/bcff2af7-72cc-473d-8dbf-be28501287c1/resource/b2380bee-3718-4ade-9dfc-e119517a4bbb/download/maf_png_rural_airstrip_status_20222.geojson",
                    "title": "MAF_PNG_Rural_Airstrip_Status_20222.geojson"},
                   {"key": "xlsx", "file": "maf-png-rural-airstrip-status-2022.xlsx", "use": False,
                    "url": f"{HDX}/dataset/bcff2af7-72cc-473d-8dbf-be28501287c1/resource/aba8dc9c-dbe8-439d-a1f3-64eaf0de3b19/download/maf-png-rural-airstrip-status-2022.xlsx",
                    "title": "PNG_MAF_Rural_Airstrip_Status.xlsx"}]},
    {"name": "somalia-airports", "iso3": "SOM", "iso2": "SO", "schema": "wfp",
     "resources": [{"key": "airport", "file": "som_airportst-2022.zip", "shp": "SOM_Airportst.shp",
                    "url": f"{HDX}/dataset/f44c8333-ace4-4efd-b5b3-8999aa75008b/resource/2b723706-fb4d-4dce-acdd-c728984f6220/download/som_airportst-2022.zip",
                    "title": "SOM_Airport 2022.zip"},
                   {"key": "airstrip", "file": "somalia_airstrip.zip", "shp": "Somalia_Airstrip.shp", "schema": "somstrip",
                    "url": f"{HDX}/dataset/f44c8333-ace4-4efd-b5b3-8999aa75008b/resource/ea8adeed-7781-46e2-9017-83d238f07b60/download/somalia_airstrip.zip",
                    "title": "Somalia_Airstrip.zip"},
                   {"key": "status", "file": "airport-status-data.xlsx", "use": False,
                    "url": f"{HDX}/dataset/f44c8333-ace4-4efd-b5b3-8999aa75008b/resource/8145f27d-6c3c-42ec-bc70-683c36c5d864/download/airport-status-data.xlsx",
                    "title": "Airport status data.xlsx"}]},
    {"name": "haiti_airports_updated", "iso3": "HTI", "iso2": "HT", "schema": "wfp",
     "resources": [{"key": "airport", "file": "hti_airports_updated.zip", "shp": "hti_Airports_Updated.shp",
                    "url": f"{HDX}/dataset/e3594058-3737-4d68-a769-8ecf0e304599/resource/1cbfc56f-a72c-405a-b193-df7ef3a07e72/download/hti_airports_updated.zip",
                    "title": "hti_Airports"}]},
    {"name": "nepal-airport-and-humanitarian-staging-area-has", "iso3": "NPL", "iso2": "NP", "schema": "wfp",
     "resources": [{"key": "airport", "file": "airport.zip", "shp": "npl_trs_airport_wfp.shp",
                    "url": f"{HDX}/dataset/228c2bb0-e5c8-4e9f-bbb7-c48e541142e0/resource/5404245d-aadb-43b8-b11b-157d0b263466/download/airport.zip",
                    "title": "Airport.zip"},
                   {"key": "hsa", "file": "humanitarianstagingarea_hsa.zip", "use": False,
                    "url": f"{HDX}/dataset/228c2bb0-e5c8-4e9f-bbb7-c48e541142e0/resource/f11ecff1-6cc4-41fe-8a48-cf8420a68c65/download/humanitarianstagingarea_hsa.zip",
                    "title": "HumanitarianStagingArea_HSA.zip"}]},
    {"name": "ethiopian-airdromes", "iso3": "ETH", "iso2": "ET", "schema": "eth",
     "resources": [{"key": "shp", "file": "eth_airdromes.zip", "shp": "ETH_Airdromes.shp",
                    "url": f"{HDX}/dataset/af9e6947-b3b9-4210-8336-d9d7dc1ed3e9/resource/bbfbf499-770e-41a9-9a62-d904a6b8a806/download/eth_airdromes.zip",
                    "title": "ETH_Airdromes.zip"},
                   {"key": "csv", "file": "eth_airdromes.csv", "use": False,
                    "url": f"{HDX}/dataset/af9e6947-b3b9-4210-8336-d9d7dc1ed3e9/resource/8a3164fa-211f-4b13-9775-9a3a985ff8ac/download/eth_airdromes.csv",
                    "title": "ETH_Airdromes.csv"}]},
    {"name": "south-sudan-airstrips", "iso3": "SSD", "iso2": "SS", "schema": "ssd",
     "resources": [{"key": "xlsx", "file": "south-sudan_airstrips_wfp_unhas-2022.xlsx",
                    "url": f"{HDX}/dataset/bd2e7cdf-4e8a-4eac-be66-eb6a1560af76/resource/1c527848-d0e7-463a-81a4-a464ff4b9105/download/south-sudan_airstrips_wfp_unhas-2022.xlsx",
                    "title": "South Sudan_airstrips.xlsx"}]},
    {"name": "unhas-airport-locations", "iso3": None, "iso2": None, "schema": "unhas",
     "resources": [{"key": "xlsx", "file": "unhas_airports.xlsx",
                    "url": f"{HDX}/dataset/31eb31dd-4ea6-4965-af3d-54f5337aee5c/resource/4538d74f-43ea-49f7-ad4e-1f08ac2a7e60/download/unhas_airports.xlsx",
                    "title": "unhas_airports.xlsx"}]},
    {"name": "syrian-arab-republic-airports", "iso3": "SYR", "iso2": "SY", "schema": "syria",
     "resources": [{"key": "shp", "file": "syria_airports_nov2023.zip", "shp": "Syria_Airports_Nov2023.shp",
                    "url": f"{HDX}/dataset/635679c8-e193-418b-b0f1-5446fb980fb8/resource/46381960-b6b7-4032-b3a5-f832f19d63ad/download/syria_airports_nov2023.zip",
                    "title": "Syria_Airports_Nov2023.zip"},
                   {"key": "xlsx", "file": "syria_airports_20231126.xlsx", "use": False,
                    "url": f"{HDX}/dataset/635679c8-e193-418b-b0f1-5446fb980fb8/resource/c2286685-20a2-48bd-8ebf-09329bb78dde/download/syria_airports_20231126.xlsx",
                    "title": "Syria_Airports_20231126.xlsx"}]},
]

# Country names in the UNHAS file -> ISO 3166-1 alpha-3 and alpha-2. The file has 21 distinct names
# and no codes, so the mapping is by name; build() fails on any name not listed here.
UNHAS_COUNTRIES = {
    "Afghanistan": ("AFG", "AF"), "Burkina Faso": ("BFA", "BF"), "Cameroon": ("CMR", "CM"),
    "Central African Republic": ("CAF", "CF"), "Chad": ("TCD", "TD"),
    "Congo, the Democratic Republic of the": ("COD", "CD"), "Ethiopia": ("ETH", "ET"),
    "Guinea": ("GIN", "GN"), "Haiti": ("HTI", "HT"), "Kenya": ("KEN", "KE"),
    "Madagascar": ("MDG", "MG"), "Mali": ("MLI", "ML"), "Mauritania": ("MRT", "MR"),
    "Mozambique": ("MOZ", "MZ"), "Niger": ("NER", "NE"), "Nigeria": ("NGA", "NG"),
    "Somalia": ("SOM", "SO"), "South Sudan": ("SSD", "SS"), "Sudan": ("SDN", "SD"),
    "Syrian Arab Republic": ("SYR", "SY"), "Yemen": ("YEM", "YE"),
}
ISO3_TO_ISO2 = {v[0]: v[1] for v in UNHAS_COUNTRIES.values()} | {"PNG": "PG", "NPL": "NP"}

# status -> status_class. Only values whose first word is the whole claim are mapped; anything else
# stays 'other' and the source text is in `status`.
STATUS_CLASS = {
    "Open": "open", "Open for MAF Operations": "open",
    "Closed": "closed", "Closed long term for MAF Operations": "closed",
    "Closed due to Notam for MAF Operations": "closed",
}


# ---------------------------------------------------------------------------
# Part 1: download and read
# ---------------------------------------------------------------------------
def fetch(refresh: bool) -> dict[str, dict]:
    """Download package_show and every resource; return {dataset name: package_show result}."""
    pkgs = {}
    for ds in DATASETS:
        name = ds["name"]
        pj = download(f"{HDX}/api/3/action/package_show?id={name}", SRC / name / "package_show.json", force=refresh)
        pkg = json.loads(pj.read_text())["result"]
        if pkg["license_id"] not in ALLOWED_LICENSES:
            raise SystemExit(f"{name}: HDX licence is now {pkg['license_title']!r} ({pkg['license_id']}); not open. Stop.")
        if pkg.get("private"):
            raise SystemExit(f"{name}: dataset is private")
        live = {r["url"] for r in pkg["resources"]}
        for r in ds["resources"]:
            if r["url"] not in live:
                log(f"WARNING {name}: pinned resource URL no longer in package_show: {r['url']}")
            p = download(r["url"], SRC / name / r["file"], force=refresh)
            if r["file"].endswith(".zip"):
                xd = SRC / name / (r["file"][:-4] + "_x")
                if not xd.exists():
                    with zipfile.ZipFile(p) as z:
                        z.extractall(xd, members=[m for m in z.namelist() if not m.startswith("__MACOSX")])
        pkgs[name] = pkg
    return pkgs


def find_shp(ds: dict, res: dict) -> Path:
    xd = SRC / ds["name"] / (res["file"][:-4] + "_x")
    hits = [p for p in xd.rglob("*") if p.name.lower() == res["shp"].lower()]
    if len(hits) != 1:
        raise SystemExit(f"{ds['name']}: expected one {res['shp']} in {xd}, found {hits}")
    return hits[0]


def clean(v):
    """JSON-safe original attribute value: NaN/NaT -> None, timestamps -> ISO text, numpy -> python."""
    import numpy as np
    import pandas as pd
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    if isinstance(v, (pd.Timestamp, dt.datetime, dt.date)):
        return v.isoformat()
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.floating):
        return float(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def attrs_json(df, geom_cols=("geometry",)) -> list[str]:
    cols = [c for c in df.columns if c not in geom_cols]
    return [json.dumps({c: clean(row[c]) for c in cols}, ensure_ascii=False) for _, row in df.iterrows()]


def dms(s: str) -> float:
    """`N9 23 29` / `E028 49 13`: hemisphere letter then degrees, minutes, seconds."""
    m = re.match(r"^([NSEW])\s*(\d+)\s+(\d+)\s+(\d+(?:\.\d+)?)$", str(s).strip())
    if not m:
        raise SystemExit(f"cannot parse DMS coordinate {s!r}")
    h, d, mi, se = m.groups()
    v = int(d) + int(mi) / 60 + float(se) / 3600
    return -v if h in "SW" else v


def read_all(pkgs: dict[str, dict]) -> "pd.DataFrame":
    """One DataFrame in the unified layout (plus lon/lat and the temporary attr_lon/attr_lat)."""
    import geopandas as gpd
    import pandas as pd
    frames = []

    def frame(ds, res, df, *, lon, lat, name, attrs, source_identifier=None, icao=None, iata=None,
              iso3=None, iso2=None, facility_type=None, status=None, paved=None, length_m=None,
              hum_use=None, hum_op=None, attr_lon=None, attr_lat=None):
        n = len(df)
        pkg = pkgs[ds["name"]]
        d = pd.DataFrame({
            "source_dataset": ds["name"], "source_resource": res["title"],
            "source_row": range(1, n + 1),
            "source_org": pkg["dataset_source"], "hdx_organization": pkg["organization"]["title"],
            "source_license": pkg["license_title"], "hdx_url": f"{HDX}/dataset/{ds['name']}",
            "country_iso3": iso3 if iso3 is not None else ds["iso3"],
            "country_iso2": iso2 if iso2 is not None else ds["iso2"],
            "name": name, "facility_type": facility_type, "icao_code": icao, "iata_code": iata,
            "source_identifier": source_identifier, "status": status, "runway_paved": paved,
            "runway_length_m": length_m, "humanitarian_use": hum_use, "humanitarian_operator": hum_op,
            "lon": lon, "lat": lat, "attr_lon": attr_lon, "attr_lat": attr_lat, "source_attributes": attrs})
        frames.append(d)

    for ds in DATASETS:
        sch = ds["schema"]
        for res in [r for r in ds["resources"] if r.get("use", True)]:
            rs = res.get("schema", sch)
            if rs == "maf":
                g = gpd.read_file(SRC / ds["name"] / res["file"])
                geom = g.geometry
                frame(ds, res, g, lon=geom.x, lat=geom.y, name=g["Airstrip N"], status=g["Status for"],
                      source_identifier=g["Identifier"], attrs=attrs_json(g),
                      attr_lon=g["Longitude"], attr_lat=g["Latitude"])
            elif rs == "wfp":
                g = gpd.read_file(find_shp(ds, res))
                iso3 = g["iso3"].where(g["iso3"].notna(), ds["iso3"])
                length = g["rwlengthm"].where(g["rwlengthm"] > 0)
                frame(ds, res, g, lon=g.geometry.x, lat=g.geometry.y, name=g["nameshort"], icao=g["icao"],
                      iata=g["iata"], iso3=iso3, facility_type=g["apttype"], status=g["status"],
                      paved=g["rwpaved"], length_m=length, hum_use=g["humuse"], hum_op=g["humoperate"],
                      attrs=attrs_json(g), attr_lon=g["longitude"], attr_lat=g["latitude"])
            elif rs == "somstrip":
                g = gpd.read_file(find_shp(ds, res))   # no CRS in the file: see README
                frame(ds, res, g, lon=g.geometry.x, lat=g.geometry.y, name=g["PPPTNAME"], attrs=attrs_json(g))
            elif rs == "eth":
                g = gpd.read_file(find_shp(ds, res))
                g4 = g.to_crs(4326)
                frame(ds, res, g, lon=g4.geometry.x, lat=g4.geometry.y, name=g["Name"], facility_type=g["Type"],
                      attrs=attrs_json(g), attr_lon=g["POINT_X"], attr_lat=g["POINT_Y"])
            elif rs == "syria":
                g = gpd.read_file(find_shp(ds, res))
                frame(ds, res, g, lon=g.geometry.x, lat=g.geometry.y, name=g["Name"], attrs=attrs_json(g),
                      attr_lon=g["Long"], attr_lat=g["Lat"])
            elif rs == "ssd":
                raw = pd.read_excel(SRC / ds["name"] / res["file"], header=None)
                a, b = raw.iloc[1:, 0:4].copy(), raw.iloc[1:, 5:9].copy()
                a.columns = b.columns = ["Name", "Latitude", "Longitude", "Dimension"]
                t = pd.concat([a, b]).dropna(how="all").reset_index(drop=True)
                frame(ds, res, t, lon=t["Longitude"].map(dms), lat=t["Latitude"].map(dms), name=t["Name"],
                      attrs=attrs_json(t, geom_cols=()))
            elif rs == "unhas":
                u = pd.read_excel(SRC / ds["name"] / res["file"])
                unknown = set(u["Country"]) - set(UNHAS_COUNTRIES)
                if unknown:
                    raise SystemExit(f"UNHAS country names without an ISO mapping: {sorted(unknown)}")
                frame(ds, res, u, lon=u["longitude"], lat=u["latitude"], name=u["Name"],
                      iso3=u["Country"].map(lambda c: UNHAS_COUNTRIES[c][0]),
                      iso2=u["Country"].map(lambda c: UNHAS_COUNTRIES[c][1]), attrs=attrs_json(u, geom_cols=()))
            else:
                raise SystemExit(f"unknown schema {rs}")
    d = pd.concat(frames, ignore_index=True)
    d["rid"] = range(len(d))
    for c in ("lon", "lat"):
        d[c] = pd.to_numeric(d[c])
    ok = d["lon"].between(-180, 180) & d["lat"].between(-90, 90)
    d.loc[~ok, ["lon", "lat"]] = None
    return d


# ---------------------------------------------------------------------------
# Part 2: GeoParquet with the OurAirports match
# ---------------------------------------------------------------------------
STATUS_SQL = "CASE " + " ".join(f"WHEN status = '{k}' THEN '{v}'" for k, v in STATUS_CLASS.items()) + \
    " WHEN status IS NOT NULL THEN 'other' END"

COLUMNS = [
    ("source_dataset", "string", "Name of the HDX dataset the row comes from (the last part of its HDX URL). Derived: set by this catalog, one value per input dataset; see `hdx_url`."),
    ("source_resource", "string", "Title of the HDX resource (file) the row was read from, as listed on the dataset's HDX page. `somalia-airports` contributes two resources; every other dataset contributes one."),
    ("source_row", "int32", "Derived. 1-based position of the row in its source resource, in file order (for `south-sudan-airstrips` the left block of the sheet first, then the right block). With `source_dataset` and `source_resource` it identifies the source row."),
    ("source_org", "string", "The HDX `Source` field of the dataset (CKAN `dataset_source`): the producer as HDX records it. Examples: 'WFP', 'UNHAS', 'Logistics Cluster', 'UN in Papua New Guinea and Mission Aviation Fellowship', 'Humanitarian partners' (Haiti: not an organisation name)."),
    ("hdx_organization", "string", "The HDX organisation that published the dataset (CKAN `organization.title`), for example 'OCHA Somalia'. This is the publisher on HDX, which can differ from the producer in `source_org`."),
    ("source_license", "string", "The dataset's HDX licence title (CKAN `license_title`) read from `package_show` at build time. The build stops if a dataset's licence stops being CC BY, CC BY-IGO or Public Domain/CC0."),
    ("hdx_url", "string", "Derived. The dataset's page on HDX, `https://data.humdata.org/dataset/<source_dataset>`."),
    ("country_iso3", "string", f"ISO 3166-1 alpha-3 country code. WFP/UNHAS-schema sets (Haiti, Nepal, Somalia airport file): the source field `iso3` where filled, otherwise the country of the HDX dataset (derived). `unhas-airport-locations`: derived from the country name in the source field `Country` by a fixed {len(UNHAS_COUNTRIES)}-name table in the builder. Every other dataset: the country of the HDX dataset (derived). A row's country is not checked against its coordinates."),
    ("name", "string", "Facility name as the source gives it. Per dataset: `nameshort` (WFP/UNHAS schema), `Airstrip N` (PNG; the column name is truncated by the source, probably 'Airstrip Name' as in the xlsx), `Name` (Ethiopia, South Sudan, UNHAS, Syria), `PPPTNAME` (Somalia_Airstrip). Not harmonised or translated. NULL where the source name is blank."),
    ("facility_type", "string", "The source's own type word, copied unchanged. Per dataset: `apttype` (WFP/UNHAS schema; values Airport, Airstrip, Airfield, Unknown) and `Type` (Ethiopia; Airport, Airstrip, Airfield). NULL for datasets with no such field. The sources define none of these words, so no meaning is added. The Somalia_Airstrip `TYPE` is a number with no key in the file or on HDX and is only in `source_attributes`."),
    ("icao_code", "string", "Four-letter code from the source field `icao` (WFP/UNHAS schema: Haiti, Nepal, Somalia airport file). Not derived for other datasets: PNG's single `Identifier` is in `source_identifier` instead. Not checked against any ICAO list."),
    ("iata_code", "string", "Three-letter code from the source field `iata` (WFP/UNHAS schema only). Not checked against any IATA list."),
    ("source_identifier", "string", "PNG only: the source field `Identifier` of the MAF airstrip list, unchanged. It is 4 letters for most rows and 3 for the rest; neither MAF nor HDX says what code system it is, so it is not copied into icao_code or iata_code. NULL for every other dataset."),
    ("status", "string", "The source's status text, copied unchanged. WFP/UNHAS schema: `status` (for example Open, Closed, 'Closed to fixed wing', 'Restricted for Pax'); PNG: `Status for` (for example 'Open for MAF Operations'; this is MAF's operating status for its own flights, not necessarily the physical state of the strip). NULL where the dataset has no status field or the cell is blank."),
    ("status_class", "string", "Derived. `open` where status is exactly 'Open' or 'Open for MAF Operations'; `closed` where it is exactly 'Closed', 'Closed long term for MAF Operations' or 'Closed due to Notam for MAF Operations'; `other` for every other non-blank status text (restrictions, partial closures); NULL where status is NULL."),
    ("runway_paved", "string", "WFP/UNHAS schema only: the source field `rwpaved`, copied unchanged (values Yes, No, Unknown). No dictionary documents the field; the name suggests 'runway paved', which fits the Yes/No values. NULL for datasets without the field and where the cell is blank."),
    ("runway_length_m", "float64", "WFP/UNHAS schema only: the source field `rwlengthm`, kept only where greater than 0 (derived: a runway cannot be 0 m long, so 0 is read as 'no value'). The '-m' suffix is the only indication of the unit; no dictionary documents the field. The feet field `rwlengthf` is in `source_attributes`; the two are not always consistent (see the README). NULL elsewhere, including South Sudan, whose `Dimension` text ('550 X 50') gives no unit."),
    ("humanitarian_use", "string", "WFP/UNHAS schema only: the source field `humuse`, copied unchanged (values Hub, Connection, 'Upon Request', No). Undocumented: the name suggests 'humanitarian use', and 'UNHAS connection' appears in the `remarks` of the Haitian rows marked Connection, but no source defines the classes."),
    ("humanitarian_operator", "string", "WFP/UNHAS schema only: the source field `humoperate`, copied unchanged (only the value UNHAS occurs). Undocumented."),
    ("attr_coord_offset_km", "float64", "Derived. Distance in km between the row's geometry and the coordinates the source also gives as attribute fields (WFP/UNHAS `longitude`/`latitude`, PNG `Longitude`/`Latitude`, Ethiopia `POINT_X`/`POINT_Y`, Syria `Long`/`Lat`), where those are present and not (0, 0). A large value means the two source coordinate pairs disagree; the geometry is the one used. NULL where the dataset has no attribute coordinates."),
    ("source_attributes", "string", "JSON text. Every original attribute of the source row under its original column name (including the ones copied into the columns above and the attribute coordinates), with blanks as null and dates as ISO text. For South Sudan the four sheet columns Name, Latitude, Longitude, Dimension (coordinates as the original `N9 23 29` text). Read it with `json_extract_string(source_attributes, '$.field')` in DuckDB."),
]
DERIVED = [
    ("ourairports_id", "int64", f"Derived. `id` of the matching row in the OurAirports airports collection, or NULL. Rule, first hit wins, per source row: (1) `icao_code` equals the OurAirports `ident`, `icao_code` or `gps_code`; (2) PNG `source_identifier` (3 or 4 letters, so ambiguous: kept only if the OurAirports point is within {FAR_KM:g} km) equals the OurAirports `ident`, `icao_code`, `gps_code`, `local_code` or `iata_code` of a record in the same country; (3) `iata_code` equals the OurAirports `iata_code` of a record in the same country (also kept only within {FAR_KM:g} km); (4) the nearest OurAirports record, of any type, within {MATCH_KM:g} km of the geometry. Among several candidates of one rule a record that is not `closed` beats a closed one, then the nearer one. OurAirports snapshot: see the collection README."),
    ("ourairports_ident", "string", "Derived. `ident` of the matched OurAirports record."),
    ("ourairports_type", "string", "Derived. `type` of the matched OurAirports record (large_airport ... closed)."),
    ("ourairports_match", "string", f"Derived. Which rule matched: 'ICAO code', 'source identifier', 'IATA code' or 'nearest within {MATCH_KM:g} km'. NULL where ourairports_id is NULL."),
    ("ourairports_distance_km", "float64", f"Derived. Great-circle distance in km from the row's geometry to the matched OurAirports point, for any rule. NULL where there is no match or the source row has no geometry. An ICAO match with a distance above {FAR_KM:g} km is a suspect match; the README counts them."),
    ("in_ourairports", "boolean", "Derived. True where ourairports_id is not NULL. False means: no OurAirports record has the row's code (where it has one) and none lies within the match radius; for a row without geometry it only means no code matched."),
    ("ourairports_class", "string", "Derived. 'matched by code' (rules 1-3), 'matched by location' (rule 4) or 'no match'. The map style `missing-from-ourairports` colours by it."),
    ("country_iso2", "string", "Derived. ISO 3166-1 alpha-2 code of the country, used for the same-country condition in the OurAirports match rules (OurAirports uses alpha-2)."),
]
TYPES = {c[0]: c[1] for c in COLUMNS + DERIVED}


def build_parquet(df) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    con = oa.connect()
    con.register("src_df", df)
    con.execute(f"""
    CREATE TEMP TABLE src AS SELECT * FROM src_df;
    CREATE TEMP TABLE oa_c1 AS SELECT DISTINCT code, id FROM (
      SELECT ident AS code, id FROM airports_raw UNION ALL SELECT icao_code, id FROM airports_raw
      UNION ALL SELECT gps_code, id FROM airports_raw) WHERE code IS NOT NULL;
    CREATE TEMP TABLE oa_c2 AS SELECT DISTINCT code, id FROM (
      SELECT code, id FROM oa_c1 UNION ALL SELECT local_code, id FROM airports_raw
      UNION ALL SELECT iata_code, id FROM airports_raw) WHERE code IS NOT NULL;
    CREATE TEMP TABLE cand0 AS
      SELECT s.rid, a.id, 1 AS rule FROM src s JOIN oa_c1 c ON c.code = s.icao_code JOIN airports_raw a ON a.id = c.id
      UNION ALL
      SELECT s.rid, a.id, 2 FROM src s JOIN oa_c2 c ON c.code = s.source_identifier
        JOIN airports_raw a ON a.id = c.id AND a.iso_country = s.country_iso2
      UNION ALL
      SELECT s.rid, a.id, 3 FROM src s JOIN airports_raw a ON a.iata_code = s.iata_code AND a.iso_country = s.country_iso2
      UNION ALL
      SELECT s.rid, a.id, 4 FROM src s JOIN airports_raw a ON s.lon IS NOT NULL
        AND a.latitude_deg BETWEEN s.lat - 0.1 AND s.lat + 0.1 AND a.longitude_deg BETWEEN s.lon - 0.1 AND s.lon + 0.1;
    CREATE TEMP TABLE cand AS
      SELECT c.rid, c.id, a.ident, a.type, c.rule,
             CASE WHEN s.lon IS NOT NULL
                  THEN ST_Distance_Sphere(ST_Point(s.lat, s.lon), ST_Point(a.latitude_deg, a.longitude_deg)) / 1000 END AS km
      FROM cand0 c JOIN src s USING (rid) JOIN airports_raw a ON a.id = c.id;
    DELETE FROM cand WHERE (rule = 4 AND km > {MATCH_KM}) OR (rule IN (2, 3) AND km > {FAR_KM});
    CREATE TEMP TABLE best AS
      SELECT * FROM cand QUALIFY row_number() OVER (PARTITION BY rid ORDER BY rule, (type = 'closed'), km NULLS LAST, id) = 1;
    """)
    sql = f"""
    SELECT s.source_dataset, s.source_resource, s.source_row::INTEGER AS source_row, s.source_org,
           s.hdx_organization, s.source_license, s.hdx_url, s.country_iso3, s.name, s.facility_type,
           s.icao_code, s.iata_code, s.source_identifier, s.status,
           {STATUS_SQL.replace('status', 's.status')} AS status_class,
           s.runway_paved, s.runway_length_m::DOUBLE AS runway_length_m,
           s.humanitarian_use, s.humanitarian_operator,
           CASE WHEN s.attr_lon IS NOT NULL AND s.lon IS NOT NULL AND NOT (s.attr_lon = 0 AND s.attr_lat = 0)
                THEN round(ST_Distance_Sphere(ST_Point(s.lat, s.lon), ST_Point(s.attr_lat, s.attr_lon)) / 1000, 3) END AS attr_coord_offset_km,
           s.source_attributes,
           b.id::BIGINT AS ourairports_id, b.ident AS ourairports_ident, b.type AS ourairports_type,
           CASE b.rule WHEN 1 THEN 'ICAO code' WHEN 2 THEN 'source identifier' WHEN 3 THEN 'IATA code'
                WHEN 4 THEN 'nearest within {MATCH_KM:g} km' END AS ourairports_match,
           round(b.km, 3) AS ourairports_distance_km,
           (b.id IS NOT NULL) AS in_ourairports,
           CASE WHEN b.rule IN (1, 2, 3) THEN 'matched by code' WHEN b.rule = 4 THEN 'matched by location'
                ELSE 'no match' END AS ourairports_class,
           s.country_iso2,
           CASE WHEN s.lon IS NOT NULL THEN ST_AsWKB(ST_Point(s.lon, s.lat)) END AS geometry
    FROM src s LEFT JOIN best b USING (rid)
    ORDER BY s.rid
    """
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"rows read {len(df)}, written {n}")
    if n != len(df):
        raise SystemExit("row count changed between read and write")
    return {"rows_in": len(df), "rows": n}


# ---------------------------------------------------------------------------
# Part 3: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["name", "source_dataset", "source_row", "country_iso3", "facility_type", "icao_code", "iata_code",
              "source_identifier", "status", "status_class", "runway_paved", "runway_length_m",
              "humanitarian_use", "ourairports_class", "ourairports_id"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="Humanitarian airstrips",
                 description="Airstrips and airports from open HDX humanitarian datasets (MAF, WFP, UNHAS, Logistics Cluster)",
                 attribution=ATTRIBUTION, include=TILE_PROPS, extra=["--min-zoom", "0"], max_zoom="10")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 4: styles
# ---------------------------------------------------------------------------
DATASET_COLORS = [
    ("papua-new-guinea-airports", "#d95f02"), ("south-sudan-airstrips", "#1b9e77"),
    ("unhas-airport-locations", "#7570b3"), ("somalia-airports", "#e7298a"),
    ("haiti_airports_updated", "#66a61e"), ("nepal-airport-and-humanitarian-staging-area-has", "#e6ab02"),
    ("ethiopian-airdromes", "#a6761d"), ("syrian-arab-republic-airports", "#666666"),
]
STATUS_COLORS = [("open", "#2e8b57"), ("closed", "#c0392b"), ("other", "#e69f00")]
PAVED_COLORS = [("Yes", "#3d3d8f"), ("No", "#b5835a"), ("Unknown", "#c7a3d9")]
USE_COLORS = [("Hub", "#b2182b"), ("Connection", "#ef8a62"), ("Upon Request", "#67a9cf"), ("No", "#bdbdbd")]
OA_COLORS = [("no match", "#e6007e"), ("matched by location", "#8fb4d6"), ("matched by code", "#1f4e79")]
LEN_BANDS = [(800, "#fdd49e"), (1200, "#fc8d59"), (2000, "#d7301f"), (3000, "#7f0000")]
RADIUS = ["interpolate", ["linear"], ["zoom"], 1, 1.6, 4, 2.6, 8, 4.5, 12, 7]
SMALL = ["interpolate", ["linear"], ["zoom"], 1, 1.2, 4, 2.2, 8, 4, 12, 6.5]

STYLES = [
    {"file": "source-dataset.json", "default": True, "title": "Source dataset",
     "description": "Each HDX dataset in its own colour: orange Papua New Guinea (MAF), green South Sudan, purple UNHAS global list, pink Somalia, light green Haiti, yellow Nepal, brown Ethiopia, grey Syria. Where datasets overlap the one drawn last (smaller datasets on top) hides the other."},
    {"file": "status.json", "default": False, "title": "Status (open, closed, other)",
     "description": "Green where the source status is Open, red where it is Closed, orange for other statuses such as restrictions or partial closure; a small grey dot where the dataset gives no status. PNG's status is MAF's operating status ('Closed long term for MAF Operations'), not necessarily a physical closure."},
    {"file": "runway-paved.json", "default": False, "title": "Runway paved (Yes / No / Unknown)",
     "description": "Only the WFP/UNHAS-schema datasets (Haiti, Nepal, Somalia airport file) carry a paved field: indigo for Yes, brown for No, lilac for Unknown. Every other airstrip is a small grey dot because its dataset has no such field."},
    {"file": "missing-from-ourairports.json", "default": False, "title": "Missing from OurAirports",
     "description": "Magenta strips have no OurAirports record (no code match and none within 2 km) and are drawn on top; light blue ones were matched by location, dark blue ones by ICAO, IATA or the PNG identifier."},
    {"file": "runway-length.json", "default": False, "title": "Runway length (m)",
     "description": "Light-to-dark red steps by the source's runway length in metres: under 800, 800-1,199, 1,200-1,999, 2,000-2,999 and 3,000 m or more. Only the WFP/UNHAS-schema rows that give a length are coloured; all other airstrips are a small grey dot."},
    {"file": "humanitarian-use.json", "default": False, "title": "Humanitarian use (WFP/UNHAS schema)",
     "description": "The undocumented `humuse` field of the WFP/UNHAS-schema datasets: red Hub, orange Connection, blue Upon Request, grey No. Other datasets are hidden. Meanings are not defined by the sources."},
]


def circle(layer_id, color, *, radius=RADIUS, opacity=0.85, flt=None, sort=None):
    layer = {"id": layer_id, "type": "circle", "source": ID, "source-layer": ID,
             "paint": {"circle-color": color, "circle-radius": radius, "circle-opacity": opacity}}
    if sort is not None:
        layer["layout"] = {"circle-sort-key": sort}
    if flt:
        layer["filter"] = flt
    return layer


def context(flt):
    return circle("context", "#9e9e9e", radius=SMALL, opacity=0.55, flt=flt)


def write_styles() -> None:
    s = {}
    n = lambda title, layers: style_doc(ID, PMTILES.name, title, layers, ATTRIBUTION)  # noqa: E731
    s["source-dataset.json"] = n("Humanitarian airstrips by source dataset", [
        circle("airstrips", match("source_dataset", DATASET_COLORS),
               sort=["match", ["get", "source_dataset"], "unhas-airport-locations", 1, "papua-new-guinea-airports", 2,
                     "south-sudan-airstrips", 3, 4])])
    has_status = ["has", "status_class"]
    s["status.json"] = n("Airstrip status", [
        circle("status", match("status_class", STATUS_COLORS), flt=has_status),
        context(["!", has_status])])
    has_paved = ["has", "runway_paved"]
    s["runway-paved.json"] = n("Runway paved", [
        circle("paved", match("runway_paved", PAVED_COLORS), flt=has_paved, opacity=0.95),
        context(["!", has_paved])])
    s["missing-from-ourairports.json"] = n("Missing from OurAirports", [
        circle("oa", match("ourairports_class", OA_COLORS),
               sort=["match", ["get", "ourairports_class"], "no match", 3, "matched by location", 2, 1])])
    has_len = ["has", "runway_length_m"]
    s["runway-length.json"] = n("Runway length", [
        circle("length", step("runway_length_m", "#fff0d9", LEN_BANDS), flt=has_len, opacity=0.95,
               radius=["interpolate", ["linear"], ["zoom"], 1, 2.2, 5, 3.6, 9, 5.5, 12, 8],
               sort=["get", "runway_length_m"]),
        context(["!", has_len])])
    has_use = ["has", "humanitarian_use"]
    s["humanitarian-use.json"] = n("Humanitarian use", [
        circle("use", match("humanitarian_use", USE_COLORS), flt=has_use, opacity=0.95,
               sort=["match", ["get", "humanitarian_use"], "Hub", 4, "Connection", 3, "Upon Request", 2, 1])])
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 5: facts and docs
# ---------------------------------------------------------------------------
def facts(pkgs) -> dict:
    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    p = PARQUET.as_posix()
    q = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    f = {}
    f["n"], f["n_geom"], f["n_oa"] = q(f"SELECT count(*), count(geometry), count(*) FILTER (WHERE in_ourairports) FROM '{p}'")[0]
    f["bbox"] = list(q(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    f["by_dataset"] = q(f"""SELECT source_dataset, source_resource, any_value(source_org), any_value(hdx_organization),
        any_value(source_license), count(*), count(geometry), count(*) FILTER (WHERE in_ourairports),
        count(*) FILTER (WHERE ourairports_match LIKE 'nearest%') FROM '{p}'
        GROUP BY 1, 2 ORDER BY 6 DESC""")
    f["by_country"] = q(f"""SELECT country_iso3, count(*) n, count(*) FILTER (WHERE in_ourairports) inoa,
        count(*) FILTER (WHERE NOT in_ourairports) missing,
        count(*) FILTER (WHERE NOT in_ourairports AND geometry IS NULL) missing_nogeom,
        round(100.0 * count(*) FILTER (WHERE in_ourairports) / count(*), 1) pct
        FROM '{p}' GROUP BY 1 ORDER BY n DESC""")
    f["by_ds_oa"] = q(f"""SELECT source_dataset, count(*) n, count(*) FILTER (WHERE ourairports_class = 'matched by code') c,
        count(*) FILTER (WHERE ourairports_class = 'matched by location') l,
        count(*) FILTER (WHERE ourairports_class = 'no match') m,
        round(100.0 * count(*) FILTER (WHERE in_ourairports) / count(*), 1) pct FROM '{p}' GROUP BY 1 ORDER BY n DESC""")
    f["far"] = q(f"SELECT source_dataset, count(*) FROM '{p}' WHERE ourairports_match NOT LIKE 'nearest%' AND ourairports_distance_km > {FAR_KM} GROUP BY 1 ORDER BY 2 DESC")
    f["status"] = q(f"SELECT source_dataset, status, status_class, count(*) FROM '{p}' WHERE status IS NOT NULL GROUP BY ALL ORDER BY 1, 4 DESC")
    f["n_status"] = q(f"SELECT count(status) FROM '{p}'")[0][0]
    f["paved"] = q(f"SELECT runway_paved, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["paved_ds"] = q(f"SELECT source_dataset, count(runway_paved) FROM '{p}' GROUP BY 1 HAVING count(runway_paved) > 0 ORDER BY 1")
    f["n_len"] = q(f"SELECT count(runway_length_m) FROM '{p}'")[0][0]
    f["len_bands"] = q(f"""SELECT CASE WHEN runway_length_m IS NULL THEN 'none' WHEN runway_length_m < 800 THEN '<800'
        WHEN runway_length_m < 1200 THEN '800-1199' WHEN runway_length_m < 2000 THEN '1200-1999'
        WHEN runway_length_m < 3000 THEN '2000-2999' ELSE '3000+' END, count(*) FROM '{p}' GROUP BY 1 ORDER BY 1""")
    f["use"] = q(f"SELECT humanitarian_use, count(*) FROM '{p}' WHERE humanitarian_use IS NOT NULL GROUP BY 1 ORDER BY 2 DESC")
    f["offset"] = q(f"""SELECT source_dataset, count(attr_coord_offset_km) n, count(*) FILTER (WHERE attr_coord_offset_km > 1) gt1,
        count(*) FILTER (WHERE attr_coord_offset_km > 10) gt10, round(max(attr_coord_offset_km), 1) mx FROM '{p}'
        GROUP BY 1 HAVING count(attr_coord_offset_km) > 0 ORDER BY 1""")
    f["nogeom"] = q(f"SELECT source_dataset, name, source_row FROM '{p}' WHERE geometry IS NULL")
    f["zero_len"] = q(f"""SELECT source_dataset, count(*) FILTER (WHERE try_cast(json_extract_string(source_attributes, '$.rwlengthm') AS DOUBLE) = 0) zero_m,
        count(*) FILTER (WHERE runway_length_m IS NOT NULL) n_m,
        count(*) FILTER (WHERE try_cast(json_extract_string(source_attributes, '$.rwlengthf') AS DOUBLE) > 0 AND runway_length_m IS NULL) ft_only,
        count(*) FILTER (WHERE runway_length_m IS NOT NULL AND try_cast(json_extract_string(source_attributes, '$.rwlengthf') AS DOUBLE) > 0
          AND abs(try_cast(json_extract_string(source_attributes, '$.rwlengthf') AS DOUBLE) / runway_length_m - 3.28084) > 0.05) inconsistent
        FROM '{p}' WHERE json_extract_string(source_attributes, '$.rwlengthm') IS NOT NULL GROUP BY 1 ORDER BY 1""")
    f["png_ident"] = q(f"""SELECT count(*) FILTER (WHERE length(source_identifier) = 4), count(*) FILTER (WHERE length(source_identifier) = 3),
        count(source_identifier) FROM '{p}' WHERE source_dataset = 'papua-new-guinea-airports'""")[0]
    f["codes"] = q(f"SELECT count(icao_code), count(iata_code) FROM '{p}'")[0]
    f["som_iso"] = q(f"""SELECT count(*) FILTER (WHERE json_extract_string(source_attributes, '$.iso3') IS NULL) FROM '{p}'
        WHERE source_dataset = 'somalia-airports' AND source_resource LIKE 'SOM_Airport%'""")[0][0]
    f["ssd_dim"] = q(f"""SELECT count(*) FILTER (WHERE json_extract_string(source_attributes, '$.Dimension') = 'HELI'),
        count(*) FILTER (WHERE json_extract_string(source_attributes, '$.Dimension') LIKE '% X %'),
        count(*) FILTER (WHERE json_extract_string(source_attributes, '$.Dimension') NOT LIKE '% X %' AND json_extract_string(source_attributes, '$.Dimension') <> 'HELI')
        FROM '{p}' WHERE source_dataset = 'south-sudan-airstrips'""")[0]
    f["ssd_heli_oa"] = q(f"""SELECT json_extract_string(source_attributes, '$.Dimension') = 'HELI' AS heli, count(*), count(*) FILTER (WHERE in_ourairports)
        FROM '{p}' WHERE source_dataset = 'south-sudan-airstrips' GROUP BY 1 ORDER BY 1""")
    f["unhas_dups"] = q(f"""SELECT count(*) FROM '{p}' u WHERE source_dataset = 'unhas-airport-locations' AND EXISTS (
        SELECT 1 FROM '{p}' o WHERE o.source_dataset <> u.source_dataset AND o.source_dataset <> 'unhas-airport-locations'
        AND o.geometry IS NOT NULL AND ST_Distance_Sphere(ST_Point(u.bbox.ymin, u.bbox.xmin), ST_Point(o.bbox.ymin, o.bbox.xmin)) < 2000)""")[0][0]
    f["rid_dup"] = q(f"SELECT count(*) FROM (SELECT ourairports_id FROM '{p}' WHERE ourairports_id IS NOT NULL GROUP BY 1 HAVING count(*) > 1)")[0][0]
    f["rid_dup_rows"] = q(f"SELECT coalesce(sum(c), 0) FROM (SELECT count(*) c FROM '{p}' WHERE ourairports_id IS NOT NULL GROUP BY ourairports_id HAVING count(*) > 1)")[0][0]
    f["som_noname"] = q(f"SELECT count(*) FROM '{p}' WHERE name IS NULL AND source_dataset = 'somalia-airports'")[0][0]
    f["countries"] = q(f"SELECT count(DISTINCT country_iso3) FROM '{p}'")[0][0]
    # radius sensitivity: rows with no code match, by nearest-record distance, any radius
    return f


def sensitivity(df) -> list[tuple]:
    """Rows that have any OurAirports record within r km, for several r (informative)."""
    con = oa.connect()
    con.register("src_df", df)
    out = []
    for r in (0.5, 1, 2, 5, 10):
        n = con.execute(f"""SELECT count(DISTINCT s.rid) FROM src_df s JOIN airports_raw a ON s.lon IS NOT NULL
            AND a.latitude_deg BETWEEN s.lat - 0.2 AND s.lat + 0.2 AND a.longitude_deg BETWEEN s.lon - 0.2 AND s.lon + 0.2
            AND ST_Distance_Sphere(ST_Point(s.lat, s.lon), ST_Point(a.latitude_deg, a.longitude_deg)) <= {r * 1000}""").fetchone()[0]
        out.append((r, n))
    return out


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "n/a"


def description(f) -> str:
    return (
        f"{f['n']:,} airports, airstrips and helicopter landing sites from {len(f['by_dataset'])} files of the "
        f"{len(DATASETS)} open humanitarian airstrip datasets on the Humanitarian Data Exchange (HDX), as points in "
        f"{f['countries']} countries: the Mission Aviation Fellowship (MAF) airstrip list of Papua New Guinea, the "
        f"WFP/UNHAS airstrip lists of South Sudan, Somalia, Haiti, Nepal and Ethiopia, the global UNHAS airport list "
        f"and the Logistics Cluster list for Syria. Every row keeps its original attributes in `source_attributes`; "
        f"the common columns are filled only where the mapping is plain. `in_ourairports` flags which strips "
        f"are also in OurAirports: {f['n'] - f['n_oa']:,} of {f['n']:,} are not."
    )


def readme_body(f, pkgs, tiles, snap, sens) -> str:
    ds_rows = []
    for ds in DATASETS:
        pkg = pkgs[ds["name"]]
        n = sum(r[5] for r in f["by_dataset"] if r[0] == ds["name"])
        used = ", ".join(f"`{r['title']}`" for r in ds["resources"] if r.get("use", True))
        ds_rows.append(
            f"| [`{ds['name']}`]({HDX}/dataset/{ds['name']}) | {pkg['dataset_source']} | {pkg['organization']['title']} | "
            f"{pkg['license_title']} | {pkg['metadata_modified'][:10]} | {used} | {n:,} |")
    ds_table = "\n".join(ds_rows)
    oa_rows = "\n".join(f"| {c} | {n:,} | {i:,} | {m:,} | {pc}% | {g:,} |" for c, n, i, m, g, pc in f["by_country"])
    oa_ds = "\n".join(f"| `{d}` | {n:,} | {c:,} | {l:,} | {m:,} | {p}% |" for d, n, c, l, m, p in f["by_ds_oa"])
    far = ", ".join(f"{d}: {n}" for d, n in f["far"]) or "none"
    sens_txt = ", ".join(f"{r:g} km: {n:,}" for r, n in sens)
    st_rows = "\n".join(f"| `{d}` | {s} | {c} | {n:,} |" for d, s, c, n in f["status"])
    off_rows = "\n".join(f"| `{d}` | {n} | {g1} | {g10} | {mx} |" for d, n, g1, g10, mx in f["offset"])
    zl = "\n".join(f"| `{d}` | {z} | {n} | {ft} | {inc} |" for d, z, n, ft, inc in f["zero_len"])
    nog = "; ".join(f"`{d}` row {r} ({n})" for d, n, r in f["nogeom"]) or "none"
    ssd = f["ssd_dim"]
    heli = {bool(h): (n, i) for h, n, i in f["ssd_heli_oa"]}
    return f"""
{description(f)}

OurAirports snapshot used for the match: **{snap}**.

## What a row is

One row per facility in one source file. The same airfield can therefore appear more than once when two datasets
list it (the UNHAS global list overlaps the country datasets: {f['unhas_dups']:,} UNHAS rows lie within 2 km of a row of another dataset here),
and nothing is merged or deduplicated: `source_dataset`, `source_resource` and `source_row` say where each row came from.
Counts are computed at build time: **{f['n']:,} rows, {f['n_geom']:,} with geometry, {tiles['n_tiled']:,} in the tiles** at the highest zoom
(the rest of the {f['n']:,} are the {f['n'] - f['n_geom']:,} without coordinates: {nog}).

| HDX dataset | Producer (HDX `Source`) | Published on HDX by | Licence on HDX | HDX metadata modified | Files read | Rows |
|---|---|---|---|---|---|---:|
{ds_table}

Each licence and publisher above is read from the HDX API (`package_show`) on every build, which stops if a licence is
no longer CC BY, CC BY-IGO or Public Domain/CC0. The dataset pages show the licence as 'Creative Commons Attribution
International' (CC BY) or 'Public Domain / No restrictions (CC0)' and give no licence text and no required credit line;
CC BY itself requires that you credit the producer, so credit the `source_org` of the rows you use and name HDX.

## What the sources are, and are not

- **Independent of OurAirports and OpenStreetMap.** Only datasets whose HDX publisher or producer is a humanitarian or
  national body were taken. HDX also carries 235 per-country slices of OurAirports and 248 OpenStreetMap extracts by HOT; neither is here
  (counts from the [research dossier]({RESEARCH}), section 8). Two cautions: the Haiti dataset's HDX description says it is
  'Based on WFP layer, we cross-checked it with other layers such as OSM, Google Maps and Where We Fly - Mission Aviation Fellowship - Haiti', and
  no source here documents how coordinates were obtained.
- **The WFP/UNHAS schema is undocumented.** Haiti, Nepal and the Somalia airport file share one 30-odd-field layout
  (`nameshort`, `namelong`, `apttype`, `rwpaved`, `humuse`, `locprecisi`, `url_lca`, ...). HDX gives no field description
  for any of them (the field and methodology boxes are empty or generic), and no data dictionary was found. The column
  meanings in this collection are inferred from the field names and the values and are marked as such; only plainly
  readable values (Yes/No, a '-m' length suffix, a code in a field named `icao`) feed the common columns. Everything else is in `source_attributes`.
- **Not read.** The Nepal humanitarian staging areas (depots with storage capacity, not airstrips), the PNG 2018 geocoded list (its columns are
  those of OurAirports records), the Somalia `Airport status data.xlsx` (a status table without coordinates) and the
  Ethiopian CSV (the same table as the shapefile) are not in the collection; the registry's assessed-sources table says why.

## How the common columns are filled

Per-dataset source fields are named in each column's description (`table:columns` in collection.json). In short: WFP/UNHAS
schema (Haiti, Nepal, Somalia airport file) feeds every common column; PNG feeds `name`, `source_identifier` and `status`; Ethiopia feeds
`name` and `facility_type`; South Sudan, UNHAS, Syria and the Somalia_Airstrip file feed `name` only. Derived values: `status_class`
(from exact status texts), `runway_length_m` (0 read as no value), `country_iso3` for rows without a country field, `attr_coord_offset_km`,
and the OurAirports columns.

### Status values

| Dataset | status | status_class | Rows |
|---|---|---|---:|
{st_rows}

{f['n_status']:,} rows carry a status. PNG's text is MAF's status for its own operations; the others are as written in the WFP/UNHAS files.

### Coordinates

Geometry is the source geometry (shapefile or GeoJSON point) or, for the Excel lists, the source's latitude/longitude text
(South Sudan `N9 23 29`-style degrees, minutes and seconds, read as such). Ethiopia's shapefile is in EPSG:32637 (UTM 37N) and was reprojected to
WGS 84. `somalia_airstrip.zip` has no CRS file; its coordinates lie within Somalia and were read as WGS 84 longitude/latitude (an assumption).
Where a source gives coordinates both as geometry and as attributes they disagree for some rows; the geometry is used and the attribute pair is kept in `source_attributes`:

| Dataset | Rows with attribute coordinates | Offset over 1 km | Offset over 10 km | Largest offset (km) |
|---|---:|---:|---:|---:|
{off_rows}

The sources say nothing about positional accuracy beyond the WFP/UNHAS field `locprecisi` (values Accurate, Approximate, Unprecise, Unknown), which is in `source_attributes`.

### Runway length

| Dataset | `rwlengthm` = 0 | `runway_length_m` given | Feet given, metres missing | Metres and feet differ from 3.28 by more than 0.05 |
|---|---:|---:|---:|---:|
{zl}

Only {f['n_len']:,} rows have a runway length at all. South Sudan's `Dimension` is `HELI` for {ssd[0]:,} rows and a pair like `550 X 50` for {ssd[1]:,}; the unit is not stated and it is left in `source_attributes`. The sources give no elevation that can be read reliably (0 stands for both 'sea level' and 'no value' in the WFP/UNHAS schema), so there is no elevation column.

## Coverage and completeness

- {f['codes'][0]:,} rows have an ICAO code and {f['codes'][1]:,} an IATA code (WFP/UNHAS-schema datasets only).
- PNG: {f['png_ident'][2]:,} rows have an `Identifier`, {f['png_ident'][0]:,} of four letters and {f['png_ident'][1]:,} of three.
- The Somalia airport file has {f['som_iso']:,} rows with no `iso3`; {f['som_noname']:,} of its rows have no name.
- The datasets differ in vintage: see the HDX modification dates above and the dataset dates in `collection.json`.

## How many strips are not in OurAirports

Rule, in order: ICAO code, then PNG identifier (same country), then IATA code (same country), then the nearest
OurAirports record of any type within **{MATCH_KM:g} km** (a radius chosen because the sources' coordinates are rough: the attribute
offsets above reach several km). Rows without geometry can only match by code. OurAirports snapshot {snap}.
**{f['n_oa']:,} of {f['n']:,} rows ({pct(f['n_oa'], f['n'])}) match an OurAirports record; {f['n'] - f['n_oa']:,} do not.**
Rows with any OurAirports record within r km (regardless of code): {sens_txt}.
{f['rid_dup']:,} OurAirports records are matched by more than one row here ({f['rid_dup_rows']:,} rows), because the datasets overlap.
Identifier and IATA matches farther than {FAR_KM:g} km are dropped (several PNG three-letter identifiers hit strips 100 to 1,000 km away). ICAO matches are kept at any distance; those farther than {FAR_KM:g} km are suspect, per dataset: {far}.

| Country (ISO3) | Rows | In OurAirports | Not in OurAirports | Share in OurAirports | Of the missing, without coordinates |
|---|---:|---:|---:|---:|---:|
{oa_rows}

| Dataset | Rows | Matched by code | Matched by location | No match | Share in OurAirports |
|---|---:|---:|---:|---:|---:|
{oa_ds}

South Sudan: {heli[True][0] if True in heli else 0:,} rows are marked `HELI` ({heli[True][1] if True in heli else 0:,} of them in OurAirports) and
{heli[False][0] if False in heli else 0:,} are not ({heli[False][1] if False in heli else 0:,} in OurAirports). A missing match means OurAirports has no
record at that place, not that the strip does not exist; the reverse also holds, because these lists are old and some strips are closed.

## Fixing the data

Corrections belong with the producers: MAF for the PNG list, the Logistics Cluster, WFP and UNHAS for the others, through the
HDX dataset pages linked above (HDX shows each dataset's contact). A strip missing from OurAirports can be added by any user on
[ourairports.com](https://ourairports.com/). Do not file data corrections against this mirror.

## Not included, and why

The registry's assessed-sources table in the [catalog README](../../README.md) lists every HDX airport dataset examined,
including those excluded for a non-open licence ('Other'), for being copies of OurAirports or OpenStreetMap, or for having no coordinates.

## Further reading

- [HDX datasets in this collection](#what-a-row-is) (linked in the table above), each with its own HDX page
- [Logistics Capacity Assessments](https://lca.logcluster.org/) (the `url_lca` field of the WFP/UNHAS schema points there; the site returned HTTP 403 to automated requests, so its terms could not be read)
- [UNHAS at WFP](https://www.wfp.org/unhas), [Mission Aviation Fellowship Papua New Guinea](https://papuanewguinea.mafint.org/)
- This catalog's [research dossier]({RESEARCH}), section 8, with the profiling behind the dataset choice
"""


def agents_md(f, tiles, snap) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    oa_url = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    return f"""# Agent guide: humanitarian airstrips (HDX)

Points, one per facility in a source file ({f['n']:,} rows from {len(f['by_dataset'])} files of {len(DATASETS)} HDX datasets,
{f['n_geom']:,} with geometry, {tiles['n_tiled']:,} in the tiles). GeoParquet 1.1, WKB point geometry in OGC:CRS84 (longitude, latitude),
`bbox` covering column, Hilbert-sorted, zstd. Licence per row: `source_license` (CC BY or CC0/Public Domain on HDX); credit `source_org`.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `source_dataset` + `source_resource` + `source_row` | Identify a row. No row is merged with another; datasets overlap. |
| `ourairports_id` | Join to `ourairports/airports` on `id` (`{oa_url}`). NULL where the strip is not in OurAirports (snapshot {snap}). |
| `icao_code`, `iata_code` | WFP/UNHAS-schema datasets only; unchecked codes as published. |
| `source_identifier` | PNG only (MAF `Identifier`, 3 or 4 letters, code system unstated). |

## Quirks a query will hit

- The WFP/UNHAS field meanings are undocumented (no dictionary on HDX or elsewhere found). Do not read more into `runway_paved`, `humanitarian_use` or `facility_type` than the plain value.
- Overlapping datasets: the UNHAS global list repeats strips of the country datasets. Group by `source_dataset` or filter before counting strips.
- `source_attributes` is JSON text: `json_extract_string(source_attributes, '$.rwlengthf')`. Values keep the source's types, so numbers are JSON numbers.
- Source coordinate attributes can disagree with the geometry (`attr_coord_offset_km`); `(0, 0)` attribute pairs are blanks.
- `in_ourairports` is False for a row without geometry unless a code matched; check `geometry IS NULL`.
- `status_class` only maps exact texts; `other` covers restricted and partial statuses.
- {f['n'] - f['n_geom']:,} row(s) without geometry: not in the tiles.

## Recipes (all tested against this build)

Rows and share in OurAirports per country:

```sql
SELECT country_iso3, count(*) AS rows, count(*) FILTER (WHERE NOT in_ourairports) AS not_in_ourairports,
       round(100.0 * count(*) FILTER (WHERE in_ourairports) / count(*), 1) AS pct_in_ourairports
FROM read_parquet('{url}')
GROUP BY country_iso3 ORDER BY rows DESC;
```

Strips with an ICAO code that OurAirports does not have (should be none: an ICAO code matches by code):

<!-- empty-ok -->
```sql
SELECT name, icao_code, source_dataset
FROM read_parquet('{url}')
WHERE icao_code IS NOT NULL AND NOT in_ourairports;
```

Open PNG strips missing from OurAirports:

```sql
SELECT name, source_identifier, status
FROM read_parquet('{url}')
WHERE source_dataset = 'papua-new-guinea-airports' AND status_class = 'open' AND NOT in_ourairports
ORDER BY name LIMIT 20;
```

Original attributes of a WFP/UNHAS-schema row (feet length and remarks are only in `source_attributes`):

```sql
SELECT name, runway_length_m, json_extract_string(source_attributes, '$.rwlengthf') AS length_ft,
       json_extract_string(source_attributes, '$.remarks') AS remarks
FROM read_parquet('{url}')
WHERE source_dataset = 'haiti_airports_updated' ORDER BY name;
```

Humanitarian strips within 100 km of a point that OurAirports lacks (filter on the bbox first; DuckDB's `ST_Distance_Sphere` wants (latitude, longitude), so flip the geometry and the point):

```sql
INSTALL spatial; LOAD spatial;
SELECT name, source_dataset, round(ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(8.0, 30.0)) / 1000, 1) AS km
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN 28.5 AND 31.5 AND bbox.ymin BETWEEN 6.5 AND 9.5
  AND NOT in_ourairports AND ST_Distance_Sphere(ST_FlipCoordinates(geometry), ST_Point(8.0, 30.0)) < 100000
ORDER BY km LIMIT 20;
```

Compare with OurAirports (types of the matched records):

```sql
SELECT o.type, count(*) AS rows
FROM read_parquet('{url}') h JOIN read_parquet('{oa_url}') o ON o.id = h.ourairports_id
GROUP BY o.type ORDER BY rows DESC;
```

## How this file was built

`tools/collections/build_humanitarian-airstrips.py` downloads each HDX resource named in its DATASETS table (and the dataset's
`package_show`, whose licence it checks), reads the files with GeoPandas/pandas, maps the fields as the column descriptions say,
matches rows to OurAirports with DuckDB (rules in `ourairports_id`), writes points with `ST_Point`, then runs
`gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}.
"""


def thumbnail(window: str) -> None:
    run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(ID), "--size", "1.5", f"--window={window}"])


def tiled_rows() -> int:
    """Distinct source rows present in the tiles at the highest zoom (decoded back to GeoParquet)."""
    import duckdb
    stats = json.loads(run([BIN / "tylertoo", "stats", "--json", PMTILES]).stdout)
    zmax = max(z["z"] for z in stats["per_zoom"])
    dec = TMP / "decoded_top.parquet"
    run([BIN / "tylertoo", "decode", "--zoom", str(zmax), "-f", PMTILES, dec])
    n = duckdb.connect().execute(
        f"SELECT count(*) FROM (SELECT DISTINCT source_dataset, source_row, name FROM '{dec.as_posix()}')").fetchone()[0]
    dec.unlink()
    return n


def temporal(pkgs) -> tuple[str, str | None]:
    starts, ends = [], []
    for p in pkgs.values():
        m = re.match(r"\[(\S+) TO (\S+)\]", p.get("dataset_date") or "")
        if m:
            starts.append(m.group(1))
            if m.group(2) != "*":
                ends.append(m.group(2))
    return min(starts) + "Z", (max(ends) + "Z") if ends else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the HDX files and package_show")
    ap.add_argument("--skip-tiles", action="store_true")
    ap.add_argument("--thumb-window", default="-80,-27,160,35")
    args = ap.parse_args()
    oa.fetch(force=args.refresh)
    snap = oa.snapshot_date()
    pkgs = fetch(args.refresh)
    df = read_all(pkgs)
    log(f"read {len(df)} rows from {df.source_dataset.nunique()} datasets, {df.lon.notna().sum()} with coordinates")
    build_parquet(df)
    tiles = build_tiles() if not args.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 10, "z0_bytes": 0}
    tiles["n_tiled"] = tiled_rows()
    write_styles()
    f = facts(pkgs)
    sens = sensitivity(df)
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [{"name": n, "type": t, "description": d} for n, t, d in DERIVED]
    cols += [{"name": "geometry", "type": "geometry", "description": "Derived. Point (WKB, OGC:CRS84) from the source geometry or coordinate fields; NULL where the source row has none. Ethiopia was reprojected from EPSG:32637."},
             {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax); for a point it repeats the coordinates."}]
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Humanitarian airstrips (HDX: MAF, WFP, UNHAS, Logistics Cluster)",
            description=description(f),
            keywords=["airstrips", "airports", "humanitarian", "HDX", "UNHAS", "WFP", "Logistics Cluster",
                      "Mission Aviation Fellowship", "aviation", "CC BY"],
            bbox=f["bbox"], temporal=temporal(pkgs), row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="Humanitarian airstrips, GeoParquet (points)",
            pmtiles_path=PMTILES, pmtiles_title="Humanitarian airstrips, PMTiles (layer: humanitarian-airstrips)",
            styles=STYLES,
            extra_fields={"airports:ourairports_snapshot": snap})
        if attempt == 0:
            thumbnail(args.thumb_window)
    write_readme(ID, readme_body(f, pkgs, tiles, snap, sens))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles, snap))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
