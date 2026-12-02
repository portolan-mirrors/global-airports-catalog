#!/usr/bin/env python3
"""Build the `national/fr-ign-aerodromes` collection end to end.

    python tools/collections/build_fr-ign-aerodromes.py [--refresh] [--skip-tiles]

Pages the IGN BD TOPO(R) V3 `aerodrome` layer from the Geoplateforme WFS into
sources/fr-ign/, joins it to OurAirports (ICAO code, IATA code, then position), and writes

  staging/publish/national/fr-ign-aerodromes/fr-ign-aerodromes.{parquet,pmtiles}
  catalog/national/fr-ign-aerodromes/{collection.json,README.md,AGENTS.md,styles/*.json}

Attribute meanings and code lists come from IGN's "BD TOPO(R) version 3.5, descriptif de
contenu" (see DC below); every number in the docs is computed here.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import eunat  # noqa: E402
from aircommon import (  # noqa: E402
    PUBLIC_BASE, catalog_dir, coll_path, entry, gpio_sort, log as _log, match, publish_dir, source_dir,
    step, style_doc, tmp_dir, tylertoo, write_style_files,
)

ID = "fr-ign-aerodromes"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
WFS = "https://data.geopf.fr/wfs/ows"
DC = "https://data.geopf.fr/annexes/ressources/documentation/DC_BDTOPO_3-5.pdf"
DCREF = f"[BD TOPO® descriptif de contenu v3.5, July 2026]({DC})"
ATTRIBUTION = "IGN – BD TOPO® (Licence Ouverte 2.0)"
WINDOW = "-5.5,41,10,51.5"


def log(msg):
    _log(ID, msg)


# ---------------------------------------------------------------------------
# Code lists, translated from the descriptif de contenu (section 13.2 and section 5)
# ---------------------------------------------------------------------------
CATEGORIE = {
    "Internationale": "International: scheduled commercial links to international destinations (DC: 'Aérodrome de statut international').",
    "Nationale": "National: scheduled commercial links for domestic traffic (DC: 'Aérodrome de statut national').",
    "Autre": "Other: no regular air links; the DC lists military aerodromes, civil aerodromes without regular passenger service, heliports, altiports and seaplane bases.",
}
NATURE = {
    "Aérodrome": "Aerodrome: any land or water area equipped for landing, take-off and manoeuvring of aircraft, with annexes. The DC groups airports, military aerodromes and civil aerodromes here.",
    "Héliport": "Heliport: aerodrome or aerodrome zone reserved for rotary-wing aircraft. The DC keeps all heliports except private and restricted-use ones and helisurfaces.",
    "Altiport": "Altiport: high-mountain landing area with minimal equipment (building, hangar). The DC also puts 'altisurfaces', roughly equipped high-mountain landing zones, here.",
    "Hydrobase": "Seaplane base: air base on a water body for seaplane take-off and alighting (civil or military).",
}
USAGE = {
    "Civil": "Civil use.",
    "Militaire": "Military use.",
    "Privé": "Private use.",
    "Civil et militaire": "Mixed civil and military use.",
}
ETAT = {
    "En service": "In service.",
    "Non exploité": "Not operated: the DC says disused airports are kept with this value.",
    "En construction": "Under construction.",
    "En projet": "Planned; works not started.",
}
STATUT = {
    "Validé": "Name validated by IGN's toponymy unit.",
    "Collecté": "Local-usage name or from a partner file, not put through IGN validation.",
    "Autre": "Other status, for example a nickname or a name of uncertain source.",
    "Historique": "Historic name no longer in use.",
    "Régional": "Name in a regional language.",
}
METHODE = {
    "Calculé": "Geometry is the result of a calculation or manual interpolation.",
    "Orthophotographie": "Geometry digitised or extracted from a colour orthophoto.",
    "BDTopo": "Geometry from BD TOPO® v1, built by photogrammetric restitution and field surveys.",
    "Géoroute": "Geometry from IGN's GEOROUTE® road database (decametre precision) used to build BD TOPO® in some cities.",
    "Fichier numérique non métrique": "Geometry from a digital file whose metric precision is not assured.",
    "Image satellite": "Geometry digitised from georeferenced satellite imagery (Landsat, Spot...).",
    "Levé non GPS": "Geometry from an IGN GNSS survey in navigation mode, or from another non-GNSS method.",
    "Photogrammétrie": "Geometry from aerial photogrammetric processing.",
    "Scan25": "Geometry digitised from a SCAN 25® scan of the 1:25,000 IGN map.",
    "Plan non métrique papier": "Geometry digitised from a paper plan whose metric precision is not assured.",
    "Plan métrique papier": "Geometry digitised from a paper plan with about 1 m precision.",
    "BDParcellaire": "Geometry from BD PARCELLAIRE®, itself built from cadastral plans.",
}


def desc_sql(col: str, mapping: dict) -> str:
    whens = " ".join(f"WHEN '{k}' THEN '{v.replace(chr(39), chr(39) * 2)}'" for k, v in mapping.items())
    return f"CASE {col} {whens} END"


# ---------------------------------------------------------------------------
# Part 1: GeoParquet
# ---------------------------------------------------------------------------
def src(col_fr: str, body: str, where: str = "section 5") -> str:
    return f"{body} Source column `{col_fr}`; definition from the {DCREF}, {where}."


COLUMNS = [
    ("cleabs", "string", src("cleabs", "IGN's unique object identifier (clé absolue): 24 characters made of an 8-character internal IGN class acronym and a 16-digit sequence number, e.g. `AERODROM0000002489287579`. This is the key of the row.")),
    ("categorie", "string", src("categorie", "How far the aerodrome 'radiates': Internationale, Nationale or Autre (decoded in `categorie_desc`).", "section 13.2")),
    ("categorie_desc", "string", "Derived. English reading of `categorie`, from the definitions in the descriptif de contenu, section 13.2."),
    ("nature", "string", src("nature", "Kind of aerodrome: Aérodrome, Altiport, Héliport or Hydrobase (decoded in `nature_desc`).", "section 13.2")),
    ("nature_desc", "string", "Derived. English reading of `nature`, from the definitions in the descriptif de contenu, section 13.2."),
    ("usage", "string", src("usage", "Use of the aerodrome: Civil, Militaire, Privé or Civil et militaire (decoded in `usage_desc`).", "section 13.2")),
    ("usage_desc", "string", "Derived. English reading of `usage`, from the definitions in the descriptif de contenu, section 13.2."),
    ("toponyme", "string", src("toponyme", "Name of the aerodrome. One name is kept per object, preferring the one with status 'Validé'. Null when the object has no name.")),
    ("statut_du_toponyme", "string", src("statut_du_toponyme", "Reliability status of the spelling of `toponyme` (Validé, Collecté, ...). Mandatory when a name is present.")),
    ("statut_du_toponyme_desc", "string", "Derived. English reading of `statut_du_toponyme`, from the definitions in the descriptif de contenu, section 5."),
    ("fictif", "boolean", src("fictif", "Whether the object's geometry is real or not significant. For an Aérodrome the DC says that when the extent is not known, cannot be defined precisely or is not significant, the geometry is an arbitrary 5 m by 5 m square (25 m²). True here means this placeholder square; the position is then only roughly right.")),
    ("outline_kind", "string", "Derived. 'Placeholder square (5 m)' where `fictif` is true, otherwise 'Mapped outline'."),
    ("etat_de_l_objet", "string", src("etat_de_l_objet", "State of the object: En service, Non exploité (disused), En construction or En projet. Mandatory.", "section 13, 'Etat de l'objet transport', p. 280")),
    ("etat_de_l_objet_desc", "string", "Derived. English reading of `etat_de_l_objet`, from the descriptif de contenu."),
    ("date_creation", "timestamp", src("date_creation", "Date and time at which the object was first entered in IGN's production database.")),
    ("date_modification", "timestamp", src("date_modification", "Date and time of the object's last modification in the production database. The DC calls it a computing date: it can change when internal, undistributed fields are touched.")),
    ("date_d_apparition", "date", src("date_d_apparition", "Date the object was created, built or appeared, or the earliest date on which its presence on the ground can be attested. Not mandatory.")),
    ("date_de_confirmation", "date", src("date_de_confirmation", "Latest date on which the object's presence on the ground or in external reference data can be attested. Not mandatory.")),
    ("sources", "string", src("sources", "Organisations, administrations or reference files that attest the object, separated by '/'. In this layer mostly `SIA <year>` (the French aeronautical information service, named in the DC as the update source of `altitude`), `MILI/RGG` and `RGG`; the DC does not expand the codes.")),
    ("identifiants_sources", "string", src("identifiants_sources", "The object's identifiers in the sources' own registers, in the form `SOURCE:identifier`, joined by '/'.")),
    ("methode_d_acquisition_planimetrique", "string", src("methode_d_acquisition_planimetrique", "Main method by which the planimetric geometry was acquired (decoded in `methode_d_acquisition_planimetrique_desc` for the values present).")),
    ("methode_d_acquisition_planimetrique_desc", "string", "Derived. English reading of `methode_d_acquisition_planimetrique`, from the DC definitions."),
    ("precision_planimetrique", "float64", src("precision_planimetrique", "Planimetric precision of the geometry in metres. Deduced from the acquisition method through a table in the DC.")),
    ("altitude", "float64", src("altitude", "Mean reference altitude of the aerodrome according to the SIA (Service de l'Information Aéronautique). The DC gives the type, decimal (7,2), but states no unit; values such as 2,000 for mountain altiports indicate metres. Null for non-SIA objects.", "section 13.2")),
    ("code_icao", "string", src("code_icao", "Four-letter ICAO location indicator. Required by the DC for categories Nationale and Internationale, otherwise optional.", "section 13.2")),
    ("code_iata", "string", src("code_iata", "Three-letter IATA code. Required for metropolitan aerodromes of category Nationale and Internationale, otherwise optional.", "section 13.2")),
    ("code_class", "string", "Derived. Which public codes the aerodrome carries: 'ICAO and IATA', 'ICAO only', 'IATA only' or 'No ICAO or IATA code'."),
    ("area_ha", "float64", "Derived. Area of the polygon in hectares, computed on a local equirectangular projection centred on the polygon (error well under 1 %). Placeholder squares come out at 0.0025 ha."),
    ("point_lon", "float64", "Derived. Longitude of a point guaranteed to lie on the polygon (shapely `representative_point`)."),
    ("point_lat", "float64", "Derived. Latitude of the same point."),
    ("ourairports_id", "int64", "Derived. `id` of the matched OurAirports airport, or null. Rule: the ICAO code equals the OurAirports ident, icao_code or gps_code; else the IATA code equals iata_code; else an OurAirports point of a compatible type inside the polygon (within 150 m for placeholder squares); else the nearest compatible point within 5 km. Compatible: heliport with heliport, seaplane base with seaplane base, other natures with land airports; 'closed' fits anything. An OurAirports row is used once by the position rules, best pair first."),
    ("ourairports_ident", "string", "Derived. `ident` of the matched OurAirports airport."),
    ("ourairports_match", "string", "Derived. Which rule matched: 'icao code', 'iata code', 'inside polygon', 'within 150 m', 'nearest within 5 km', or null."),
    ("ourairports_distance_m", "float64", "Derived. Distance in metres from the matched OurAirports point to the polygon (0 when inside), measured on a local projection. For code matches it shows how far apart the two sources put the same code."),
    ("ourairports_type", "string", "Derived. OurAirports `type` of the matched airport."),
]


def build_parquet() -> dict:
    import geopandas as gpd
    import pandas as pd
    import shapely

    OUT.mkdir(parents=True, exist_ok=True)
    files, hits = eunat.wfs_pages(WFS, "BDTOPO_V3:aerodrome", source_dir(ID), force=ARGS.refresh)
    g = pd.concat([gpd.read_file(f) for f in files], ignore_index=True)
    g = gpd.GeoDataFrame(g, geometry="geometry", crs=4326)
    log(f"WFS reports {hits} features, read {len(g)}, cleabs unique {g.cleabs.is_unique}")
    if len(g) != hits:
        raise SystemExit(f"paging lost rows: {len(g)} of {hits}")
    g = g.drop(columns=["id"])  # WFS feature id such as 'aerodrome.1': an ephemeral row number
    g["geometry"] = shapely.force_2d(g.geometry.values)
    if g.geometry.isna().any() or (~g.geometry.is_valid).any():
        log(f"geometry problems: {int(g.geometry.isna().sum())} null, {int((~g.geometry.is_valid).sum())} invalid")

    metrics = [eunat.local_metrics(x) for x in g.geometry]
    g["area_ha"] = [round(m[0] / 10_000, 4) for m in metrics]
    pts = g.geometry.representative_point()
    g["point_lon"] = pts.x.round(6)
    g["point_lat"] = pts.y.round(6)

    def compat(row, t):
        if t == "closed":
            return True
        if row.nature == "Héliport":
            return t == "heliport"
        if row.nature == "Hydrobase":
            return t == "seaplane_base"
        return t in ("large_airport", "medium_airport", "small_airport")

    oa_df = eunat.load_oa()
    m = eunat.match_oa(g, oa_df, icao_col="code_icao", iata_col="code_iata", compat=compat)
    g = g.join(m)
    g["ourairports_type"] = g.ourairports_id.map(dict(zip(oa_df.oa_id, oa_df.oa_type)))
    for c in ("ourairports_ident", "ourairports_match", "ourairports_type"):
        g[c] = g[c].astype("object").where(g[c].notna(), None)
    g["ourairports_id"] = g["ourairports_id"].astype("Int64")

    g["date_creation"] = pd.to_datetime(g["date_creation"], utc=True).dt.tz_convert(None)
    g["date_modification"] = pd.to_datetime(g["date_modification"], utc=True).dt.tz_convert(None)
    g["date_d_apparition"] = pd.to_datetime(g["date_d_apparition"]).dt.date
    g["date_de_confirmation"] = pd.to_datetime(g["date_de_confirmation"]).dt.date
    tmp = TMP / "stage.parquet"
    g.to_parquet(tmp, index=False)

    import duckdb
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    cols = ", ".join(f'"{c}"' for c, _, _ in COLUMNS if c in g.columns)
    derived = {
        "categorie_desc": desc_sql("categorie", CATEGORIE), "nature_desc": desc_sql("nature", NATURE),
        "usage_desc": desc_sql("usage", USAGE), "etat_de_l_objet_desc": desc_sql("etat_de_l_objet", ETAT),
        "statut_du_toponyme_desc": desc_sql("statut_du_toponyme", STATUT),
        "methode_d_acquisition_planimetrique_desc": desc_sql("methode_d_acquisition_planimetrique", METHODE),
        "outline_kind": "CASE WHEN fictif THEN 'Placeholder square (5 m)' ELSE 'Mapped outline' END",
        "code_class": ("CASE WHEN code_icao IS NOT NULL AND code_iata IS NOT NULL THEN 'ICAO and IATA' "
                       "WHEN code_icao IS NOT NULL THEN 'ICAO only' WHEN code_iata IS NOT NULL THEN 'IATA only' "
                       "ELSE 'No ICAO or IATA code' END"),
    }
    sel = ", ".join(derived.get(c, f'"{c}"') + f' AS "{c}"' for c, _, _ in COLUMNS)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"COPY (SELECT {sel}, ST_AsWKB(geometry) AS geometry FROM read_parquet('{tmp}')) "
                f"TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    tmp.unlink()
    eunat.check_columns(PARQUET, [c for c, _, _ in COLUMNS])
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    return {"rows": n, "hits": hits}


# ---------------------------------------------------------------------------
# Part 2: PMTiles
# ---------------------------------------------------------------------------
TILE_PROPS = ["cleabs", "toponyme", "categorie", "nature", "usage", "etat_de_l_objet", "fictif", "outline_kind",
              "code_icao", "code_iata", "code_class", "altitude", "area_ha", "ourairports_id",
              "ourairports_match", "ourairports_ident"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="IGN BD TOPO aerodromes",
                 description="Aerodrome, heliport, altiport and seaplane-base polygons of France from IGN BD TOPO V3",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="auto:14")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B, max tile {t['max_tile_bytes']:,} B")
    return t


# ---------------------------------------------------------------------------
# Part 3: styles (fill layers with match/step, so the browser draws a legend)
# ---------------------------------------------------------------------------
NATURE_COLORS = [("Aérodrome", "#c0392b"), ("Héliport", "#6c3fa0"), ("Altiport", "#e08a00"), ("Hydrobase", "#0e8fb5")]
CATEGORIE_COLORS = [("Internationale", "#b2182b"), ("Nationale", "#ef8a62"), ("Autre", "#5e7b99")]
USAGE_COLORS = [("Civil", "#2e7d32"), ("Militaire", "#8c1d18"), ("Civil et militaire", "#d98c1f"), ("Privé", "#6a5acd")]
ETAT_COLORS = [("En service", "#1f6f8b"), ("Non exploité", "#b0463c")]
OUTLINE_COLORS = [("Mapped outline", "#2a7f62"), ("Placeholder square (5 m)", "#c77d2a")]
CODE_COLORS = [("ICAO and IATA", "#00429d"), ("ICAO only", "#4771b2"), ("No ICAO or IATA code", "#b8b8b8")]
OA_COLORS = [("icao code", "#1b7837"), ("inside polygon", "#2166ac"),
             ("within 150 m", "#67a9cf"), ("nearest within 5 km", "#ef8a62")]
ALT_BANDS = [(0, "#e5f5e0"), (100, "#c7e9c0"), (250, "#a1d99b"), (500, "#d9c38c"), (1000, "#b5835a"),
             (1500, "#8c510a"), (2000, "#543005")]
AREA_BANDS = [(0.01, "#fde0c5"), (1, "#facba6"), (10, "#f59e72"), (50, "#e8604b"), (200, "#c0303f"), (1000, "#7a0c3b")]

STYLES = [
    {"file": "nature.json", "default": True, "title": "Kind of aerodrome",
     "description": "BD TOPO's `nature`: red aerodromes (airports and airfields), purple heliports, orange altiports (high-mountain strips) and blue seaplane bases."},
    {"file": "category.json", "default": False, "title": "Reach (international, national, other)",
     "description": "BD TOPO's `categorie`: dark red aerodromes with scheduled international links, orange those with scheduled domestic links, slate blue everything else (military, general aviation, heliports, altiports)."},
    {"file": "usage.json", "default": False, "title": "Civil, military or private use",
     "description": "BD TOPO's `usage`: green civil, dark red military, amber mixed civil and military, violet private."},
    {"file": "state.json", "default": False, "title": "In service or disused",
     "description": "Teal aerodromes are in service; brick red ones are flagged 'Non exploité' (not operated)."},
    {"file": "outline.json", "default": False, "title": "Mapped outline or placeholder square",
     "description": "Green polygons are mapped outlines; amber ones are IGN's 5 m by 5 m placeholder squares, used where the real extent is unknown. Their position is approximate and the polygon says nothing about size."},
    {"file": "codes.json", "default": False, "title": "Which codes an aerodrome has",
     "description": "Dark blue aerodromes carry an ICAO and an IATA code, mid blue an ICAO code only, grey neither."},
    {"file": "altitude.json", "default": False, "title": "Altitude (SIA reference, metres)",
     "description": "Green-to-brown steps by `altitude`: below 100, 100-249, 250-499, 500-999, 1,000-1,499, 1,500-1,999 and 2,000 or more. Aerodromes with no altitude are a pale grey layer underneath."},
    {"file": "area.json", "default": False, "title": "Polygon area (hectares)",
     "description": "Light-to-dark red steps by polygon area: under 1 ha, 1-9, 10-49, 50-199, 200-999 and 1,000 ha or more. Placeholder squares fall in the lightest class."},
    {"file": "ourairports-match.json", "default": False, "title": "Match to OurAirports",
     "description": "How each polygon was joined to an OurAirports airport: green by ICAO code, blue by position inside the polygon or within 150 m, orange nearest within 5 km. Unmatched polygons are pale grey."},
]


def write_styles() -> None:
    s = {}

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    P = eunat.poly_layers
    s["nature.json"] = doc("IGN aerodromes by kind", P(ID, match("nature", NATURE_COLORS), layer_id="nature"))
    s["category.json"] = doc("IGN aerodromes by reach", P(ID, match("categorie", CATEGORIE_COLORS), layer_id="category"))
    s["usage.json"] = doc("IGN aerodromes by use", P(ID, match("usage", USAGE_COLORS), layer_id="usage"))
    s["state.json"] = doc("IGN aerodromes in service or disused", P(ID, match("etat_de_l_objet", ETAT_COLORS), layer_id="state"))
    s["outline.json"] = doc("IGN aerodromes: mapped outline or placeholder", P(ID, match("outline_kind", OUTLINE_COLORS), layer_id="outline"))
    s["codes.json"] = doc("IGN aerodromes by code", P(ID, match("code_class", CODE_COLORS), layer_id="codes"))
    has_alt = ["has", "altitude"]
    s["altitude.json"] = doc("IGN aerodromes by altitude", [
        *P(ID, "#d6d6d6", layer_id="no-altitude", flt=["!", has_alt], opacity=0.55),
        *P(ID, step("altitude", "#4eb3d3", ALT_BANDS), layer_id="altitude", flt=has_alt)])
    s["area.json"] = doc("IGN aerodromes by area", P(ID, step("area_ha", "#fff5eb", AREA_BANDS), layer_id="area"))
    has_oa = ["has", "ourairports_match"]
    s["ourairports-match.json"] = doc("IGN aerodromes matched to OurAirports", [
        *P(ID, "#d6d6d6", layer_id="unmatched", flt=["!", has_oa], opacity=0.6),
        *P(ID, match("ourairports_match", OA_COLORS), layer_id="matched", flt=has_oa)])
    write_style_files(CDIR, s)


# ---------------------------------------------------------------------------
# Part 4: facts and docs
# ---------------------------------------------------------------------------
def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()

    def rows(sql):
        return con.execute(sql).fetchall()

    def vc(col):
        return dict(rows(f"SELECT coalesce(CAST({col} AS VARCHAR), 'null'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))

    f = {"n": rows(f"SELECT count(*) FROM '{p}'")[0][0]}
    f["geom"] = rows(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]
    for c in ("nature", "categorie", "usage", "etat_de_l_objet", "outline_kind", "code_class", "ourairports_match"):
        f[c] = vc(c)
    f["nat_cat"] = rows(f"SELECT nature, categorie, count(*) FROM '{p}' GROUP BY 1,2 ORDER BY 1,3 DESC")
    f["fictif_by_nature"] = rows(f"SELECT nature, count(*) FILTER (WHERE fictif), count(*) FROM '{p}' GROUP BY 1 ORDER BY 3 DESC")
    f["icao"], f["iata"], f["name"], f["alt"] = rows(
        f"SELECT count(code_icao), count(code_iata), count(toponyme), count(altitude) FROM '{p}'")[0]
    f["dup_icao"] = rows(f"SELECT count(*) FROM (SELECT code_icao FROM '{p}' WHERE code_icao IS NOT NULL GROUP BY 1 HAVING count(*) > 1)")[0][0]
    f["dup_icao_list"] = [r[0] for r in rows(f"SELECT code_icao FROM '{p}' WHERE code_icao IS NOT NULL GROUP BY 1 HAVING count(*) > 1 ORDER BY 1")]
    f["fictif_icao"] = rows(f"SELECT count(*) FROM '{p}' WHERE fictif AND code_icao IS NOT NULL")[0][0]
    f["fictif_n"] = rows(f"SELECT count(*) FROM '{p}' WHERE fictif")[0][0]
    f["req_missing"] = rows(f"SELECT count(*) FROM '{p}' WHERE categorie IN ('Nationale','Internationale') AND code_icao IS NULL")[0][0]
    f["req_n"] = rows(f"SELECT count(*) FROM '{p}' WHERE categorie IN ('Nationale','Internationale')")[0][0]
    f["oa_matched"] = rows(f"SELECT count(*) FROM '{p}' WHERE ourairports_id IS NOT NULL")[0][0]
    f["oa_distinct"] = rows(f"SELECT count(DISTINCT ourairports_id) FROM '{p}'")[0][0]
    f["code_far"] = rows(f"SELECT count(*) FROM '{p}' WHERE ourairports_match IN ('icao code','iata code') AND ourairports_distance_m > 2000")[0][0]
    f["code_far_list"] = rows(f"SELECT code_icao, toponyme, ourairports_ident, round(ourairports_distance_m/1000,1) FROM '{p}' WHERE ourairports_match IN ('icao code','iata code') AND ourairports_distance_m > 2000 ORDER BY ourairports_distance_m DESC LIMIT 5")
    f["match_by_nature"] = rows(f"""SELECT nature, count(*), count(ourairports_id) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC""")
    f["prec20"] = rows(f"SELECT count(*) FROM '{p}' WHERE precision_planimetrique >= 20")[0][0]
    f["prec_good"] = rows(f"SELECT count(*) FROM '{p}' WHERE precision_planimetrique <= 3")[0][0]
    f["last_mod"] = rows(f"SELECT max(date_modification) FROM '{p}'")[0][0]
    f["first_created"] = rows(f"SELECT min(date_creation) FROM '{p}'")[0][0]
    f["sources_top"] = rows(f"SELECT coalesce(sources,'null'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC LIMIT 4")
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    f["alt_range"] = rows(f"SELECT min(altitude), max(altitude) FROM '{p}'")[0]
    f["area_total_ha"] = rows(f"SELECT round(sum(area_ha)) FROM '{p}' WHERE NOT fictif")[0][0]
    f["largest"] = rows(f"SELECT toponyme, code_icao, area_ha FROM '{p}' ORDER BY area_ha DESC LIMIT 3")
    return f


def description(f) -> str:
    return (
        f"The {f['n']:,} aerodrome, heliport, altiport and seaplane-base polygons of France in the IGN's BD TOPO® "
        f"topographic database (class `aerodrome`, theme Transport), read from the Géoplateforme WFS. "
        f"{f['nature'].get('Héliport', 0):,} are heliports and {f['nature'].get('Aérodrome', 0):,} aerodromes; "
        f"{f['fictif_n']:,} rows have no mapped outline, only a 5 m placeholder square. Each row has IGN's `nature`, `categorie` "
        f"(international, national, other), `usage` and operating state, decoded into English `*_desc` columns from IGN's "
        f"descriptif de contenu, plus the ICAO and IATA codes where IGN holds them and a join to OurAirports. "
        f"The runway polygons are in the companion collection [fr-ign-runways](../fr-ign-runways/README.md). "
        f"Licence Ouverte 2.0: reuse, including commercial, is free if the source and its update date are credited."
    )


def readme_body(f, tiles) -> str:
    T = eunat.md_table
    nat = T([(k, v) for k, v in f["nature"].items()], ("`nature`", "Rows"))
    nat_def = "\n".join(f"- **{k}**: {v}" for k, v in NATURE.items())
    cat = T([(k, v) for k, v in f["categorie"].items()], ("`categorie`", "Rows"))
    use = T([(k, v) for k, v in f["usage"].items()], ("`usage`", "Rows"))
    st = T([(k, v) for k, v in f["etat_de_l_objet"].items()], ("`etat_de_l_objet`", "Rows"))
    mt = T([(a, b, c, eunat.pct(c, b)) for a, b, c in f["match_by_nature"]], ("`nature`", "Rows", "Matched", "Share"))
    mm = T([(k, v) for k, v in f["ourairports_match"].items()], ("`ourairports_match`", "Rows"))
    fb = T([(a, c, b, eunat.pct(b, c)) for a, b, c in f["fictif_by_nature"]], ("`nature`", "Rows", "Placeholder squares", "Share"))
    far = "; ".join(f"{a} {b} vs OurAirports {c}: {d} km" for a, b, c, d in f["code_far_list"]) or "none"
    return f"""
{description(f)}

