#!/usr/bin/env python3
"""Build the `national/fr-ign-runways` collection end to end.

    python tools/collections/build_fr-ign-runways.py [--refresh] [--skip-tiles]

Pages the IGN BD TOPO(R) V3 `piste_d_aerodrome` layer from the Geoplateforme WFS into sources/fr-ign/,
links each polygon to its aerodrome in the `fr-ign-aerodromes` collection (build that first: this
script reads its GeoParquet), and writes

  staging/publish/national/fr-ign-runways/fr-ign-runways.{parquet,pmtiles}
  catalog/national/fr-ign-runways/{collection.json,README.md,AGENTS.md,styles/*.json}

Attribute meanings and code lists come from IGN's "BD TOPO(R) version 3.5, descriptif de contenu"
(section 13.6 Piste d'aerodrome and section 5); every number in the docs is computed here.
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

ID = "fr-ign-runways"
AERO_ID = "fr-ign-aerodromes"
OUT = publish_dir(ID)
AERO_PARQUET = publish_dir(AERO_ID) / f"{AERO_ID}.parquet"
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


NATURE = {
    "Piste en dur": "Runway on a hard surface (DC: 'Piste aménagée sur une surface dure').",
    "Piste en herbe": "Grass runway (DC: 'Piste aménagée sur de l'herbe').",
}
FONCTION = {
    "Piste d'envol": "Take-off runway: dedicated to aircraft take-off and built to carry aircraft rolling during take-off and landing. For small grass aerodromes the DC says it is the whole runway.",
    "Aire de stationnement": "Parking apron: defined area of an aerodrome or heliport for parking aircraft.",
    "Aire de circulation": "Taxiing area: surface for aircraft movement on the ground, linking the parts of the aerodrome.",
    "Prolongement d'arrêt": "Stopway (also called POR, 'Prolongement Occasionnellement Roulable'): rectangular area at the end of the run where an aircraft can stop after an aborted take-off.",
}
ETAT = {
    "En service": "In service.",
    "Non exploité": "Not operated: the DC says disused runways are kept with this value.",
    "En projet": "Planned; works not started.",
    "En construction": "Under construction.",
}
METHODE = {
    "Photogrammétrie": "Geometry from aerial photogrammetric processing.",
    "BDTopo": "Geometry from BD TOPO® v1, built by photogrammetric restitution and field surveys.",
    "Orthophotographie": "Geometry digitised or extracted from a colour orthophoto.",
    "Image satellite": "Geometry digitised from georeferenced satellite imagery (Landsat, Spot...).",
    "Plan non métrique papier": "Geometry digitised from a paper plan whose metric precision is not assured.",
    "Levé GPS": "Geometry from a differential GNSS survey by IGN.",
    "Fichier numérique non métrique": "Geometry from a digital file whose metric precision is not assured.",
    "Levé non GPS": "Geometry from an IGN GNSS survey in navigation mode, or from another non-GNSS method.",
}
METHODE_ALTI = {
    "Photogrammétrie": "Z from aerial photogrammetric processing.",
    "BDTopo": "Z from BD TOPO® v1, built by photogrammetric restitution and field surveys.",
    "Pas de Z": "The object has a 3D geometry but the Z is unknown or unreliable; the DC says any Z present must not be used.",
    "Photogrammétrie longue focale": "Z from long-focal-length aerial photogrammetry.",
    "BDAlti": "Z interpolated on a BD ALTI® terrain model.",
    "Lidar": "Z from a lidar-derived terrain model.",
    "Levé GPS": "Z from a differential GNSS survey by IGN.",
    "Z corrigé": "Corrected Z (the DC gives no definition in the section read).",
}


def desc_sql(col: str, mapping: dict) -> str:
    whens = " ".join(f"WHEN '{k.replace(chr(39), chr(39) * 2)}' THEN '{v.replace(chr(39), chr(39) * 2)}'" for k, v in mapping.items())
    return f"CASE {col} {whens} END"


def src(col_fr: str, body: str, where: str = "section 5") -> str:
    return f"{body} Source column `{col_fr}`; definition from the {DCREF}, {where}."


COLUMNS = [
    ("cleabs", "string", src("cleabs", "IGN's unique object identifier (clé absolue): 24 characters made of an 8-character internal IGN class acronym and a 16-digit sequence number, e.g. `PISTAERO0000000331513174`. The key of the row.")),
    ("nature", "string", src("nature", "Nature of the runway's surface: Piste en dur (hard) or Piste en herbe (grass). Mandatory.", "section 13.6")),
    ("nature_desc", "string", "Derived. English reading of `nature`, from the descriptif de contenu, section 13.6."),
    ("fonction", "string", src("fonction", "Function of the surface: Piste d'envol, Aire de circulation, Aire de stationnement or Prolongement d'arrêt. Not mandatory: null in most rows (the DC's value list also has 'Sans valeur'; the service returns null).", "section 13.6")),
    ("fonction_label", "string", "Derived. `fonction`, with null shown as 'Not specified'."),
    ("fonction_desc", "string", "Derived. English reading of `fonction`, from the descriptif de contenu, section 13.6; null where `fonction` is null."),
    ("etat_de_l_objet", "string", src("etat_de_l_objet", "State of the object: En service, Non exploité (disused runway), En construction or En projet. Mandatory.", "section 13, 'Etat de l'objet transport', p. 280")),
    ("etat_de_l_objet_desc", "string", "Derived. English reading of `etat_de_l_objet`, from the descriptif de contenu."),
    ("date_creation", "timestamp", src("date_creation", "Date and time at which the object was first entered in IGN's production database.")),
    ("date_modification", "timestamp", src("date_modification", "Date and time of the object's last modification in the production database; a computing date that can change when internal, undistributed fields are touched.")),
    ("date_d_apparition", "date", src("date_d_apparition", "Date the object was created, built or appeared, or the earliest date on which its presence on the ground can be attested. Not mandatory.")),
    ("date_de_confirmation", "date", src("date_de_confirmation", "Latest date on which the object's presence on the ground or in external reference data can be attested. Not mandatory.")),
    ("sources", "string", src("sources", "Organisations, administrations or reference files that attest the object, separated by '/'. Null for most runways.")),
    ("identifiants_sources", "string", src("identifiants_sources", "The object's identifiers in the sources' own registers, `SOURCE:identifier`. Empty or null for most runways.")),
    ("methode_d_acquisition_planimetrique", "string", src("methode_d_acquisition_planimetrique", "Main method by which the planimetric geometry was acquired.")),
    ("methode_d_acquisition_planimetrique_desc", "string", "Derived. English reading of `methode_d_acquisition_planimetrique`, from the DC definitions, for the values present."),
    ("precision_planimetrique", "float64", src("precision_planimetrique", "Planimetric precision of the geometry in metres, deduced from the acquisition method through a table in the DC.")),
    ("methode_d_acquisition_altimetrique", "string", src("methode_d_acquisition_altimetrique", "Main method by which the altimetry (Z) of the object was acquired. 'Pas de Z' means the Z is unknown or unreliable.")),
    ("methode_d_acquisition_altimetrique_desc", "string", "Derived. English reading of `methode_d_acquisition_altimetrique`, from the DC definitions, for the values present."),
    ("precision_altimetrique", "float64", src("precision_altimetrique", "Altimetric precision of the Z in metres. The DC says the value 9999.0 means the object has no altimetric information.")),
    ("elevation_m", "float64", "Derived. Mean of the Z values of the polygon's vertices in the source 3D geometry, which this file otherwise drops; null where `methode_d_acquisition_altimetrique` is 'Pas de Z'. The DC does not state the unit of Z; with a precision given in metres it reads as metres above the reference surface."),
    ("area_m2", "float64", "Derived. Polygon area in square metres, on a local equirectangular projection centred on the polygon (error well under 1 %)."),
    ("length_m", "float64", "Derived. Length in metres of the longer side of the polygon's minimum rotated rectangle, local projection. A good length for a straight runway; for curved or L-shaped surfaces and for aprons it is only the extent of the shape. It is not a published declared distance."),
    ("width_m", "float64", "Derived. Length in metres of the shorter side of the same rectangle."),
    ("point_lon", "float64", "Derived. Longitude of a point guaranteed to lie on the polygon (shapely `representative_point`)."),
    ("point_lat", "float64", "Derived. Latitude of the same point."),
    ("aerodrome_cleabs", "string", "Derived. `cleabs` of the aerodrome in the fr-ign-aerodromes collection that this runway belongs to, found spatially because IGN's layer has no link field: the aerodrome polygon with the largest overlap, mapped outlines before placeholder squares; else the nearest aerodrome polygon within 1 km; else null."),
    ("aerodrome_link", "string", "Derived. How the aerodrome was found: 'inside aerodrome outline', 'on placeholder square', 'nearest within 1 km' or null."),
    ("aerodrome_distance_m", "float64", "Derived. Distance in metres from the runway polygon to the linked aerodrome polygon (0 when they overlap)."),
    ("aerodrome_name", "string", "Derived. `toponyme` of the linked aerodrome."),
    ("aerodrome_nature", "string", "Derived. `nature` of the linked aerodrome."),
    ("aerodrome_categorie", "string", "Derived. `categorie` of the linked aerodrome (Internationale, Nationale, Autre); null where there is no link."),
    ("aerodrome_code_icao", "string", "Derived. `code_icao` of the linked aerodrome."),
    ("ourairports_id", "int64", "Derived. `ourairports_id` of the linked aerodrome (see fr-ign-aerodromes): the OurAirports `id` the aerodrome was matched to by code or position, so only as reliable as that link."),
]


def build_parquet() -> dict:
    import duckdb
    import geopandas as gpd
    import numpy as np
    import pandas as pd
    import shapely
    from shapely import STRtree

    OUT.mkdir(parents=True, exist_ok=True)
    if not AERO_PARQUET.exists():
        raise SystemExit(f"build {AERO_ID} first: {AERO_PARQUET} is missing")
    files, hits = eunat.wfs_pages(WFS, "BDTOPO_V3:piste_d_aerodrome", source_dir(ID), force=ARGS.refresh)
    g = gpd.GeoDataFrame(pd.concat([gpd.read_file(f) for f in files], ignore_index=True), geometry="geometry", crs=4326)
    log(f"WFS reports {hits} features, read {len(g)}, cleabs unique {g.cleabs.is_unique}")
    if len(g) != hits:
        raise SystemExit(f"paging lost rows: {len(g)} of {hits}")
    g = g.drop(columns=["id"])  # WFS feature id such as 'piste_d_aerodrome.1': an ephemeral row number
    z = np.array([np.nanmean(shapely.get_coordinates(x, include_z=True)[:, 2]) if x is not None else np.nan for x in g.geometry])
    g["elevation_m"] = np.where(g.methode_d_acquisition_altimetrique == "Pas de Z", np.nan, np.round(z, 2))
    g["geometry"] = shapely.force_2d(g.geometry.values)
    if g.geometry.isna().any() or (~g.geometry.is_valid).any():
        log(f"geometry problems: {int(g.geometry.isna().sum())} null, {int((~g.geometry.is_valid).sum())} invalid")

    m = [eunat.local_metrics(x) for x in g.geometry]
    g["area_m2"] = [round(a, 1) for a, _, _ in m]
    g["length_m"] = [round(l, 1) for _, l, _ in m]
    g["width_m"] = [round(w, 1) for _, _, w in m]
    pts = g.geometry.representative_point()
    g["point_lon"] = pts.x.round(6)
    g["point_lat"] = pts.y.round(6)

    # Link to the aerodrome polygons (spatial: IGN's runway layer has no link field).
    a = gpd.read_parquet(AERO_PARQUET).reset_index(drop=True)
    tree = STRtree(a.geometry.values)
    link, dist, aidx = [], [], []
    for gm in g.geometry:
        js = list(tree.query(gm, predicate="intersects"))
        real = [j for j in js if not a.fictif.iat[j]]
        if real:
            best = max(real, key=lambda j: gm.intersection(a.geometry.iat[j]).area)
            link.append("inside aerodrome outline"); dist.append(0.0); aidx.append(best)
            continue
        if js:
            best = min(js, key=lambda j: gm.distance(a.geometry.iat[j]))
            link.append("on placeholder square"); dist.append(0.0); aidx.append(best)
            continue
        c = gm.representative_point()
        kx = 111_320.0 * np.cos(np.radians(c.y))
        near = tree.query(gm.buffer(1500 / 111_000 * 1.7))
        ds = [(eunat._local(gm, c.y, c.x).distance(eunat._local(a.geometry.iat[j], c.y, c.x)), j) for j in near]
        ds = [t for t in ds if t[0] <= 1000]
        if ds:
            d, j = min(ds)
            link.append("nearest within 1 km"); dist.append(round(d, 1)); aidx.append(j)
        else:
            link.append(None); dist.append(np.nan); aidx.append(-1)
    g["aerodrome_link"] = link
    g["aerodrome_distance_m"] = dist
    ai = pd.Series(aidx)
    for new, old in [("aerodrome_cleabs", "cleabs"), ("aerodrome_name", "toponyme"), ("aerodrome_nature", "nature"),
                     ("aerodrome_categorie", "categorie"), ("aerodrome_code_icao", "code_icao"),
                     ("ourairports_id", "ourairports_id")]:
        vals = a[old].astype("object").where(a[old].notna(), None)
        g[new] = [vals.iat[j] if j >= 0 else None for j in ai]
    g["ourairports_id"] = pd.array(g["ourairports_id"], dtype="Int64")

    g["date_creation"] = pd.to_datetime(g["date_creation"], utc=True).dt.tz_convert(None)
    g["date_modification"] = pd.to_datetime(g["date_modification"], utc=True).dt.tz_convert(None)
    g["date_d_apparition"] = pd.to_datetime(g["date_d_apparition"]).dt.date
    g["date_de_confirmation"] = pd.to_datetime(g["date_de_confirmation"]).dt.date
    tmp = TMP / "stage.parquet"
    g.to_parquet(tmp, index=False)

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    derived = {
        "nature_desc": desc_sql("nature", NATURE), "fonction_desc": desc_sql("fonction", FONCTION),
        "fonction_label": "coalesce(fonction, 'Not specified')",
        "etat_de_l_objet_desc": desc_sql("etat_de_l_objet", ETAT),
        "methode_d_acquisition_planimetrique_desc": desc_sql("methode_d_acquisition_planimetrique", METHODE),
        "methode_d_acquisition_altimetrique_desc": desc_sql("methode_d_acquisition_altimetrique", METHODE_ALTI),
    }
    sel = ", ".join(derived.get(c, f'"{c}"') + f' AS "{c}"' for c, _, _ in COLUMNS)
    unsorted = TMP / "unsorted.parquet"
    con.execute(f"COPY (SELECT {sel}, ST_AsWKB(geometry) AS geometry FROM read_parquet('{tmp}')) "
                f"TO '{unsorted}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(unsorted, PARQUET))
    unsorted.unlink()
    tmp.unlink()
    eunat.check_columns(PARQUET, [c for c, _, _ in COLUMNS])
    return {"rows": con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0], "hits": hits}


TILE_PROPS = ["cleabs", "nature", "fonction_label", "etat_de_l_objet", "methode_d_acquisition_planimetrique",
              "elevation_m", "length_m", "width_m", "area_m2", "aerodrome_cleabs", "aerodrome_name",
              "aerodrome_categorie", "aerodrome_code_icao", "ourairports_id"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="IGN BD TOPO runway polygons",
                 description="Runway, taxiway and apron polygons of French aerodromes from IGN BD TOPO V3",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="auto:14")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B, max tile {t['max_tile_bytes']:,} B")
    return t


SURFACE_COLORS = [("Piste en dur", "#34495e"), ("Piste en herbe", "#7fb03a")]
FONCTION_COLORS = [("Not specified", "#9aa5b1"), ("Piste d'envol", "#c0392b"), ("Aire de stationnement", "#e6a117"),
                   ("Aire de circulation", "#2e86c1")]
ETAT_COLORS = [("En service", "#1f6f8b"), ("Non exploité", "#b0463c"), ("En projet", "#8e6bbf")]
REACH_COLORS = [("Internationale", "#b2182b"), ("Nationale", "#ef8a62"), ("Autre", "#5e7b99")]
METHODE_COLORS = [("Photogrammétrie", "#2a7f62"), ("BDTopo", "#c77d2a"), ("Orthophotographie", "#6a5acd"),
                  ("Image satellite", "#0e8fb5")]
LEN_BANDS = [(300, "#fde0c5"), (600, "#facba6"), (1000, "#f59e72"), (2000, "#e8604b"), (3000, "#c0303f"), (4000, "#7a0c3b")]
ELEV_BANDS = [(50, "#c7e9c0"), (150, "#a1d99b"), (300, "#d9c38c"), (600, "#b5835a"), (1000, "#8c510a"), (1500, "#543005")]

STYLES = [
    {"file": "surface.json", "default": True, "title": "Hard or grass surface",
     "description": "BD TOPO's `nature`: dark slate polygons are runways on a hard surface, green ones are grass runways. Taxiways and aprons are included under the same two colours."},
    {"file": "function.json", "default": False, "title": "Function (take-off runway, taxiway, apron)",
     "description": "BD TOPO's `fonction`: red take-off runways, blue taxiing areas, amber parking aprons; grey where IGN gives no function, which is most polygons."},
    {"file": "state.json", "default": False, "title": "In service or disused",
     "description": "Teal runways are in service, brick red ones are marked 'Non exploité' (disused) and violet ones are planned."},
    {"file": "length.json", "default": False, "title": "Length of the polygon (metres)",
     "description": "Light-to-dark red steps by the longer side of the polygon's minimum rotated rectangle: under 300 m, 300-599, 600-999, 1,000-1,999, 2,000-2,999, 3,000-3,999 and 4,000 m or more. A derived measure of shape, not a declared runway length."},
    {"file": "aerodrome-reach.json", "default": False, "title": "Reach of the aerodrome it belongs to",
     "description": "Dark red runways belong to an aerodrome with scheduled international links, orange to one with scheduled domestic links, slate blue to any other aerodrome; pale grey polygons could not be linked to an aerodrome."},
    {"file": "elevation.json", "default": False, "title": "Elevation of the polygon (metres)",
     "description": "Green-to-brown steps by the mean Z of the polygon: below 50 m, 50-149, 150-299, 300-599, 600-999, 1,000-1,499 and 1,500 m or more. Polygons with no reliable Z are pale grey underneath."},
    {"file": "geometry-source.json", "default": False, "title": "How the outline was captured",
     "description": "BD TOPO's `methode_d_acquisition_planimetrique`: green photogrammetry, amber BD TOPO v1, violet orthophoto, blue satellite image; anything rarer is pale grey."},
]


def write_styles() -> None:
    s = {}
    P = eunat.poly_layers

    def doc(name, layers):
        return style_doc(ID, PMTILES.name, name, layers, ATTRIBUTION)

    s["surface.json"] = doc("IGN runways by surface", P(ID, match("nature", SURFACE_COLORS), layer_id="surface", opacity=0.9))
    s["function.json"] = doc("IGN runways by function", P(ID, match("fonction_label", FONCTION_COLORS), layer_id="function", opacity=0.9))
    s["state.json"] = doc("IGN runways in service or disused", P(ID, match("etat_de_l_objet", ETAT_COLORS), layer_id="state", opacity=0.9))
    s["length.json"] = doc("IGN runways by polygon length", P(ID, step("length_m", "#fff5eb", LEN_BANDS), layer_id="length", opacity=0.9))
    has_reach = ["has", "aerodrome_categorie"]
    s["aerodrome-reach.json"] = doc("IGN runways by aerodrome reach", [
        *P(ID, "#d0d0d0", layer_id="unlinked", flt=["!", has_reach], opacity=0.8),
        *P(ID, match("aerodrome_categorie", REACH_COLORS), layer_id="reach", flt=has_reach, opacity=0.9)])
    has_z = ["has", "elevation_m"]
    s["elevation.json"] = doc("IGN runways by elevation", [
        *P(ID, "#d0d0d0", layer_id="no-z", flt=["!", has_z], opacity=0.8),
        *P(ID, step("elevation_m", "#4eb3d3", [(0, "#e5f5e0")] + ELEV_BANDS), layer_id="elevation", flt=has_z, opacity=0.9)])
    s["geometry-source.json"] = doc("IGN runways by capture method", P(ID, match("methode_d_acquisition_planimetrique", METHODE_COLORS), layer_id="source", opacity=0.9))
    write_style_files(CDIR, s)


def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()
    ap = AERO_PARQUET.as_posix()

    def rows(sql):
        return con.execute(sql).fetchall()

    def vc(col):
        return dict(rows(f"SELECT coalesce(CAST({col} AS VARCHAR), 'null'), count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC"))

    f = {"n": rows(f"SELECT count(*) FROM '{p}'")[0][0]}
    f["geom"] = rows(f"SELECT count(*) FROM '{p}' WHERE geometry IS NOT NULL")[0][0]
    for c in ("nature", "fonction_label", "etat_de_l_objet", "aerodrome_link", "aerodrome_categorie",
              "methode_d_acquisition_planimetrique", "methode_d_acquisition_altimetrique"):
        f[c] = vc(c)
    f["linked"] = rows(f"SELECT count(*) FROM '{p}' WHERE aerodrome_cleabs IS NOT NULL")[0][0]
    f["oa"] = rows(f"SELECT count(*) FROM '{p}' WHERE ourairports_id IS NOT NULL")[0][0]
    f["aero_with_rwy"] = rows(f"SELECT count(DISTINCT aerodrome_cleabs) FROM '{p}'")[0][0]
    f["aero_total"] = rows(f"SELECT count(*) FROM '{ap}'")[0][0]
    f["aero_nonfictif_with"] = rows(f"SELECT count(DISTINCT aerodrome_cleabs) FROM '{p}' WHERE aerodrome_link = 'inside aerodrome outline'")[0][0]
    f["z"] = rows(f"SELECT count(elevation_m) FROM '{p}'")[0][0]
    f["z_range"] = rows(f"SELECT min(elevation_m), max(elevation_m) FROM '{p}'")[0]
    f["prec_range"] = rows(f"SELECT min(precision_planimetrique), max(precision_planimetrique) FROM '{p}'")[0]
    f["longest"] = rows(f"SELECT aerodrome_name, aerodrome_code_icao, round(length_m) FROM '{p}' WHERE fonction_label <> 'Aire de stationnement' ORDER BY length_m DESC LIMIT 3")
    f["median_len"] = rows(f"SELECT round(median(length_m)) FROM '{p}' WHERE fonction_label = 'Piste d''envol'")[0][0]
    f["last_mod"] = rows(f"SELECT max(date_modification) FROM '{p}'")[0][0]
    f["first_created"] = rows(f"SELECT min(date_creation) FROM '{p}'")[0][0]
    f["bbox"] = list(rows(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'")[0])
    f["nonexp_by_nature"] = rows(f"SELECT nature, count(*) FROM '{p}' WHERE etat_de_l_objet = 'Non exploité' GROUP BY 1")
    return f


def description(f) -> str:
    return (
        f"The {f['n']:,} runway, taxiway and apron polygons of French aerodromes in the IGN's BD TOPO® (class `piste_d_aerodrome`, "
        f"theme Transport), read from the Géoplateforme WFS. Each polygon has IGN's surface (`nature`: hard or grass), `fonction` "
        f"(mostly empty), operating state and capture method, plus derived length, width, area and mean elevation, and a spatial "
        f"link to its aerodrome in [fr-ign-aerodromes](../fr-ign-aerodromes/README.md), which carries the name, reach and "
        f"OurAirports id. Licence Ouverte 2.0: reuse, including commercial, is free if the source and its update date are credited."
    )


def readme_body(f, tiles) -> str:
    T = eunat.md_table
    nat = T(list(f["nature"].items()), ("`nature`", "Rows"))
    fon = T(list(f["fonction_label"].items()), ("`fonction`", "Rows"))
    st = T(list(f["etat_de_l_objet"].items()), ("`etat_de_l_objet`", "Rows"))
    lk = T(list(f["aerodrome_link"].items()), ("`aerodrome_link`", "Rows"))
    cat = T(list(f["aerodrome_categorie"].items()), ("`aerodrome_categorie`", "Rows"))
    longest = "; ".join(f"{a} ({b}): {c:,.0f} m" for a, b, c in f["longest"])
    return f"""
{description(f)}

