# Wikidata airports

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

Every item on Wikidata that carries an ICAO (P239), FAA (P240) or, for items that are aerodromes, IATA (P238) airport code: 38,735 items, queried on 2026-12-02 with flat SPARQL queries against the Wikidata Query Service. Each row has the item's coordinates (kept as a null geometry where Wikidata has none), instance-of class, country, operator, state of use, opening dates, English label and its most recent annual patronage figure (P3872) with the year it refers to, plus this catalog's link to the matching [OurAirports](../../ourairports/airports/README.md) row. Wikidata is crowd-sourced: the patronage figures mix sources and counting bases, so treat them as leads, not as a statistical series; [passenger-traffic](../passenger-traffic/README.md) holds figures from named statistical offices.

Release: Wikidata Query Service results fetched **2026-12-02** (UTC). Wikidata changes continuously, so a later query returns other rows and figures.

## What a row is

One Wikidata item, identified by `qid`. The collection holds items that satisfy at least one of:

- the item has an ICAO airport code (P239);
- the item has an FAA airport code (P240);
- the item has an IATA airport code (P238) **and** an `instance of` (P31) value that is `aerodrome` (Q62447) or one of its subclasses. P238 is also used on railway stations and cities, so an IATA code alone is not enough.

Wikidata returned 38,878 items with any of the three codes; 143 had only an IATA code and no aerodrome class and were dropped, leaving **38,735**. 68 of those carry an ICAO or FAA code but no aerodrome class in P31 (class `not an aerodrome class`), and are kept because the code is the condition.
This is not a list of airports by definition: it is whatever Wikidata editors have given an airport code, including heliports, closed fields and a few oddities.

| `class_group` | Rows |
|---|---:|
| airport | 15,567 |
| aerodrome | 9,669 |
| heliport | 6,298 |
| commercial traffic aerodrome | 3,265 |
| international airport | 1,268 |
| airbase | 1,057 |
| other aerodrome subclass | 577 |
| seaplane base | 540 |
| airstrip | 260 |
| glider airfield | 166 |
| not an aerodrome class | 68 |

Of the rows, 38,421 have coordinates and **314 have none** (null geometry; they are not in the tiles and not on the map).

## Patronage (P3872) and why not to rank airports with it

Wikidata describes patronage as "number of passengers, patrons or visitors in specified time period". It is used on airports, museums and stations alike. For airports the statements:

- mix counting bases (arrivals plus departures, boardings only, with or without transit), without saying which in the value;
- come from different sources and years for different airports; the year is in `patronage_year`;
- are often monthly or otherwise partial: of 152,721 patronage statements on these items, only 67,508 qualified here (year precision, not deprecated, no `applies to part` qualifier), on 5,197 of the 5,358 items that have any statement. Time precision of all statements: precision 10: 77,383, precision 9: 75,238, precision none: 99, precision 11: 1.

This collection carries each item's latest qualifying statement: 5,197 items, of which 4,897 are above zero and 300 equal 0. Years of the figures, newest first: 2026 (1), 2025 (264), 2024 (201), 2023 (133), 2022 (1,279), 2021 (372), 2020 (138), 2019 (1,711). Largest: Hartsfield–Jackson Atlanta International Airport (ATL): 106,302,208 in 2025; Dubai International Airport (DXB): 95,200,000 in 2025; Tokyo International Airport (HND): 85,900,617 in 2024; Dallas/Fort Worth International Airport (DFW): 85,660,127 in 2025; Shanghai Pudong International Airport (PVG): 84,994,548 in 2025.
The default map style is a step on this number. For traffic by source, definition and year use [passenger-traffic](../passenger-traffic/README.md), which keeps the counting basis in a column. Do not compare a `patronage` of one airport with another unless `patronage_year` agrees, and even then the bases may differ.

## Link to OurAirports

