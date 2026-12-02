#!/usr/bin/env python3
"""Build `openstreetmap/osm-airfield-features`: runways, taxiways, aprons, helipads, gates.

    python tools/collections/build_osm-airfield-features.py [--reuse-parquet]

Every Overture base/infrastructure feature with subtype 'airport' that is
not an aerodrome itself, each linked to the OSM aerodrome outline it lies in
(from osm-aerodromes, which must be built first). ODbL.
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
import osmcommon as om  # noqa: E402

ID = "osm-airfield-features"
OUT = publish_dir(ID)
PARQUET = OUT / f"{ID}.parquet"
PMTILES = OUT / f"{ID}.pmtiles"
CDIR = catalog_dir(ID)
TMP = tmp_dir(ID)
AERODROMES = publish_dir("osm-aerodromes") / "osm-aerodromes.parquet"
ATTRIBUTION = "© OpenStreetMap contributors (ODbL), via Overture Maps"
WIKI = "https://wiki.openstreetmap.org/wiki"


def log(m):
    _log(ID, m)


CLASS_DOC = {
    "runway": f"[aeroway=runway]({WIKI}/Tag:aeroway%3Drunway): the strip aircraft take off from and land on; a line along the centreline, or an area.",
    "stopway": f"[aeroway=stopway]({WIKI}/Tag:aeroway%3Dstopway): the area beyond a runway end for an aborted take-off.",
    "taxiway": f"[aeroway=taxiway]({WIKI}/Tag:aeroway%3Dtaxiway): the path between runways and aprons.",
    "taxilane": f"[aeroway=taxilane]({WIKI}/Tag:aeroway%3Dtaxilane): a taxi path inside an apron, leading to stands.",
    "apron": f"[aeroway=apron]({WIKI}/Tag:aeroway%3Dapron): where aircraft park, load and refuel.",
    "helipad": f"[aeroway=helipad]({WIKI}/Tag:aeroway%3Dhelipad): a landing area for helicopters.",
    "airport_gate": f"[aeroway=gate]({WIKI}/Tag:aeroway%3Dgate): a boarding gate, usually a point.",
    "launchpad": "A launch pad; Overture classifies these under airport infrastructure (OSM aeroway=launchpad or similar).",
}

COLUMNS = [
    ("id", "string", "Overture feature id. Not yet stable across releases for base-theme features; prefer osm_type + osm_id."),
    ("osm_type", "string", "Derived. node, way or relation, from Overture's sources[1].record_id."),
    ("osm_id", "int64", "Derived. OpenStreetMap element id."),
    ("osm_version", "int32", "Derived. OpenStreetMap element version Overture read."),
    ("osm_url", "string", "Derived. Link to the element on openstreetmap.org."),
    ("osm_updated", "timestamp", "When the element was last edited in OSM (Overture sources[1].update_time)."),
    ("class", "string", "Overture class: " + " ".join(f"`{k}`: {v}" for k, v in CLASS_DOC.items())),
    ("aeroway", "string", f"The OSM aeroway tag. [Key:aeroway]({WIKI}/Key:aeroway)."),
    ("name", "string", "Overture names.primary (OSM name)."),
    ("ref", "string", "OSM `ref`: for a runway, its designator such as `09L/27R`; for a taxiway its letter; for a gate its number."),
    ("surface", "string", f"Overture `surface`, else the OSM `surface` tag. [Key:surface]({WIKI}/Key:surface)."),
    ("width", "string", "OSM `width` tag, metres by OSM convention; free text."),
    ("length", "string", "OSM `length` tag, where mapped; free text."),
    ("ele", "string", "OSM `ele` tag."),
    ("operator", "string", "OSM `operator` tag."),
    ("level", "int32", "Overture `level`: relative vertical order (bridges, roofs)."),
    ("source_tags", "map<string,string>", "OSM tags Overture passed through, as a key-value map."),
]
DERIVED = [
    ("surface_class", "string", "Derived. paved, unpaved, water, other or 'not tagged', grouping OSM surface values as the [Key:surface](https://wiki.openstreetmap.org/wiki/Key:surface) page does into paved and unpaved: paved = asphalt, concrete, paved, concrete_plates, paving_stones, bitumen, sett, metal, chipseal and similar; unpaved = grass, unpaved, ground, dirt, gravel, compacted, sand, earth, fine_gravel, mud, salt, ice, snow, clay, laterite, coral and similar."),
    ("geometry_kind", "string", "Derived. 'line', 'area' or 'point'."),
    ("length_m", "float64", "Derived. Length of a line on the WGS84 ellipsoid (ST_Length_Spheroid), metres. Null for areas and points."),
    ("area_m2", "float64", "Derived. Area of an area feature on the WGS84 ellipsoid, m². Null otherwise."),
    ("edit_year", "int32", "Derived. Year of osm_updated."),
    ("aerodrome_osm_type", "string", "Derived. osm_type of the OSM aerodrome outline (from osm-aerodromes) this feature intersects; when it intersects several, the smallest."),
    ("aerodrome_osm_id", "int64", "Derived. osm_id of that aerodrome."),
    ("aerodrome_name", "string", "Derived. Name of that aerodrome."),
    ("ourairports_id", "int64", "Derived. The aerodrome's OurAirports id, carried over from osm-aerodromes."),
    ("class_rank", "int32", "Derived. Drawing order: runway 8, stopway 7, apron 6, taxiway 5, helipad 4, taxilane 3, airport_gate 2, launchpad 1."),
]
RANK = {"runway": 8, "stopway": 7, "apron": 6, "taxiway": 5, "helipad": 4, "taxilane": 3, "airport_gate": 2, "launchpad": 1}


def build_parquet() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    if not AERODROMES.exists():
        raise SystemExit(f"missing {AERODROMES}; run build_osm-aerodromes.py first")
    om.fetch()
    con = om.connect()
    classes = ", ".join(f"'{c}'" for c in om.FEATURE_CLASSES)
    rank = "CASE class " + " ".join(f"WHEN '{c}' THEN {r}" for c, r in RANK.items()) + " ELSE 0 END"
    con.execute(f"CREATE TEMP TABLE f AS SELECT * FROM osm WHERE class IN ({classes})")
    con.execute(f"""CREATE TEMP TABLE ad AS SELECT osm_type, osm_id, name, ourairports_id, area_km2,
                    geometry FROM '{AERODROMES}' WHERE geometry_kind = 'outline'""")
    log("linking features to aerodrome outlines (spatial join)")
    con.execute("""CREATE TEMP TABLE link AS
        SELECT f.id, arg_min(ad.osm_type, ad.area_km2) AS a_type, arg_min(ad.osm_id, ad.area_km2) AS a_id,
               arg_min(ad.name, ad.area_km2) AS a_name, arg_min(ad.ourairports_id, ad.area_km2) AS a_oa
        FROM f JOIN ad ON ST_Intersects(f.geometry, ad.geometry)
        GROUP BY f.id""")
    sql = f"""
    SELECT f.id, f.osm_type, f.osm_id, f.osm_version,
           'https://www.openstreetmap.org/' || f.osm_type || '/' || f.osm_id AS osm_url,
           f.osm_updated, f.class, f.aeroway, f.name, f.ref, f.surface, f.width, f.length, f.ele,
           f.operator, f.level, f.source_tags,
           {om.surface_class_sql('f.surface')} AS surface_class,
           CASE WHEN ST_GeometryType(f.geometry) IN ('LINESTRING', 'MULTILINESTRING') THEN 'line'
                WHEN ST_GeometryType(f.geometry) IN ('POLYGON', 'MULTIPOLYGON') THEN 'area' ELSE 'point' END AS geometry_kind,
           CASE WHEN ST_GeometryType(f.geometry) IN ('LINESTRING', 'MULTILINESTRING')
                THEN round(ST_Length_Spheroid(ST_FlipCoordinates(f.geometry)), 1) END AS length_m,
           CASE WHEN ST_GeometryType(f.geometry) IN ('POLYGON', 'MULTIPOLYGON')
                THEN round(ST_Area_Spheroid(ST_FlipCoordinates(f.geometry)), 1) END AS area_m2,
           year(f.osm_updated)::INTEGER AS edit_year,
           l.a_type AS aerodrome_osm_type, l.a_id AS aerodrome_osm_id, l.a_name AS aerodrome_name,
           l.a_oa AS ourairports_id,
           ({rank.replace('class', 'f.class')})::INTEGER AS class_rank,
           f.geometry
    FROM f LEFT JOIN link l ON l.id = f.id
    """
    tmp = TMP / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(tmp, PARQUET, row_group_size=65536))
    tmp.unlink()
    return {}


# Kept lean: each property costs bytes in ~500k features. Names and raw tags stay in the GeoParquet.
TILE_PROPS = ["osm_id", "class", "ref", "surface_class", "edit_year", "aerodrome_osm_id", "class_rank"]


def build_tiles() -> dict:
    t = tylertoo(PARQUET, PMTILES, layer=ID, name="OpenStreetMap airfield features",
                 description="Runways, taxiways, aprons, helipads and gates mapped in OpenStreetMap, via Overture",
                 attribution=ATTRIBUTION, include=TILE_PROPS, max_zoom="13",
                 extra=["--min-zoom", "6", "--sort-key", "class_rank", "--feature-order", "class_rank:asc"],
                 memory="2500MB")
    log(f"pmtiles {PMTILES.stat().st_size:,} bytes z{t['zmin']}-{t['zmax']}, z0 max tile {t['z0_bytes']:,} B")
    return t


CLASS_COLORS = [("runway", "#252525"), ("stopway", "#969696"), ("taxiway", "#f0a30a"),
                ("taxilane", "#fdd49e"), ("apron", "#8c96c6"), ("helipad", "#c51b8a"),
                ("airport_gate", "#238b45"), ("launchpad", "#e31a1c")]
SURF_COLORS = [("paved", "#3f007d"), ("unpaved", "#a6611a"), ("water", "#2c7fb8"),
               ("other", "#c2a5cf"), ("not tagged", "#bdbdbd")]
LINKED = [("linked", "#1b7837"), ("not linked", "#d6604d")]
YEAR_EDGES = [(2014, "#c7e9b4"), (2018, "#7fcdbb"), (2021, "#41b6c4"), (2023, "#1d91c0"),
              (2025, "#225ea8"), (2026, "#0c2c84")]


def layer_set(color, flt=None):
    """fill (areas; the browser legend comes from it), line (lines), circle (points)."""
    def f(geom, extra):
        return ["all", ["==", ["geometry-type"], geom]] + ([flt] if flt else []) + extra
    return [
        {"id": "areas", "type": "fill", "source": ID, "source-layer": ID, "filter": f("Polygon", []),
         "paint": {"fill-color": color, "fill-opacity": 0.55, "fill-outline-color": "rgba(40,40,40,0.5)"}},
        {"id": "lines", "type": "line", "source": ID, "source-layer": ID, "filter": f("LineString", []),
         "layout": {"line-cap": "round", "line-sort-key": ["get", "class_rank"]},
         "paint": {"line-color": color,
                   "line-width": ["interpolate", ["exponential", 1.6], ["zoom"], 6,
                                  ["match", ["get", "class"], "runway", 1.2, 0.4], 12,
                                  ["match", ["get", "class"], "runway", 6, "taxiway", 2.5, 1.5], 15,
                                  ["match", ["get", "class"], "runway", 28, "taxiway", 10, 4]]}},
        {"id": "points", "type": "circle", "source": ID, "source-layer": ID, "filter": f("Point", []),
         "paint": {"circle-color": color, "circle-radius": ["interpolate", ["linear"], ["zoom"], 8, 1.5, 14, 5],
                   "circle-opacity": 0.9}},
    ]


STYLES = [
    {"file": "class.json", "default": True, "title": "Feature type",
     "description": "Black runways, grey stopways, amber taxiways and pale taxilanes, lavender aprons, magenta helipads, green gates and red launch pads. The legend lists every class; lines carry the same colours."},
    {"file": "surface.json", "default": False, "title": "Surface (paved or unpaved)",
     "description": "Purple features are tagged with a paved surface (asphalt, concrete, ...), brown with an unpaved one (grass, gravel, dirt, ...), blue water; lilac is any other value and grey has no surface tag."},
    {"file": "runways-surface.json", "default": False, "title": "Runways only, by surface",
     "description": "Only runways and stopways, coloured by surface as in the surface style, so the paved and grass strips of an airfield stand out."},
    {"file": "linked.json", "default": False, "title": "Inside a mapped aerodrome outline",
     "description": "Green features lie inside an OpenStreetMap aerodrome outline; red ones do not, which usually means the aerodrome is mapped only as a point, or not at all."},
    {"file": "last-edited.json", "default": False, "title": "Year last edited in OpenStreetMap",
     "description": "Pale green to dark blue by the year of the latest edit: before 2014, 2014-2017, 2018-2020, 2021-2022, 2023-2024, 2025, 2026."},
]


def write_styles():
    linked = ["case", ["has", "aerodrome_osm_id"], "linked", "not linked"]
    s = {
        "class.json": style_doc(ID, PMTILES.name, "Airfield features by type", layer_set(match("class", CLASS_COLORS)), ATTRIBUTION),
        "surface.json": style_doc(ID, PMTILES.name, "Airfield surfaces", layer_set(match("surface_class", SURF_COLORS)), ATTRIBUTION),
        "runways-surface.json": style_doc(ID, PMTILES.name, "Runway surfaces", layer_set(
            match("surface_class", SURF_COLORS), flt=["match", ["get", "class"], ["runway", "stopway"], True, False]), ATTRIBUTION),
        "last-edited.json": style_doc(ID, PMTILES.name, "Year last edited", layer_set(step("edit_year", "#ffffd9", YEAR_EDGES)), ATTRIBUTION),
    }
    lk = ["match", linked, "linked", "#1b7837", "#d6604d"]
    s["linked.json"] = style_doc(ID, PMTILES.name, "Inside an aerodrome outline", layer_set(lk), ATTRIBUTION)
    write_style_files(CDIR, s)


def facts() -> dict:
    import duckdb
    con = duckdb.connect()
    p = PARQUET.as_posix()

    def d(sql):
        return dict(con.execute(sql).fetchall())

    f = {"n": con.execute(f"SELECT count(*) FROM '{p}'").fetchone()[0]}
    f["by_class"] = d(f"SELECT class, count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["by_kind"] = d(f"SELECT class || ' (' || geometry_kind || ')', count(*) FROM '{p}' GROUP BY 1 ORDER BY 2 DESC")
    f["rw_surface"] = d(f"SELECT surface_class, count(*) FROM '{p}' WHERE class='runway' GROUP BY 1 ORDER BY 2 DESC")
    f["linked"] = con.execute(f"SELECT count(aerodrome_osm_id) FROM '{p}'").fetchone()[0]
    f["rw_linked"] = con.execute(f"SELECT count(aerodrome_osm_id), count(*) FROM '{p}' WHERE class='runway'").fetchone()
    f["rw_km"] = con.execute(f"SELECT sum(length_m)/1000 FROM '{p}' WHERE class='runway'").fetchone()[0]
    f["bbox"] = list(con.execute(f"SELECT min(bbox.xmin), min(bbox.ymin), max(bbox.xmax), max(bbox.ymax) FROM '{p}'").fetchone())
    f["first"], f["last"] = con.execute(f"SELECT min(osm_updated)::DATE::VARCHAR, max(osm_updated)::DATE::VARCHAR FROM '{p}'").fetchone()
    return f


def table(d, h):
    return f"| {h} | Features |\n|---|---:|\n" + "\n".join(f"| {k} | {v:,} |" for k, v in d.items())


def description(f) -> str:
    return (
        f"The inside of the world's airfields as mapped in [OpenStreetMap](https://www.openstreetmap.org/): "
        f"{f['n']:,} runways, taxiways, taxilanes, stopways, aprons, helipads, gates and launch pads, as lines, "
        "areas and points, from the [Overture Maps](https://overturemaps.org/) base theme. Each feature keeps "
        "its OSM tags (runway designator, surface, width), a derived paved/unpaved surface class and length, and "
        "a link to the [OSM aerodrome](../osm-aerodromes/README.md) outline it lies in, and through it to "
        "[OurAirports](../../ourairports/airports/README.md). © OpenStreetMap contributors, under the ODbL. "
        "Read the [AGENTS.md](AGENTS.md) guide before you query."
    )


def readme_body(f, tiles) -> str:
    return f"""
{description(f)}

