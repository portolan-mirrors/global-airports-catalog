# Source gaps: airports missing from OurAirports or OpenStreetMap

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/derived/source-gaps/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

Where the open sources disagree: 17,534 airports that at least one source in this catalog has and OurAirports does not, and 34,609 open OurAirports airports that no OpenStreetMap aerodrome or airfield feature links to. A gap corroborated by several sources is a strong lead for an edit to [OurAirports](https://ourairports.com/) or [OpenStreetMap](https://www.openstreetmap.org/); a gap found in one source only may be a matching miss or a record that should not exist. Built from the [airport crosswalk](../airport-crosswalk/README.md). ODbL.

## The two kinds of gap

| Gap | Rows |
|---|---:|
| not in OpenStreetMap | 34,609 |
| not in OurAirports | 17,534 |

**Not in OurAirports.** Candidate airports from the crosswalk. How many independent sources have each one:

| Sources that have it | Rows |
|---|---:|
| 1 | 16,932 |
| 2 | 565 |
| 3 | 37 |

By source (a candidate found in several sources counts once per source):

| Source collection | Rows |
|---|---:|
| osm-aerodromes | 12,712 |
| wikidata-airports | 3,197 |
| humanitarian-airstrips | 1,360 |
| fr-ign-aerodromes | 389 |
| us-faa-airports | 353 |
| ca-bc-airports | 79 |
| au-wa-airstrips | 35 |
| nz-linz-aerodromes | 23 |
| ar-anac-airports | 11 |
| ch-foca-aerodromes | 7 |
| natural-earth-airports | 7 |

**Not in OpenStreetMap.** Open OurAirports airports (large, medium, small, seaplane base, heliport) that
no OSM aerodrome links to and no OSM runway, taxiway or apron lies inside. By type:

| OurAirports type | Rows |
|---|---:|
| heliport | 22,341 |
| small_airport | 11,776 |
| seaplane_base | 438 |
| medium_airport | 50 |
| large_airport | 4 |

Top countries:

| Country | Airports |
|---|---:|
| US | 11,644 |
| BR | 4,863 |
| JP | 3,078 |
| MX | 1,632 |
| KR | 1,307 |
| AU | 961 |
| CA | 910 |
| RU | 686 |
| VE | 553 |
| PH | 488 |

Gaps that carry an ICAO or IATA code: not in OurAirports 3,140, not in OpenStreetMap 2,344.

## Using it to improve the sources

- Add a missing airport to OurAirports through its [add-airport page](https://ourairports.com/) (sign in first),
  or report a problem with an existing one from its page.
- Map a missing aerodrome in OpenStreetMap following
  [Tag:aeroway=aerodrome](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Daerodrome); check imagery and the
  source licence before copying any position: positions from these sources may not be copied into OSM unless
  their licence allows it.
- Prefer gaps corroborated by two or more sources, and coded airports.

## Licence and attribution

ODbL 1.0. Contains: OurAirports (public domain); FAA NASR (public domain); © OpenStreetMap contributors,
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
| GeoParquet | [`source-gaps.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/source-gaps/source-gaps.parquet) | 3.0 MB |
| PMTiles | [`source-gaps.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/derived/source-gaps/source-gaps.pmtiles) | 13.5 MB |

Row count: 52,143 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Which source is missing the airport (default) | Orange points are airports other sources know but OurAirports does not; purple points are open OurAirports airports with no OpenStreetMap aerodrome linked. |
| Missing from OurAirports: how many sources agree | Only the airports missing from OurAirports, light to dark by how many independent sources have them: 1, 2, 3 or more. Several sources agreeing makes a real gap likely. |
| Missing from OpenStreetMap, by OurAirports type | Only the OurAirports airports with no OpenStreetMap aerodrome, coloured by OurAirports type: red large, orange medium, blue small, green seaplane base, purple heliport. |
| Missing from OurAirports, by first source | Only the airports missing from OurAirports, coloured by the first source (alphabetically) that has them. |
| Gaps that carry an ICAO or IATA code | Gaps whose record carries an ICAO or IATA code, by gap type; coded airports missing from a source are the most surprising gaps. Others are grey context. |

## Source and license

Producer: [OurAirports](https://ourairports.com/), [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [Federal Aviation Administration](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/), [National and humanitarian producers listed in the README](https://github.com/portolan-mirrors/global-airports-catalog/tree/main/docs/research).
Original source: [Computed from every source collection in this catalog](https://github.com/portolan-mirrors/global-airports-catalog).

Mirrored release: **see collection.json `updated`**.

License: [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). This collection combines every source in the catalog, including OpenStreetMap (ODbL 1.0), so it is a derived database under the ODbL and is offered under the ODbL. The attribution and licence terms of every input also apply: OurAirports (public domain), FAA NASR (public domain), OpenStreetMap contributors (ODbL), IGN BD TOPO (Licence Ouverte 2.0), Swiss FOCA (open use, source must be provided), Kadaster/PDOK (Public Domain Mark), Argentina Ministerio de Transporte (CC BY 4.0), Province of British Columbia (Open Government Licence – British Columbia), Western Australia Department of Transport (CC BY 3.0 AU), the HDX humanitarian datasets (CC BY / CC0), and, where present, Wikidata (CC0) and Natural Earth (public domain). The README lists the required attribution for each.

Attribution: *Portolan Mirrors global airports crosswalk; contains OurAirports (public domain), FAA NASR (public domain), © OpenStreetMap contributors (ODbL), IGN BD TOPO (Licence Ouverte), FOCA, Kadaster, Argentina Ministerio de Transporte (CC BY 4.0), Open Government Licence – British Columbia, WA Department of Transport (CC BY 3.0 AU), HDX contributors (CC BY), Wikidata (CC0), Natural Earth*

Cite as: *Portolan Mirrors. Airports found in one open source but missing from another. https://github.com/portolan-mirrors/global-airports-catalog*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
