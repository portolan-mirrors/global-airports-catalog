# Brief for writing a collection builder

Read this before writing or changing `tools/collections/build_<id>.py`. It is
the checklist that the existing builders follow. The repository rules are in
[AGENTS.md](../AGENTS.md).

## Inputs you must read

- The source's dossier in `docs/research/`. Every column description and every
  sentence in the generated README and AGENTS.md must be one of:
  - **attested**: from the producer's own page or data dictionary, with the link;
  - **researched**: from another page, with the link;
  - **derived**: computed at build time, with the query in AGENTS.md.
  Anything else is invention. When a meaning is unknown, say so.
- `tools/collections/build_airports.py`, the reference builder: COLUMNS/DERIVED
  dictionaries, `build_parquet`, `build_tiles`, `write_styles`, `facts`,
  `readme_body`, `agents_md`, and `main()` writing the collection twice so the
  thumbnail is included.
- `tools/aircommon.py`: `download`, `source_dir`, `publish_dir`, `catalog_dir`,
  `tmp_dir`, `gpio_sort`, `tylertoo`, `style_doc`, `match`, `step`,
  `write_style_files`, `write_collection`, `write_readme`.

## Registry

Put your registry entries in `tools/sources.d/<source>.json` as
`{"collections": [...], "assessed_sources": [...]}`. Never edit
`tools/sources.json` or another builder's file. A collection entry needs:
`id`, `group`, `built`, `source_cache`, `source_name`, `source_page`,
`license` (SPDX id, or `other`), `license_title`, `license_url`,
`license_note`, `attribution` (the producer's required wording where one
exists), `citation`, `release`, `providers` (producer and licensor roles;
the host is added automatically), optional `source_assets` (upstream URLs,
role `source` or `metadata`) and `links`. `assessed_sources` rows are
`{"name", "url", "verdict", "reason"}` and feed the "Sources assessed" table
in the root README, which is where a rejected source and its reason go.

## Data rules

- GeoParquet 1.1 via `gpio_sort` (Hilbert, bbox column, zstd). Geometry in
  CRS84. Keep the source's CRS only if it is not lon/lat and say why you
  reprojected (tiles need 4326/3857 anyway).
- Keep every source row; NULL geometry where the source has none. Report
  total, with-geometry and tiled counts in README and AGENTS.md.
- snake_case column names; say the source column name in each description.
- Decode coded columns into a companion `*_desc` (or a clearly named derived
  column) from a cited code list.
- Add `ourairports_id` (derived) where you can match to OurAirports
  (`import oacommon as oa; oa.fetch(); con = oa.connect()`; view
  `airports_raw`): codes first (ICAO, IATA, national code), then nearest
  within a stated distance. State the rule and the match rate.

## Tiles and styles

- `tylertoo()`; check `tylertoo stats --json`: small z0, sane total.
- 5 or more styles where the data supports distinct readings (3 minimum),
  exactly one default, palette distinct from the siblings. The browser derives
  a legend from a `match` or `step` colour on a **circle or fill** layer;
  line layers get none, so for line data either accept that and say so in the
  style description, or tile a companion point layer.
- Every `match` branch value must occur in the data (`tests/test_styles.py`).
- Style descriptions say what the colours mean, in the reader's language.

## Docs

- README body: what a row is, coverage and completeness with computed
  numbers, quirks, where to fix data upstream, further reading (link the
  producer's pages generously, and the dossier in the GitHub repository).
- AGENTS.md: keys, CRS, quirks, recipes. Every SQL fence must run against
  the local file (`tests/test_queries.py` rewrites the public URL).
- No numbers typed by hand in prose.

## Before you finish

```bash
python tools/collections/build_<id>.py
python tools/thumbnail.py <group>/<id> --window=<xmin,ymin,xmax,ymax>   # then look at the PNG
python tests/test_styles.py && python tests/test_queries.py
```
