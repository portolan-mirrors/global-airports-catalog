"""Shared paths, provenance, links and STAC writing for every collection.

Every builder under tools/collections/ imports from here, so the facts that
must agree across the catalog (host provider, navigation links, checksum
format, the README skeleton) have one home. Edit them here, never in a
generated collection.json or README.md.

Unlike a single-publisher mirror, this catalog mixes sources with different
producers and different licenses (public domain, ODbL, CC BY, national open
licences). Every per-source fact (producer, license, attribution, citation,
source page) lives in tools/sources.json, keyed by collection id, and is read
from there by write_collection() and write_readme().
"""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
SOURCES = ROOT / "sources"
PUBLISH = ROOT / "staging" / "publish"
TMP = ROOT / "staging" / "tmp"
CATALOG = ROOT / "catalog"
REGISTRY = TOOLS / "sources.json"
BIN = Path(sys.executable).parent

# --- Where things live -----------------------------------------------------
# The repository and bucket follow the portolan-mirrors convention used by the
# sibling catalogs (global-energy-monitor-catalog, geoboundaries-catalog).
# Both exist and the catalog is published: data goes up with
# tools/upload_data.py --confirm, metadata with tools/publish.py --confirm or
# on merge to main.
REPO = "https://github.com/portolan-mirrors/global-airports-catalog"
PUBLIC_BASE = "https://data.source.coop/portolan-mirrors/global-airports-catalog"
HOSTING_PAGE = "https://source.coop/portolan-mirrors/global-airports-catalog"
BROWSER = "https://browser.portolan-sdi.org/#/external/"
ROOT_TITLE = "Global airports and airstrips"

PORTOLAN_SCHEMA = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
TABLE_EXT = "https://stac-extensions.github.io/table/v1.2.0/schema.json"
FILE_EXT = "https://stac-extensions.github.io/file/v2.1.0/schema.json"
WEB_MAP_LINKS_EXT = "https://stac-extensions.github.io/web-map-links/v1.3.0/schema.json"
STYLE_TYPE = "application/vnd.mapbox.style+json"
GLYPHS = "https://protomaps.github.io/basemaps-assets/fonts/{fontstack}/{range}.pbf"

HOST_PROVIDER = {
    "name": "Portolan Mirrors",
    "description": (
        "Republishes open airport and aerodrome data as cloud-native GeoParquet "
        "and PMTiles with documentation, map styles and cross-source "
        "crosswalks. Converts formats, builds geometry from each source's own "
        "coordinates and renames columns to snake_case; derived columns are "
        "marked 'Derived.' in their descriptions."
    ),
    "roles": ["processor", "host"],
    "url": REPO,
}


# --- Small helpers -----------------------------------------------------------
def log(cid: str, msg: str) -> None:
    print(f"[{cid}] {msg}", flush=True)


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def checksum(path: Path) -> str:
    """file:checksum as a sha2-256 multihash, hex encoded."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return "1220" + h.hexdigest()


def snake(name: str) -> str:
    s = name.strip().lower()
    s = s.replace("%", "pct").replace("&", "and").replace("/", " ")
    s = re.sub(r"\(([^)]*)\)", r" \1 ", s)
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return re.sub(r"_+", "_", s)


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if p.returncode != 0:
        raise SystemExit(f"command failed ({p.returncode}): {' '.join(map(str, cmd))[:400]}\n{p.stderr[-3000:]}")
    return p


def download(url: str, dest: Path, *, force: bool = False, timeout: int = 600) -> Path:
    """Fetch url to dest with curl (follows redirects). Skips when present."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest
    part = dest.with_suffix(dest.suffix + ".part")
    run(["curl", "-sSfL", "--retry", "3", "-m", str(timeout), "-A",
         "portolan-mirrors-global-airports (+https://github.com/portolan-mirrors/global-airports-catalog)",
         "-o", part, url])
    part.rename(dest)
    return dest


# --- Registry ------------------------------------------------------------------
def registry() -> dict[str, Any]:
    """tools/sources.json plus one file per source under tools/sources.d/.

    sources.d/<name>.json holds {"collections": [...], "assessed_sources": [...]}
    (either key optional), so builders written in parallel never edit the
    same file. Collections are ordered by sources.json first, then file name.
    """
    reg = json.loads(REGISTRY.read_text())
    reg.setdefault("assessed_sources", [])
    for extra in sorted((TOOLS / "sources.d").glob("*.json")):
        d = json.loads(extra.read_text())
        reg["collections"] += d.get("collections", [])
        reg["assessed_sources"] += d.get("assessed_sources", [])
    return reg


