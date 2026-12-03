# Handoff: global-airports-catalog

Read this first if you are picking the work up. Then read [AGENTS.md](../AGENTS.md),
[BUILDER_BRIEF.md](BUILDER_BRIEF.md) and the dossier in `research/` for whatever you touch.

## State (second session, 2026-12-02)

**Published.** The catalog is live:

- Repository: <https://github.com/portolan-mirrors/global-airports-catalog>
- Data and metadata: <https://data.source.coop/portolan-mirrors/global-airports-catalog>
- Browser: <https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/catalog.json>

CI runs the gates on every push. The Publish workflow writes `catalog/` to the
bucket on merge to `main`, through the `source-coop` environment and the
repository variable `SOURCE_SA_ID` (`portolan-mirrors--cholmes-cli-syncs`),
both set. Data is not in git: upload it with `tools/upload_data.py --confirm`
**before** merging metadata that points at it.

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
| national | nz-linz-aerodromes, nz-linz-runways | LINZ NZ Topo (NZ, Chatham, Kermadec, Niue, Cook Is, Ross Dependency) | CC BY 4.0 |
| national | humanitarian-airstrips | 8 HDX datasets (WFP/UNHAS, MAF, Logistics Cluster…) | CC BY / CC0 per dataset |
| reference | natural-earth-airports, wikidata-airports, passenger-traffic | Natural Earth, Wikidata, Eurostat/FAA/StatCan/BITRE | per source |
| derived | airport-access | H3 r5 distance grid from OurAirports | public domain |
| (root) | all-airports | every collection above | ODbL |
| derived | source-gaps | every collection above | ODbL |

Check `tools/sources.json` and `tools/sources.d/*.json` for the authoritative list; the
"Sources assessed" table in `catalog/README.md` lists every rejected or pending source with its reason.

### Third session, 2026-12-02: low-zoom density and one entry point

The maintainer reported two problems with the published catalog. Both are fixed
across the catalog, not in one collection.

1. **The tiles were thinned to nothing at a world zoom.** The `ourairports/airports`
   z0 tile held 256 of 86,416 points, and the polygon collections had no tiles at
   all below z3 or z4. tylertoo thins coarse zooms with a per-level density budget
   and a cell-winner grid, and a sub-pixel polygon collapses to nothing.
   `aircommon.TILING_DEFAULTS` now sets the density per geometry kind, so the tiles
   thin only as far as the per-tile byte budget demands. The z0 tile of
   `ourairports/airports` holds about 10,700 points, z2 about 52,000, and every
   polygon collection starts at z0. The airports archive grew from 30.5 MB to 62.0 MB.
   `derived/airport-access` opts out: it is a continuous coverage and already
   passes `--coverage-fill --no-collapse`.
2. **Nothing said which collection to use.** `derived/airport-crosswalk` moved to
   the catalog root. Its id is now `all-airports`, its path is
   `catalog/all-airports/`, and its title is "Every airport, every source: one row
   each". The root holds it as a `child`, so the browser shows it on the first
   page. A registry entry with no `group` gets that treatment, and
   `aircommon.coll_path` returns the bare id for it. The registry's `featured` list
   drives the root description and the "Which collection do I want?" table in the
   root README. `ourairports/airports` stays in its group and gets a `related`
   link, because a `child` link is structural (rashid `PTL-LNK-006`).

   The 11 objects at the old path `derived/airport-crosswalk/` are orphaned. The
   `tools/prune_bucket.py` dry run lists exactly those 11 and nothing else. Run it
   with `--confirm` to remove them.

3. **`tools/wdqs.py` accepted a cut-short Wikidata response.** The service answers
   HTTP 200, streams part of the CSV, then appends its own timeout dump. The
   response carries no Content-Length, so curl reports success. Two cached query
   results were broken this way, and one had been in use. The runner now reads
   every row and fails an attempt whose rows do not match the header.
   `reference/wikidata-airports` rebuilt on 2026-12-03 after this fix: label 49,433
   rows, patronage 326,680 rows.

4. **Upstream issue filed.** <https://github.com/geoparquet-io/tylertoo/issues/947>
   asks tylertoo to give points the tile-size-aware thinning that #751 gave lines
   and polygons. It carries the measured A/B from this work.

## How the work was done

The first session built the data in a cloud workspace (the maintainer's Mac was short of disk at the
time) and copied the repository, including `staging/publish/`, to `~/repos/global-airports-catalog`.
Every builder re-downloads its own inputs, so `tools/build_all.sh` rebuilds everything from scratch
(about 30-40 minutes; the Overture extract is the slow step, roughly 20 minutes over S3).

Builders were written partly by parallel agents. Shared helpers they added beside `aircommon.py`:
`tools/eunat.py` (France/Switzerland/Netherlands WFS + matching), `tools/collections/ao_national.py`
(Argentina/BC/WA), `tools/refmatch.py` and `tools/wdqs.py` (reference group). Consolidating them into
`aircommon.py` is worthwhile cleanup.