Mirrored release: Overture `{om.release()}` (OSM edits from {f['first']} to {f['last']}).

## What a row is

One OpenStreetMap element with one of these aeroway tags, as Overture classifies it:

{chr(10).join(f'- `{k}`: {v}' for k, v in CLASS_DOC.items())}

{table(f['by_class'], 'Class')}

By class and geometry:

{table(f['by_kind'], 'Class (geometry)')}

Runway lines add up to {f['rw_km']:,.0f} km. {f['rw_linked'][0]:,} of {f['rw_linked'][1]:,} runways
({100 * f['rw_linked'][0] / f['rw_linked'][1]:.1f}%) lie inside a mapped aerodrome outline; the rest
belong to aerodromes mapped only as a point, or not mapped at all.

Runway surfaces:

{table(f['rw_surface'], 'Surface class')}

## Quirks

- A runway is usually a centreline (LineString); some mappers draw it as an area too, so one physical
  runway can appear twice.
- `width`, `length` and `ele` are free text; cast with `try_cast(... AS DOUBLE)`.
- `surface_class` groups the OSM surface values; untagged surfaces are common.
- The tiles start at zoom 6: these features are too small to see below it.

## Fixing the data

Edit OpenStreetMap through each row's `osm_url`. The runway tagging page is
[Tag:aeroway=runway](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Drunway).