Read from the IGN Géoplateforme WFS (`{WFS}`, layer `BDTOPO_V3:aerodrome`) on the date in the
release line below. The newest `date_modification` in the data is **{str(f['last_mod'])[:10]}**.

## What a row is

One row per BD TOPO® `aerodrome` object: a 2D multipolygon (lon/lat) for
an aerodrome with its annexes. {f['n']:,} rows, {f['geom']:,} with geometry, {f['n']:,} in the tiles. The key is `cleabs`
(unique here).

{nat}

What IGN says each `nature` covers ({DCREF}, section 13.2):

{nat_def}

IGN's selection rules matter for coverage: private and restricted-use heliports and helisurfaces are
**not** collected; ULM (microlight) strips and model-aircraft strips are not collected as runways. Disused
airports are kept, flagged 'Non exploité'.

### Reach, use and state

{cat}

`categorie` is IGN's: 'Internationale' means regular commercial links to international destinations, 'Nationale'
regular commercial links for domestic traffic, and 'Autre' everything without regular air links, which
the DC says includes military aerodromes, civil aerodromes without regular passenger service, heliports and altiports.

{use}

{st}

## Placeholder squares: the `fictif` column

IGN's definition (descriptif de contenu, section 5, 'Fictif'): for surface classes, the attribute means that the
object's extent 'n'est pas connue, ne peut être définie précisément ou n'est pas significative', and then the
geometry is 'un carré de 5 m de coté (25 m² de surface)'. In this layer {f['fictif_n']:,} of {f['n']:,} rows
({eunat.pct(f['fictif_n'], f['n'])}) are such squares, so their polygon says nothing about the size of the site.
{f['fictif_icao']:,} of them carry an ICAO code. Filter on `fictif = false` for real outlines, or use
`point_lon`, `point_lat` for a position.

