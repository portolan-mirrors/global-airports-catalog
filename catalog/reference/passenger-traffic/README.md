# Airport passenger traffic (Eurostat, FAA, Statistics Canada, BITRE)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

Annual passenger counts as one long table, 44,110 rows, one per airport, source, year and metric, from four open sources: Eurostat (EU and EFTA airports, avia_paoa), the US FAA (calendar-year enplanements), Statistics Canada (table 23-10-0253-01) and Australia's BITRE. The sources count different things (arrivals plus departures, or boardings only), so every row carries a `metric` and a `count_basis`, and the maps never put the two on one legend. Rows are matched to [OurAirports](../../ourairports/airports/README.md) and drawn at its point; unmatched rows stay in the table without a geometry. UK and Brazil are not included (licence unconfirmed).

## What a row is

One number: the passengers an airport handled in one year, as one source counts them. A row is identified by (`source`, `source_airport_key`, `metric`, `year`). The same airport appears once per source and metric
(Statistics Canada publishes two metrics, so a Canadian airport has two rows a year). Airports are matched to OurAirports, whose point is the row's geometry; it is **not** a position the source published.

| Source | Rows | Source airports | Matched to OurAirports | Years | Matched share of latest-year volume |
|---|---:|---:|---:|---|---:|
| BITRE | 3,690 | 101 | 99 (98.0%) | 1986 to 2024 | 99.9% |
| Eurostat avia_paoa | 12,646 | 854 | 788 (92.3%) | 1993 to 2025 | 95.6% |
| FAA enplanements | 23,907 | 3,117 | 3,088 (99.1%) | 2011 to 2025 | 100.0% |
| Statistics Canada 23-10-0253-01 | 3,867 | 548 | 407 (74.3%) | 2008 to 2025 | 100.0% |

| `metric` | Counts | Rows | Years |
|---|---|---:|---|
| `passenger_movements_rpt` | arrivals plus departures | 3,690 | 1986 to 2024 |
| `passengers_carried` | arrivals plus departures | 12,646 | 1993 to 2025 |
| `enplanements` | departures only (boardings) | 23,907 | 2011 to 2025 |
| `passengers_enplaned` | departures only (boardings) | 1,993 | 2008 to 2025 |
| `passengers_enplaned_deplaned` | arrivals plus departures | 1,874 | 2008 to 2025 |

## What each metric counts

These are the producers' own words wherever they give a definition, and a statement where they do not.

