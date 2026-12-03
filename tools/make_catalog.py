#!/usr/bin/env python3
"""Write the root catalog, the subcatalogs (one per source group), and their docs.

Subcatalogs are split by source and license (tools/sources.json `groups`), so a
public-domain table never sits beside a share-alike one without the reader
seeing the boundary. Each collection lives at `catalog/<group>/<id>/`.

Run after any collection build:

    python3 tools/make_catalog.py
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aircommon import (  # noqa: E402
    CATALOG, PORTOLAN_SCHEMA, PUBLIC_BASE, REPO, ROOT_TITLE, browser_url, coll_path, icon_link,
    nav_markdown, navigation_links, registry,
)

TITLE = ROOT_TITLE
DESCRIPTION = (
    "Every airport, airstrip, heliport and seaplane base in the world that open data knows of, "
    "brought together from the sources that describe them, as cloud-native GeoParquet and PMTiles "
    "with map styles. The public-domain [OurAirports](https://ourairports.com/) database is the spine. "
    "[OpenStreetMap](https://www.openstreetmap.org/) adds aerodrome outlines, runway geometry and "
    "remote strips. National aviation authorities that publish their aerodrome registers openly add "
    "the official record for their countries, and [Wikidata](https://www.wikidata.org/) and "
    "statistical offices add identifiers and passenger counts. A derived crosswalk links the same "
    "airport across every source, and gap layers show where the sources disagree. Collections are "
    "grouped by source because their licenses differ: public domain, CC BY, national open licences "
    "and the share-alike ODbL. Each collection states its own license and producer. Read the "
    "[agent guide](AGENTS.md) before you query."
)

# The root catalog and the root README both open with this, so a reader who wants one airports
# layer does not have to judge 24 collections first. The collections and the reasons come from
# the registry's `featured` list.
START_HEADING = "Which collection do I want?"


def main() -> int:
    reg = registry()
    groups = reg["groups"]
    built = [t for t in reg["collections"]
             if (CATALOG / coll_path(t["id"]) / "collection.json").exists()]
    colls = {t["id"]: json.loads((CATALOG / coll_path(t["id"]) / "collection.json").read_text())
             for t in built}
    by_group = {g["slug"]: [t for t in built if t.get("group") == g["slug"]] for g in groups}
    rootlevel = [t for t in built if not t.get("group")]
    live = [g for g in groups if by_group[g["slug"]]]
    updated = max((c["updated"] for c in colls.values()), default=None) or \
        dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    total_rows = sum(c["table:row_count"] for c in colls.values())

    def data_name(cid):
        return Path(colls[cid]["assets"]["data"]["href"]).name

    def lic(cid):
        t = next(x for x in reg["collections"] if x["id"] == cid)
        return f"[{t['license_title']}]({t['license_url']})"

    # ---------------- subcatalogs ------------------------------------------
    for g in live:
        slug, members = g["slug"], by_group[g["slug"]]
        rel = f"{slug}/catalog.json"
        links = [
            {"rel": "root", "href": "../catalog.json", "type": "application/json", "title": TITLE},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": TITLE},
            {"rel": "self", "href": f"{PUBLIC_BASE}/{rel}", "type": "application/json", "title": g["title"]},
            icon_link("../", slug, f"{g['title']} icon"),
            {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": f"{g['title']} README"},
            {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": f"{g['title']} agent guide"},
            {"rel": "via", "href": g["source_page"], "type": "text/html", "title": f"{g['title']} (source)"},
            *navigation_links(rel, g["title"]),
        ]
        for t in members:
            links.append({"rel": "child", "href": f"./{t['id']}/collection.json",
                          "type": "application/json", "title": colls[t["id"]]["title"]})
        sub = {"type": "Catalog", "stac_version": "1.1.0", "stac_extensions": [PORTOLAN_SCHEMA],
               "id": slug, "title": g["title"], "description": g["description"],
               "updated": updated, "links": links}
        d = CATALOG / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / "catalog.json").write_text(json.dumps(sub, indent=2, ensure_ascii=False) + "\n")

        rows = "\n".join(
            f"| [{colls[t['id']]['title']}]({browser_url(coll_path(t['id']) + '/collection.json')}) | "
            f"[{t['source_name']}]({t['source_page']}) | {lic(t['id'])} | "
            f"{colls[t['id']]['table:row_count']:,} | "
            f"[README]({t['id']}/README.md) · [agent guide]({t['id']}/AGENTS.md) |"
            for t in members)
        others = "\n".join(
            f"- [{o['title']}](../{o['slug']}/README.md), {len(by_group[o['slug']])} "
            f"collection{'s' if len(by_group[o['slug']]) != 1 else ''}"
            for o in live if o["slug"] != slug)
        (d / "README.md").write_text(f"""# {g['title']}

