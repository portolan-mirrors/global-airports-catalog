#!/usr/bin/env python3
"""Build `openstreetmap/osm-aerodromes`: OSM aerodromes, airstrips and heliports.

    python tools/collections/build_osm-aerodromes.py

One row per OpenStreetMap aerodrome-level feature (aeroway=aerodrome,
airstrip or heliport) as republished by Overture: an outline where a mapper
drew one, a point otherwise. Runways, taxiways and the like are in
`osm-airfield-features`. ODbL.
"""
from __future__ import annotations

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
import osmcommon as om  # noqa: E402

ID = "osm-aerodromes"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
ATTRIBUTION = "© OpenStreetMap contributors (ODbL), via Overture Maps"
OV_SCHEMA = "https://docs.overturemaps.org/schema/reference/base/infrastructure"
WIKI = "https://wiki.openstreetmap.org/wiki"


def log(m):
    _log(ID, m)


COLUMNS = [
    ("id", "string", f"Overture feature id (a GERS-format UUID). Overture does not yet register base-theme features in GERS, so do not rely on it staying the same across releases; prefer `osm_type` + `osm_id`. Source: [Overture schema]({OV_SCHEMA})."),
    ("osm_type", "string", "Derived. node, way or relation, from the first character of Overture's `sources[1].record_id` (for example `w53844212@5`)."),
    ("osm_id", "int64", "Derived. The OpenStreetMap element id, from `sources[1].record_id`."),
    ("osm_version", "int32", "Derived. The OpenStreetMap element version Overture read, from the `@` suffix of `sources[1].record_id`."),
    ("osm_url", "string", "Derived. `https://www.openstreetmap.org/<osm_type>/<osm_id>`: the element's history and the place to fix it."),
    ("osm_updated", "timestamp", "When the OpenStreetMap element was last edited, as Overture records it in `sources[1].update_time`."),
    ("class", "string", f"Overture's classification: international_airport, regional_airport, municipal_airport, airport, private_airport, military_airport, seaplane_airport, airstrip, heliport. Overture says only that the class is derived from OSM tags and publishes no mapping table ([infrastructure class list](https://docs.overturemaps.org/schema/reference/base/types/infrastructure_class/)). This catalog's research dossier has a cross-tabulation of class against the aeroway, aerodrome:type, aerodrome and military tags; it is not a simple function of aerodrome:type."),
    ("aeroway", "string", f"The OSM `aeroway` tag: aerodrome, airstrip or heliport. See [Key:aeroway]({WIKI}/Key:aeroway)."),
    ("name", "string", "Overture `names.primary`, normally the OSM `name` tag."),
    ("name_en", "string", "Overture `names.common['en']`, normally the OSM `name:en` tag."),
    ("wikidata", "string", "Wikidata item id, from the OSM `wikidata` tag via Overture."),
    ("icao", "string", f"OSM `icao` tag: the ICAO location indicator. [Key:icao]({WIKI}/Key:icao)."),
    ("iata", "string", f"OSM `iata` tag. [Key:iata]({WIKI}/Key:iata)."),
    ("faa", "string", f"OSM `faa` tag: the US FAA location identifier. [Key:faa]({WIKI}/Key:faa)."),
    ("local_ref", "string", "OSM `local_ref` tag: a national or local code (used in several countries for aerodrome codes)."),
    ("ref", "string", "OSM `ref` tag."),
    ("aerodrome_type", "string", f"OSM `aerodrome:type` tag (international, regional, public, private, military, airfield, gliding and others; free text in practice). [Key:aerodrome:type]({WIKI}/Key:aerodrome:type)."),
    ("aerodrome", "string", f"OSM `aerodrome` tag, the newer scheme for the aerodrome's role (international, regional, public, private, ...). [Key:aerodrome]({WIKI}/Key:aerodrome)."),
    ("operator", "string", "OSM `operator` tag."),
    ("operator_type", "string", "OSM `operator:type` tag."),
    ("military", "string", f"OSM `military` tag (for example airfield). [Key:military]({WIKI}/Key:military)."),
    ("access", "string", "OSM `access` tag."),
    ("ele", "string", "OSM `ele` tag: elevation, by OSM convention in metres; free text, so not cast."),
    ("surface", "string", "Overture `surface`, else the OSM `surface` tag."),
    ("disused", "string", "OSM `disused` tag where a mapper set it."),
    ("source_tags", "map<string,string>", "Every OSM tag Overture passed through for this feature, as a key-value map. Overture passes a selection, not all tags."),
]
DERIVED = [
    ("geometry_kind", "string", "Derived. 'outline' where the aerodrome is mapped as an area (Polygon or MultiPolygon), 'point' where it is a single node, 'line' for the few mapped as a line."),
    ("area_km2", "float64", "Derived. Area of the outline on the WGS84 ellipsoid (ST_Area_Spheroid), km². Null for points."),
    ("code_class", "string", "Derived. 'ICAO and IATA', 'ICAO only', 'IATA only', 'FAA or local code only' or 'no code tagged', from the icao, iata, faa and local_ref tags."),
    ("edit_year", "int32", "Derived. Year of osm_updated."),
    ("centroid_lon", "float64", "Derived. Longitude of a point on the feature (ST_PointOnSurface), for matching to point datasets."),
    ("centroid_lat", "float64", "Derived. Latitude of the same point."),
    ("ourairports_id", "int64", "Derived. The matching OurAirports airport `id`. Rule, in order: the OSM icao tag equals OurAirports icao_code, ident or gps_code; the iata tag equals iata_code; the faa tag equals local_code; each code match only if the two points are within 20 km. Then, for features with no code match, the nearest non-closed OurAirports airport within 2 km of the outline (or of the point). Null when nothing qualifies."),
    ("ourairports_match", "string", "Derived. How ourairports_id was found: 'icao', 'iata', 'faa', 'within 2 km', or 'none'."),
    ("class_rank", "int32", "Derived. Drawing priority for the tiles: international 9, regional 8, municipal 7, military 6, airport 5, private 4, seaplane 3, airstrip 2, heliport 1."),
]
RANK = {c: r for c, r in [("international_airport", 9), ("regional_airport", 8), ("municipal_airport", 7),
                           ("military_airport", 6), ("airport", 5), ("private_airport", 4),
                           ("seaplane_airport", 3), ("airstrip", 2), ("heliport", 1)]}


