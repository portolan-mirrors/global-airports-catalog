"""Shared helpers for the Americas/Oceania national builders.

Used by build_ar-anac-airports.py, build_ca-bc-airports.py and
build_au-wa-airstrips.py. Kept apart from tools/aircommon.py (owned by the
catalog maintainer) so that the three builders can share the OurAirports join
and the build sequence without editing common code.

Nothing here knows a source's facts; those live in each builder and cite the
research dossier docs/research/national-americas-oceania.md.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import oacommon as oa  # noqa: E402
from aircommon import (  # noqa: E402
    BIN, browser_url, catalog_dir, coll_path, gpio_sort, publish_dir, run, tmp_dir,
    write_collection, write_readme,
)

STOP = {"airport", "airstrip", "aerodrome", "airfield", "field", "station", "strip", "heliport", "helipad",
        "aeropuerto", "aerodromo", "helipuerto", "de", "del", "la", "el", "los", "las", "y", "the", "of",
        "and", "landing", "community", "regional", "international", "national", "base", "raaf", "airpark",
        "water", "seaplane", "mine", "camp", "mission", "shire", "private", "hospital"}


def tokens(name: str | None) -> set[str]:
    if not name:
        return set()
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return {t for t in re.findall(r"[a-z0-9]+", s) if t not in STOP and len(t) > 1}


def oa_match(con, src, *, country: str, code_rungs: list[tuple[str, str, str]],
             radius_km: float, name_radius_km: float | None = None, name_col: str = "name"):
    """Match source rows to OurAirports rows of one country.

    `src` is a DuckDB table with columns sid, lon, lat, the code columns named
    in `code_rungs` and `name_col`. `code_rungs` is an ordered list of
    (source column, OurAirports column, method label). Null and empty keys are
    dropped before joining (pandas and SQL would otherwise pair NULL with NULL).

    Order: each code rung in turn; then the nearest still-unclaimed
    OurAirports point within `radius_km`; then, if `name_radius_km` is given,
    the nearest unclaimed point within that larger radius whose name shares a
    significant word with the source name. A spatial match never takes an
    OurAirports row that another row claimed by code, and each OurAirports row
    is claimed by at most one spatial match.

    Returns a DataFrame: sid, ourairports_id, ourairports_ident, ourairports_match,
    ourairports_distance_km (NULL where the source row has no geometry).
    """
    import pandas as pd

    con.execute(f"""CREATE OR REPLACE TEMP TABLE oa_c AS
        SELECT id, ident, name, gps_code, icao_code, iata_code, local_code,
               longitude_deg AS lon, latitude_deg AS lat
        FROM airports_raw WHERE iso_country = '{country}'""")
    cands = []
    for i, (scol, ocol, label) in enumerate(code_rungs):
        cands.append(con.execute(f"""
            SELECT s.sid, o.id AS oid, '{label}' AS method, {i} AS rk,
                   CASE WHEN s.lon IS NULL THEN NULL ELSE
                     ST_Distance_Sphere(ST_Point(s.lat, s.lon), ST_Point(o.lat, o.lon)) / 1000 END AS d
            FROM {src} s JOIN oa_c o ON s.{scol} = o.{ocol}
            WHERE s.{scol} IS NOT NULL AND s.{scol} <> '' AND o.{ocol} IS NOT NULL""").df())
    code = pd.concat(cands, ignore_index=True) if cands else pd.DataFrame(columns=["sid", "oid", "method", "rk", "d"])
    code = code.sort_values(["rk", "d"], na_position="last")
    out, used_s, used_o = {}, set(), set()
    for r in code.itertuples():
        if r.sid in used_s:
            continue
        out[r.sid] = (r.oid, r.method, r.d)
        used_s.add(r.sid)
        used_o.add(r.oid)

    big = max(radius_km, name_radius_km or 0)
    sp = con.execute(f"""
        SELECT s.sid, o.id AS oid, s.{name_col} AS sname, o.name AS oname,
               ST_Distance_Sphere(ST_Point(s.lat, s.lon), ST_Point(o.lat, o.lon)) / 1000 AS d
        FROM {src} s JOIN oa_c o
          ON abs(s.lat - o.lat) < {big / 100 + 0.01} AND abs(s.lon - o.lon) < {big / 60 + 0.02}
        WHERE s.lon IS NOT NULL""").df()
    sp = sp[sp.d <= big].sort_values("d")
    for r in sp.itertuples():
        if r.sid in used_s or r.oid in used_o:
            continue
        if r.d <= radius_km:
            method = f"nearest within {radius_km:g} km"
        elif name_radius_km and r.d <= name_radius_km and tokens(r.sname) & tokens(r.oname):
            method = f"nearest within {name_radius_km:g} km with a shared name word"
        else:
            continue
        out[r.sid] = (r.oid, method, r.d)
        used_s.add(r.sid)
        used_o.add(r.oid)

    idents = dict(con.execute("SELECT id, ident FROM oa_c").fetchall())
    rows = [(sid, oid, idents[oid], m, None if d is None or d != d else round(float(d), 3))
            for sid, (oid, m, d) in out.items()]
    return pd.DataFrame(rows, columns=["sid", "ourairports_id", "ourairports_ident",
                                       "ourairports_match", "ourairports_distance_km"])


OA_COLUMNS = [
    ("ourairports_id", "int64", "Derived. `id` of the matching row in the OurAirports airports collection, or null. Rule in this collection's README and AGENTS.md; join with `airports.id` in [ourairports/airports](../../ourairports/airports/README.md)."),
    ("ourairports_ident", "string", "Derived. `ident` of the matching OurAirports row (its URL key), or null."),
    ("ourairports_match", "string", "Derived. How the OurAirports row was found: the code pair that agreed, or the distance rule. Null where there is no match."),
    ("ourairports_status", "string", "Derived. 'in OurAirports' where `ourairports_id` is set, otherwise 'not in OurAirports' (no code agreed and no point lay within the distance rule). Used by the OurAirports coverage style."),
    ("ourairports_distance_km", "float64", "Derived. Great-circle distance in kilometres between this row's point and the matched OurAirports point. Large values on a code match point to a coordinate error on one side."),
]

GEOM_COLUMNS = [
    {"name": "bbox", "type": "struct", "description": "Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax); for a point it repeats the coordinates."},
]


def to_parquet(con, sql: str, out: Path, tmp: Path, log) -> int:
    """COPY a query to an unsorted parquet, then Hilbert-sort it into `out`."""
    out.parent.mkdir(parents=True, exist_ok=True)
    unsorted = tmp / "unsorted.parquet"
    con.execute(f"COPY ({sql}) TO '{unsorted.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    log("gpio check: " + gpio_sort(unsorted, out))
    unsorted.unlink()
    return con.execute(f"SELECT count(*) FROM '{out.as_posix()}'").fetchone()[0]


def pct(a, b) -> str:
    return f"{100 * a / b:.1f}%" if b else "n/a"


def md_table(rows, head=("Value", "Rows")) -> str:
    out = [f"| {head[0]} | {head[1]} |", "|---|---:|"]
    out += [f"| {k} | {v:,} |" for k, v in rows]
    return "\n".join(out)


def thumbnail(ID: str, window: str, size: float) -> None:
    """Run tools/thumbnail.py in-process with geopandas' latitude aspect switched off.

    geopandas sets the axes aspect to 1/cos(mean latitude) of the points; thumbnail.py then fixes the
    window to 3:2 in degrees, so at BC's latitude the drawing shrinks to a narrow box and the sides
    stay the ocean colour over what should be land. Plain longitude/latitude fills the frame.
    """
    import importlib.util
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.axes import _base
    spec = importlib.util.spec_from_file_location("thumbnail_tool", ROOT / "tools" / "thumbnail.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    orig, argv = _base._AxesBase.set_aspect, sys.argv
    _base._AxesBase.set_aspect = lambda self, *a, **k: None
    sys.argv = ["thumbnail.py", coll_path(ID), "--size", str(size), f"--window={window}"]
    try:
        mod.main()
    finally:
        _base._AxesBase.set_aspect, sys.argv = orig, argv


def finish(ID: str, *, title: str, description: str, keywords: list[str], bbox, temporal, n: int,
           columns: list[dict], parquet: Path, pmtiles: Path, data_title: str, pmtiles_title: str,
           styles: list[dict], readme: str, agents: str, window: str, point_size: float, log,
           extra_fields: dict | None = None) -> None:
    """Write collection.json twice (so the thumbnail's checksum lands), README and AGENTS.md."""
    cdir = catalog_dir(ID)
    for attempt in range(2):
        write_collection(collection_id=ID, title=title, description=description, keywords=keywords,
                         bbox=bbox, temporal=temporal, row_count=n, columns=columns, data_path=parquet,
                         data_title=data_title, pmtiles_path=pmtiles, pmtiles_title=pmtiles_title,
                         styles=styles, extra_fields=extra_fields)
        if attempt == 0:
            thumbnail(ID, window, point_size)
    write_readme(ID, readme)
    (cdir / "AGENTS.md").write_text(agents)
    log(f"done: {browser_url(coll_path(ID) + '/collection.json')}")