{nav_markdown(rel)}

{g['description']}

## Collections

| Collection | Source | License | Rows | Docs |
|---|---|---|---:|---|
{rows}

Each collection has a GeoParquet file you can query in place over HTTP, a PMTiles
file for maps, and several map styles. Open one in the
[data browser]({browser_url(rel)}) to see the styles and download the files.

## The other groups

{others}

See the [catalog README](../README.md) for the licenses across the catalog.
""")
        agent_rows = "\n".join(
            f"| `{coll_path(t['id'])}` | {colls[t['id']]['title']} | {colls[t['id']]['license']} | "
            f"{colls[t['id']]['table:row_count']:,} | `{PUBLIC_BASE}/{coll_path(t['id'])}/{data_name(t['id'])}` |"
            for t in members)
        (d / "AGENTS.md").write_text(f"""# AGENTS.md — {g['title']}

What this subcatalog holds. Column-level detail, join keys and tested queries are
in each collection's own `AGENTS.md`; rules that hold across the catalog are in the
[catalog agent guide](../AGENTS.md).

Self: `{PUBLIC_BASE}/{rel}`

| id | Collection | License | Rows | GeoParquet |
|---|---|---|---:|---|
{agent_rows}

A collection id is its path from the catalog root, as the Portolan spec requires for a
nested collection: `{coll_path(members[0]['id'])}`, not `{members[0]['id']}`.
""")

    # ---------------- root ---------------------------------------------------
    links = [
        {"rel": "self", "href": f"{PUBLIC_BASE}/catalog.json", "type": "application/json", "title": TITLE},
        {"rel": "root", "href": "./catalog.json", "type": "application/json", "title": TITLE},
        icon_link("./", "catalog", f"{TITLE} catalog icon"),
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown", "title": "Catalog README"},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown", "title": "Catalog agent guide"},
        {"rel": "via", "href": "https://ourairports.com/data/", "type": "text/html",
         "title": "OurAirports open data (the catalog's spine)"},
        *navigation_links("catalog.json", TITLE),
    ]
    featured = [f for f in reg.get("featured", []) if f["id"] in colls]
    # A collection with no group sits directly under the root, so the root holds it as a
    # `child` and the browser shows it on the first page. A featured collection that lives in
    # a group subcatalog gets a `related` link instead: a `child` link is structural, and the
    # Portolan spec requires its target to sit under the object that holds it (PTL-LNK-006).
    for t_ in rootlevel:
        links.append({"rel": "child", "href": f"./{coll_path(t_['id'])}/collection.json",
                      "type": "application/json", "title": colls[t_["id"]]["title"]})
    for f in featured:
        if f["id"] in {t_["id"] for t_ in rootlevel}:
            continue
        links.append({"rel": "related", "href": f"./{coll_path(f['id'])}/collection.json",
                      "type": "application/json",
                      "title": f"Start here: {colls[f['id']]['title']}"})
    for g in live:
        links.append({"rel": "child", "href": f"./{g['slug']}/catalog.json",
                      "type": "application/json", "title": g["title"]})
    description = f"{DESCRIPTION}\n\n### {START_HEADING}\n\n" + "\n\n".join(
        f"- **[{colls[f['id']]['title']}]({browser_url(coll_path(f['id']) + '/collection.json')})** "
        f"(`{coll_path(f['id'])}`): {f['when']}" for f in featured) if featured else DESCRIPTION
    cat = {"type": "Catalog", "stac_version": "1.1.0", "stac_extensions": [PORTOLAN_SCHEMA],
           "id": "global-airports-catalog", "title": TITLE, "description": description,
           "updated": updated, "links": links}
    (CATALOG / "catalog.json").write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n")

    sections = "\n\n".join(
        f"### [{g['title']}]({g['slug']}/README.md)\n\n"
        "| Collection | Source | License | Rows | Docs |\n|---|---|---|---:|---|\n"
        + "\n".join(
            f"| [{colls[t['id']]['title']}]({browser_url(coll_path(t['id']) + '/collection.json')}) | "
            f"[{t['source_name']}]({t['source_page']}) | {lic(t['id'])} | "
            f"{colls[t['id']]['table:row_count']:,} | "
            f"[README]({coll_path(t['id'])}/README.md) · [agent guide]({coll_path(t['id'])}/AGENTS.md) |"
            for t in by_group[g["slug"]])
        for g in live)
    start_rows = ("| Collection | License | Rows | Use it for |\n|---|---|---:|---|\n" + "\n".join(
        f"| [{colls[f['id']]['title']}]({browser_url(coll_path(f['id']) + '/collection.json')})"
        f"<br>`{coll_path(f['id'])}` | {lic(f['id'])} | {colls[f['id']]['table:row_count']:,} | "
        f"{f['when'][0].upper() + f['when'][1:]} |" for f in featured)) if featured else ""
    assessed = reg.get("assessed_sources", [])
    assessed_rows = "\n".join(
        f"| [{a['name']}]({a['url']}) | {a['verdict']} | {a['reason']} |" for a in assessed)
    readme = f"""# {TITLE}

