"""Helpers shared by the national-authority builders (fr-ign-*, ch-foca-*, nl-pdok-*, nz-linz-*).

Kept out of aircommon.py (not ours to edit). Provides:

- `wfs_pages`: page a WFS 2.0 layer to JSON files in source_dir via aircommon.download.
- `load_oa`: OurAirports points as a DataFrame, for matching.
- `match_oa`: join features (points or polygons) to OurAirports by code, then by position.
- `local_metrics`: area and minimum-rotated-rectangle length/width in metres, computed on a
  local equirectangular projection (good to well under 1 % at airport scale).
- `finish`: the common tail of every builder (write the collection twice so the thumbnail is
  included, README, AGENTS.md).
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
import shapely
from shapely import STRtree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import aircommon as ac  # noqa: E402
import oacommon as oa  # noqa: E402

UA_NOTE = "pages fetched with aircommon.download (curl)"


# ---------------------------------------------------------------------------
# Downloads
# ---------------------------------------------------------------------------
def wfs_pages(base: str, typename: str, dest: Path, *, count: int = 1000, sortby: str = "cleabs",
              force: bool = False) -> tuple[list[Path], int]:
    """Download a WFS 2.0 layer as GeoJSON pages (EPSG:4326, stable order). Returns (files, hits)."""
    hits_file = ac.download(
        f"{base}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES={typename}&RESULTTYPE=hits",
        dest / f"{typename.replace(':', '_')}_hits.xml", force=force)
    hits = int(re.search(r'numberMatched="(\d+)"', hits_file.read_text()).group(1))
    files = []
    for i, start in enumerate(range(0, hits, count)):
        url = (f"{base}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES={typename}"
               f"&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&SORTBY={sortby}"
               f"&COUNT={count}&STARTINDEX={start}")
        files.append(ac.download(url, dest / f"{typename.replace(':', '_')}_{i:03d}.json", force=force))
    return files, hits


# ---------------------------------------------------------------------------
# OurAirports matching
# ---------------------------------------------------------------------------
def load_oa() -> pd.DataFrame:
    """OurAirports points for matching. Downloads the CSVs first if the cache is cold, so a
    fresh checkout can run a single builder without running the OurAirports ones first."""
    oa.fetch()
    con = oa.connect()
    return con.execute("""SELECT id AS oa_id, ident AS oa_ident, type AS oa_type, name AS oa_name,
        icao_code, iata_code, gps_code, iso_country, latitude_deg AS lat, longitude_deg AS lon
        FROM airports_raw WHERE latitude_deg IS NOT NULL AND longitude_deg IS NOT NULL""").df()


TYPE_RANK = {"large_airport": 6, "medium_airport": 5, "small_airport": 4, "seaplane_base": 3,
             "heliport": 2, "balloonport": 1, "closed": 0}


def _local(geom, lat0, lon0):
    """Project a lon/lat geometry to metres around (lat0, lon0)."""
    kx = 111_320.0 * math.cos(math.radians(lat0))
    ky = 110_574.0
    return shapely.transform(geom, lambda c: np.column_stack(((c[:, 0] - lon0) * kx, (c[:, 1] - lat0) * ky)))


def match_oa(gdf, oa_df: pd.DataFrame, *, icao_col: str | None, iata_col: str | None,
             compat: Callable[[pd.Series, str], bool], max_m: float = 5000.0) -> pd.DataFrame:
    """Return a frame (same index as gdf) with ourairports_id, ourairports_ident,
    ourairports_match and ourairports_distance_m.

    Order of rules: (1) ICAO code equals OurAirports ident, icao_code or gps_code (in that
    preference); (2) IATA code equals OurAirports iata_code; (3) an OurAirports point inside the
    polygon (points and IGN's 5 m placeholder squares: within 150 m); (4) the nearest OurAirports
    point within `max_m` metres. Rules 3 and 4 only consider OurAirports rows whose type
    `compat(row, type)` accepts, never reuse an OurAirports id, and are assigned best pair first
    (inside, then smaller distance, then larger OurAirports type).
    """
    out = pd.DataFrame({"ourairports_id": pd.array([None] * len(gdf), dtype="Int64"),
                        "ourairports_ident": pd.Series([None] * len(gdf), dtype="object"),
                        "ourairports_match": pd.Series([None] * len(gdf), dtype="object"),
                        "ourairports_distance_m": pd.Series([None] * len(gdf), dtype="float64")},
                       index=gdf.index)
    by_code: dict[str, int] = {}
    for col in ("gps_code", "icao_code", "oa_ident"):  # later columns overwrite: ident wins
        for k, i in zip(oa_df[col], oa_df.index):
            if isinstance(k, str) and k:
                by_code[k] = i
    by_iata = {k: i for k, i in zip(oa_df.iata_code, oa_df.index) if isinstance(k, str) and k}
    taken: set[int] = set()
    for idx, row in gdf.iterrows():
        code = row[icao_col] if icao_col else None
        if isinstance(code, str) and code in by_code:
            o = oa_df.loc[by_code[code]]
            out.loc[idx, ["ourairports_id", "ourairports_ident", "ourairports_match"]] = [int(o.oa_id), o.oa_ident, "icao code"]
            taken.add(by_code[code])
    for idx, row in gdf.iterrows():
        if out.at[idx, "ourairports_id"] is not pd.NA:
            continue
        code = row[iata_col] if iata_col else None
        if isinstance(code, str) and code in by_iata and by_iata[code] not in taken:
            o = oa_df.loc[by_iata[code]]
            out.loc[idx, ["ourairports_id", "ourairports_ident", "ourairports_match"]] = [int(o.oa_id), o.oa_ident, "iata code"]
            taken.add(by_iata[code])
    pts = shapely.points(oa_df.lon.to_numpy(), oa_df.lat.to_numpy())
    tree = STRtree(pts)
    cands = []  # (rank key, row idx, oa position, distance, label)
    for idx, row in gdf.iterrows():
        if out.at[idx, "ourairports_id"] is not pd.NA or row.geometry is None:
            continue
        g = row.geometry
        c = g.representative_point()
        lat0, lon0 = c.y, c.x
        dlat = max_m / 110_574.0
        dlon = max_m / (111_320.0 * max(math.cos(math.radians(lat0)), 0.05))
        minx, miny, maxx, maxy = g.bounds
        gl = _local(g, lat0, lon0)
        is_poly = gl.geom_type != "Point"
        placeholder = is_poly and gl.area < 100  # IGN's 5 m x 5 m stand-in squares
        for j in tree.query(shapely.box(minx - dlon, miny - dlat, maxx + dlon, maxy + dlat)):
            if j in taken or not compat(row, oa_df.oa_type.iat[j]):
                continue
            d = gl.distance(_local(pts[j], lat0, lon0))
            if is_poly and not placeholder and d == 0.0:
                label, tier = "inside polygon", 0
            elif d <= 150 and (placeholder or not is_poly):
                label, tier = "within 150 m", 0
            elif d <= max_m:
                label, tier = f"nearest within {int(max_m / 1000)} km", 1
            else:
                continue
            cands.append(((tier, d, -TYPE_RANK.get(oa_df.oa_type.iat[j], 0)), idx, j, d, label))
    cands.sort(key=lambda t: t[0])
    done_rows: set = set()
    for _, idx, j, d, label in cands:  # best pairs first; one OurAirports row per feature and vice versa
        if idx in done_rows or j in taken:
            continue
        o = oa_df.iloc[j]
        out.loc[idx, ["ourairports_id", "ourairports_ident", "ourairports_match", "ourairports_distance_m"]] = [
            int(o.oa_id), o.oa_ident, label, round(float(d), 1)]
        done_rows.add(idx)
        taken.add(j)
    # distance for code matches
    for idx, row in gdf.iterrows():
        if out.at[idx, "ourairports_match"] in ("icao code", "iata code") and row.geometry is not None:
            o = oa_df[oa_df.oa_id == out.at[idx, "ourairports_id"]].iloc[0]
            c = row.geometry.representative_point()
            gl = _local(row.geometry, c.y, c.x)
            out.at[idx, "ourairports_distance_m"] = round(float(gl.distance(_local(shapely.Point(o.lon, o.lat), c.y, c.x))), 1)
    return out


# ---------------------------------------------------------------------------
# Geometry metrics
# ---------------------------------------------------------------------------
def local_metrics(geom) -> tuple[float, float, float]:
    """(area_m2, length_m, width_m) of a lon/lat polygon; length and width are the sides of its
    minimum rotated rectangle, in metres, on a local equirectangular projection."""
    c = geom.representative_point()
    g = _local(geom, c.y, c.x)
    rect = g.minimum_rotated_rectangle
    if rect.geom_type != "Polygon":
        return float(g.area), 0.0, 0.0
    xs, ys = rect.exterior.coords.xy
    s1 = math.hypot(xs[1] - xs[0], ys[1] - ys[0])
    s2 = math.hypot(xs[2] - xs[1], ys[2] - ys[1])
    return float(g.area), max(s1, s2), min(s1, s2)


# ---------------------------------------------------------------------------
# Docs helpers
# ---------------------------------------------------------------------------
def pct(a, b) -> str:
    return f"{100 * a / b:.1f}%" if b else "n/a"


def md_table(rows: list[tuple], head: tuple[str, ...]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---:" if i else "---" for i in range(len(head))) + "|"]
    for r in rows:
        out.append("| " + " | ".join(f"{c:,}" if isinstance(c, int) else str(c) for c in r) + " |")
    return "\n".join(out)


def check_columns(parquet: Path, documented: list[str]) -> None:
    import duckdb
    cols = [r[0] for r in duckdb.connect().execute(f"DESCRIBE SELECT * FROM '{parquet}'").fetchall()]
    want = set(documented) | {"geometry", "bbox"}
    if set(cols) != want:
        raise SystemExit(f"column mismatch: undocumented {set(cols) - want}, missing {want - set(cols)}")


# ---------------------------------------------------------------------------
# Styles and the common builder tail
# ---------------------------------------------------------------------------
# A circle layer on a source that holds polygons or lines needs this filter. Without it,
# MapLibre draws a circle at every vertex of every polygon and line. MapLibre reports a
# multi-part point as "MultiPoint", so the filter accepts both names.
POINT_ONLY = ["match", ["geometry-type"], ["Point", "MultiPoint"], True, False]


def poly_layers(cid: str, colour, *, layer_id: str, flt=None, opacity: float = 0.8, line_width=None) -> list[dict]:
    """A fill layer coloured by `colour`, an outline layer, and a dot layer, in the same colours.

    The legend comes from the fill layer's match or step. The dot layer draws the points that
    `aircommon.TILING_DEFAULTS` asks tylertoo for with `--collapse`: an airfield is far below
    one pixel at a world zoom, so the tiles carry it as a point there, and a fill layer does
    not draw a point.

    The dot layer must carry the POINT_ONLY filter. MapLibre draws a circle layer at every
    vertex of a polygon or line feature, not only at point features. An unfiltered dot layer
    covers each polygon outline with circles. With the filter it draws nothing at the zooms
    that carry the polygon."""
    lw = line_width or ["interpolate", ["linear"], ["zoom"], 4, 0.4, 10, 0.8, 14, 1.4]
    fill = {"id": layer_id, "type": "fill", "source": cid, "source-layer": cid,
            "paint": {"fill-color": colour, "fill-opacity": opacity}}
    line = {"id": layer_id + "-outline", "type": "line", "source": cid, "source-layer": cid,
            "paint": {"line-color": colour, "line-width": lw}}
    dot = {"id": layer_id + "-dot", "type": "circle", "source": cid, "source-layer": cid,
           "paint": {"circle-color": colour,
                     "circle-radius": ["interpolate", ["linear"], ["zoom"], 0, 1.6, 4, 2.4, 8, 3.2],
                     "circle-opacity": opacity}}
    if flt:
        fill["filter"] = flt
        line["filter"] = flt
    dot["filter"] = ["all", POINT_ONLY, flt] if flt else POINT_ONLY
    return [fill, line, dot]


def finish(cid: str, *, title: str, description: str, keywords: list[str], columns: list[dict],
           styles_meta: list[dict], readme: str, agents: str, parquet: Path, pmtiles: Path,
           bbox: list[float], temporal: tuple[str, str | None], row_count: int,
           data_title: str, pmtiles_title: str, window: str, extra_fields: dict | None = None,
           marker: float = 7.0) -> None:
    cdir = ac.catalog_dir(cid)
    for attempt in range(2):
        ac.write_collection(collection_id=cid, title=title, description=description, keywords=keywords,
                            bbox=bbox, temporal=temporal, row_count=row_count, columns=columns,
                            data_path=parquet, data_title=data_title, pmtiles_path=pmtiles,
                            pmtiles_title=pmtiles_title, styles=styles_meta, extra_fields=extra_fields)
        if attempt == 0:
            thumbnail(cid, window, marker=marker)
    ac.write_readme(cid, readme)
    (cdir / "AGENTS.md").write_text(agents)
    ac.log(cid, f"done: {ac.browser_url(ac.coll_path(cid) + '/collection.json')}")


def thumbnail(cid: str, window: str, marker: float = 7.0) -> None:
    """Like tools/thumbnail.py, but also draws a dot on every polygon's representative point.

    Airfield polygons are a few hundred metres across, so at country scale tools/thumbnail.py
    draws them as specks and the 5 m placeholder squares not at all. This reuses its land layer
    and colour-expression evaluator, and adds the dots. A point layer gets dots only, and a
    collection that mixes polygons and points gets both."""
    import matplotlib
    matplotlib.use("Agg")
    import geopandas as gpd
    import matplotlib.pyplot as plt
    import thumbnail as th

    coll_dir = ac.CATALOG / ac.coll_path(cid)
    coll = json.loads((coll_dir / "collection.json").read_text())
    default = next(a for a in coll["assets"].values() if "default" in a.get("roles", []))
    style = json.loads((coll_dir / default["href"]).read_text())
    layer = next(l for l in style["layers"] if l["type"] in ("circle", "line", "fill"))
    key = {"circle": "circle-color", "line": "line-color", "fill": "fill-color"}[layer["type"]]
    expr = layer["paint"][key]
    gdf = gpd.read_parquet(ac.PUBLISH / ac.coll_path(cid) / Path(coll["assets"]["data"]["href"]).name)
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]
    cols = [c for c in gdf.columns if c != "geometry"]
    gdf["_c"] = [th.colour_for(expr, dict(zip(cols, row))) for row in gdf[cols].itertuples(index=False)]
    minx, miny, maxx, maxy = map(float, window.split(","))
    fig = plt.figure(figsize=(6, 4), dpi=150, facecolor="#dfe6ec")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor("#dfe6ec")
    th.land().plot(ax=ax, color="#f6f4ef", edgecolor="#c9c4b8", linewidth=0.2)
    # A collection can hold both (nz-linz-aerodromes: airport polygons and helipad points), so
    # fill the polygons it has and dot every row. representative_point() returns a point as itself.
    polys = gdf[gdf.geometry.geom_type.isin(("Polygon", "MultiPolygon"))]
    if not polys.empty:
        polys.plot(ax=ax, color=polys["_c"], linewidth=0)
    pts = gdf.geometry.representative_point()
    ax.scatter(pts.x, pts.y, s=marker, c=gdf["_c"], linewidths=0.3, edgecolors="#33333388", zorder=3)
    # Frame to 3:2 on the ground: a degree of longitude is cos(lat) as long as a degree of latitude.
    k = math.cos(math.radians((miny + maxy) / 2))
    w, h = (maxx - minx) * k, maxy - miny
    if w / h > 1.5:
        cy = (miny + maxy) / 2
        miny, maxy = cy - w / 3, cy + w / 3
    else:
        cx = (minx + maxx) / 2
        minx, maxx = cx - h * 0.75 / k, cx + h * 0.75 / k
    ax.set_xlim(minx, maxx)
    ax.set_ylim(miny, maxy)
    ax.set_aspect("auto")
    ax.set_axis_off()
    out = coll_dir / "thumbnail.png"
    fig.savefig(out, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    ac.log(cid, f"wrote {out} ({out.stat().st_size // 1024} KB)")
