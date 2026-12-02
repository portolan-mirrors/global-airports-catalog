"""Match records from a reference source (Natural Earth, Wikidata, traffic tables) to OurAirports.

Used by the `reference` group builders (build_natural-earth-airports.py,
build_wikidata-airports.py, build_passenger-traffic.py). The rules follow
docs/research/identifiers-traffic.md section 6.2:

1. A code or identity link is a *candidate*. Candidate rules, in order of
   preference (the order is the `RULES` list below).
2. A candidate is *accepted* only after a distance gate, where the source has a
   coordinate: <= 5 km is `high`; 5-20 km is `medium` if the normalised names
   have Jaro-Winkler similarity >= 0.70; anything farther or less similar is
   rejected (the dossier calls these the review queue). Where the source has no
   coordinate the candidate is accepted as `unchecked`.
3. Among the accepted candidates for one source record the winner is the OurAirports
   row on which most rules agree, then the best confidence, then the best rule,
   then the nearest, then the one that is not `closed`.
4. Records with no accepted candidate try the spatial and name fallback: the
   nearest OurAirports row of a compatible family (airport, heliport, seaplane
   base) within 500 m with similarity >= 0.85, or within 1 km with similarity
   >= 0.90. The dossier proposes these thresholds from one snapshot; they are
   not validated against labelled pairs.

DuckDB spatial's ST_Distance_Sphere takes (lat, lon); nothing here uses it. The
distance is a haversine on the stored (lon, lat) pairs.
"""
from __future__ import annotations

RULES = [
    ("icao_code", "source ICAO = OurAirports icao_code"),
    ("ident", "source ICAO = OurAirports ident"),
    ("gps_code", "source ICAO = OurAirports gps_code"),
    ("local_code", "source FAA LID = OurAirports local_code"),
    ("faa_ident", "source FAA LID = OurAirports ident"),
    ("faa_k_gps_code", "'K' + source FAA LID = OurAirports gps_code"),
    ("faa_k_icao", "'K' + source FAA LID = OurAirports icao_code or ident"),
    ("iata_code", "source IATA = OurAirports iata_code"),
    ("wikipedia_link", "source English Wikipedia URL = OurAirports wikipedia_link"),
]
RULE_RANK = {r: i + 1 for i, (r, _) in enumerate(RULES)}
STOP = ("international|intl|airport|airfield|aerodrome|airstrip|regional|municipal|field|heliport|"
        "aeropuerto|aeroport|aeroporto|flughafen|aerodromo|lufthavn|flygplats|havalimani")

MACROS = f"""
CREATE OR REPLACE TEMP MACRO norm_name(s) AS
  regexp_replace(regexp_replace(lower(strip_accents(coalesce(s, ''))), '\\b({STOP})\\b', '', 'g'),
                 '[^a-z0-9]+', '', 'g');
CREATE OR REPLACE TEMP MACRO hav_km(lat1, lon1, lat2, lon2) AS
  2 * 6371.0088 * asin(sqrt(least(1.0, sin(radians(lat2 - lat1) / 2) ^ 2 +
       cos(radians(lat1)) * cos(radians(lat2)) * sin(radians(lon2 - lon1) / 2) ^ 2)));
CREATE OR REPLACE TEMP MACRO wiki_key(u) AS
  lower(regexp_replace(regexp_replace(coalesce(u, ''), '^https?://', ''), '[?#].*$', ''));
"""


def wiki_norm_sql(col: str) -> str:
    """Normalised key of an English Wikipedia URL (scheme, case and fragment removed; percent-decoding left alone)."""
    return f"NULLIF(CASE WHEN {col} ILIKE '%en.wikipedia.org/wiki/%' THEN wiki_key({col}) END, '')"


