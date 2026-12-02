# global-airports-catalog

The git-backed [Portolan](https://www.portolan-sdi.org/) catalog of the
world's airports, airstrips, heliports and seaplane bases, assembled from open
sources as cloud-native GeoParquet and PMTiles, with map styles, agent guides
and cross-source products.

Planned home: **source.coop/portolan-mirrors/global-airports-catalog** (not
published yet; see [docs/HANDOFF.md](docs/HANDOFF.md)).

| Subcatalog | What it holds | License |
|---|---|---|
| `ourairports/` | airports, runways, navaids, radio frequencies from [OurAirports](https://ourairports.com/) | public domain |
| `openstreetmap/` | aerodrome outlines, runways, helipads from OpenStreetMap via [Overture](https://overturemaps.org/) | ODbL |
| `national/` | official registers from aviation authorities that publish openly (FAA NASR first) | per source |
| `reference/` | Wikidata identifiers, Natural Earth airports, passenger statistics | per source |
| `derived/` | crosswalk across sources, gap layers, accessibility grid | inherits inputs |

`tools/sources.json` is the registry, and `docs/research/` holds one cited
dossier per source, including the sources that were assessed and rejected.

## Layout

| Path | What it is | Published? | In git? |
|---|---|---|---|
| `catalog/` | STAC JSON, READMEs, agent guides, styles, thumbnails, icons | yes, 1:1 | yes |
| `staging/publish/` | built GeoParquet and PMTiles | yes, by `upload_data.py` | no |
| `sources/` | downloads from each producer | **never** | no |
| `tools/` | builders, publisher | never | yes |
| `tests/` | gates run by CI and before every publish | never | yes |
| `docs/` | research dossiers, handoff, conformance notes | never | yes |

## Build

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
tools/build_all.sh          # downloads sources, builds every collection, runs the gates
```

Or one collection: `python tools/collections/build_airports.py`, then
`python tools/make_catalog.py`.

## License

Tooling and catalog metadata: Apache-2.0. Data: each collection's own license,
stated in its `collection.json` and README.