{nav_markdown('catalog.json')}

{DESCRIPTION}

{len(colls)} collections, {total_rows:,} rows, in {len(live)} groups.

## {START_HEADING}

{start_rows}

Every other collection answers a narrower question: one country's official register,
one OpenStreetMap geometry type, one derived view. The table below lists them all.

## Collections

{sections}

## Sources assessed

Every open source considered for this catalog, and what was decided. The research
behind each verdict, with citations, is in
[docs/research]({REPO}/tree/main/docs/research) in the source repository.

| Source | Verdict | Reason |
|---|---|---|
{assessed_rows}

## License and attribution

There is no single license. Each collection states its own in `license`, its README
and a `rel: license` link, and names its producer in `providers`. In short:
OurAirports and US federal data are public domain; OpenStreetMap-derived collections,
and any derived product that uses them, are under the
[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) and must be attributed
"© OpenStreetMap contributors"; other national sources carry the open licence their
publisher states. No producer endorses this catalog.

Catalog metadata, styles and tooling: Apache-2.0, maintained in
[{REPO.removeprefix('https://')}]({REPO}). Report a problem with the mirror in the
[issue tracker]({REPO}/issues); report a problem with a record to its producer, as
each collection's README explains.
"""
    (CATALOG / "README.md").write_text(readme)

    coll_rows = "\n".join(
        f"| `{coll_path(t['id'])}` | {colls[t['id']]['title']} | {colls[t['id']]['license']} | "
        f"{colls[t['id']]['table:row_count']:,} | `{PUBLIC_BASE}/{coll_path(t['id'])}/{data_name(t['id'])}` |"
        for t in rootlevel + [t for g in live for t in by_group[g["slug"]]])
    first = coll_path(built[0]["id"])
    agents = f"""# AGENTS.md — {TITLE}

Guidance for AI agents and automated clients. Each collection's own `AGENTS.md`
has the column-level detail, join keys and tested queries; read it before querying
that collection.

Root: `{PUBLIC_BASE}/catalog.json`

## Shape

One subcatalog per source group ({', '.join(f'`{g["slug"]}`' for g in live)}), and every
collection under its group. A collection id is its path from the root, for example
`{first}`.

| id | Collection | License | Rows | GeoParquet |
|---|---|---|---:|---|
{coll_rows}

## How to read it

GeoParquet 1.1, CRS84 (longitude, latitude), WKB `geometry` plus a `bbox` covering
struct, Hilbert-sorted, zstd. DuckDB reads it in place over HTTP range requests:

```sql
SELECT ident, name, type
FROM read_parquet('{PUBLIC_BASE}/{first}/{data_name(built[0]['id'])}')
WHERE bbox.xmin > 4 AND bbox.xmax < 6 AND bbox.ymin > 51.5 AND bbox.ymax < 53
LIMIT 10;
```

The PMTiles files are for maps and carry a subset of columns; query the GeoParquet.

## Rules that hold across the catalog

- **Licenses differ by collection.** Check `license` before you combine. Joining an
  ODbL collection (group `openstreetmap`, or any derived collection that says it uses
  OSM) with another table can make the result a derivative database subject to the ODbL's share-alike
  terms; see the [OSMF community guidelines](https://osmfoundation.org/wiki/Licence/Community_Guidelines). Not legal advice.
- **The same airport appears in several sources.** Do not union collections and count:
  use `all-airports` (when present) to deduplicate, or pick one source.
- **Codes:** ICAO four-letter indicators and IATA three-letter codes are the common
  keys. OurAirports `gps_code` and `ident` are not ICAO codes for small fields. US
  airports use the FAA location identifier (OurAirports `local_code`, FAA `ARPT_ID`).
- **Types are source-specific.** An OurAirports `small_airport`, an OSM
  `aerodrome:type` and an FAA site type are different classifications; never compare
  the strings across sources.
- Columns marked *Derived.* in `table:columns` are computed by this catalog; all others
  are as published by the producer.
"""
    (CATALOG / "AGENTS.md").write_text(agents)
    print(f"wrote catalog.json with {len(live)} subcatalog(s) and {len(colls)} collection(s), {total_rows:,} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