{fb}

## Coverage and completeness

- ICAO code on {f['icao']:,} rows ({eunat.pct(f['icao'], f['n'])}), IATA on {f['iata']:,}. The DC requires an ICAO code for every
  Nationale and Internationale aerodrome; {f['req_missing']:,} of {f['req_n']:,} such rows have none.
- Duplicate ICAO codes inside the layer: {f['dup_icao']:,} ({', '.join(f['dup_icao_list']) or 'none'}).
- Name (`toponyme`) on {f['name']:,} rows; altitude on {f['alt']:,} (range {f['alt_range'][0]:,.0f} to {f['alt_range'][1]:,.0f}).
- `precision_planimetrique` is 20 m for {f['prec20']:,} rows ({eunat.pct(f['prec20'], f['n'])}), 3 m or better for {f['prec_good']:,}: most outlines are approximate.
- The layer covers metropolitan France and the overseas departments and territories that IGN maps; the bounding
  box is {', '.join(f'{x:.2f}' for x in f['bbox'])}.

## Join to OurAirports

`ourairports_id` is derived by this catalog, not by IGN. Rules, in order: ICAO code equal to an OurAirports `ident`,
`icao_code` or `gps_code`; IATA code equal to `iata_code`; an OurAirports point of a compatible type inside the
polygon (within 150 m for placeholder squares); the nearest compatible point within 5 km. Each OurAirports row is
used once by the position rules, best pair first. **{f['oa_matched']:,} of {f['n']:,} rows ({eunat.pct(f['oa_matched'], f['n'])}) match**,
{f['oa_distinct']:,} distinct OurAirports rows.