def entry(collection_id: str) -> dict[str, Any]:
    for t in registry()["collections"]:
        if t["id"] == collection_id:
            return t
    raise KeyError(collection_id)


def groups() -> list[dict[str, Any]]:
    return registry()["groups"]


def group(slug_or_collection_id: str) -> dict[str, Any]:
    reg = registry()
    for g in reg["groups"]:
        if g["slug"] == slug_or_collection_id:
            return g
    for t in reg["collections"]:
        if t["id"] == slug_or_collection_id:
            return group(t["group"]) if t.get("group") else None
    raise KeyError(slug_or_collection_id)


def coll_path(collection_id: str) -> str:
    """Published path of a collection, which is also its STAC id.

    `<group>/<id>` for a collection in a group subcatalog. A registry entry with no
    `group` sits directly under the root catalog, and its path is its id. The catalog
    holds one of those: the collection the root features as the one global list. The
    root can hold it as a `child`, which the Portolan spec requires of a structural
    link (rashid `PTL-LNK-006`), and its own `license` states the terms the group
    subcatalogs otherwise signal by position.
    """
    g = entry(collection_id).get("group")
    return f"{g}/{collection_id}" if g else collection_id


def catalog_dir(collection_id: str) -> Path:
    return CATALOG / coll_path(collection_id)


def publish_dir(collection_id: str) -> Path:
    return PUBLISH / coll_path(collection_id)