## Further reading

- [Key:aeroway](https://wiki.openstreetmap.org/wiki/Key:aeroway) and the pages linked from it
- [Overture base theme guide](https://docs.overturemaps.org/guides/base/)
- This catalog's [research dossier on Overture and OSM](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/overture-osm.md)
"""


def agents_md(f, tiles) -> str:
    url = f"{PUBLIC_BASE}/{coll_path(ID)}/{PARQUET.name}"
    return f"""# Agent guide: OpenStreetMap airfield features

{f['n']:,} rows, mixed LineString/Polygon/Point geometry, GeoParquet 1.1, CRS84, bbox column,
Hilbert-sorted. **ODbL 1.0** ("© OpenStreetMap contributors"); share-alike applies to derivative databases; see the
[OSMF community guidelines](https://osmfoundation.org/wiki/Licence/Community_Guidelines) (not legal advice).

Data: `{url}`

## Keys

- `osm_type`, `osm_id`: the OSM element.
- `aerodrome_osm_type`, `aerodrome_osm_id`: the aerodrome outline it lies in (osm-aerodromes).
- `ourairports_id`: that aerodrome's OurAirports id, where one was matched.

## Recipes (tested)

Runways of one airport with designator, surface and length:

```sql
SELECT ref, surface, round(length_m) AS length_m
FROM read_parquet('{url}')
WHERE class = 'runway' AND aerodrome_name ILIKE '%Schiphol%'
ORDER BY length_m DESC;
```

Total mapped runway length per surface class:

```sql
SELECT surface_class, count(*) AS runways, round(sum(length_m) / 1000) AS km
FROM read_parquet('{url}')
WHERE class = 'runway' AND geometry_kind = 'line'
GROUP BY surface_class ORDER BY km DESC;
```

## How this file was built

`tools/collections/build_osm-airfield-features.py` keeps the non-aerodrome classes of the Overture
extract made by `tools/osmcommon.py`, measures lengths and areas on the ellipsoid, joins each feature
to the smallest osm-aerodromes outline it intersects, then `gpio sort hilbert --add-bbox`. Tiles:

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
    cols += [{"name": "geometry", "type": "geometry", "description": "The OSM element's geometry as Overture publishes it (OGC:CRS84)."},
             {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column."}]
    for attempt in range(2):
        write_collection(
            collection_id=ID, title="Runways, taxiways and aprons (OpenStreetMap)", description=description(f),
            keywords=["runways", "taxiways", "aprons", "helipads", "airport gates", "OpenStreetMap", "Overture", "ODbL"],
            bbox=f["bbox"], temporal=(f"{f['first']}T00:00:00Z", f"{om.release()[:10]}T00:00:00Z"),
            row_count=f["n"], columns=cols, data_path=PARQUET,
            data_title="OpenStreetMap airfield features, GeoParquet (lines, areas, points)",
            pmtiles_path=PMTILES, pmtiles_title="OpenStreetMap airfield features, PMTiles (layer: osm-airfield-features)",
            styles=STYLES, extra_fields={"airports:overture_release": om.release()})
        if attempt == 0:
            run([BIN / "python", ROOT / "tools" / "thumbnail.py", coll_path(ID), "--window=4.65,52.27,4.82,52.35",
                 "--size", "2", "--line-width", "1.2"])
    write_readme(ID, readme_body(f, tiles))
    (CDIR / "AGENTS.md").write_text(agents_md(f, tiles))
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