Read from the IGN Géoplateforme WFS (`{WFS}`, layer `BDTOPO_V3:piste_d_aerodrome`) on the date in the
release line below. The newest `date_modification` in the data is **{str(f['last_mod'])[:10]}**.

## What a row is

One row per BD TOPO® `piste_d_aerodrome` object: the outline of a runway, or of a taxiing or parking area, on an aerodrome
('Contour de l'ensemble des pistes et des aires de roulement, au sol', DC section 13.6). {f['n']:,} rows, {f['geom']:,} with
geometry, {f['n']:,} in the tiles; the key is `cleabs` (unique here). The source geometry is 3D; this file keeps 2D polygons and
moves the Z into `elevation_m`.

{nat}

IGN's selection rules ({DCREF}, section 13.6): all runways inside an aerodrome are included, hard or grass; runways reserved
for ULM (microlight) aircraft and model-aircraft strips are **not**; disused runways are kept and flagged 'Non exploité';
heliports with a pad under 1,000 m² have no runway polygon, only an aerodrome object.

### Function and state

`fonction` separates the surfaces of an aerodrome. The DC marks it as not mandatory, and it is empty for most rows:

{fon}

{st}

Taxiways and aprons are therefore mixed with runways in this layer; filter on `fonction` or use `length_m` and `width_m`.

## Derived measures

`length_m` and `width_m` are the sides of the polygon's minimum rotated rectangle, `area_m2` its area, all on a local
projection. They describe the shape, not a declared runway length: the median `length_m` of polygons with `fonction` = 'Piste d'envol'
is {f['median_len']:,.0f} m, and the longest polygons are {longest}. `elevation_m` is the mean source Z, null for
{f['n'] - f['z']:,} rows ({eunat.pct(f['n'] - f['z'], f['n'])}) whose altimetric method is 'Pas de Z' (the DC says that Z is unreliable).
Range {f['z_range'][0]:,.0f} to {f['z_range'][1]:,.0f}. `precision_planimetrique` runs from {f['prec_range'][0]} to {f['prec_range'][1]} m.

## Link to the aerodrome

IGN's runway layer has no field naming the aerodrome, so the link is spatial and derived by this catalog: the
`fr-ign-aerodromes` polygon with the largest overlap, mapped outlines before placeholder squares; otherwise the nearest
aerodrome polygon within 1 km. **{f['linked']:,} of {f['n']:,} polygons ({eunat.pct(f['linked'], f['n'])}) are linked**, to {f['aero_with_rwy']:,} of the
{f['aero_total']:,} aerodromes; {f['oa']:,} inherit an OurAirports id from the aerodrome (see that collection for the matching rule).

{lk}

{cat}

Unlinked polygons are runways with no aerodrome object within 1 km in BD TOPO, mostly small fields whose aerodrome IGN does not
hold; the 'nearest within 1 km' links are suggestions.

## Styles and legends

All styles are fill layers, so the browser draws a legend from each. Line layers would get none.

## Fixing the data

Corrections belong with IGN, the producer, through its BD TOPO® pages linked below; this build did not find a dedicated
correction channel for single objects. Do not file data corrections against this mirror.

## Further reading

- [BD TOPO® on data.gouv.fr](https://www.data.gouv.fr/datasets/bd-topo): licence and update dates
- {DCREF}: section 13.6 Piste d'aérodrome and section 5 common attributes
- [Licence Ouverte 2.0 (Etalab)](https://www.etalab.gouv.fr/licence-ouverte-open-licence/)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-europe-asia-africa.md), section 4
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    ap = f"{PUBLIC_BASE}/national/fr-ign-aerodromes/fr-ign-aerodromes.parquet"
    return f"""# Agent guide: IGN BD TOPO runway polygons (France)

Polygons, one per BD TOPO® `piste_d_aerodrome` object ({f['n']:,} rows, {f['geom']:,} with geometry, all tiled).
GeoParquet 1.1, WKB polygon/multipolygon geometry in OGC:CRS84 (the WFS was asked for EPSG:4326), 2D, a `bbox` covering column,
Hilbert-sorted, zstd. Licence Ouverte 2.0: credit "IGN – BD TOPO®" and the update date.

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `cleabs` | IGN's persistent object key; unique. |
| `aerodrome_cleabs` | Derived spatial link to `cleabs` in `fr-ign-aerodromes` ({f['linked']:,} rows); `aerodrome_link` says how. |
| `ourairports_id` | OurAirports `id` inherited from the aerodrome ({f['oa']:,} rows). |

## Quirks a query will hit

- A row is a surface, not always a runway: `fonction` can be 'Aire de circulation' (taxiway) or 'Aire de stationnement' (apron),
  but is null for most rows. `length_m` of an apron is the extent of the apron.
- `length_m`, `width_m` and `area_m2` are derived from the polygon shape, not declared distances.
- Text values are French (`Piste en dur`, `Non exploité`). `*_desc` columns carry English readings.
- `elevation_m` is the mean of the source Z; null where the altimetric method is 'Pas de Z'. `precision_altimetrique` 9999.0 means no altimetry.
- Runways of ULM strips are not collected by IGN.

## Recipes (tested against this release)

Longest take-off or unspecified runways at international aerodromes:

```sql
SELECT aerodrome_name, aerodrome_code_icao, nature, round(length_m) AS length_m, round(width_m) AS width_m
FROM read_parquet('{url}')
WHERE aerodrome_categorie = 'Internationale' AND fonction_label <> 'Aire de stationnement'
ORDER BY length_m DESC
LIMIT 10;
```

Count by surface and function:

```sql
SELECT nature, fonction_label, count(*) AS n
FROM read_parquet('{url}')
GROUP BY ALL ORDER BY n DESC;
```

Runway polygons with the aerodrome's name and category (join to the companion collection):

```sql
SELECT a.toponyme, a.categorie, count(*) AS surfaces, round(max(r.length_m)) AS longest_m
FROM read_parquet('{url}') r
JOIN read_parquet('{ap}') a ON a.cleabs = r.aerodrome_cleabs
WHERE r.etat_de_l_objet = 'En service'
GROUP BY ALL ORDER BY longest_m DESC
LIMIT 10;
```

## How this file was built

`tools/collections/build_fr-ign-runways.py` pages `BDTOPO_V3:piste_d_aerodrome` from `{WFS}` (WFS 2.0.0, `OUTPUTFORMAT=application/json`,
`SRSNAME=EPSG:4326`, `SORTBY=cleabs`, pages of 1,000) with `aircommon.download`, takes the mean Z of each polygon, drops the Z, computes
shape measures on a local projection, links each polygon to the `fr-ign-aerodromes` GeoParquet by overlap then distance (it must be built
first), decodes the code lists in SQL, then runs `gpio sort hilbert --add-bbox --geoparquet-version 1.1 --compression zstd`. Tiles:

```
{tiles['command']}
```

Tiles cover z{tiles['zmin']}-z{tiles['zmax']}.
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
    cols += [{"name": "geometry", "type": "geometry", "description": "Derived. Polygon or multipolygon (WKB, OGC:CRS84), the source 3D `geometry` with the Z dropped (kept as `elevation_m`). IGN's WFS delivered it in EPSG:4326 as requested."},
             {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax)."}]
    eunat.finish(
        ID, title="Runway polygons of France (IGN BD TOPO)", description=description(f),
        keywords=["runways", "taxiways", "aprons", "aerodromes", "France", "IGN", "BD TOPO", "polygons", "Licence Ouverte"],
        columns=cols, styles_meta=STYLES, readme=readme_body(f, tiles), agents=agents_md(f, tiles),
        parquet=PARQUET, pmtiles=PMTILES, bbox=f["bbox"],
        temporal=(f"{str(f['first_created'])[:10]}T00:00:00Z", f"{str(f['last_mod'])[:10]}T00:00:00Z"),
        row_count=f["n"], data_title="IGN BD TOPO runway polygons, GeoParquet (polygons)",
        pmtiles_title=f"IGN BD TOPO runway polygons, PMTiles (layer: {ID})", window=WINDOW, marker=2.5,
        extra_fields={"airports:source_edition": entry(ID)["cycle"]})
    return 0


ARGS = None
if __name__ == "__main__":
    raise SystemExit(main())