- **`passengers_carried`** (arrivals plus departures). Eurostat PAS_CRD, 'Passengers carried': 'All passengers on a particular flight (with one flight number) counted once only and not repeatedly on each individual stage of that flight. All revenue and non-revenue passengers whose journey begins or terminates at the reporting airport and transfer passengers joining or leaving the flight at the reporting airport. Excludes direct transit passengers.' All reporting types combined (schedule TOTAL, traffic coverage TOTAL), arrivals and departures together. Source: [Eurostat metadata](https://ec.europa.eu/eurostat/cache/metadata/en/avia_pa_esms.htm).

- **`enplanements`** (departures only (boardings)). FAA 'CY nn Enplanements': passenger boardings at the airport in the calendar year. The FAA page is titled 'Passenger Boarding (Enplanement) and All-Cargo Data for U.S. Airports' and lists the files as 'Passenger Boardings'; it gives no further definition. Source: [FAA](https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger). Roughly half of a two-way passenger count.

- **`passengers_enplaned_deplaned`** (arrivals plus departures). Statistics Canada 'Total, passengers enplaned and deplaned'. Enplaned is 'Traffic (passengers and cargo) which embarks and takes off from an airport in Canada'; deplaned is 'Traffic (passengers and cargo) which lands and disembarks at an airport in Canada'. The glossary does not say whether transit or transfer passengers are included. Source: [Airport Activity Survey glossary](https://www.statcan.gc.ca/en/statistical-programs/document/2701_D2_V1).

- **`passengers_enplaned`** (departures only (boardings)). Statistics Canada 'Passengers enplaned': 'Traffic (passengers and cargo) which embarks and takes off from an airport in Canada', passengers only. Source: [Airport Activity Survey glossary](https://www.statcan.gc.ca/en/statistical-programs/document/2701_D2_V1).

- **`passenger_movements_rpt`** (arrivals plus departures). BITRE 'Pax_Total': 'Airport passenger movement numbers are the sum of passenger arrivals and departures at each airport for Regular Public Transport operations only. Each domestic passenger generates two passenger movements (a departure and an arrival)... Each international passenger, however, generates only one passenger movement.' Regular public transport only; charter excluded. Source: [BITRE annual notes](https://data.gov.au/data/dataset/cc5d888f-5850-47f3-815d-08289b22f5a8/resource/0b22c80c-b05b-41f1-b6e5-4cd81eb5f1bf/download/annualnotes.txt).

## Comparing rows

- **Do not add or compare `enplanements` or `passengers_enplaned` with the two-way metrics.** A boarding count is about half of the arrivals plus departures for the same airport. This catalog derives no combined `passengers_comparable` column: converting boardings to a two-way figure would need an assumption that does not hold at airports with large transit or one-way flows, and none of the sources states one.
- The two-way metrics differ in detail too: Eurostat counts a passenger once per flight number and excludes direct transit; BITRE counts RPT movements only, and an international passenger is one movement (see its definition above); Statistics Canada's glossary does not say how transit is treated. They are the same order of quantity, not the same quantity.
- Years differ: BITRE is the year ended 30 June, the others are calendar years. Latest years per source (airports with that latest year):
  - BITRE: 2024: 101
  - Eurostat avia_paoa: 2025: 413, 2024: 8, 2023: 2, 2022: 3, 2021: 2, 2020: 4, 2019: 47, 2018: 5 ...
  - FAA enplanements: 2025: 1,676, 2024: 244, 2023: 176, 2022: 80, 2021: 59, 2020: 66, 2019: 123, 2018: 155 ...
  - Statistics Canada 23-10-0253-01: 2025: 114, 2024: 105, 2023: 63, 2022: 42, 2021: 54, 2020: 47, 2019: 30, 2018: 20 ...
- The default map and `is_latest_year` use each series' own last year, so an airport whose series ended in 2012 appears there with its 2012 figure; use the year style or filter `series_latest_year` for a fixed year.
- `change_vs_2019_pct` is a ratio inside one series (same source and metric), so it is the one measure that can be put across sources. It is null for airports that did not report in 2019 or have no later year (2,056 latest-year rows with a geometry have a value).

## Coverage gaps

- **United Kingdom: none.** Eurostat's series for UK airports (prefix `UK`, 86 airports) ends in 2019; the UK CAA publishes current data but its licence statement could not be confirmed, so it is not republished (listed as pending in the catalog's source assessment).
- **Brazil: none.** ANAC's data is open in practice but the licence page could not be read by an automated client; pending.
- Eurostat reports airports of the EU, EFTA and some other European countries above its reporting threshold; the FAA covers US airports with commercial service (enplanements only); Statistics Canada and BITRE cover airports in their own countries. Nothing here for Asia, Africa, the Middle East or South America except Turkey in Eurostat.
- Eurostat flags and Statistics Canada status codes are kept in `value_flag`: Eurostat avia_paoa `u`: 3,385.
- BITRE's annual file used is the year-ended-June table; its monthly file is not included.

## Link to OurAirports

`ourairports_id` is derived. Code-keyed sources (Eurostat by ICAO code, FAA by location identifier) go through the same ladder as the other reference collections: Candidates come from code equality (ICAO, FAA LID, IATA) and from equality of the English Wikipedia URL, in this order: `icao_code` (source ICAO = OurAirports icao_code); `ident` (source ICAO = OurAirports ident); `gps_code` (source ICAO = OurAirports gps_code); `local_code` (source FAA LID = OurAirports local_code); `faa_ident` (source FAA LID = OurAirports ident); `faa_k_gps_code` ('K' + source FAA LID = OurAirports gps_code); `faa_k_icao` ('K' + source FAA LID = OurAirports icao_code or ident); `iata_code` (source IATA = OurAirports iata_code); `wikipedia_link` (source English Wikipedia URL = OurAirports wikipedia_link). A candidate is accepted when the two points are within 5 km (`high`), or within 20 km with a normalised-name Jaro-Winkler similarity of at least 0.70 (`medium`); where the source has no coordinate the candidate is accepted unchecked (`unchecked`). Where several OurAirports rows are accepted, the one on which most rules agree wins, then the best confidence, then the best rule, then the nearest, then a row that is not closed. A record with no accepted candidate falls back to the nearest OurAirports row of a compatible family (airport, heliport, seaplane base) within 500 m with similarity at least 0.85, or within 1 km with similarity at least 0.90 (`spatial_name`, `medium`). Names are lower-cased, stripped of accents and of words such as international, airport, airfield, regional and municipal before comparing. The thresholds are the research dossier's proposals from one snapshot and are not validated against labelled pairs. The sources carry no coordinates, so these matches are `unchecked`: the code agrees but no distance could be tested. FAA keys are additionally required to land in a US state or territory, which removed a code collision (a US identifier that is also an ICAO code in Mexico).
Name-keyed sources (Statistics Canada, BITRE) are matched on normalised names within the same country (and province for Canada): equal name, equal municipality, name contained in the OurAirports name (eight characters or more) or Jaro-Winkler 0.95 or more. A short table of manual matches in the builder covers names the rule cannot reach (renamed airports, names that differ from the OurAirports municipality); every entry was checked and the builder stops if a code does not exist.
If two source keys land on the same OurAirports airport and their years overlap, only the larger series keeps the link (they may be one airport reported twice); 2 key(s) were unlinked this way: FR_LFSB, Winnipeg, Manitoba. If the years do not overlap they continue one series (a renamed airport).

| Source | Rule | Source airports |
|---|---|---:|
| BITRE | `name_exact` | 80 |
| BITRE | `municipality_exact` | 10 |
| BITRE | `manual_name_table` | 8 |
| BITRE | `none` | 2 |
| BITRE | `name_similar` | 1 |
| Eurostat avia_paoa | `icao_code` | 718 |
| Eurostat avia_paoa | `ident` | 68 |
| Eurostat avia_paoa | `none` | 66 |
| Eurostat avia_paoa | `gps_code` | 2 |
| FAA enplanements | `local_code` | 3,055 |
| FAA enplanements | `none` | 29 |
| FAA enplanements | `faa_k_icao` | 24 |
| FAA enplanements | `faa_ident` | 9 |
| Statistics Canada 23-10-0253-01 | `name_exact` | 329 |
| Statistics Canada 23-10-0253-01 | `none` | 141 |
| Statistics Canada 23-10-0253-01 | `municipality_exact` | 48 |
| Statistics Canada 23-10-0253-01 | `name_similar` | 18 |
| Statistics Canada 23-10-0253-01 | `manual_name_table` | 12 |

The largest latest-year figures left unmatched: Eurostat avia_paoa: PARIS airport system (FR_LF90, 2000): 73,498,299; Eurostat avia_paoa: ATHINAI airport (EL_LGAT, 2000): 13,345,671; Eurostat avia_paoa: BERLIN-TEGEL airport (DE_EDDT, 2020): 5,865,117; Eurostat avia_paoa: HANNOVER UIR airport (DE_EDVV, 2001): 5,030,071; Eurostat avia_paoa: FUNCHAL/MADEIRA I. airport (PT_LPFU, 2005): 2,319,705; Eurostat avia_paoa: Unknown airport - SLOVAKIA (SK_LZ99, 2005): 1,519,452; Eurostat avia_paoa: DONCASTER SHEFFIELD airport (UK_EGCN, 2019): 1,407,862; Eurostat avia_paoa: BALE-MULHOUSE airport (FR_LFSB, 2025): 926,010. Most unmatched Eurostat keys are old, closed or aggregate codes. Thresholds are the research dossier's proposals, not validated against a labelled set.
Largest latest-year two-way figures: İstanbul Airport (Eurostat, 2025): 84,512,620; London Heathrow Airport (Eurostat, 2019): 80,886,588; PARIS airport system (Eurostat, 2000): 73,498,299.

## Source and license

Each row carries its own `source_license` and `source_attribution`. The collection licence is `other` because four licences apply; reusing rows means keeping the attribution of each source you use.

- **Eurostat avia_paoa**: Eurostat's [copyright notice](https://ec.europa.eu/eurostat/help/copyright-notice) says the content "is licensed under the Creative Commons Attribution 4.0 International licence", that reuse "for commercial or non-commercial purposes is authorised provided the source is acknowledged" and that "you can re-use the content provided you acknowledge the source and indicate any changes you have made." Attribution used here: "Source: Eurostat (avia_paoa). Changes made: reshaped to one row per airport, year and metric; airports matched to OurAirports."
- **FAA**: the [FAA page](https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger) carries no licence statement. Under 17 U.S.C. 105(a), "Copyright protection under this title is not available for any work of the United States Government", so this catalog treats the data as public domain. That is this catalog's reading, not an FAA statement. Credit used: "Source: Federal Aviation Administration, Passenger Boarding (Enplanement) data."
- **Statistics Canada**: the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) grants "a worldwide, royalty-free, non-exclusive licence to: use, reproduce, publish, freely distribute, or sell the Information", and asks for the wording "Source: Statistics Canada, name of product, reference date." Attribution used here: "Source: Statistics Canada, Table 23-10-0253-01 Air passenger traffic at Canadian airports, annual, reference year (adapted by Portolan Mirrors)." The Open Licence is the Open Government Licence - Canada.
- **BITRE**: the data.gov.au catalogue record for [Airport Traffic Data](https://data.gov.au/data/dataset/airport-traffic-data) states `license_title` "Creative Commons Attribution 3.0 Australia" with licence URL http://creativecommons.org/licenses/by/3.0/au/. Attribution used here: "Source: Bureau of Infrastructure and Transport Research Economics (BITRE), Airport Traffic Data, CC BY 3.0 AU. Changes made: reshaped to one row per airport, year and metric; airports matched to OurAirports."

All four are reshaped here (one row per airport, year and metric; airports matched to OurAirports), which the Eurostat and BITRE licences ask to be indicated. OurAirports data used for matching and geometry is public domain.

## Fixing the data

Report a wrong figure to the publisher; a correction arrives with its next release and this catalog's next build. Wrong matches to OurAirports can be reported against this collection (give the source, key and the OurAirports ident you expect).

## Further reading

- [Eurostat avia_paoa metadata](https://ec.europa.eu/eurostat/cache/metadata/en/avia_pa_esms.htm); [FAA passenger boarding data](https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger); [Statistics Canada table 23-10-0253-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2310025301); [BITRE airport traffic data](https://data.gov.au/data/dataset/airport-traffic-data)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/identifiers-traffic.md), sections 4 and 5

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`passenger-traffic.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/passenger-traffic.parquet) | 0.9 MB |
| PMTiles | [`passenger-traffic.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/passenger-traffic/passenger-traffic.pmtiles) | 2.8 MB |

Row count: 44,110 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Latest figure, arrivals plus departures (default) | Each series' most recent year, for the sources that count passengers arriving and departing (Eurostat, Statistics Canada total, BITRE), stepped from pale yellow (under 100,000) to dark maroon (50 million or more). FAA boardings are not on this map because they are about half of a two-way count; see the 'boardings' style. Airports shown can have different latest years; see 'Year of the latest figure'. |
| Latest figure, boardings only | Each series' most recent year, for the sources that count passengers boarding only (FAA enplanements, Statistics Canada 'passengers enplaned'), stepped from pale to dark blue on a scale of half the two-way one: the bands are 50,000, 250,000, 500,000, 2.5 million, 5 million, 12.5 million and 25 million. Do not read a blue dot against a yellow-red dot of the two-way style. |
| Change from 2019 to the latest year | Percentage change of a series' latest year against its own 2019 value (same source and metric), red for falls and blue for rises: below -75%, -75 to -50, -50 to -25, -25 to -5, within 5% (white), +5 to +25, +25 to +50, +50% or more. A ratio inside one series, so it can sit on one legend across sources, but the latest year differs by source and airport. |
| Source | Colour by publisher: Eurostat (indigo), FAA (orange), Statistics Canada (red), BITRE (teal). Coverage map: UK and most of Africa, Asia and South America are missing from these four sources. |
| Year of the latest figure | Grey: latest figure from before 2019. Blue shades: 2019, 2020 to 2021, 2022, 2023, 2024, 2025 or later. Airports whose series ended years ago are still on the other maps with their last figure. |
| Counting basis | Orange: the figure counts arrivals plus departures. Blue: the figure counts boardings only (departures). Shows which airports can be read on which of the two maps. |
| Busiest airports, labelled | Two-way figures coloured as in the default style; airports with 10 million or more are labelled with the IATA code (or the source's code or name) from zoom 3 and with the OurAirports name from zoom 6. |

## Source and license

Producer: [Eurostat](https://ec.europa.eu/eurostat/), [Federal Aviation Administration](https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger), [Statistics Canada](https://www150.statcan.gc.ca/), [Bureau of Infrastructure and Transport Research Economics (BITRE)](https://www.bitre.gov.au/).
Original source: [Eurostat avia_paoa; FAA CY enplanements; Statistics Canada 23-10-0253-01; BITRE Australia airport traffic data](https://ec.europa.eu/eurostat/databrowser/view/avia_paoa/default/table).
Original files:

- [Eurostat avia_paoa bulk TSV (original)](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/avia_paoa/?format=TSV&compressed=true)
- [FAA passenger boarding (enplanement) data page (original)](https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger)
- [Statistics Canada 23-10-0253-01 full table CSV (original)](https://www150.statcan.gc.ca/n1/tbl/csv/23100253-eng.zip)
- [BITRE airport traffic data on data.gov.au (original)](https://data.gov.au/data/dataset/airport-traffic-data)

Mirrored release: **BITRE to 2024; Eurostat to 2025; FAA to 2025; Statistics Canada to 2025**.

License: [Mixed: per-row `source_license` (CC BY 4.0, US public domain, Open Government Licence - Canada, CC BY 3.0 AU)](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/catalog/reference/passenger-traffic/README.md#source-and-license). Rows come from four publishers under four licences, recorded per row in `source_license`: Eurostat, CC BY 4.0 (acknowledge the source and indicate changes); FAA, a work of the US federal government and not subject to US copyright (17 U.S.C. 105), a reading by this catalog because the FAA page states no licence; Statistics Canada, Statistics Canada Open Licence (the licence names the wording "Source: Statistics Canada, name of product, reference date"); BITRE, Creative Commons Attribution 3.0 Australia. Anyone reusing rows must keep each row's attribution. See the README for the exact wording per source.

Attribution: *Eurostat (avia_paoa), CC BY 4.0; FAA, Passenger Boarding (Enplanement) data; Statistics Canada, Table 23-10-0253-01, Open Government Licence - Canada; BITRE, Airport Traffic Data, CC BY 3.0 AU. Changes made: reshaped into one long table, airports matched to OurAirports.*

Cite as: *Eurostat avia_paoa; FAA CY enplanements; Statistics Canada Table 23-10-0253-01; BITRE Airport Traffic Data. Compiled by Portolan Mirrors. https://github.com/portolan-mirrors/global-airports-catalog*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
