"""Shared pieces of the two LINZ builders (`nz-linz-aerodromes`, `nz-linz-runways`).

The LINZ Data Service needs a key on every data request, so this module holds
the download, the layer table and the data-dictionary text that both builders
quote.

## The key

Downloads read the key from the environment variable `LINZ_API_KEY`. The key
is a credential. It never reaches the repository, the generated metadata or
the bucket:

- `fetch` puts the key in the request path, which is what the service wants,
  and replaces it by `<key>` in any error it raises.
- The cached file names under `sources/nz-linz/` carry the layer id only.
- The `source`-role assets in both collections link the layer pages on
  data.linz.govt.nz, which are public. A keyed URL is never written down.

Get a key from https://data.linz.govt.nz/ with a free LINZ
account. The catalogue metadata is public, so the layer table below was
checked without one.

## The layers

LINZ publishes one layer per object class per map series per territory, so a
collection of New Zealand aerodromes is 6 layers and one of runways is 8. The
table names every layer each builder reads, with the territory and map scale
that the layer title states. Counts are not recorded here: each builder counts
the rows it reads and the docs quote that count.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import aircommon as ac  # noqa: E402

CACHE = "nz-linz"  # both collections share one download cache: sources/nz-linz/
WFS = "https://data.linz.govt.nz/services;key={key}/wfs"
LAYER_PAGE = "https://data.linz.govt.nz/layer/{id}"
API_LAYER = "https://data.linz.govt.nz/services/api/v1/layers/{id}/"
LICENSE_URL = "https://data.linz.govt.nz/license/attribution-4-0-international/"
ATTRIBUTION = "Land Information New Zealand (LINZ), NZ Topo data. CC BY 4.0"
PAGE_SIZE = 1000

# layer id -> (title as LINZ states it, territory, map scale, object class)
LAYERS = {
    # airport_poly
    50237: ("NZ Airport Polygons (Topo, 1:50k)", "New Zealand", "1:50k", "airport_poly"),
    50063: ("NZ Chatham Island Airport Polygons (Topo, 1:50k)", "Chatham Islands", "1:50k", "airport_poly"),
    52168: ("Niue Airport Polygons (Topo, 1:50k)", "Niue", "1:50k", "airport_poly"),
    52231: ("Cook Islands Airport Polygons (Topo, 1:25k, Zone4)", "Cook Islands", "1:25k", "airport_poly"),
    # helipad_pnt
    50285: ("NZ Helipad Points (Topo, 1:50k)", "New Zealand", "1:50k", "helipad_pnt"),
    51164: ("NZ Ross Dependency Helipad Points (ANT, 1:50k)", "Ross Dependency", "1:50k", "helipad_pnt"),
    # runway_poly
    50333: ("NZ Runway Polygons (Topo, 1:50k)", "New Zealand", "1:50k", "runway_poly"),
    50103: ("NZ Chatham Island Runway Polygons (Topo, 1:50k)", "Chatham Islands", "1:50k", "runway_poly"),
    50914: ("NZ Kermadec Is Runway Polygons (Topo, 1:25k)", "Kermadec Islands", "1:25k", "runway_poly"),
    51168: ("NZ Ross Dependency Runway Polygons (ANT, 1:50k)", "Ross Dependency", "1:50k", "runway_poly"),
    52190: ("Niue Runway Polygons (Topo, 1:50k)", "Niue", "1:50k", "runway_poly"),
    52211: ("Cook Islands Runway Polygons (Topo, 1:50k, Zone4)", "Cook Islands", "1:50k", "runway_poly"),
    52268: ("Cook Islands Runway Polygons (Topo, 1:25k, Zone4)", "Cook Islands", "1:25k", "runway_poly"),
    52302: ("Cook Islands Runway Polygons (Topo, 1:25k, Zone3)", "Cook Islands", "1:25k", "runway_poly"),
}

AERODROME_LAYERS = [50237, 50063, 52168, 52231, 50285, 51164]
RUNWAY_LAYERS = [50333, 50103, 50914, 51168, 52190, 52211, 52268, 52302]

# Data dictionary text, quoted from docs.topo.linz.govt.nz. One home for the
# strings both builders repeat.
DICT = "https://docs.topo.linz.govt.nz/data-dictionary"
RUNWAY_USE = {
    "airstrip": "an area that consists only of a grass (sometimes limestone) runway in a remote location",
    "aerodrome": "other airfields licensed by the Civil Aviation Authority of New Zealand, and also military airfields",
    "airport": "those used for scheduled air services",
}
SURFACE_EMPTY = "Any other surface other than sealed"
RUNWAY_DESC = "The usable surface where aircraft land and take-off."
RUNWAY_TOPO50 = ("All known instances captured; note that the oustide perimeter of large airports are held as "
                 "'airport_poly'. In the case of airstrips, the availability cannot be relied upon as farmers may "
                 "graze the land and/or erect temporary fences")
AIRPORT_DESC = ("A facility where aircraft can take off and land; usually consists of hard-surfaced landing strips, "
                "a control tower, hangars and accommodation for passengers and cargo")
AIRPORT_TOPO50 = ("All known airports are held in the data and shown on the printed maps; airstrips and large airport "
                  "runways are held as 'runway_poly'")
HELIPAD_DESC = "An area set aside for the landing of helicopters"
HELIPAD_TOPO50 = ("Only those that are permanent surface features/structures established specifically for the purpose "
                  "of landing helicopters are held in the data and shown on the printed maps. Helipads on tops of "
                  "buildings are not generally held in the data or shown on the printed maps")


def cache_dir() -> Path:
    """sources/nz-linz/. Built from the path, not from ac.source_dir, because two collections
    share the cache and ac.source_dir resolves one collection id."""
    d = ac.SOURCES / CACHE
    d.mkdir(parents=True, exist_ok=True)
    return d


def key() -> str:
    k = os.environ.get("LINZ_API_KEY", "").strip()
    if not k:
        raise SystemExit(
            "set LINZ_API_KEY to a LINZ Data Service key (https://data.linz.govt.nz/).\n"
            "The key is a credential: pass it in the environment, never on the command line of a\n"
            "shared machine and never in a file in this repository.")
    return k


def fetch(layer_id: int, *, force: bool = False) -> list[Path]:
    """Download one layer as GeoJSON pages into sources/nz-linz/. Returns the files.

    WFS 2.0 with `SRSNAME=EPSG:4326` delivers longitude, latitude in that
    order, so no axis swap is needed. Paging sorts by `t50_fid` where the layer
    has one; the small territory layers have no attribute to sort by and fit in
    one page, so they are requested whole.
    """
    k = key()
    dest = cache_dir()
    base = WFS.format(key=k)
    sortable = layer_id in (50237, 50063, 52231, 50285, 50333, 50103, 50914, 52268, 52302)
    hits = _hits(base, layer_id, dest, force=force)
    files = []
    for i, start in enumerate(range(0, max(hits, 1), PAGE_SIZE)):
        url = (f"{base}?service=WFS&version=2.0.0&request=GetFeature&typeNames=layer-{layer_id}"
               f"&outputFormat=application/json&SRSNAME=EPSG:4326&count={PAGE_SIZE}&startIndex={start}")
        if sortable:
            url += "&SORTBY=t50_fid"
        files.append(_download(url, dest / f"layer-{layer_id}_{i:03d}.json", force=force, key=k))
    return files


def _hits(base: str, layer_id: int, dest: Path, *, force: bool) -> int:
    import re
    f = _download(f"{base}?service=WFS&version=2.0.0&request=GetFeature&typeNames=layer-{layer_id}&resultType=hits",
                  dest / f"layer-{layer_id}_hits.xml", force=force, key=key())
    m = re.search(r'numberMatched="(\d+)"', f.read_text())
    if not m:
        raise SystemExit(f"layer {layer_id}: no numberMatched in the hits response")
    return int(m.group(1))


def _download(url: str, dest: Path, *, force: bool, key: str) -> Path:
    """ac.download, with the key hidden from any error it raises."""
    try:
        return ac.download(url, dest, force=force)
    except SystemExit as exc:
        raise SystemExit(str(exc).replace(key, "<key>")) from None


def load(layer_ids: list[int], *, force: bool = False) -> gpd.GeoDataFrame:
    """Read the given layers into one frame in EPSG:4326.

    Adds `source_layer_id`, `source_layer_title`, `territory`, `map_scale` and
    `object_class` from LAYERS, `layer_published` from the layer's catalogue
    record, and `record_key`, which is unique across
    layers: `<layer id>:<t50_fid>`, or `<layer id>:r<n>` for the territory
    layers that publish no identifier.
    """
    frames = []
    for lid in layer_ids:
        title, territory, scale, klass = LAYERS[lid]
        rows = []
        for path in fetch(lid, force=force):
            rows += json.loads(path.read_text())["features"]
        g = gpd.GeoDataFrame.from_features(rows, crs="EPSG:4326") if rows else gpd.GeoDataFrame()
        if g.empty:
            raise SystemExit(f"layer {lid}: no features")
        g["source_layer_id"] = lid
        g["source_layer_title"] = title
        g["territory"] = territory
        g["map_scale"] = scale
        g["object_class"] = klass
        fid = g["t50_fid"] if "t50_fid" in g.columns else pd.Series([None] * len(g), index=g.index)
        g["record_key"] = [f"{lid}:{int(v)}" if pd.notna(v) else f"{lid}:r{n}" for n, v in enumerate(fid)]
        meta = layer_meta(lid, force=force)
        g["layer_published"] = meta["published"]
        if meta["features"] is not None and meta["features"] != len(g):
            raise SystemExit(f"layer {lid}: read {len(g)} features, LINZ reports {meta['features']}")
        if "t50_fid" not in g.columns:
            g["t50_fid"] = pd.array([None] * len(g), dtype="Int64")
        else:
            g["t50_fid"] = g["t50_fid"].astype("Int64")
        frames.append(g)
    out = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs="EPSG:4326")
    if out.record_key.duplicated().any():
        raise SystemExit("record_key is not unique: the crosswalk needs a unique key")
    return out


def layer_meta(layer_id: int, *, force: bool = False) -> dict:
    """The layer's public catalogue record. No key: this endpoint is open.

    Used for the publication date the docs quote and for the publisher's own
    feature count, which `load` checks the downloaded rows against.
    """
    f = _download(API_LAYER.format(id=layer_id), cache_dir() / f"meta-{layer_id}.json",
                  force=force, key="never-sent")
    d = json.loads(f.read_text())
    data = d.get("data") or {}
    return {"title": d.get("title"), "published": (d.get("published_at") or "")[:10],
            "features": data.get("feature_count"), "crs": data.get("crs"),
            "license": ((d.get("license") or {}).get("title"))}