def tmp_dir(collection_id: str) -> Path:
    d = TMP / collection_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def source_dir(collection_id: str) -> Path:
    d = SOURCES / entry(collection_id).get("source_cache", collection_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def coll_url(collection_id: str) -> str:
    return f"{PUBLIC_BASE}/{coll_path(collection_id)}"


def json_url(rel: str) -> str:
    return f"{PUBLIC_BASE}/{rel}"


def browser_url(rel: str) -> str:
    return BROWSER + json_url(rel).removeprefix("https://")


def icon_link(up: str, name: str, title: str) -> dict[str, Any]:
    return {"rel": "icon", "href": f"{up}_assets/icons/{name}.png",
            "type": "image/png", "title": title}


def navigation_links(rel_json: str, title: str) -> list[dict]:
    return [
        {"rel": "alternate", "href": browser_url(rel_json), "type": "text/html",
         "title": f"{title} in the Portolan data browser"},
        {"rel": "vcs", "href": REPO, "type": "text/html", "title": "Source repository"},
        {"rel": "issues", "href": f"{REPO}/issues", "type": "text/html",
         "title": "Issue tracker"},
        {"rel": "about", "href": HOSTING_PAGE, "type": "text/html",
         "title": "Hosting page on Source Cooperative"},
    ]


def nav_markdown(rel_json: str) -> str:
    return (
        f"[Open in data browser]({browser_url(rel_json)}) · "
        f"[Source repository]({REPO}) · "
        f"[Report a problem]({REPO}/issues) · "
        f"[Hosting repository]({HOSTING_PAGE})"
    )


# --- PMTiles -----------------------------------------------------------------
def pmtiles_layers(path: Path) -> dict[str, list[str]]:
    """Vector layer name -> attribute names, read from a PMTiles v3 header."""
    with path.open("rb") as fh:
        header = fh.read(127)
        if header[:7] != b"PMTiles":
            raise ValueError(f"{path} is not PMTiles v3")
        meta_off, meta_len = struct.unpack("<QQ", header[24:40])
        compression = header[97]
        fh.seek(meta_off)
        raw = fh.read(meta_len)
    if compression == 2:
        raw = gzip.decompress(raw)
    meta = json.loads(raw)
    return {layer["id"]: sorted(layer.get("fields", {}).keys())
            for layer in meta.get("vector_layers", [])}


def geometry_kinds(parquet: Path) -> set[str]:
    """{'point'}, {'line'}, {'polygon'} or a mix, from the GeoParquet `geo` metadata.

    gpio writes `geometry_types` on every file this catalog publishes. A file without it
    returns an empty set, and the caller then adds no geometry-specific tiling flag.
    """
    import pyarrow.parquet as pq

    md = pq.read_schema(parquet).metadata or {}
    geo = json.loads(md.get(b"geo", b"{}") or b"{}")
    col = (geo.get("columns") or {}).get(geo.get("primary_column", "geometry"), {})
    out = set()
    for g in col.get("geometry_types") or []:
        g = g.lower()
        if "point" in g:
            out.add("point")
        elif "linestring" in g:
            out.add("line")
        elif "polygon" in g:
            out.add("polygon")
    return out


# Tiling defaults, by what the file holds. tylertoo thins coarse zooms twice over: a
# per-level density budget, and a cell-winner grid. Both are meant for basemap layers that
# must stay legible under labels. A catalog layer is read on its own, and a reader opening
# the world view wants to see where the data is, so this catalog thins only as far as the
# per-tile byte budget demands.
#
# - Points: turn the density budget off and shrink the thinning cell. On
#   `ourairports/airports` this takes the z0 tile from 256 of 83,000 points to about
#   10,700, and z2 to about 52,000, inside tylertoo's default 500 KiB compressed-tile cap.
# - Polygons: an airfield is a few hundred metres across, which is far below one pixel at
#   z0 (about 39 km). Such a polygon collapses to nothing and its level is dropped, so the
#   collection shows an empty map until z3 or z4. `--collapse` draws it as a point instead
#   at those zooms, and `eunat.poly_layers` gives every style the circle layer that draws
#   it. The polygons themselves return as soon as a level can hold them.
# - Lines: left alone. A 2 km runway is also sub-pixel at z0, but tylertoo has no
#   line-to-point collapse, and lowering --line-visibility moves z0 from 1 line to 7.
# Each entry gives the flags to add, and the flags that mean the builder decides this itself.
# `derived/airport-access` is the one collection that opts out: it is a continuous H3 coverage,
# it already passes `--coverage-fill --no-collapse`, and it holds 2,566 cells in the z0 tile.
TILING_DEFAULTS = {
    "point": {
        "flags": ["--no-density-drop", "--point-thinning", "1"],
        "overrides": ("--no-density-drop", "--point-thinning", "--drop-rate", "--verbatim"),
    },
    "polygon": {
        "flags": ["--collapse", "--polygon-visibility", "0"],
        "overrides": ("--collapse", "--no-collapse", "--collapse-square", "--polygon-visibility",
                      "--representation", "--coverage-fill", "--verbatim"),
    },
}


def tylertoo(parquet: Path, pmtiles: Path, *, layer: str, name: str, description: str,
             attribution: str, include: list[str], extra: list[str] | None = None,
             max_zoom: str = "auto:12", memory: str = "1500MB") -> dict:
    """Tile one GeoParquet into PMTiles with tylertoo; returns stats + the command shown in docs."""
    spill = parquet.parent.parent / "spill"
    spill = TMP / "spill"
    spill.mkdir(parents=True, exist_ok=True)
    cmd = [BIN / "tylertoo", "tiles", parquet, pmtiles, "--layer-name", layer,
           "--max-zoom", max_zoom, "--name", name, "--description", description,
           "--attribution", attribution, "--spill-dir", spill, "--memory-limit", memory, "-f"]
    extra = list(extra or [])
    kinds = geometry_kinds(parquet)
    for kind, spec in TILING_DEFAULTS.items():
        if kind in kinds and not any(f in extra for f in spec["overrides"]):
            cmd += spec["flags"]
    cmd += extra
    for p in include:
        cmd += ["--include-property", p]
    run(cmd)
    stats = json.loads(run([BIN / "tylertoo", "stats", "--json", pmtiles]).stdout)
    zooms = [z["z"] for z in stats["per_zoom"]]
    by = {z["z"]: z for z in stats["per_zoom"]}
    shown = " ".join(str(c) if " " not in str(c) else f'"{c}"' for c in cmd)
    shown = (shown.replace(str(parquet), parquet.name).replace(str(pmtiles), pmtiles.name)
             .replace(str(BIN) + "/", "").replace(str(spill), "<tmp dir>"))
    return {"zmin": min(zooms), "zmax": max(zooms), "command": shown,
            "z0_bytes": by[min(zooms)]["max_bytes"],
            "max_tile_bytes": max(z["max_bytes"] for z in stats["per_zoom"])}


def gpio_sort(unsorted: Path, out: Path, row_group_size: int = 16384) -> str:
    """Hilbert-sort, add the 1.1 bbox covering column, zstd. Returns gpio check summary.

    Row groups of ~10k rows let a reader skip most of a file on a bbox filter.
    """
    run([BIN / "gpio", "sort", "hilbert", "--add-bbox", "--geoparquet-version", "1.1",
         "--compression", "zstd", "--row-group-size", str(row_group_size), "--overwrite", unsorted, out])
    chk = subprocess.run([str(BIN / "gpio"), "check", "all", str(out)], capture_output=True, text=True)
    return " | ".join(line.strip() for line in chk.stdout.splitlines() if line.strip())[:600]


# --- Styles ------------------------------------------------------------------
def _luminance(hex_colour: str) -> float | None:
    if not (isinstance(hex_colour, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", hex_colour)):
        return None
    r, g, b = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(colour):
    lum = _luminance(colour)
    if lum is None:
        return "rgba(20,20,20,0.55)"
    return "rgba(20,20,20,0.6)" if lum > 0.18 else "rgba(255,255,255,0.85)"


def _mirror(expr):
    if isinstance(expr, str):
        return _contrast(expr)
    if not isinstance(expr, list) or not expr:
        return "rgba(20,20,20,0.55)"
    if expr[0] == "match":
        out = ["match", expr[1]]
        pairs = expr[2:-1]
        for i in range(0, len(pairs), 2):
            out += [pairs[i], _mirror(pairs[i + 1])]
        return out + [_mirror(expr[-1])]
    if expr[0] == "step":
        out = ["step", expr[1], _mirror(expr[2])]
        for i in range(3, len(expr) - 1, 2):
            out += [expr[i], _mirror(expr[i + 1])]
        return out
    return "rgba(20,20,20,0.55)"


def polish_styles(coll_dir: Path) -> None:
    """Give every match/step-coloured circle layer a per-class contrast stroke.

    Keeps pale and dark palette ends visible on light and dark basemaps.
    Idempotent; runs inside write_collection before style checksums.
    """
    for path in sorted((coll_dir / "styles").glob("*.json")):
        style = json.loads(path.read_text())
        changed = False
        for layer in style.get("layers", []):
            if layer.get("type") != "circle":
                continue
            paint = layer.setdefault("paint", {})
            colour = paint.get("circle-color")
            if not (isinstance(colour, list) and colour and colour[0] in ("match", "step")):
                continue
            if layer.get("metadata", {}).get("keep-stroke"):
                continue
            stroke = _mirror(colour)
            if paint.get("circle-stroke-color") != stroke:
                paint["circle-stroke-color"] = stroke
                changed = True
            width = ["interpolate", ["linear"], ["zoom"], 0, 0.3, 6, 0.5, 10, 0.9, 14, 1.2]
            if paint.get("circle-stroke-width") != width:
                paint["circle-stroke-width"] = width
                changed = True
            paint.pop("circle-stroke-opacity", None)
        if changed:
            path.write_text(json.dumps(style, indent=2, ensure_ascii=False) + "\n")


def match(field, pairs, fallback="#d9d9d9"):
    expr = ["match", ["get", field]]
    for k, v in pairs:
        expr += [k, v]
    return expr + [fallback]


def step(field, base, edges):
    expr = ["step", ["get", field], base]
    for edge, col in edges:
        expr += [edge, col]
    return expr


def style_doc(collection_id: str, pmtiles_name: str, name: str, layers: list[dict],
              attribution: str, labels: bool = False, source_id: str | None = None) -> dict:
    sid = source_id or collection_id
    s = {
        "version": 8,
        "name": name,
        "metadata": {"portolan:collection": coll_path(collection_id)},
        "sources": {sid: {"type": "vector", "url": f"pmtiles://../{pmtiles_name}",
                          "attribution": attribution}},
        "layers": layers,
    }
    if labels:
        s["glyphs"] = GLYPHS
    return s


def write_style_files(coll_dir: Path, styles: dict[str, dict]) -> None:
    sd = coll_dir / "styles"
    sd.mkdir(parents=True, exist_ok=True)
    for old in sd.glob("*.json"):
        if old.name not in styles:
            old.unlink()
    for fn, doc in styles.items():
        (sd / fn).write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")


def style_asset(coll_dir: Path, filename: str, title: str, default: bool, description: str) -> dict:
    path = coll_dir / "styles" / filename
    return {
        "href": f"./styles/{filename}",
        "type": STYLE_TYPE,
        "title": title,
        "description": description,
        "roles": ["style", "default"] if default else ["style"],
        "file:size": path.stat().st_size,
        "file:checksum": checksum(path),
    }


# --- Providers and licensing from the registry -----------------------------------
def providers(collection_id: str) -> list[dict]:
    t = entry(collection_id)
    return [*t["providers"], HOST_PROVIDER]


def license_link(collection_id: str) -> dict:
    t = entry(collection_id)
    return {"rel": "license", "href": t["license_url"], "type": "text/html",
            "title": t["license_title"]}


# --- Collection writer -------------------------------------------------------------
def data_asset(path: Path, title: str, *, row_count: int | None, description: str | None = None,
               primary_geometry: str | None = "geometry", key: str = "data") -> tuple[str, dict]:
    a = {
        "href": f"./{path.name}",
        "type": "application/vnd.apache.parquet",
        "title": title,
        "roles": ["data"],
        "file:size": path.stat().st_size,
        "file:checksum": checksum(path),
    }
    if description:
        a["description"] = description
    if primary_geometry:
        a["table:primary_geometry"] = primary_geometry
    if row_count is not None:
        a["table:row_count"] = row_count
    return key, a


def write_collection(
    *,
    collection_id: str,
    title: str,
    description: str,
    keywords: list[str],
    bbox: list[float],
    temporal: tuple[str, str | None],
    row_count: int,
    columns: list[dict],
    data_path: Path,
    data_title: str,
    pmtiles_path: Path | None,
    pmtiles_title: str | None,
    styles: list[dict],
    extra_assets: dict | None = None,
    extra_links: list[dict] | None = None,
    primary_geometry: str | None = "geometry",
    extra_fields: dict | None = None,
) -> dict:
    """Write catalog/<group>/<id>/collection.json and return it.

    `styles`: list of {"file", "title", "description", "default"}; the style
    JSON files must already exist under the collection's styles/ directory.
    `temporal`: (start, end) ISO datetimes; end None = open.
    The source page (`via`), license, providers and attribution come from
    tools/sources.json.
    """
    t = entry(collection_id)
    cpath = coll_path(collection_id)
    g = group(collection_id)
    coll_dir = CATALOG / cpath
    coll_dir.mkdir(parents=True, exist_ok=True)
    rel = f"{cpath}/collection.json"
    up = "../" * (cpath.count("/") + 1)

    assets: dict[str, Any] = {}
    k, a = data_asset(data_path, data_title, row_count=row_count, primary_geometry=primary_geometry)
    assets[k] = a
    layers: dict[str, list[str]] = {}
    if pmtiles_path is not None:
        layers = pmtiles_layers(pmtiles_path)
        assets["pmtiles"] = {
            "href": f"./{pmtiles_path.name}",
            "type": "application/vnd.pmtiles",
            "title": pmtiles_title,
            "roles": ["visual"],
            "file:size": pmtiles_path.stat().st_size,
            "file:checksum": checksum(pmtiles_path),
            "pmtiles:layers": list(layers),
        }
    if styles:
        if sum(bool(s["default"]) for s in styles) != 1:
            raise ValueError("exactly one style must be the default")
        polish_styles(coll_dir)
        for s in styles:
            assets["style-" + Path(s["file"]).stem] = style_asset(
                coll_dir, s["file"], s["title"], s["default"], s["description"])
    thumb = coll_dir / "thumbnail.png"
    if thumb.exists():
        assets["thumbnail"] = {
            "href": "./thumbnail.png", "type": "image/png",
            "title": "Thumbnail rendered from the default style",
            "roles": ["thumbnail"],
            "file:size": thumb.stat().st_size, "file:checksum": checksum(thumb),
        }
    for src in t.get("source_assets", []):
        assets[src["key"]] = {
            "href": src["href"], "type": src["type"], "title": src["title"],
            "roles": src.get("roles", ["source"]),
            **({"description": src["description"]} if src.get("description") else {}),
        }
    if extra_assets:
        assets.update(extra_assets)

    links = [
        {"rel": "root", "href": f"{up}catalog.json", "type": "application/json", "title": ROOT_TITLE},
        {"rel": "parent", "href": "../catalog.json", "type": "application/json",
         "title": g["title"] if g else ROOT_TITLE},
        {"rel": "self", "href": json_url(rel), "type": "application/json", "title": title},
        icon_link(up, collection_id, f"{title} icon"),
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": "Collection README"},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": "Collection agent guide"},
        {"rel": "via", "href": t["source_page"], "type": "text/html",
         "title": f"{t['source_name']} (original source)"},
        license_link(collection_id),
    ]
    for extra in t.get("links", []):
        links.append(extra)
    if pmtiles_path is not None:
        links.append({"rel": "pmtiles", "href": f"./{pmtiles_path.name}",
                      "type": "application/vnd.pmtiles", "title": pmtiles_title,
                      "pmtiles:layers": list(layers)})
    links += navigation_links(rel, title)
    if extra_links:
        links.extend(extra_links)

    coll: dict[str, Any] = {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": [PORTOLAN_SCHEMA, TABLE_EXT, FILE_EXT, WEB_MAP_LINKS_EXT],
        "id": cpath,
        "title": title,
        "description": description,
        "license": t["license"],
        "keywords": keywords,
        "providers": providers(collection_id),
        "attribution": t["attribution"],
        "extent": {
            "spatial": {"bbox": [[round(v, 6) for v in bbox]]},
            "temporal": {"interval": [[temporal[0], temporal[1]]]},
        },
        "updated": now_iso(),
        "table:row_count": row_count,
        "table:columns": columns,
        "assets": assets,
        "links": links,
    }
    if primary_geometry:
        coll["table:primary_geometry"] = primary_geometry
    if t.get("release"):
        coll["airports:source_release"] = t["release"]
    if extra_fields:
        coll.update(extra_fields)
    (coll_dir / "collection.json").write_text(json.dumps(coll, indent=2, ensure_ascii=False) + "\n")
    return coll


def citation(collection_id: str) -> str:
    t = entry(collection_id)
    return t.get("citation") or f"{t['source_name']}."


def write_readme(collection_id: str, body_markdown: str) -> None:
    """README.md = generated header + builder-supplied body + provenance footer.

    The builder owns the body. Never edit README.md by hand; edit the builder.
    """
    t = entry(collection_id)
    cpath = coll_path(collection_id)
    coll = json.loads((CATALOG / cpath / "collection.json").read_text())
    rel = f"{cpath}/collection.json"
    a = coll["assets"]

    def size(b):
        return f"{b / 1e6:.1f} MB"

    files = []
    for key, v in a.items():
        if "data" in v.get("roles", []) or key == "pmtiles":
            kind = "GeoParquet" if v["type"].endswith("parquet") else "PMTiles"
            name = Path(v["href"]).name
            files.append(f"| {kind} | [`{name}`]({PUBLIC_BASE}/{cpath}/{name}) | {size(v['file:size'])} |")
    styles = [v for k, v in a.items() if k.startswith("style-")]
    style_rows = "\n".join(
        f"| {s['title']}{' (default)' if 'default' in s['roles'] else ''} | {s['description']} |"
        for s in styles)
    style_block = f"""## Map styles

| Style | What it shows |
|---|---|
{style_rows}
""" if styles else ""
    sources_rows = "\n".join(
        f"- [{s['title']}]({s['href']})" for s in t.get("source_assets", []))
    text = f"""# {coll['title']}

{nav_markdown(rel)}

{body_markdown.strip()}

## Files

| Asset | File | Size |
|---|---|---|
{chr(10).join(files)}

Row count: {coll['table:row_count']:,} (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

{style_block}
## Source and license

Producer: {', '.join(f"[{p['name']}]({p['url']})" for p in t['providers'] if 'producer' in p['roles'])}.
Original source: [{t['source_name']}]({t['source_page']}).
{('Original files:' + chr(10) + chr(10) + sources_rows + chr(10)) if sources_rows else ''}
Mirrored release: **{t.get('release', 'see collection.json `updated`')}**.

License: [{t['license_title']}]({t['license_url']}). {t.get('license_note', '')}

Attribution: *{t['attribution']}*

Cite as: *{citation(collection_id)}*

{t.get('changes_note', 'Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.')}
The producer does not endorse this mirror.
"""
    (CATALOG / cpath / "README.md").write_text(re.sub(r"\n{3,}", "\n\n", text))