def build_parquet() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    om.fetch()
    oa.fetch()
    con = om.connect()
    oacon = oa.connect()
    oacon.execute(f"COPY (SELECT id, ident, icao_code, iata_code, gps_code, local_code, type, latitude_deg, longitude_deg FROM airports_raw) TO '{TMP / 'oa.parquet'}' (FORMAT parquet)")
    classes = ", ".join(f"'{c}'" for c in om.AERODROME_CLASSES)
    rank = "CASE class " + " ".join(f"WHEN '{c}' THEN {r}" for c, r in RANK.items()) + " ELSE 0 END"
    con.execute(f"""CREATE TEMP TABLE a AS
      SELECT *, ST_PointOnSurface(geometry) AS _pt FROM osm WHERE class IN ({classes})""")
    con.execute(f"CREATE TEMP TABLE oa AS SELECT * FROM '{TMP / 'oa.parquet'}'")
    # Code matches (gated at 20 km), then spatial within 2 km.
    dist = "ST_Distance_Sphere(ST_Point(ST_Y(a._pt), ST_X(a._pt)), ST_Point(o.latitude_deg, o.longitude_deg))"
    code_rules = [
        ("icao", "upper(a.icao) IN (o.icao_code, o.ident, o.gps_code)", 1),
        ("iata", "upper(a.iata) = o.iata_code", 2),
        ("faa", "upper(a.faa) = o.local_code", 3),
    ]
    parts = [f"""SELECT a.id AS fid, o.id AS oa_id, '{name}' AS how, {pri} AS pri, {dist} AS d
                 FROM a JOIN oa o ON {cond} WHERE {dist} < 20000""" for name, cond, pri in code_rules]
    con.execute(f"""CREATE TEMP TABLE code_m AS SELECT * EXCLUDE rn FROM (
        SELECT *, row_number() OVER (PARTITION BY fid ORDER BY pri, d) rn FROM ({' UNION ALL '.join(parts)})) WHERE rn = 1""")
    con.execute(f"""CREATE TEMP TABLE near_m AS SELECT * EXCLUDE rn FROM (
        SELECT a.id AS fid, o.id AS oa_id, 'within 2 km' AS how, 9 AS pri,
               ST_Distance_Sphere(ST_FlipCoordinates(ST_ClosestPoint(a.geometry, ST_Point(o.longitude_deg, o.latitude_deg))),
                                  ST_Point(o.latitude_deg, o.longitude_deg)) AS d,
               row_number() OVER (PARTITION BY a.id ORDER BY 1) rn
        FROM a JOIN oa o
          ON o.longitude_deg BETWEEN ST_XMin(a.geometry) - 0.03 AND ST_XMax(a.geometry) + 0.03
         AND o.latitude_deg BETWEEN ST_YMin(a.geometry) - 0.02 AND ST_YMax(a.geometry) + 0.02
        WHERE o.type <> 'closed' AND a.id NOT IN (SELECT fid FROM code_m)) WHERE d < 2000""")
    con.execute("""CREATE TEMP TABLE near_best AS SELECT fid, arg_min(oa_id, d) AS oa_id, 'within 2 km' AS how
                   FROM near_m GROUP BY fid""")
    con.execute("CREATE TEMP TABLE m AS SELECT fid, oa_id, how FROM code_m UNION ALL SELECT * FROM near_best")
    sql = f"""
    SELECT a.id, a.osm_type, a.osm_id, a.osm_version,
           {om.OSM_URL_SQL.replace('osm_type', 'a.osm_type').replace('osm_id', 'a.osm_id')} AS osm_url,
           a.osm_updated, a.class, a.aeroway, a.name, a.name_en, a.wikidata, a.icao, a.iata, a.faa,
           a.local_ref, a.ref, a.aerodrome_type, a.aerodrome, a.operator, a.operator_type, a.military,
           a.access, a.ele, a.surface, a.disused, a.source_tags,
           CASE WHEN ST_GeometryType(a.geometry) IN ('POLYGON', 'MULTIPOLYGON') THEN 'outline'
                WHEN ST_GeometryType(a.geometry) = 'POINT' THEN 'point' ELSE 'line' END AS geometry_kind,
           CASE WHEN ST_GeometryType(a.geometry) IN ('POLYGON', 'MULTIPOLYGON')
                THEN round(ST_Area_Spheroid(ST_FlipCoordinates(a.geometry)) / 1e6, 4) END AS area_km2,
           CASE WHEN a.icao IS NOT NULL AND a.iata IS NOT NULL THEN 'ICAO and IATA'
                WHEN a.icao IS NOT NULL THEN 'ICAO only' WHEN a.iata IS NOT NULL THEN 'IATA only'
                WHEN a.faa IS NOT NULL OR a.local_ref IS NOT NULL THEN 'FAA or local code only'
                ELSE 'no code tagged' END AS code_class,
           year(a.osm_updated)::INTEGER AS edit_year,
           round(ST_X(a._pt), 6) AS centroid_lon, round(ST_Y(a._pt), 6) AS centroid_lat,
           m.oa_id AS ourairports_id, coalesce(m.how, 'none') AS ourairports_match,
           ({rank})::INTEGER AS class_rank,
           a.geometry
    FROM a LEFT JOIN m ON m.fid = a.id
    """
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET))
    tmp.unlink()
    n = con.execute(f"SELECT count(*) FROM '{PARQUET}'").fetchone()[0]
    log(f"{n:,} aerodrome features")
    return {"rows": n}