## Open: let CI publish

The Publish workflow passes its gates and then fails at the Source Cooperative sign-in:

    Could not assume role with OIDC: Not authorized to perform sts:AssumeRoleWithWebIdentity

The service account `portolan-mirrors--cholmes-cli-syncs` does not yet trust this repository.
It already reaches the product, which is why a local `tools/publish.py --confirm` works.
Source Cooperative adds the trust in the web interface only, one repository at a time, and does
not accept a wildcard. On the service account's page, under **Signs in with**, choose
**Add sign-in** then **GitHub workflow**, and enter:

| Field | Value |
|---|---|
| Repository | `portolan-mirrors/global-airports-catalog`, or `portolan-mirrors@326047098/global-airports-catalog@1481242852` if the dialog asks for the numeric form |
| Allow runs from | **Environment** |
| Environment name | `source-coop` |

The job declares `environment: source-coop`, so the subject GitHub sends is
`repo:portolan-mirrors/global-airports-catalog:environment:source-coop`. The dialog shows that
subject before you confirm; it must match. Then re-run the failed Publish workflow.

Until then, publish metadata by hand with `tools/publish.py --confirm`, as this session did.

## Decisions waiting on the maintainer

1. ~~**Publish target.**~~ Done. The repository, the bucket prefix, the `source-coop`
   environment and `SOURCE_SA_ID` all exist, and the first data and metadata publish is live.
   CORS needed no setting: the Source Cooperative gateway already answers
   `access-control-allow-origin: *`, the same as the sibling catalogs.
2. **Crosswalk licence.** `all-airports` and `source-gaps` are declared ODbL because OSM is an
   input, with every other input's attribution listed. CC BY inputs (Argentina, WA, HDX) permit
   adaptation with attribution; confirm you are content with offering the combination under ODbL, or
   build a non-OSM variant.
3. **Brazil ANAC** public and private aerodrome registers (about 4,459 aerodromes, ready to build,
   see `research/national-americas-oceania.md`): no licence statement found on ANAC's pages. Ask ANAC,
   or decide that Brazil's open-data decree (Decreto 8.777/2016) is enough.
4. ~~**New Zealand LINZ Topo50.**~~ Done. The maintainer supplied a key and
   `national/nz-linz-aerodromes` (87 airport outlines, 49 helipads) and
   `national/nz-linz-runways` (3,057 runway polygons, 2,929 of them remote airstrips) are
   published. They cover New Zealand, the Chatham Islands, the Kermadec Islands, Niue, the Cook
   Islands and the Ross Dependency. The key lives only in the environment variable
   `LINZ_API_KEY`; nothing in git, `catalog/` or the bucket records it. The 1:250k and 1:500k
   point layers and the hydrographic layers were assessed and excluded, with the reasons in
   `docs/research/national-americas-oceania.md`, section 5.
5. **Eurostat GISCO airports** (13k points, global): Eurostat's reuse policy restricts non-EU data
   to non-commercial use. Ask Eurostat, or build an EU/EFTA-only subset.
6. **British Columbia**: 45% of rows were digitised from the Canadian Flight Supplement, which NAV
   CANADA says is copyright. The README flags it; GeoBC is the one to ask.

## Environment notes from the second session

A fresh checkout on the maintainer's Mac needed three dependency fixes, now recorded:

- `stac-check` was 1.14.0 locally and still raised the dialect crash that
  `tests/test_stac_valid.py` stopped exempting on 2026-12-01. Upgrading to 2.1.0 fixed it. The
  gate is correct; the local install was old.
- `geoparquet-io` was 1.2.0, whose `gpio` entry point raises `TypeError: 'module' object is not
  callable`. `requirements.txt` already asked for `>=1.8`.
- `scikit-learn` was missing from `requirements.txt` although `build_all-airports.py` and
  `build_airport-access.py` both import `sklearn.neighbors.BallTree`. It is listed now.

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
- The crosswalk reads `nz-linz-aerodromes` (136 records, 113 linked to OurAirports) but not
  `nz-linz-runways`, the same way it reads `fr-ign-aerodromes` and not `fr-ign-runways`. A runway
  is not an airport, so it has no row there.
- Automated refresh: OurAirports is nightly, NASR every 28 days, Overture monthly. Use the
  `automated-catalog-updates` skill pattern; nothing is scheduled yet.
- Add a population layer to `airport-access` (e.g. a CC BY population grid at H3) to report
  people, not land area, within reach of an airport.
- Consolidate shared helpers; add `tests/` coverage for the crosswalk counts.
- Icons: `tools/icons.py` draws one glyph per collection; the runway glyph's dashes do not render.
