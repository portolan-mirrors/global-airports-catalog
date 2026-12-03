# Every airport, every source: one row each

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-crosswalk/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

The one global list in this catalog, and the place to start. One row per real-world airport across every source: 86,416 OurAirports airports, each with the records that other sources hold for it, plus 17,534 candidate airports that other sources have and OurAirports does not. Each row lists its OpenStreetMap elements, Wikidata QIDs, FAA identifier, ICAO and IATA codes, and every linked source record, so you can move from any source to any other. Links come from each source collection's own documented `ourairports_id` match; unlinked records within 1 km of each other are grouped into one candidate. ODbL, because OpenStreetMap is an input. Read the [AGENTS.md](AGENTS.md) guide.

## What a row is

| Entity kind | Rows |
|---|---:|
| OurAirports airport | 86,416 |
| candidate (not in OurAirports) | 17,534 |

`source_count` counts OurAirports (for OurAirports rows) plus each other source collection with
at least one linked record:

| source_count | Rows |
|---|---:|
| 1 | 52,776 |
| 2 | 19,237 |
| 3 | 18,117 |
| 4 | 13,539 |
| 5 | 277 |
| 6 | 4 |

Records linked, by source collection:

| Source collection | Rows |
|---|---:|
| osm-aerodromes | 50,812 |
| wikidata-airports | 38,190 |
| us-faa-airports | 19,448 |
| humanitarian-airstrips | 2,490 |
| fr-ign-aerodromes | 1,350 |
| natural-earth-airports | 892 |
| ar-anac-airports | 693 |
| ca-bc-airports | 450 |
| au-wa-airstrips | 176 |
| nz-linz-aerodromes | 136 |
| ch-foca-aerodromes | 87 |
| nl-pdok-aerodromes | 26 |

38,100 OurAirports airports have an OpenStreetMap aerodrome linked; 41,513 rows carry
at least one Wikidata QID.

## How the links were made

Each source collection's builder matched its records to OurAirports and documents the rule in its own
README (codes first — ICAO, IATA, FAA or national code — then position within a stated distance).
This crosswalk does not re-match; it gathers those `ourairports_id` values. Records that matched
nothing are clustered: any two unmatched records from any sources within 1 km of each other
are put in the same candidate (single linkage, so a chain of near points becomes one candidate).

| Source collection | License | Record key in `records` |
|---|---|---|
| [ar-anac-airports](../../national/ar-anac-airports/README.md) | Creative Commons Attribution 4.0 International | `local` |
| [au-wa-airstrips](../../national/au-wa-airstrips/README.md) | Creative Commons Attribution 3.0 Australia | `CAST(objectid AS VARCHAR)` |
| [ca-bc-airports](../../national/ca-bc-airports/README.md) | Open Government Licence - British Columbia | `CAST(sequence_id AS VARCHAR)` |
| [ch-foca-aerodromes](../../national/ch-foca-aerodromes/README.md) | opendata.swiss terms of use: Open use. Must provide the source. (OPEN BY) | `icao` |
| [fr-ign-aerodromes](../../national/fr-ign-aerodromes/README.md) | Licence Ouverte / Open Licence version 2.0 (Etalab) | `cleabs` |
| [humanitarian-airstrips](../../national/humanitarian-airstrips/README.md) | Per dataset: CC BY (7 datasets) and Public Domain / CC0 (1 dataset), as stated on HDX | `source_dataset || ':' || source_resource || ':' || source_row` |
| [natural-earth-airports](../../reference/natural-earth-airports/README.md) | Public domain (Natural Earth terms of use) | `CAST(ne_id AS VARCHAR)` |
| [nl-pdok-aerodromes](../../national/nl-pdok-aerodromes/README.md) | Public Domain Mark 1.0 | `local_id` |
| [nz-linz-aerodromes](../../national/nz-linz-aerodromes/README.md) | Creative Commons Attribution 4.0 International | `record_key` |
| [osm-aerodromes](../../openstreetmap/osm-aerodromes/README.md) | Open Database License 1.0 | `osm_type || '/' || osm_id` |
| [us-faa-airports](../../national/us-faa-airports/README.md) | Public domain (work of the US Government, 17 U.S.C. § 105) | `arpt_id` |
| [wikidata-airports](../../reference/wikidata-airports/README.md) | Creative Commons CC0 1.0 Universal (Wikidata licensing) | `qid` |