TILE_PROPS = ["osm_type", "osm_id", "class", "name", "icao", "iata", "faa", "aerodrome_type",
              "geometry_kind", "code_class", "edit_year", "ourairports_id", "ourairports_match", "class_rank"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="OpenStreetMap aerodromes",
                 description="Aerodromes, airstrips and heliports mapped in OpenStreetMap, via Overture",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="12",
                 # Outlines too small for a zoom become points (--collapse) and share the
                 # point density budget (--drop-polygons); international airports enter at
                 # z0 and regional ones at z3, the rest by density.
                 extra=["--collapse", "--drop-polygons", "--sort-key", "class_rank",
                        "--entry-zoom", "class_rank:9=0,8=3"])
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


CLASS_COLORS = [("international_airport", "#08519c"), ("regional_airport", "#3182bd"),
                ("municipal_airport", "#6baed6"), ("airport", "#31a354"), ("private_airport", "#a1d99b"),
                ("military_airport", "#636363"), ("seaplane_airport", "#17becf"), ("airstrip", "#d95f0e"),
                ("heliport", "#c51b8a")]
CODE_COLORS = [("ICAO and IATA", "#54278f"), ("ICAO only", "#807dba"), ("IATA only", "#e6550d"),
               ("FAA or local code only", "#bcbddc"), ("no code tagged", "#d9d9d9")]
MATCH_COLORS = [("icao", "#1a9850"), ("iata", "#66bd63"), ("faa", "#a6d96a"),
                ("within 2 km", "#fee08b"), ("none", "#d73027")]
