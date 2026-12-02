# Airports (OurAirports)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

Every place a pilot can land in [OurAirports](https://ourairports.com/): 86,416 airports, private strips, heliports, seaplane bases, balloonports and closed fields in 247 countries and territories, as points. OurAirports is a community-edited database run by David Megginson and released to the public domain; it is rebuilt every night. Each row carries the ICAO, IATA, GPS and national codes, the OurAirports type, whether the airport has scheduled airline service, elevation, and the municipality it serves. This catalog adds runway summaries from the [runways](../runways/README.md) collection (longest open runway, best surface, lighting) and counts of [frequencies](../frequencies/README.md) and [navaids](../navaids/README.md). The `id` column is the stable key. Read the [AGENTS.md](AGENTS.md) guide for join keys to FAA, Wikidata and OpenStreetMap, and for the quirks of the type and code columns.

Snapshot: OurAirports nightly dump downloaded **2026-12-02**. The CSVs carry no
per-row timestamps, so the download date is the version.

## What a row is

One row per OurAirports airport record: a location where aircraft land or once landed.
OurAirports sorts records into seven types. The definitions come from the
[OurAirports map legend](https://ourairports.com/help/); OurAirports publishes no traffic or size threshold behind them.

| Type | Rows | With scheduled service | OurAirports definition |
|---|---:|---:|---|
| `large_airport` | 1,174 | 1,153 | Land airport with scheduled major airline service with millions of passengers a year, or a major military base. |
| `medium_airport` | 4,106 | 2,115 | Land airport with scheduled regional airline service, or regular general aviation or military traffic. |
| `small_airport` | 42,792 | 866 | Land airport with little or no scheduled service, light general aviation traffic. |
| `seaplane_base` | 1,274 | 89 | Docking/fueling area for seaplanes, with no facilities for land aircraft. |
| `heliport` | 23,302 | 105 | Helicopter pad(s) with no runways available for fixed-wing aircraft. |
| `balloonport` | 62 | 0 | OurAirports publishes no definition for this type. |
| `closed` | 13,706 | 9 | Any type of airport that is no longer operational. |

The data dictionary lists the closed type as `closed_airport`; the data says `closed`. Filter on `closed`.

## Coverage and completeness

- 10,756 rows (12.4%) have an ICAO code, 9,054 (10.5%) an IATA code,
  and 4,337 (5.0%) are flagged with scheduled airline service.
- 41,316 rows (47.8%) have only an OurAirports-generated `ident` such as `KR-0234`:
  these are real places with no code that OurAirports knows of, mostly small strips, heliports and closed fields.
- 43,940 rows (50.8%) have no runway rows in OurAirports, so the runway summary
  columns are empty for them. Elevation is missing for 14,973 rows.
- Coverage follows volunteer effort and the sources OurAirports has drawn on. The United States has by far
  the most records; OurAirports [credits](https://ourairports.com/about.html) the US government for "free
  airport and aviation weather data through the FAA".

| Country | Name | Rows |
|---|---|---:|
| US | United States | 32,729 |
| BR | Brazil | 8,144 |
| JP | Japan | 3,748 |
| CA | Canada | 3,369 |
| AU | Australia | 2,795 |
| MX | Mexico | 2,696 |
| RU | Russia | 1,852 |
| FR | France | 1,789 |
| GB | United Kingdom | 1,615 |
| DE | Germany | 1,435 |

OurAirports gives "no guarantee of accuracy or fitness for use". Use the FAA and other national
collections in this catalog where you need an official record, and the
[crosswalk](../../derived/airport-crosswalk/README.md) to move between them.

## Fixing the data

OurAirports is edited by its users. Each row's `ourairports_url` opens the airport's page, where
anyone with a free account can edit it, and the problem-report button above the satellite view
handles what users cannot change themselves (duplicates, deletions, ident changes). Fixes reach
this catalog on its next rebuild. Do not file data corrections against this mirror.

## Further reading

- OurAirports [data downloads page](https://ourairports.com/data/), [data dictionary](https://ourairports.com/help/data-dictionary.html), [map legend and help](https://ourairports.com/help/)
- [OurAirports data repository on GitHub](https://github.com/davidmegginson/ourairports-data)
- [About OurAirports and its credits](https://ourairports.com/about.html)
- Chen et al., [Assessing completeness of global airport data in OSM](https://ica-adv.copernicus.org/articles/4/3/2023/) (2023), which uses OurAirports as the reference
- This catalog's [research dossier on OurAirports](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/ourairports.md), with the profiling queries behind every number here

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`airports.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.parquet) | 6.3 MB |
| PMTiles | [`airports.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/airports/airports.pmtiles) | 30.5 MB |

Row count: 86,416 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Airport type (default) | OurAirports' own category: red large airports, orange medium, blue small, green seaplane bases, purple heliports, yellow balloonports and grey closed fields. Large and medium airports are drawn bigger and on top. |
| Scheduled airline service | Only the airports OurAirports flags as having scheduled airline service today, coloured by type; every other airport is a faint grey dot. |
| Longest open runway (feet) | Light-to-dark red steps by the length of each airport's longest open runway: under 3,000 ft, 3,000-4,999, 5,000-7,999, 8,000-9,999, 10,000-11,999 and 12,000 ft or more. Airports with no runway length are a small grey layer underneath. |
| Best runway surface | Indigo airports have at least one paved open runway, brown ones only unpaved strips, blue ones only water lanes; lilac airports have runways of unclassified surface and grey ones have no runway rows at all. |
| Elevation (metres) | Blue for airports below sea level, then green-to-brown steps by field elevation: 0-249 m, 250-499, 500-999, 1,000-1,999, 2,000-2,999, 3,000-3,999 and 4,000 m or more. Airports with no elevation are a grey layer underneath. |
| Which codes an airport has | Dark blue airports carry both an ICAO and an IATA code, mid blue ICAO only, gold IATA only, light blue only a GPS or national code, grey only an OurAirports-generated ident. |
| Heliports, seaplane bases and balloonports | Only the non-runway landing sites: purple heliports, green seaplane bases and yellow balloonports. Closed sites and runway airports are hidden. |
| Closed airports by continent | The fields OurAirports lists as no longer operational, coloured by continent; every open site is hidden. |
| Large and medium airports with codes | Large and medium airports only, coloured by type and labelled with the IATA code (or ICAO where there is no IATA) from zoom 4 and the name from zoom 8. |

## Source and license

Producer: [OurAirports](https://ourairports.com/).
Original source: [OurAirports open data downloads](https://ourairports.com/data/).
Original files:

- [airports.csv, OurAirports nightly dump (original)](https://davidmegginson.github.io/ourairports-data/airports.csv)
- [countries.csv, OurAirports country names joined in (original)](https://davidmegginson.github.io/ourairports-data/countries.csv)
- [regions.csv, OurAirports subdivision names joined in (original)](https://davidmegginson.github.io/ourairports-data/regions.csv)
- [OurAirports data dictionary](https://ourairports.com/help/data-dictionary.html)

Mirrored release: **see collection.json `updated`**.

License: [Public domain (OurAirports terms of use)](https://ourairports.com/data/). OurAirports states on its data page that all data is released to the public domain and comes with no guarantee of accuracy or fitness for use. Credit is requested but not required. STAC has no SPDX identifier for an unlicensed public-domain dedication, so `license` is `other` with this link.

Attribution: *OurAirports (https://ourairports.com/), public domain*

Cite as: *Megginson, D. and contributors. OurAirports open data, airports.csv. https://ourairports.com/data/*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