`ourairports_id` is derived. Candidates come from code equality (ICAO, FAA LID, IATA) and from equality of the English Wikipedia URL, in this order: `icao_code` (source ICAO = OurAirports icao_code); `ident` (source ICAO = OurAirports ident); `gps_code` (source ICAO = OurAirports gps_code); `local_code` (source FAA LID = OurAirports local_code); `faa_ident` (source FAA LID = OurAirports ident); `faa_k_gps_code` ('K' + source FAA LID = OurAirports gps_code); `faa_k_icao` ('K' + source FAA LID = OurAirports icao_code or ident); `iata_code` (source IATA = OurAirports iata_code); `wikipedia_link` (source English Wikipedia URL = OurAirports wikipedia_link). A candidate is accepted when the two points are within 5 km (`high`), or within 20 km with a normalised-name Jaro-Winkler similarity of at least 0.70 (`medium`); where the source has no coordinate the candidate is accepted unchecked (`unchecked`). Where several OurAirports rows are accepted, the one on which most rules agree wins, then the best confidence, then the best rule, then the nearest, then a row that is not closed. A record with no accepted candidate falls back to the nearest OurAirports row of a compatible family (airport, heliport, seaplane base) within 500 m with similarity at least 0.85, or within 1 km with similarity at least 0.90 (`spatial_name`, `medium`). Names are lower-cased, stripped of accents and of words such as international, airport, airfield, regional and municipal before comparing. The thresholds are the research dossier's proposals from one snapshot and are not validated against labelled pairs.

A Wikidata item can have several codes, and each is tried; the best candidate (high before medium, more agreeing rules first, then nearest) is kept.
Result: **35,317 of 38,735** items (91.2%) matched; by confidence high: 33,259, no OurAirports match: 3,418, medium: 1,924, unchecked: 134. By winning rule:

| Rule | Rows |
|---|---:|
| `local_code` | 15,613 |
| `icao_code` | 9,422 |
| `ident` | 6,076 |
| `none` | 3,418 |
| `spatial_name` | 1,582 |
| `gps_code` | 1,263 |
| `faa_ident` | 477 |
| `iata_code` | 475 |
| `wikipedia_link` | 385 |
| `faa_k_icao` | 24 |

Match rates in sub-populations (matched share, and the share matched with `high` confidence):

| Rows | Count | Matched | High confidence |
|---|---:|---:|---:|
| with ICAO | 20,592 | 87.1% | 82.3% |
| with IATA | 9,203 | 97.7% | 95.2% |
| with only an FAA identifier | 17,565 | 96.2% | 90.5% |
| with a patronage figure | 5,197 | 98.9% | 97.4% |
| with coordinates | 38,421 | 91.6% | 86.6% |
| without coordinates | 314 | 42.7% | 0.0% |
| heliports | 6,298 | 92.4% | 91.0% |
| in use | 3,598 | 99.6% | 99.1% |

Distance between the Wikidata and OurAirports points: median 0.05 km, 90th percentile 0.72 km, maximum 19.7 km. 324 OurAirports rows are the match of more than one item (for example duplicate items for one airport). The highest-patronage items left unmatched: Bazhong Enyang Airport (BZX): 250,848 in 2022; Shuozhou Zirun Airport (SZH): 195,955 in 2025; Thursday Island Airport (TIS): 95,957 in 2022; Tonghua Sanyuanpu Airport (TNH): 92,450 in 2022; Tumxuk Tangwangcheng Airport (TWC): 91,902 in 2022.
The distance and similarity thresholds are the proposals of the research dossier; they have not been tested against a labelled set of pairs, so treat `medium` and `unchecked` as leads.

## Quirks

- Coordinates: 6,259 items have more than one distinct coordinate; one is chosen (preferred rank, else first by text). Check `n_coords`.
- `icao`, `iata` and `faa` hold one value each; additional values are in `other_codes`.
- `operator` can be a QID, not a name, where the operator item has no English label.
- Dates (`opening_date`, `inception_date`, `closed_date`) are as stored, so a date known only to the year reads YYYY-01-01.
- `operational_status` is empty on most rows; absence does not mean the airport is open.
- Items with patronage only in months, or only for part of the airport, show no `patronage` here.

## Licence