KIND_COLORS = [("outline", "#2b8cbe"), ("point", "#f03b20"), ("line", "#bdbdbd")]
YEAR_EDGES = [(2012, "#fde0dd"), (2016, "#fcc5c0"), (2019, "#fa9fb5"), (2022, "#f768a1"),
              (2024, "#c51b8a"), (2026, "#7a0177")]

POINT_R = ["interpolate", ["linear"], ["zoom"], 1, ["match", ["get", "class_rank"], [9, 8], 3, 1.4],
           6, ["match", ["get", "class_rank"], [9, 8], 5, 2.6], 9, 4.5, 13, 7]


def layers(color, flt=None, outline_color=None):
    """A fill for outlines (legend source) and a circle for point features, same colour expression."""
    fl = {"id": "outlines", "type": "fill", "source": ID, "source-layer": ID,
          "filter": ["==", ["geometry-type"], "Polygon"],
          "paint": {"fill-color": color, "fill-opacity": 0.45,
                    "fill-outline-color": outline_color or "rgba(30,30,30,0.6)"}}
    ci = {"id": "points", "type": "circle", "source": ID, "source-layer": ID,
          "filter": ["==", ["geometry-type"], "Point"],
          "paint": {"circle-color": color, "circle-radius": POINT_R, "circle-opacity": 0.85},
          "layout": {"circle-sort-key": ["get", "class_rank"]}}
    if flt:
        fl["filter"] = ["all", fl["filter"], flt]
        ci["filter"] = ["all", ci["filter"], flt]
    return [fl, ci]


STYLES = [
    {"file": "class.json", "default": True, "title": "Overture aerodrome class",
     "description": "Blues are international, regional and municipal airports, green general airports and pale green private ones, grey military, cyan seaplane bases, orange airstrips and magenta heliports. At low zooms an outline too small to see is drawn as a dot, and only the larger classes appear until zoom 5 or so."},
    {"file": "codes.json", "default": False, "title": "Codes tagged in OpenStreetMap",
     "description": "Dark purple aerodromes carry both icao and iata tags, light purple icao only, orange iata only, lilac only an faa or local_ref code, grey no code at all."},
    {"file": "ourairports-match.json", "default": False, "title": "Matched to OurAirports",
     "description": "Green aerodromes were linked to an OurAirports record by ICAO, IATA or FAA code, yellow only by being within 2 km of one, and red ones have no OurAirports record nearby: candidates missing from OurAirports."},
    {"file": "mapped-as.json", "default": False, "title": "Mapped as outline or point",
     "description": "Blue aerodromes have a drawn outline in OpenStreetMap, red ones are a single point that a mapper could improve."},
    {"file": "last-edited.json", "default": False, "title": "Year last edited in OpenStreetMap",
     "description": "Pale to dark magenta by the year of the latest edit: before 2012, 2012-2015, 2016-2018, 2019-2021, 2022-2023, 2024-2025, 2026."},
    {"file": "unmatched.json", "default": False, "title": "In OpenStreetMap but not in OurAirports",
     "description": "Only the aerodromes with no OurAirports record by code or within 2 km, coloured by Overture class."},
]


def write_styles():
    s = {}
    s["class.json"] = style_doc(ID, PMTILES.name, "OSM aerodromes by class", layers(match("class", CLASS_COLORS)), ATTRIBUTION)
    s["codes.json"] = style_doc(ID, PMTILES.name, "OSM aerodrome codes", layers(match("code_class", CODE_COLORS)), ATTRIBUTION)
    s["ourairports-match.json"] = style_doc(ID, PMTILES.name, "Match to OurAirports", layers(match("ourairports_match", MATCH_COLORS)), ATTRIBUTION)
    s["mapped-as.json"] = style_doc(ID, PMTILES.name, "Outline or point", layers(match("geometry_kind", KIND_COLORS[:2])), ATTRIBUTION)
    s["last-edited.json"] = style_doc(ID, PMTILES.name, "Year last edited", layers(step("edit_year", "#fff7f3", YEAR_EDGES)), ATTRIBUTION)
    s["unmatched.json"] = style_doc(ID, PMTILES.name, "Not in OurAirports",
                                    layers(match("class", CLASS_COLORS), flt=["==", ["get", "ourairports_match"], "none"]), ATTRIBUTION)
    write_style_files(CDIR, s)


