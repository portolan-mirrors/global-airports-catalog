# Frequencies (OurAirports)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

The 30,403 radio frequencies in [OurAirports](https://ourairports.com/), at 11,227 airports in 236 countries, as points. A frequency has no position of its own, so each row takes **the point of its airport** (derived), and the rows of one airport are stacked on that point. OurAirports is a community-edited database run by David Megginson and released to the public domain; it is rebuilt every night. Each row has the free-text type (TWR, GND, ATIS, CTAF and hundreds of others), the description a pilot would use to call, and the frequency in MHz. This catalog adds the airport's name, type and country and a `type_group` that sorts the free-text types into tower, ground, approach/departure, clearance delivery, area control, ATIS/weather, CTAF/UNICOM/advisory and other. Join to the [airports](../airports/README.md) collection on `airport_ref = id`. Read the [AGENTS.md](AGENTS.md) guide for quirks and tested queries.

Snapshot: OurAirports nightly dump downloaded **2026-12-02**. The CSVs carry no
per-row timestamps, so the download date is the version.

## What a row is, and where it is drawn

One row per OurAirports frequency record: a frequency, its type text and a description, at one airport. The
[data dictionary](https://ourairports.com/help/data-dictionary.html) says the same frequency may appear more than once at an airport, serving different functions.
1,315 airport and frequency pairs occur on more than one row here.

**The geometry is the airport's position, not a position of the frequency.** All 30,403 rows have a point, and all rows of an
airport share it: the 11,227 airports give 11,225 distinct points. An airport has a median of
2 rows and at most 31, so on a map the points are stacked and only the top row of each pile shows. The styles draw the
tower row last, then ground, approach/departure and so on (`group_rank`); click through or use the GeoParquet to see all rows of an airport.
Distinct frequencies in the tiles: 30,401 at z10, 5,599 at z8, 1,061 at z6 (of 30,403 rows); lower zooms thin the piles, and the finest zoom holds all or nearly all rows.

| Airport type | Frequency rows |
|---|---:|
| small_airport | 13,852 |
| medium_airport | 10,661 |
| large_airport | 4,985 |
| closed | 718 |
| heliport | 173 |
| seaplane_base | 12 |
| balloonport | 2 |

## type_group

`type` is free text: 574 distinct strings, 521 after upper-casing. OurAirports lists TWR, ATF/CTAF, GND,
RMP, ATIS, RCO, ARR, DEP, UNICOM and RDO as examples only and defines no type. `type_group` is this catalog's grouping. The rule, in order:

1. The whole upper-cased type A/D or A/G is mapped directly.
2. Otherwise the text is split on every character that is not A-Z, and the first token in the table decides (`APP/DEP` is approach/departure, `TWR/APP` is tower, `CLNC DEL` is clearance delivery).
3. Everything else is `other`. Only `type` is read, never `description`.

| type_group | Rows | Airports | Tokens (the standard abbreviations this catalog reads them as) |
|---|---:|---:|---|
| tower | 3,536 | 3,343 | TWR, TOWER |
| ground | 1,702 | 1,639 | GND, GROUND, GMC, SMC |
| approach/departure | 4,127 | 3,452 | APP, APPR, APPROACH, DEP, ARR and the whole string A/D |
| clearance delivery | 772 | 765 | CLD, DEL, DELIVERY, DLV |
| area control | 1,438 | 1,419 | CNTR, CENTER, CENTRE, CTR, ACC, ARTC |
| ATIS/weather | 3,162 | 3,025 | ATIS, AWOS, ASOS, AWIS, VOLMET, WEATHER, WX |
| CTAF/UNICOM/advisory | 8,241 | 7,654 | CTAF, ATF, UNICOM, UNIC, MULTICOM, AFIS, SAFETYCOM, SAFETY, MF, MBZ, AAS and the whole string A/G |
| other | 7,425 | 5,269 | every other `type` string, including `MISC`, `RDO`, `INFO`, `FSS`, `OPS`, `PMSV` |

The `other` group is 24.4% of rows across 338 distinct strings; the largest are:

| type (upper-cased) | Rows |
|---|---:|
| `MISC` | 2,192 |
| `RDO` | 1,562 |
| `INFO` | 763 |
| `FSS` | 513 |
| `OPS` | 318 |
| `PMSV` | 229 |
| `RADIO` | 195 |
| `RCO` | 181 |
| `RDR` | 144 |
| `POST` | 122 |
| `PTD` | 112 |
| `FIS` | 59 |

Those are left in `other` because their meaning is unclear or because they are not one of the groups (`MISC` and `RDO` say nothing about function). The raw `type` is always kept.

## Tower, advisory or neither

`airport_service_class` summarises an airport's rows: any tower row gives `has tower`; otherwise any CTAF/UNICOM/advisory row gives
`advisory frequency, no tower`. It reflects what OurAirports lists, not whether a tower is staffed.

| airport_service_class | Airports |
|---|---:|
| advisory frequency, no tower | 6,728 |
| has tower | 3,343 |
| neither tower nor advisory | 1,156 |

## Frequency values

`frequency_mhz` is as given. 27,790 rows (91.4%) lie in 118 to 137 MHz; the others, 2,613 rows, include 8 rows that are 0 or negative.
OurAirports calls the column a voice frequency and does not explain values outside that range.

| frequency_mhz | Rows |
|---|---:|
| < 30 | 391 |
| 30-107.99 | 724 |
| 108-117.99 | 709 |
| 118-136.99 | 27,790 |
| 137-299.99 | 331 |
| 300+ | 458 |

Frequencies per airport:

| Rows at the airport | Airports |
|---|---:|
| 1 | 3,662 |
| 2 | 2,998 |
| 3-4 | 3,126 |
| 5-9 | 1,292 |
| 10+ | 149 |

## Where

| Country | Frequency rows | Airports |
|---|---:|---:|
| US | 13,244 | 4,043 |
| AU | 3,945 | 1,472 |
| CA | 1,512 | 666 |
| DE | 1,336 | 532 |
| GB | 797 | 291 |
| FR | 537 | 215 |
| JP | 381 | 112 |
| BR | 344 | 169 |

OurAirports gives "no guarantee of accuracy or fitness for use"; frequencies change and a listed one may no longer be in use.
Use an official source (a national AIP) for flight planning.

## Fixing the data

OurAirports is edited by its users. Open the airport's page (`https://ourairports.com/airports/<airport_ident>/`),
where anyone with a free account can edit its frequencies. Fixes reach this catalog on its next rebuild. Do not file data corrections against this mirror.

## Further reading

- OurAirports [data downloads page](https://ourairports.com/data/), [data dictionary](https://ourairports.com/help/data-dictionary.html), [map legend and help](https://ourairports.com/help/)
- [OurAirports data repository on GitHub](https://github.com/davidmegginson/ourairports-data)
- This catalog's [research dossier on OurAirports](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/ourairports.md), with the profiling queries behind every number here

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`frequencies.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.parquet) | 0.9 MB |
| PMTiles | [`frequencies.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/frequencies/frequencies.pmtiles) | 9.1 MB |

Row count: 30,403 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Frequency type group (default) | Each frequency coloured by its type group: red tower, orange ground, purple approach/departure, pink clearance delivery, blue area control, teal ATIS/weather, green CTAF/UNICOM/advisory and grey other. Rows of one airport sit on one point; the highest-ranked group (tower first) is drawn on top. |
| Frequency (MHz) | Steps of frequency_mhz: under 30, 30-107, 108-117, 118-136, 137-299 and 300 MHz or more. Most rows lie in the 118-137 MHz step; the others are a thin minority worth checking, since OurAirports calls the column a voice frequency. |
| Tower or advisory frequency only | Each airport's frequencies summarised: red airports list a tower frequency, green ones list a CTAF, UNICOM or other advisory frequency but no tower, grey ones list neither. It describes the frequencies in OurAirports, not whether a tower is staffed. |
| Type of the airport | Each frequency coloured by the OurAirports type of its airport: vermilion large airports, orange medium, blue small, green seaplane bases, pink heliports, sky blue balloonports and grey closed airports. |
| Frequencies per airport | Steps of how many frequency rows an airport has: 1, 2, 3-4, 5-9 and 10 or more, from pale yellow to dark red. Busy airports with many frequencies stand out; every row of an airport shares the point. |
| Tower and ground with frequencies | Only tower and ground rows, coloured by group and labelled with the frequency in MHz from zoom 9 and the description from zoom 11. Other groups are hidden. |

## Source and license

Producer: [OurAirports](https://ourairports.com/).
Original source: [OurAirports open data downloads](https://ourairports.com/data/).
Original files:

- [airport-frequencies.csv, OurAirports nightly dump (original)](https://davidmegginson.github.io/ourairports-data/airport-frequencies.csv)
- [OurAirports data dictionary](https://ourairports.com/help/data-dictionary.html)

Mirrored release: **see collection.json `updated`**.

License: [Public domain (OurAirports terms of use)](https://ourairports.com/data/). OurAirports states on its data page that all data is released to the public domain and comes with no guarantee of accuracy or fitness for use.

Attribution: *OurAirports (https://ourairports.com/), public domain*

Cite as: *Megginson, D. and contributors. OurAirports open data, airport-frequencies.csv. https://ourairports.com/data/*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
