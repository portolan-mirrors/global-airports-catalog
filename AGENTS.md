<!-- ops-sync:begin — synced from portolan-sdi/portolan-ops. Edit there, not here. -->
# Portolan agent norms

All agents MUST read this document before starting work, with no exceptions, ever. (Claude Code does not read `AGENTS.md` but imports this file via a one-line `CLAUDE.md`.) Most of this content is synced downstream from `portolan-ops`. Put repo-specific instructions in `AGENTS.md`, never in `CLAUDE.md`, which the sync overwrites.

## Ground rules

Agents MUST read the complete contents of [norms](https://github.com/portolan-sdi/portolan-ops/blob/main/norms) and [policies](https://github.com/portolan-sdi/portolan-ops/blob/main/policies/) before starting work, with no exceptions, ever.

The [portolan-spec](https://github.com/portolan-sdi/portolan-spec) repo is the absolute ground truth for the Portolan spec. All other tools are downstream of it.

Before documenting any command, flag, or API, verify that it exists.

Use conventional commits always.

All tickets and PRs MUST follow the [templates](https://github.com/portolan-sdi/portolan-ops/blob/main/templates/).

GitHub applies issue forms only in the web UI. With `gh issue create`, write each form field as a `### <field label>` heading, in the form's order. Include `### Priority` with one of `P0` to `P3` from the [priority rubric](https://github.com/portolan-sdi/portolan-ops/blob/main/norms/repos.md#priority). Pass the form's type label with `--label`, and pass the body with `--body-file`. The writing hook denies a body that skips its form, and issue governance flags one.

## Org-wide facts

The canonical homepage is <https://www.portolan-sdi.org/>. Canonical URLs live in [copy/urls.md](https://github.com/portolan-sdi/portolan-ops/blob/main/copy/urls.md). Do not hardcode variants.

Community discussion happens in the [Portolan Google Group](https://groups.google.com/g/portolan) and the [Portolan channel](https://cloudnativegeo.slack.com/archives/C0A1JBH9529) in Cloud-Native Geo Slack. Planning happens in [org-level GitHub projects](https://github.com/orgs/portolan-sdi/projects/1).

Files between `ops-sync` markers are synced from [portolan-ops](https://github.com/portolan-sdi/portolan-ops). They are overwritten on every sync run. To change one, edit it in portolan-ops.

One canonical home per fact. If a value like a color, URL, or policy line exists in portolan-ops, link to it rather than copying it.
<!-- ops-sync:end -->

## This Repository

The git-backed Portolan catalog of the world's airports, airstrips, heliports
and seaplane bases, assembled from several open sources. It publishes to
`s3://portolan-mirrors/global-airports-catalog` and is served at
https://data.source.coop/portolan-mirrors/global-airports-catalog. See
[docs/HANDOFF.md](docs/HANDOFF.md) for the state of the work and what is next.

The layout and tooling copy `global-energy-monitor-catalog` (same
maintainer, same gates), generalised for many sources and licenses.

### Read before you change anything

1. [docs/HANDOFF.md](docs/HANDOFF.md): status, open decisions, next steps.
2. `docs/research/*.md`: one cited dossier per source. Every column
   description and every claim in the published docs must trace to one of
   them, to the source's own pages, or to a query run at build time.
3. `tools/sources.json`: the registry. Groups (subcatalogs) and one entry per
   collection with its producer, license, attribution and source URLs.

### One entry point

A reader who wants "the airports layer" must not have to judge 24 collections.
`all-airports` answers that, and the root holds it as a `child`. The
registry's `featured` list names the collections the root points at, with the
reason to pick each one. `tools/make_catalog.py` puts them in the root
description and in a `Which collection do I want?` table in the root README.
A featured collection that lives in a group subcatalog also gets a `related`
link. It cannot get a `child` link, which is structural: its target must sit
directly under the object that holds it (rashid `PTL-LNK-006`).

### Catalog shape: subcatalogs by source and license

Groups are `ourairports`, `openstreetmap`, `national`, `reference` and
`derived`. They split by source because licenses differ (public domain,
ODbL, CC BY, national open licences). Never mix an ODbL input into a
collection outside `openstreetmap/`, `derived/` or the root, and every
derived collection states the licenses it inherits. A collection lives at
`catalog/<group>/<id>/` and its STAC id is `<group>/<id>`.

One collection sits at the root instead: `all-airports`, at
`catalog/all-airports/`, with the STAC id `all-airports`. A registry entry
with no `group` gets that treatment. The root holds it as a `child`, so the
browser shows it on the first page. Position therefore says nothing about
its license, and the collection must state the terms itself, in `license`,
in its README and in a `rel: license` link. `all-airports` is ODbL, because
OpenStreetMap is one of its inputs. Add a second root-level collection only
for the same reason: it answers the first question a reader asks.

### Generated files: edit the generator

Every file under `catalog/` is generated:

- root and group `catalog.json`, `README.md`, `AGENTS.md`: `tools/make_catalog.py`
- `catalog/<group>/<id>/**`: `tools/collections/build_<id>.py`, using
  `tools/aircommon.py` (paths, providers, links, checksums, styles, README
  skeleton) and, for OurAirports, `tools/oacommon.py` (download and typed
  DuckDB views, the derived runway surface classes)
- `catalog/_assets/icons/*.png`: `tools/icons.py`
- thumbnails: `tools/thumbnail.py`, called by each builder

### Builders

- Each builder downloads its own source into `sources/<cache>/` (gitignored)
  and writes data to `staging/publish/<group>/<id>/` (gitignored). Nothing a
  builder downloads is committed or uploaded; upstream originals are linked as
  `source`-role assets at their upstream URL.
- A builder computes every number its docs quote at build time. No numbers
  in prose by hand.
- Keep rows without usable geometry, with NULL geometry. State three numbers:
  total rows, rows with geometry, rows that reach the tiles.
- Column descriptions: cite the producer's dictionary; mark computed columns
  `Derived.`; where the producer documents nothing, say so.
- 5 or more styles where the data supports distinct readings; a `match` or
  `step` colour on a circle or fill layer so the browser draws a legend;
  palettes distinct from sibling collections; every legend class populated
  (`tests/test_styles.py`).
- Tiles with tylertoo, never tippecanoe (maintainer decision inherited from
  the sibling catalogs). Record the command in the collection's AGENTS.md.
- Low-zoom density is set once, in `aircommon.TILING_DEFAULTS`, and
  `aircommon.tylertoo` adds the flags that match what the GeoParquet holds.
  Points turn the density budget off. Polygons collapse to a point at the
  zooms that cannot hold them, and `eunat.poly_layers` adds the circle layer
  that draws it. A builder that passes one of the listed override flags keeps
  its own choice. Do not tune thinning in a single builder: a reader compares
  collections, so they must thin alike.

### Adding a collection

1. Write the research dossier in `docs/research/` (or extend one).
2. Add the registry entry to `tools/sources.json` (`built: true` only when
   the builder exists).
3. Copy the closest builder: points `build_airports.py`, lines
   `build_runways.py`, national register `build_us-faa-airports.py`.
4. Add a glyph to `tools/icons.py` `GLYPHS`, run it with `--sheet` and look.
5. Run the builder, `tools/icons.py`, `tools/make_catalog.py`,
   `tests/run_all.py`.

### Publishing

Same flow as the sibling catalogs: `tools/upload_data.py --confirm` for
data, `tools/publish.py --confirm` for metadata (CI does the latter on merge,
through the `source-coop` environment and the `SOURCE_SA_ID` variable). Both
never delete; `tools/prune_bucket.py` is the only tool that does. Upload the
data before you merge a change to `catalog/`: the publish workflow refuses
metadata that points at data the bucket does not hold.

### Environment notes

The maintainer's Mac is short of disk. The data was first built in a cloud
workspace; the builders re-download everything, so a fresh checkout can
rebuild with `tools/build_all.sh`.

One credential is needed: `LINZ_API_KEY`, a free key from the
[LINZ Data Service](https://data.linz.govt.nz/), which the two `nz-linz-*`
builders use. Pass it in the environment. Never write a key into this
repository, into `catalog/`, or into a URL the metadata records.