def prepare(con) -> None:
    """Create macros and the `oa` table from the OurAirports views (oacommon.connect())."""
    con.execute(MACROS)
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE oa AS
    SELECT id, ident, type, name, icao_code, iata_code, gps_code, local_code,
           {wiki_norm_sql('wikipedia_link')} AS wiki,
           longitude_deg AS lon, latitude_deg AS lat,
           CASE type WHEN 'heliport' THEN 'heliport' WHEN 'seaplane_base' THEN 'seaplane'
                     WHEN 'balloonport' THEN 'other' ELSE 'airport' END AS family,
           CASE type WHEN 'large_airport' THEN 7 WHEN 'medium_airport' THEN 6 WHEN 'small_airport' THEN 5
                     WHEN 'seaplane_base' THEN 4 WHEN 'heliport' THEN 3 WHEN 'balloonport' THEN 2 ELSE 1 END AS type_rank,
           norm_name(name) AS nname,
           CAST(floor(longitude_deg / 0.02) AS BIGINT) AS bx, CAST(floor(latitude_deg / 0.02) AS BIGINT) AS by
    FROM airports_raw
    WHERE latitude_deg BETWEEN -90 AND 90 AND longitude_deg BETWEEN -180 AND 180""")


def match(con, src: str = "src", out: str = "src_match") -> dict:
    """Match table `src` to OurAirports; create temp table `out`; return counts.

    `src` needs: sid (unique), name, lon, lat (nullable), icao, iata, faa, wiki (normalised with
    wiki_norm_sql, nullable), family ('airport' | 'heliport' | 'seaplane' | NULL = any).
    `out` columns: sid, ourairports_id, match_rule (the best rule among those that agree),
    match_rules (all agreeing rules, '+'-joined), match_confidence (high | medium | unchecked),
    match_km (haversine km, NULL when the source has no coordinate), match_name_similarity.
    """
    cand = " UNION ALL ".join([
        "SELECT s.sid, o.id, 'icao_code' r FROM {s} s JOIN oa o ON s.icao = o.icao_code",
        "SELECT s.sid, o.id, 'ident' FROM {s} s JOIN oa o ON s.icao = o.ident",
        "SELECT s.sid, o.id, 'gps_code' FROM {s} s JOIN oa o ON s.icao = o.gps_code",
        "SELECT s.sid, o.id, 'local_code' FROM {s} s JOIN oa o ON s.faa = o.local_code",
        "SELECT s.sid, o.id, 'faa_ident' FROM {s} s JOIN oa o ON s.faa = o.ident",
        "SELECT s.sid, o.id, 'faa_k_gps_code' FROM {s} s JOIN oa o ON 'K' || s.faa = o.gps_code",
        "SELECT s.sid, o.id, 'faa_k_icao' FROM {s} s JOIN oa o ON 'K' || s.faa IN (o.icao_code, o.ident)",
        "SELECT s.sid, o.id, 'iata_code' FROM {s} s JOIN oa o ON s.iata = o.iata_code",
        "SELECT s.sid, o.id, 'wikipedia_link' FROM {s} s JOIN oa o ON s.wiki = o.wiki",
    ]).replace("{s}", src)
    rank_case = "CASE r " + " ".join(f"WHEN '{r}' THEN {i}" for r, i in RULE_RANK.items()) + " END"
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE _cand AS
    WITH c AS (SELECT DISTINCT * FROM ({cand})),
    g AS (SELECT sid, id, list(r ORDER BY {rank_case}) AS rules, min({rank_case}) AS best_rank FROM c GROUP BY 1, 2)
    SELECT g.sid, g.id, g.rules, g.best_rank,
           CASE WHEN s.lat IS NULL OR s.lon IS NULL THEN NULL
                ELSE hav_km(s.lat, s.lon, o.lat, o.lon) END AS km,
           CASE WHEN norm_name(s.name) = '' OR o.nname = '' THEN NULL
                ELSE jaro_winkler_similarity(norm_name(s.name), o.nname) END AS sim,
           o.type_rank
    FROM g JOIN {src} s USING (sid) JOIN oa o ON o.id = g.id""")
    con.execute("""
    CREATE OR REPLACE TEMP TABLE _acc AS
    SELECT *, CASE WHEN km IS NULL THEN 'unchecked'
                   WHEN km <= 5 THEN 'high'
                   WHEN km <= 20 AND sim >= 0.70 THEN 'medium' END AS conf
    FROM _cand""")
    n_cand = con.execute("SELECT count(DISTINCT sid) FROM _cand").fetchone()[0]
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE _best AS
    SELECT sid, id AS ourairports_id, rules[1] AS match_rule, array_to_string(rules, '+') AS match_rules,
           conf AS match_confidence, round(km, 3) AS match_km, round(sim, 3) AS match_name_similarity
    FROM (SELECT *, row_number() OVER (PARTITION BY sid ORDER BY
            CASE conf WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END,
            len(rules) DESC, best_rank, km NULLS LAST, type_rank DESC, id) AS rn
          FROM _acc WHERE conf IS NOT NULL) WHERE rn = 1""")
    # Fallback: nearest compatible OurAirports row, for records with no accepted candidate.
    # A 0.02-degree grid with the 3x3 neighbouring cells keeps the join to nearby rows only.
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE _fb_in AS
    SELECT s.sid, s.name, s.lon, s.lat, s.family, norm_name(s.name) AS sn,
           CAST(floor(s.lon / 0.02) AS BIGINT) + dx.v AS bx, CAST(floor(s.lat / 0.02) AS BIGINT) + dy.v AS by
    FROM {src} s, (SELECT unnest([-1, 0, 1]) AS v) dx, (SELECT unnest([-1, 0, 1]) AS v) dy
    WHERE s.lat IS NOT NULL AND s.lon IS NOT NULL AND norm_name(s.name) <> ''
      AND NOT EXISTS (SELECT 1 FROM _best b WHERE b.sid = s.sid)""")
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE _fb AS
    SELECT sid, ourairports_id, 'spatial_name' AS match_rule, 'spatial_name' AS match_rules,
           'medium' AS match_confidence, round(km, 3) AS match_km, round(sim, 3) AS match_name_similarity
    FROM (SELECT f.sid, o.id AS ourairports_id, hav_km(f.lat, f.lon, o.lat, o.lon) AS km,
                 jaro_winkler_similarity(f.sn, o.nname) AS sim,
                 row_number() OVER (PARTITION BY f.sid ORDER BY hav_km(f.lat, f.lon, o.lat, o.lon), o.type_rank DESC, o.id) AS rn
          FROM _fb_in f JOIN oa o ON o.bx = f.bx AND o.by = f.by AND (f.family IS NULL OR f.family = o.family)
          WHERE o.nname <> ''
            AND ((hav_km(f.lat, f.lon, o.lat, o.lon) <= 0.5 AND jaro_winkler_similarity(f.sn, o.nname) >= 0.85)
              OR (hav_km(f.lat, f.lon, o.lat, o.lon) <= 1.0 AND jaro_winkler_similarity(f.sn, o.nname) >= 0.90)))
    WHERE rn = 1""")
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE {out} AS
    SELECT * FROM _best UNION ALL BY NAME SELECT * FROM _fb""")
    stats = {
        "src_rows": con.execute(f"SELECT count(*) FROM {src}").fetchone()[0],
        "with_code_candidate": n_cand,
        "matched": con.execute(f"SELECT count(*) FROM {out}").fetchone()[0],
        "by_rule": dict(con.execute(f"SELECT match_rule, count(*) FROM {out} GROUP BY 1 ORDER BY 2 DESC").fetchall()),
        "by_confidence": dict(con.execute(f"SELECT match_confidence, count(*) FROM {out} GROUP BY 1 ORDER BY 2 DESC").fetchall()),
        "code_candidates_all_rejected": con.execute(
            "SELECT count(DISTINCT sid) FROM _cand c WHERE NOT EXISTS (SELECT 1 FROM _best b WHERE b.sid = c.sid)").fetchone()[0],
    }
    return stats