def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()

    def d(sql):
        return dict(con.execute(sql).fetchall())

    f = {"n": con.execute(f"SELECT count(*) FROM '{p}'").fetchone()[0]}
    f["by_class"] = d(f"SELECT class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_kind"] = d(f"SELECT geometry_kind, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_code"] = d(f"SELECT code_class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_match"] = d(f"SELECT ourairports_match, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["unmatched_by_class"] = d(f"SELECT class, count(*) FROM '{p}' WHERE ourairports_match='none' GROUP BY 1 ORDER BY 2 DESC")
    f["wikidata"] = con.execute(f"SELECT count(wikidata) FROM '{p}'").fetchone()[0]
    f["oa_linked"] = con.execute(f"SELECT count(DISTINCT ourairports_id) FROM '{p}'").fetchone()[0]
    f["years"] = d(f"""SELECT CASE WHEN edit_year < 2016 THEN 'before 2016' WHEN edit_year < 2020 THEN '2016-2019'
                      WHEN edit_year < 2024 THEN '2020-2023' ELSE '2024 or later' END, count(*) FROM '{p}' GROUP BY 1 ORDER BY 1""")
    f["bbox"] = list(con.execute(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'").fetchone())
    f["first"], f["last"] = con.execute(f"SELECT min(osm_updated)::DATE::VARCHAR, max(osm_updated)::DATE::VARCHAR FROM '{p}'").fetchone()
    return f


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def table(d, h):
    return f"| {h} | Features |\n|---|---:|\n" + "\n".join(f"| {k} | {v:,} |" for k, v in d.items())


def description(f) -> str:
    return (
        f"Aerodromes, airstrips and heliports as mapped in [OpenStreetMap](https://www.openstreetmap.org/): "
        f"{f['n']:,} features, {f['by_kind'].get('outline', 0):,} of them with a drawn outline and the rest as points. "
        "Taken from the [Overture Maps](https://overturemaps.org/) base theme, which republishes OSM each month and "
        "classifies each aerodrome (international, regional, municipal, private, military, seaplane, airstrip, "
        "heliport). Each row keeps the OSM codes (icao, iata, faa), the wikidata link, the OSM element id and "
        "edit date, and a derived link to the matching [OurAirports](../../ourairports/airports/README.md) record. "
        f"{f['by_match'].get('none', 0):,} features have no OurAirports record by code or within 2 km. "
        "Runways, taxiways, aprons and helipads are in [airfield features](../osm-airfield-features/README.md). "
        "© OpenStreetMap contributors, under the ODbL, whose share-alike terms can apply to databases derived from it "
        "(see the [OSMF community guidelines](https://osmfoundation.org/wiki/Licence/Community_Guidelines)). "
        "Read the [AGENTS.md](AGENTS.md) guide before you query."
    )


def readme_body(f, tiles) -> str:
    return f"""
{description(f)}

Mirrored release: Overture `{om.release()}`. OSM edits in this release run from
{f['first']} to {f['last']}.

## What a row is

One OpenStreetMap element tagged `aeroway=aerodrome`, `aeroway=airstrip` or
`aeroway=heliport` (see [Key:aeroway](https://wiki.openstreetmap.org/wiki/Key:aeroway) and
[Tag:aeroway=aerodrome](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Daerodrome)).
Overture assigns the `class`; the raw OSM tags are kept beside it.

{table(f['by_class'], 'Overture class')}

{table(f['by_kind'], 'Mapped as')}

## Codes and links

{table(f['by_code'], 'Codes tagged')}

{f['wikidata']:,} features ({pct(f['wikidata'], f['n'])}) carry a `wikidata` tag.

## Against OurAirports

`ourairports_id` links {f['oa_linked']:,} distinct OurAirports records. How each feature was matched:

{table(f['by_match'], 'Match')}

The {f['by_match'].get('none', 0):,} unmatched features, by class — the first place to look for airports
OurAirports lacks (or for OSM features that are not really aerodromes):

{table(f['unmatched_by_class'], 'Class')}

The [source gaps](../../derived/source-gaps/README.md) collection follows this up across every source.

## Quirks

- Overture's `class` is derived from OSM tags by Overture, not stated by a mapper, and Overture publishes
  no mapping table. `airport` is by far the largest class ({f['by_class'].get('airport', 0):,} rows); the
  [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/overture-osm.md)
  cross-tabulates class against the OSM tags.
- `aerodrome_type` and `aerodrome` are free text in practice; values such as `military/public` and
  `international;public` occur.
- `ele` is text. Cast with `try_cast(ele AS DOUBLE)`; units are metres by OSM convention, not enforced.
- An aerodrome can appear twice: once as an outline and once as a separate node. Both rows are kept, as in OSM.
- `id` is Overture's, and Overture does not yet keep base-theme ids stable across releases. Use `osm_type`/`osm_id`.

## Fixing the data

Edit OpenStreetMap. Each row's `osm_url` opens the element; the
[aerodrome tagging page](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Daerodrome) says how to map one.
Fixes reach Overture within a monthly release or two, and this catalog on its next rebuild.

## Further reading

- [Overture base theme guide](https://docs.overturemaps.org/guides/base/) and [infrastructure schema]({OV_SCHEMA})
- [OpenStreetMap copyright and licence](https://www.openstreetmap.org/copyright)
- Chen et al., [Assessing completeness of global airport data in OSM](https://ica-adv.copernicus.org/articles/4/3/2023/) (2023)
- This catalog's [research dossier on Overture and OSM](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/overture-osm.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    oa_url = f"{PUBLIC_BASE}/ourairports/airports/airports.parquet"
    return f"""# Agent guide: OpenStreetMap aerodromes

{f['n']:,} rows, mixed Polygon/MultiPolygon/Point (and a few LineString) geometry, GeoParquet 1.1,
CRS84, bbox column, Hilbert-sorted. **ODbL 1.0**: attribute "© OpenStreetMap contributors"; a
derivative database made from it is subject to the ODbL's share-alike terms; see the
[OSMF community guidelines](https://osmfoundation.org/wiki/Licence/Community_Guidelines) for what counts as one (not legal advice).

Data: `{url}`

## Keys

| Column | Use |
|---|---|
| `osm_type`, `osm_id` | The OSM element. Stable in OSM; use these, not `id`. |
| `icao`, `iata`, `faa` | OSM tags, upper case not enforced. Compare with `upper()`. |
| `wikidata` | Wikidata QID. |
| `ourairports_id` | Derived link to OurAirports `id`; `ourairports_match` says how. |
| `centroid_lon`, `centroid_lat` | A point on the feature, for point joins. |

## Recipes (tested)

Unmatched international or regional airports (likely gaps in OurAirports, or tagging errors):

```sql
SELECT osm_url, name, class, icao, iata
FROM read_parquet('{url}')
WHERE ourairports_match = 'none' AND class IN ('international_airport', 'regional_airport')
ORDER BY name
LIMIT 20;
```

OSM outline area next to the OurAirports record:

```sql
SELECT o.name, o.area_km2, a.ident, a.type, a.longest_runway_ft
FROM read_parquet('{url}') o
JOIN read_parquet('{oa_url}') a ON a.id = o.ourairports_id
WHERE o.geometry_kind = 'outline'
ORDER BY o.area_km2 DESC
LIMIT 10;
```

Raw OSM tags are in the `source_tags` map:

```sql
SELECT source_tags['aerodrome:type'] AS t, count(*) AS n
FROM read_parquet('{url}')
GROUP BY t ORDER BY n DESC
LIMIT 10;
```

## How this file was built

`tools/osmcommon.py` extracts `subtype = 'airport'` from Overture
`s3://overturemaps-us-west-2/release/{om.release()}/theme=base/type=infrastructure/*`;
`tools/collections/build_osm-aerodromes.py` keeps the aerodrome classes, flattens tags, matches
OurAirports, and runs `gpio sort hilbert --add-bbox`. Tiles:

```
{tiles['command']}
```
"""


def main() -> int:
    if "--reuse-parquet" not in sys.argv or not PARQUET.exists():
        build_parquet()
    tiles = build_tiles()
    write_styles()
    f = facts()
    cols = [{"name": n, "type": t, "description": d} for n, t, d in COLUMNS + DERIVED]
    cols += [{"name": "geometry", "type": "geometry", "description": "The OSM element's geometry as Overture publishes it: Polygon/MultiPolygon for an outline, Point for a node (OGC:CRS84)."},
             {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column."}]
    rel_date = om.release()[:10]
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Aerodromes (OpenStreetMap)", description=description(f),
            keywords=["airports", "aerodromes", "airstrips", "heliports", "OpenStreetMap", "Overture", "ODbL"],
            bbox=f["bbox"], temporal=(f"{f['first']}T00:00:00Z", f"{rel_date}T00:00:00Z"),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="OpenStreetMap aerodromes, GeoParquet (outlines and points)",
            pmtiles_path=PMTILES, pmtiles_title="OpenStreetMap aerodromes, PMTiles (layer: osm-aerodromes)",
            styles=STYLES, extra_fields={"airports:overture_release": om.release()})
        if attempt == 0:
            run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(ID), "--size", "0.3"])
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