Wikidata's licensing page says: "All structured data in the main, property and lexeme namespaces is made available under the Creative Commons CC0 License; text in other namespaces is made available under the Creative Commons Attribution-Sharealike License." ([Wikidata:Licensing](https://www.wikidata.org/wiki/Wikidata:Licensing)). Everything here is structured data from the main namespace, so CC0 applies; no attribution is required. The `ourairports_*` columns are computed from public-domain OurAirports data.

## Fixing the data

Edit Wikidata itself ([WikiProject Airports](https://www.wikidata.org/wiki/Wikidata:WikiProject_Airports)); a fix reaches this catalog at the next query run. Do not file data corrections against this mirror; file problems with the OurAirports link or the class and status groupings here.

## Further reading

- [Wikidata:Licensing](https://www.wikidata.org/wiki/Wikidata:Licensing)
- [Wikidata Query Service user manual](https://www.mediawiki.org/wiki/Wikidata_Query_Service/User_Manual) (rate limits, the reason the queries here are small and paced)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/identifiers-traffic.md), section 1

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`wikidata-airports.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/wikidata-airports.parquet) | 2.5 MB |
| PMTiles | [`wikidata-airports.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/wikidata-airports/wikidata-airports.pmtiles) | 15.2 MB |

Row count: 38,735 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Latest annual patronage (passengers) (default) | Items with a stated annual patronage (P3872), stepped from pale yellow (under 100,000) through orange and red to dark maroon (50 million or more); bigger dots for bigger figures. Items without a figure are a faint grey context layer. The figure is Wikidata's most recent year-precision statement, whatever its source or counting basis; see the README before comparing airports. |
| Instance-of class (class_group) | Colour by the most specific aerodrome class among the item's `instance of` (P31) values, in this catalog's precedence order: heliport, seaplane base, glider airfield, airstrip, airbase, international airport, commercial traffic aerodrome, airport, aerodrome; other subclasses of aerodrome, and items with no aerodrome class, are separate classes. |
| Which airport codes the item has | Teal: both ICAO (P239) and IATA (P238). Blue: ICAO only. Orange: IATA only. Brown: only an FAA identifier (P240). Shows how far each code system reaches. |
| Operational status (P5817) | Green: state of use is an in-use value. Red: decommissioned, abandoned, closed or similar. Blue: proposed, under construction or built but not yet in use. Grey: no state of use stated, which is most items. |
| Year of the patronage figure | Items with a patronage figure, coloured by the year it refers to: grey is before 2019; light to dark blue is 2019, 2020 to 2021, 2022, 2023, 2024 and 2025 or later. A figure from 2019 and one from 2024 are not comparable for traffic recovery after the pandemic. |
| Match to OurAirports | Teal: matched to an OurAirports row within 5 km. Amber: matched with a looser test (5 to 20 km with similar names, or by position and name). Purple: matched by code but the item has no coordinates to check against. Red: no match. |
| Airports over a million passengers, labelled | Items with a patronage of one million or more, coloured as in the default style, labelled with the IATA code (ICAO where there is none) from zoom 3 and with the English label from zoom 6. |

## Source and license

Producer: [Wikidata](https://www.wikidata.org/).
Original source: [Wikidata Query Service (items with an ICAO, IATA or FAA airport code)](https://www.wikidata.org/wiki/Q1248784).
Original files:

- [Wikidata Query Service SPARQL endpoint (queries are listed in AGENTS.md)](https://query.wikidata.org/sparql)
- [Wikidata licensing](https://www.wikidata.org/wiki/Wikidata:Licensing)

Mirrored release: **2026-12-02**.

License: [Creative Commons CC0 1.0 Universal (Wikidata licensing)](https://www.wikidata.org/wiki/Wikidata:Licensing). Wikidata's licensing page says: "All structured data in the main, property and lexeme namespaces is made available under the Creative Commons CC0 License; text in other namespaces is made available under the Creative Commons Attribution-Sharealike License." Every value in this collection is structured data from the main namespace, so CC0 applies and no attribution is required. The derived `ourairports_*` columns are computed by this catalog from public-domain OurAirports data.

Attribution: *Wikidata (CC0, no attribution required)*

Cite as: *Wikidata contributors. Wikidata items with ICAO, IATA or FAA airport codes, queried via the Wikidata Query Service. https://www.wikidata.org/*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
