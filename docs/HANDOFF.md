# Handoff: global-airports-catalog

Read this first if you are picking the work up. Then read [AGENTS.md](../AGENTS.md),
[BUILDER_BRIEF.md](BUILDER_BRIEF.md) and the dossier in `research/` for whatever you touch.

## State (first session, 2026-12-02)

Built locally and passing the gates (`python tests/run_all.py`), **not published**.
The repository and the bucket prefix do not exist yet.

| Group | Collection | Source | License |
|---|---|---|---|
| ourairports | airports, runways, navaids, frequencies | OurAirports nightly CSVs | public domain |
| openstreetmap | osm-aerodromes, osm-airfield-features | Overture 2026-11-18.0 base/infrastructure, subtype airport | ODbL |
| national | us-faa-airports, us-faa-runways | FAA NASR cycle 2026-11-26 (+ NPIAS, CY2025 enplanements) | public domain |
| national | fr-ign-aerodromes, fr-ign-runways | IGN BD TOPO via Géoplateforme WFS | Licence Ouverte 2.0 |
| national | ch-foca-aerodromes | FOCA via geo.admin.ch | open use, give source |
| national | nl-pdok-aerodromes | Kadaster TOP10NL via PDOK | Public Domain Mark |
| national | ar-anac-airports | Argentina Ministerio de Transporte "Lista de Aeropuertos" | CC BY 4.0 |
| national | ca-bc-airports | GeoBC BC Airports WFS | OGL-BC |
| national | au-wa-airstrips | WA Department of Transport DOT-039 | CC BY 3.0 AU |
| national | humanitarian-airstrips | 8 HDX datasets (WFP/UNHAS, MAF, Logistics Cluster…) | CC BY / CC0 per dataset |
| reference | natural-earth-airports, wikidata-airports, passenger-traffic | Natural Earth, Wikidata, Eurostat/FAA/StatCan/BITRE | per source |
| derived | airport-access | H3 r5 distance grid from OurAirports | public domain |
| derived | airport-crosswalk, source-gaps | every collection above | ODbL |

Check `tools/sources.json` and `tools/sources.d/*.json` for the authoritative list; the
"Sources assessed" table in `catalog/README.md` lists every rejected or pending source with its reason.

## How the work was done

The first session built the data in a cloud workspace (the maintainer's Mac was short of disk at the
time) and copied the repository, including `staging/publish/`, to `~/repos/global-airports-catalog`.
Every builder re-downloads its own inputs, so `tools/build_all.sh` rebuilds everything from scratch
(about 30-40 minutes; the Overture extract is the slow step, roughly 20 minutes over S3).

Builders were written partly by parallel agents. Shared helpers they added beside `aircommon.py`:
`tools/eunat.py` (France/Switzerland/Netherlands WFS + matching), `tools/collections/ao_national.py`
(Argentina/BC/WA), `tools/refmatch.py` and `tools/wdqs.py` (reference group). Consolidating them into
`aircommon.py` is worthwhile cleanup.

## Decisions waiting on the maintainer

1. **Publish target.** Create `github.com/portolan-mirrors/global-airports-catalog` and the
   `portolan-mirrors/global-airports-catalog` prefix on Source Cooperative, set up CORS and the
   `source-coop` OIDC environment as for the sibling catalogs, then `tools/upload_data.py --confirm`
   and `tools/publish.py --confirm`. Nothing has been pushed anywhere.
2. **Crosswalk licence.** `airport-crosswalk` and `source-gaps` are declared ODbL because OSM is an
   input, with every other input's attribution listed. CC BY inputs (Argentina, WA, HDX) permit
   adaptation with attribution; confirm you are content with offering the combination under ODbL, or
   build a non-OSM variant.
3. **Brazil ANAC** public and private aerodrome registers (about 4,459 aerodromes, ready to build,
   see `research/national-americas-oceania.md`): no licence statement found on ANAC's pages. Ask ANAC,
   or decide that Brazil's open-data decree (Decreto 8.777/2016) is enough.
4. **New Zealand LINZ Topo50** aerodromes, runways and helipads (CC BY 4.0): needs a LINZ API key.
5. **Eurostat GISCO airports** (13k points, global): Eurostat's reuse policy restricts non-EU data
   to non-commercial use. Ask Eurostat, or build an EU/EFTA-only subset.
6. **British Columbia**: 45% of rows were digitised from the Canadian Flight Supplement, which NAV
   CANADA says is copyright. The README flags it; GeoBC is the one to ask.

## Known issues and next steps

- An independent review pass (a separate agent re-running README numbers against the data) found
  and the first session fixed: a non-unique humanitarian record key that fanned out in the
  crosswalk (the crosswalk builder now refuses a non-unique key), overstated ODbL wording, an
  FAA count, UK coverage wording, a duplicate FAA enplanement row, and the airport-access target
  naming. Still open from that review: `candidate_kind`/`kind` are source-native strings, not
  normalised; a few "not in OpenStreetMap" gaps are matching misses (for example KGSO).

- Styles have been checked by `tests/test_styles.py` and by matplotlib thumbnails, not in the real
  data browser. Open each collection in the browser before publishing, especially the line styles
  (runways use an invisible `fill` layer to carry a legend, which is unproven in the browser).
- `tests/test_queries.py` runs every SQL fence but cannot catch a wrong answer. One class of bug
  was found and fixed across builders: DuckDB spatial's `ST_Distance_Sphere` takes (lat, lon).
  Use `ST_FlipCoordinates(geometry)`; grep for new uses.
- The crosswalk does not re-match: it trusts each source's `ourairports_id`. A second pass that
  matches sources to each other directly (not only through OurAirports) would merge more
  candidates. Hand-label ~300 pairs before tightening thresholds (`research/identifiers-traffic.md`).
- Candidate ids in the crosswalk (`cand:<n>`) are not stable across builds.
- Automated refresh: OurAirports is nightly, NASR every 28 days, Overture monthly. Use the
  `automated-catalog-updates` skill pattern; nothing is scheduled yet.
- Add a population layer to `airport-access` (e.g. a CC BY population grid at H3) to report
  people, not land area, within reach of an airport.
- Consolidate shared helpers; add `tests/` coverage for the crosswalk counts.
- Icons: `tools/icons.py` draws one glyph per collection; the runway glyph's dashes do not render.