# The same rules, as text for the generated documentation.
RULE_TEXT = (
    "Candidates come from code equality (ICAO, FAA LID, IATA) and from equality of the English Wikipedia URL, "
    "in this order: " + "; ".join(f"`{r}` ({d})" for r, d in RULES) + ". "
    "A candidate is accepted when the two points are within 5 km (`high`), or within 20 km with a normalised-name "
    "Jaro-Winkler similarity of at least 0.70 (`medium`); where the source has no coordinate the candidate is "
    "accepted unchecked (`unchecked`). Where several OurAirports rows are accepted, the one on which most rules agree wins, "
    "then the best confidence, then the best rule, then the nearest, then a row that is not closed. "
    "A record with no accepted candidate falls back to the nearest OurAirports row of a compatible family "
    "(airport, heliport, seaplane base) within 500 m with similarity at least 0.85, or within 1 km with similarity at least 0.90 "
    "(`spatial_name`, `medium`). Names are lower-cased, stripped of accents and of words such as international, airport, "
    "airfield, regional and municipal before comparing. The thresholds are the research dossier's proposals from one snapshot "
    "and are not validated against labelled pairs."
)


def thumbnail(cid: str, *, where=None, context=None, sort_by=None, window: str = "-170,-58,190,78", size: float = 1.2,
              context_size: float = 0.25, context_color: str = "#b8b8b8") -> None:
    """Render a collection's thumbnail like tools/thumbnail.py, with a row filter.

    tools/thumbnail.py colours every row by the default style's first colour expression and ignores layer
    filters. Collections whose default style shows a subset (wikidata-airports: only items with a patronage figure;
    passenger-traffic: latest-year two-way totals) need the same filter, or the image would show every other
    row in the lowest class colour. `where(df)` returns a boolean mask of rows to colour; `context(df)`, if given,
    returns rows to draw first as faint grey dots. Everything else is tools/thumbnail.py's code.
    """
    import json
    import sys as _sys
    from pathlib import Path

    import geopandas as gpd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from aircommon import CATALOG, PUBLISH
    import thumbnail as T

    coll = json.loads((CATALOG / cid / "collection.json").read_text())
    default = next(a for a in coll["assets"].values() if "default" in a.get("roles", []))
    style = json.loads((CATALOG / cid / default["href"]).read_text())
    layer = next(lyr for lyr in style["layers"] if lyr["type"] == "circle" and isinstance(lyr["paint"]["circle-color"], list))
    expr = layer["paint"]["circle-color"]
    data = PUBLISH / cid / Path(coll["assets"]["data"]["href"]).name
    gdf = gpd.read_parquet(data)
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]
    ctx = gdf[context(gdf)] if context is not None else None
    if where is not None:
        gdf = gdf[where(gdf)]
    if sort_by is not None:
        gdf = gdf.sort_values(sort_by, na_position="first")
    cols = [c for c in gdf.columns if c != "geometry"]
    gdf = gdf.copy()
    gdf["_c"] = [T.colour_for(expr, dict(zip(cols, row))) for row in gdf[cols].itertuples(index=False)]
    minx, miny, maxx, maxy = map(float, window.split(","))
    fig = plt.figure(figsize=(6, 4), dpi=150, facecolor="#dfe6ec")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor("#dfe6ec")
    T.land().plot(ax=ax, color="#f6f4ef", edgecolor="#c9c4b8", linewidth=0.2)
    if ctx is not None and len(ctx):
        ctx.plot(ax=ax, color=context_color, markersize=context_size, linewidth=0, alpha=0.6)
    gdf.plot(ax=ax, color=gdf["_c"], markersize=size, linewidth=0)
    w, h = maxx - minx, maxy - miny
    if w / h > 1.5:
        cy = (miny + maxy) / 2
        miny, maxy = cy - w / 3, cy + w / 3
    else:
        cx = (minx + maxx) / 2
        minx, maxx = cx - h * 0.75, cx + h * 0.75
    ax.set_xlim(minx, maxx)
    ax.set_ylim(miny, maxy)
    ax.set_axis_off()
    out = CATALOG / cid / "thumbnail.png"
    fig.savefig(out, dpi=150, facecolor=fig.get_facecolor())
    print(f"wrote {out} ({out.stat().st_size // 1024} KB) from {default['href']} ({len(gdf)} coloured rows)")