## Caveats

- A link is only as good as the source builder's match. Check `records` and the source collection's
  match columns (`ourairports_match`, distance) before you rely on a single link.
- Candidates are not verified airports. A candidate from one source may be a heliport on a hospital roof,
  a closed field, or a record with a wrong position.
- Several records of one source can link to one airport (an OSM outline and a separate OSM node, for example).

## Licence and attribution

ODbL 1.0, as a database derived from OpenStreetMap. Contains: OurAirports (public domain); FAA NASR (public domain); © OpenStreetMap contributors,
[ODbL](https://www.openstreetmap.org/copyright), via Overture Maps; IGN – BD TOPO® ([Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/));
Swiss FOCA (open use, source must be provided); Kadaster TOP10NL via PDOK (Public Domain Mark);
Argentina Ministerio de Transporte ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/));
Contains information licensed under the [Open Government Licence – British Columbia](https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc);
Western Australia Department of Transport ([CC BY 3.0 AU](https://creativecommons.org/licenses/by/3.0/au/));
Land Information New Zealand, NZ Topo ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/));
humanitarian datasets on [HDX](https://data.humdata.org/) (CC BY / CC0, see that collection);
Wikidata (CC0) and Natural Earth (public domain) where those collections are built.

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`airport-crosswalk.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-crosswalk/airport-crosswalk.parquet) | 7.4 MB |
| PMTiles | [`airport-crosswalk.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/airport-crosswalk/airport-crosswalk.pmtiles) | 49.1 MB |

Row count: 103,950 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| How many sources know this airport (default) | Pale to dark blue by the number of sources that have a record for this airport, OurAirports included: 1 (grey), 2, 3, 4, 5 or more. Candidate airports missing from OurAirports count only the sources that have them. |
| OurAirports airport or candidate | Blue points are OurAirports airports; orange points are candidate airports that one or more other sources have and OurAirports does not. |
| Linked to an OpenStreetMap aerodrome | Green points have at least one OpenStreetMap aerodrome linked; grey points have none. |
| Linked to a Wikidata item | Purple points carry at least one Wikidata QID, from an OSM wikidata tag, Natural Earth or the Wikidata collection; grey points carry none. |
| OurAirports type | OurAirports airports coloured by OurAirports type (large, medium, small, seaplane base, heliport); closed airports and candidates are grey context. |

## Source and license

Producer: [OurAirports](https://ourairports.com/), [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [Federal Aviation Administration](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/), [National and humanitarian producers listed in the README](https://github.com/portolan-mirrors/global-airports-catalog/tree/main/docs/research).
Original source: [Computed from every source collection in this catalog](https://github.com/portolan-mirrors/global-airports-catalog).

Mirrored release: **see collection.json `updated`**.

License: [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). This collection combines every source in the catalog, including OpenStreetMap (ODbL 1.0), so it is a derived database under the ODbL and is offered under the ODbL. The attribution and licence terms of every input also apply: OurAirports (public domain), FAA NASR (public domain), OpenStreetMap contributors (ODbL), IGN BD TOPO (Licence Ouverte 2.0), Swiss FOCA (open use, source must be provided), Kadaster/PDOK (Public Domain Mark), Argentina Ministerio de Transporte (CC BY 4.0), Province of British Columbia (Open Government Licence – British Columbia), Western Australia Department of Transport (CC BY 3.0 AU), the HDX humanitarian datasets (CC BY / CC0), and, where present, Wikidata (CC0) and Natural Earth (public domain). The README lists the required attribution for each.

Attribution: *Portolan Mirrors global airports crosswalk; contains OurAirports (public domain), FAA NASR (public domain), © OpenStreetMap contributors (ODbL), IGN BD TOPO (Licence Ouverte), FOCA, Kadaster, Argentina Ministerio de Transporte (CC BY 4.0), Open Government Licence – British Columbia, WA Department of Transport (CC BY 3.0 AU), HDX contributors (CC BY), Wikidata (CC0), Natural Earth*

Cite as: *Portolan Mirrors. Global airport crosswalk across OurAirports, OpenStreetMap, national registers and reference datasets. https://github.com/portolan-mirrors/global-airports-catalog*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