{mm}

{mt}

The position rules can pair the wrong neighbours in places with several heliports close together; treat
'nearest within 5 km' as a suggestion. Code matches more than 2 km apart: {f['code_far']:,} ({far}).

## Fixing the data

Corrections belong with IGN, the producer, through its BD TOPO® pages linked below; this build did not find a dedicated
correction channel for single objects. Do not file data corrections against this mirror.

## Further reading

- [BD TOPO® on data.gouv.fr](https://www.data.gouv.fr/datasets/bd-topo): licence and update dates
- {DCREF}: the attribute and code definitions used here (section 13.2 Aérodrome, section 5 common attributes)
- [Licence Ouverte 2.0 (Etalab)](https://www.etalab.gouv.fr/licence-ouverte-open-licence/)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-europe-asia-africa.md), section 4
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    rw = f"{PUBLIC_BASE}/national/fr-ign-runways/fr-ign-runways.parquet"
    return f"""# Agent guide: IGN BD TOPO aerodromes (France)

Polygons, one per BD TOPO® `aerodrome` object ({f['n']:,} rows, {f['geom']:,} with geometry, all tiled).
GeoParquet 1.1, WKB polygon/multipolygon geometry in OGC:CRS84 (lon/lat; IGN's WFS was asked for EPSG:4326), a `bbox`
covering column, Hilbert-sorted, zstd. Licence Ouverte 2.0: credit "IGN – BD TOPO®" and the update date.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `cleabs` | IGN's persistent object key; unique. `fr-ign-runways` does not reference it, join spatially or through `aerodrome_cleabs` there. |
| `code_icao` | ICAO code; {f['dup_icao']:,} codes occur twice ({', '.join(f['dup_icao_list']) or 'none'}), so it is not a primary key. |
| `ourairports_id` | Derived join to `ourairports/airports` (`id`); {f['oa_matched']:,} rows. `ourairports_match` says how reliable it is. |

## Quirks a query will hit

- `fictif = true` means a 5 m placeholder square, not a real outline ({f['fictif_n']:,} rows). Areas and polygon-based
  tests are meaningless for them.
- Text values are French with accents (`Aérodrome`, `Héliport`, `Privé`). `*_desc` columns carry English readings.
- `altitude` has no stated unit in the IGN documentation; the values read as metres.
- `date_creation` and `date_modification` are timestamps, the other two dates are dates. `date_modification` is
  a database date and can change without a real-world change.
- Private heliports and ULM strips are outside IGN's selection, so a missing airfield is not proof it does not exist.

## Recipes (tested against this release)

Airports with scheduled service, largest first:

```sql
SELECT toponyme, code_icao, code_iata, categorie, area_ha
FROM read_parquet('{url}')
WHERE categorie IN ('Internationale', 'Nationale') AND NOT fictif
ORDER BY area_ha DESC
LIMIT 10;
```

Count by kind and state:

```sql
SELECT nature, etat_de_l_objet, count(*) AS n
FROM read_parquet('{url}')
GROUP BY ALL ORDER BY n DESC;
```

Aerodromes within 30 km of a point (DuckDB spatial; bbox first so only nearby row groups are read; note `ST_Distance_Sphere` takes latitude first, so the points are built as `ST_Point(lat, lon)`):

```sql
INSTALL spatial; LOAD spatial;
SELECT toponyme, nature,
       round(ST_Distance_Sphere(ST_Point(point_lat, point_lon), ST_Point(48.85, 2.35)) / 1000, 1) AS km
FROM read_parquet('{url}')
WHERE bbox.xmin BETWEEN 1.9 AND 2.8 AND bbox.ymin BETWEEN 48.5 AND 49.2
  AND ST_Distance_Sphere(ST_Point(point_lat, point_lon), ST_Point(48.85, 2.35)) < 30000
ORDER BY km;
```

Runway polygons of one aerodrome (companion collection):

```sql
SELECT a.toponyme, r.nature, r.fonction, round(r.length_m) AS length_m
FROM read_parquet('{url}') a
JOIN read_parquet('{rw}') r ON r.aerodrome_cleabs = a.cleabs
WHERE a.code_icao = 'LFPG'
ORDER BY r.length_m DESC;
```

## How this file was built

`tools/collections/build_fr-ign-aerodromes.py` pages `BDTOPO_V3:aerodrome` from `{WFS}` (WFS 2.0.0,
`OUTPUTFORMAT=application/json`, `SRSNAME=EPSG:4326`, `SORTBY=cleabs`, pages of 1,000) with `aircommon.download`, drops the WFS row id
and the Z coordinate, computes area and a representative point on a local projection, joins OurAirports
(`tools/eunat.py: match_oa`), decodes the code lists in SQL, then runs `gpio sort hilbert --add-bbox
--geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}; tylertoo replaces polygons too small to see by placeholder squares at coarse zooms.
"""


def main() -> int:
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download the WFS pages")
    ap.add_argument("--skip-tiles", action="store_true")
    ARGS = ap.parse_args()
    build_parquet()
    tiles = build_tiles() if not ARGS.skip_tiles or not PMTILES.exists() else {"command": "(skipped)", "zmin": 0, "zmax": 14}
    write_styles()
    f = facts()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS]
    cols += [{"name": "geometry", "type": "geometry", "description": "Derived. Polygon or multipolygon (WKB, OGC:CRS84), the source `geometry` with its Z dimension dropped. IGN's WFS delivered it in EPSG:4326 as requested."},
             {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax)."}]
    eunat.finish(
        ID, title="Aerodromes of France (IGN BD TOPO)", description=description(f),
        keywords=["airports", "aerodromes", "heliports", "altiports", "France", "IGN", "BD TOPO", "polygons",
                  "ICAO", "IATA", "Licence Ouverte"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=(f"{str(f['first_created'])[:10]}T00:00:00Z", f"{str(f['last_mod'])[:10]}T00:00:00Z"),
        row_count=f["n"], data_title="IGN BD TOPO aerodromes, GeoParquet (polygons)",
        pmtiles_title=f"IGN BD TOPO aerodromes, PMTiles (layer: {ID})", window=WINDOW,
        extra_fields={"airports:source_edition": entry(ID)["cycle"]})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
