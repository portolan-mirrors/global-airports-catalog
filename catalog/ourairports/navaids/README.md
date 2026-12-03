# Navaids (OurAirports)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

The 11,008 radio navigation aids in [OurAirports](https://ourairports.com/): NDBs, VORs, DMEs, TACANs and their combinations in 231 countries, as points. OurAirports is a community-edited database run by David Megginson and released to the public domain; it is rebuilt every night. **OurAirports does not document the columns of this file**, so every column description here says what the name and the observed values show and no more. This catalog adds the associated airport's name and type, the frequency in MHz for the VHF types, and flags for the placeholder frequencies. Join to the [airports](../airports/README.md) collection on `associated_airport = ident`. Read the [AGENTS.md](AGENTS.md) guide for quirks and tested queries.

Snapshot: OurAirports nightly dump downloaded **2026-12-02**. The CSVs carry no
per-row timestamps, so the download date is the version.

## What a row is, and what OurAirports does not say

One row per navaid record, 11,008 in all, each with a point from `latitude_deg` and `longitude_deg`.
The OurAirports [data dictionary](https://ourairports.com/help/data-dictionary.html) describes airports, runways, frequencies, countries and regions but **not this file**,
and the [data page](https://ourairports.com/data/) only calls it a list of "worldwide radio navigation aids". OurAirports
does not define its type, usage_type or power values either. In this catalog:

- Column descriptions say "OurAirports does not document this column" and then give only what the column name and the observed values show.
- The standard meaning of each `type` is quoted from the FAA's Aeronautical Information Manual
  ([chapter 1, section 1](https://www.faa.gov/air_traffic/publications/atpubs/aim_html/chap1_section_1.html), read on 2026-12-02), not from OurAirports.
- `id` is the key. `ident` is shared by 4,986 more rows than there are distinct identifiers (the same code is reused in different countries).
- 4 navaid names carry a bracketed "Closed" note, for example `Bindook (Closed May 2016)`. OurAirports has no closed flag for navaids, so such rows are still listed and cannot be filtered out except by this text.

## Types

| Type | Rows | Standard meaning (not from OurAirports) | frequency_khz range | With DME fields |
|---|---:|---|---|---:|
| `VOR-DME` | 2,601 | VHF Omni-directional Range with Distance Measuring Equipment (the AIM writes VOR/DME). [AIM 1-1-3 and 1-1-7](https://www.faa.gov/air_traffic/publications/atpubs/aim_html/chap1_section_1.html) | 11,495-117,900 | 2,596 |
| `VORTAC` | 744 | VHF Omni-directional Range / Tactical Air Navigation: a facility of two components, VOR and TACAN. [AIM 1-1-6](https://www.faa.gov/air_traffic/publications/atpubs/aim_html/chap1_section_1.html) | 108,200-117,900 | 743 |
| `VOR` | 308 | VHF Omni-directional Range. [AIM 1-1-3](https://www.faa.gov/air_traffic/publications/atpubs/aim_html/chap1_section_1.html) | 108,200-117,900 | 0 |
| `TACAN` | 442 | Tactical Air Navigation, developed by the military and naval forces. [AIM 1-1-5](https://www.faa.gov/air_traffic/publications/atpubs/aim_html/chap1_section_1.html) | 108,000-135,500 | 442 |
| `DME` | 167 | Distance Measuring Equipment. [AIM 1-1-7](https://www.faa.gov/air_traffic/publications/atpubs/aim_html/chap1_section_1.html) | 108,050-117,700 | 167 |
| `NDB-DME` | 137 | An NDB paired with DME by its name; the AIM defines no combined NDB-DME. [AIM 1-1-2 and 1-1-7](https://www.faa.gov/air_traffic/publications/atpubs/aim_html/chap1_section_1.html) | 163-530 | 137 |
| `NDB` | 6,609 | Nondirectional Radio Beacon, a low or medium frequency radio beacon. [AIM 1-1-2](https://www.faa.gov/air_traffic/publications/atpubs/aim_html/chap1_section_1.html) | 100-1,290 | 0 |

The AIM writes the combined facility as "VOR/DME"; OurAirports writes `VOR-DME`. The AIM defines no `NDB-DME`. Frequencies of NDB and
NDB-DME rows are kilohertz values (100 to 1,290 for NDB). The AIM gives the normal NDB band as 190 to 535 kHz (and notes ICAO Annex 10 allows 190 to 1,750 kHz) and VOR as
108.0 to 117.95 MHz; 26 TACAN rows lie above 117.95 MHz. The
DME fields are filled on 4,085 rows, on no NDB or VOR row, and on 6 rows of the DME-bearing types the fields are empty.

## Frequencies

`frequency_khz` is as given. `frequency_mhz` is derived for the 4,260 rows of type VOR, VOR-DME, VORTAC, DME and TACAN whose value lies in
108,000 to 137,000 kHz. No `frequency_band` column is offered: OurAirports gives no band, and the values already separate
by type (kHz for NDB, VHF for the rest). Rows flagged in `frequency_flag`:

| id | Type | Ident | Name | frequency_khz | Flag |
|---|---|---|---|---:|---|
| 86550 | NDB | `CAA` | Calga (Closed May 2016) | -1 | placeholder -1 |
| 86054 | NDB | `BIK` | Bindook (Closed May 2016) | -1 | placeholder -1 |
| 91209 | VOR | `MQD` | Mount Mcquoid (Closed Nov 2008) | -1 | placeholder -1 |
| 91210 | NDB | `MQD` | Mount Mcquoid (Closed May 2016) | -1 | placeholder -1 |
| 92093 | VOR-DME | `BEG` | BERGAMO | 11,495 | outside VHF band |

## Airport association

7,375 navaids (67.0%) name an `associated_airport`; they point to 4,563 distinct airports, and
every one matches an airports `ident` (0 do not). OurAirports does not say what "associated" means.
The airports concerned, by OurAirports type:

| Airport type | Navaids |
|---|---:|
| medium_airport | 3,847 |
| large_airport | 2,242 |
| small_airport | 1,077 |
| closed | 179 |
| heliport | 30 |

## usage_type, power and magnetic variation (as given)

| usage_type | Rows |
|---|---:|
| BOTH | 6,318 |
| TERMINAL | 2,578 |
| LO | 1,866 |
| RNAV | 176 |
| HI | 43 |
| none | 27 |

| power | Rows |
|---|---:|
| HIGH | 3,889 |
| LOW | 3,627 |
| MEDIUM | 3,461 |
| none | 27 |
| UNKNOWN | 4 |

`magnetic_variation_deg` is filled on 11,000 rows. The sign is not documented. The mean is AU 8.0, BR -18.2, IE -5.5, RU 6.1 in four countries, which is
the usual east-positive convention, so the "Magnetic variation" style reads negative as west. This is an observation, not an OurAirports statement.

| magnetic_variation_deg | Rows |
|---|---:|
| < -30 | 43 |
| -30 to -15 | 751 |
| -15 to -5 | 2,016 |
| -5 to 0 | 2,527 |
| 0 to 5 | 3,092 |
| 5 to 15 | 2,032 |
| 15 to 30 | 535 |
| 30 + | 4 |
| none | 8 |

## Where

| Country | Navaids |
|---|---:|
| US | 2,804 |
| CA | 622 |
| RU | 460 |
| AU | 374 |
| BR | 323 |
| CN | 277 |
| DE | 225 |
| JP | 219 |

OurAirports gives "no guarantee of accuracy or fitness for use". Coordinates carry float precision, which says nothing about accuracy.

## Fixing the data

OurAirports is edited by its users; fixes reach this catalog on its next rebuild. Do not file data corrections against this mirror.
The OurAirports [problem reports](https://ourairports.com/problem-reports.html) page is the place to raise them.

## Further reading

- OurAirports [data downloads page](https://ourairports.com/data/), [data dictionary](https://ourairports.com/help/data-dictionary.html), [map legend and help](https://ourairports.com/help/)
- [OurAirports data repository on GitHub](https://github.com/davidmegginson/ourairports-data)
- FAA [Aeronautical Information Manual, chapter 1 section 1: navigation aids](https://www.faa.gov/air_traffic/publications/atpubs/aim_html/chap1_section_1.html)
- This catalog's [research dossier on OurAirports](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/ourairports.md), with the profiling queries behind every number here

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`navaids.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.parquet) | 0.6 MB |
| PMTiles | [`navaids.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/navaids/navaids.pmtiles) | 13.9 MB |

Row count: 11,008 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Navaid type (default) | OurAirports' type value: magenta VOR-DME, violet VORTAC, blue VOR, green TACAN, gold DME, orange NDB-DME and dark grey NDB. The VOR family and TACAN are larger and drawn on top; NDBs, the most numerous type, are the small grey dots. |
| Usage type (as given) | The `usage_type` values BOTH, TERMINAL, LO, HI and RNAV in five colours. OurAirports does not document what they mean, so the legend shows the raw values. Navaids with no usage type are small grey dots underneath. |
| Power (as given) | The `power` values LOW, MEDIUM, HIGH and UNKNOWN as a pale-to-dark brown ramp, grey for UNKNOWN. OurAirports does not document the column, so the legend shows the raw values. Navaids with no power value are small grey dots underneath. |
| Linked to an airport | Teal navaids name an associated airport (a join to airports `ident`); amber ones do not. |
| Magnetic variation (degrees) | Diverging blue-to-red steps of `magnetic_variation_deg`: blues are negative (west, by the usual convention), reds positive (east). Steps at -30, -15, -5, 0, 5, 15 and 30 degrees. Navaids with no value are small grey dots underneath. |
| Has DME fields | Red navaids carry a DME frequency or channel in OurAirports; blue-grey ones carry none. Having the fields does not say the DME works. |
| VOR family with frequencies | VOR, VOR-DME, VORTAC and TACAN only, coloured by type and labelled with the identifier from zoom 6 and the frequency in MHz from zoom 8. NDBs and DMEs are hidden. |

## Source and license

Producer: [OurAirports](https://ourairports.com/).
Original source: [OurAirports open data downloads](https://ourairports.com/data/).
Original files:

- [navaids.csv, OurAirports nightly dump (original)](https://davidmegginson.github.io/ourairports-data/navaids.csv)
- [OurAirports data dictionary](https://ourairports.com/help/data-dictionary.html)

Mirrored release: **see collection.json `updated`**.

License: [Public domain (OurAirports terms of use)](https://ourairports.com/data/). OurAirports states on its data page that all data is released to the public domain and comes with no guarantee of accuracy or fitness for use.

Attribution: *OurAirports (https://ourairports.com/), public domain*

Cite as: *Megginson, D. and contributors. OurAirports open data, navaids.csv. https://ourairports.com/data/*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
