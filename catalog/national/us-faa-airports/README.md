# Airports and landing facilities (FAA NASR)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

The FAA's official register of US landing facilities as points: 19,451 airports, heliports, seaplane bases, gliderports, ultralight parks and balloonports (US states and territories: 19,304; outside the US: 147, mostly CA 82, BS 26, MH 14, included by the FAA for border-region cartography), read from the [NASR 28-day subscription](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/) cycle effective 2026-11-26. Each row is one FAA Form 5010 airport master record: location identifier, ownership, public or private use, status, elevation, control tower, Part 139 certification and federal agreements, with every coded column expanded into a plain-text companion column. Joined from other FAA files: the airport's role and hub size in the National Plan of Integrated Airport Systems (NPIAS 2025-2029) and its 2025 passenger boardings; and a derived `ourairports_id` that links to the [OurAirports collection](../../ourairports/airports/README.md). Runways are in the [us-faa-runways](../us-faa-runways/README.md) collection, joined on `site_no` and `site_type_code` together. Phone numbers and contacts are not included. Read the [AGENTS.md](AGENTS.md) guide for join keys and tested queries.

Snapshot: NASR cycle effective **2026-11-26** (rows carry `eff_date`). The FAA publishes a new cycle every
28 days; NPIAS 2025-2029 and the CY2025 enplanements are fixed releases.

## What a row is

One row per landing facility in `APT_BASE.csv` of the [APT CSV bundle](https://nfdc.faa.gov/webContent/28DaySub/extra/26_Nov_2026_APT_CSV.zip). The facility types are:

| Code | Type | Rows |
|---|---|---:|
| `A` | Airport | 13,012 |
| `H` | Heliport | 5,720 |
| `C` | Seaplane base | 563 |
| `U` | Ultralight flightpark | 108 |
| `G` | Gliderport | 36 |
| `B` | Balloonport | 12 |

Ownership and use are separate: 5,156 facilities are open to the public (`facility_use_code = 'PU'`),
and 4,854 of them are operational airports (`site_type_code = 'A'`). A private owner can open a facility to the public and a public owner can restrict it.
285 facilities are closed indefinitely and 3 closed permanently; they stay in the file with `arpt_status` set.

Every coded column keeps its code and has a `*_desc` companion with the meaning, taken from the FAA's data dictionary,
the APT DATA LAYOUT.pdf in the APT CSV bundle. Columns the layout gives no code list for (`arpt_psn_source`) are
as published. `Y`/`N` flags are stored as booleans (`Y` true, `N` false, blank null).

## Coordinates

Points are the airport reference point from `LONG_DECIMAL` and `LAT_DECIMAL`, stored as OGC:CRS84 longitude, latitude. The
layout does not state the datum; ADDS declares NAD83 for the same positions, and the difference from WGS84 is
metres, so this catalog treats them as WGS84. The research dossier checked the decimal values against the degrees-minutes-seconds columns and found no disagreement.

The FAA writes longitudes east of the antimeridian as positive numbers, so the file has 19,417 facilities in the
western hemisphere and 34 in the eastern (Guam, the Northern Mariana Islands, Wake, and the Pacific islands
that straddle 180 degrees; for example SYA (AK, 174.11), ATU (AK, 173.18), AWK (QW, 166.64)). 0 points have a longitude above 180; the builder would
subtract 360 if any did. The data therefore spans the antimeridian and the STAC bbox
`[-177.38, -14.33, 174.11, 76.53]` (computed from the data) is nearly worldwide although
18,492 of the points lie in the box 125 W to 66 W, 24 N to 50 N (the conterminous US). A tighter box would need west greater than east. Query a region with the
`bbox` column, not the collection extent.

## Joins to other FAA data

**NPIAS 2025-2029 Appendix A** ([FAA](https://www.faa.gov/airports/planning_capacity/npias/current), sheet "All NPIAS Airports", 3,287 rows) joins on `arpt_id` = `LocID`.
3,283 of 3,287 rows match a NASR facility and set `in_npias_list`.
The 4 that do not (2V5, 8A0, PBI, U42) are absent from the NASR file for this cycle and are not in this collection.
This gives `npias_svc_lvl`, `npias_hub`, `npias_role` and the derived `npias_category`:

| npias_category | Rows |
|---|---:|
| Not in NPIAS | 16,168 |
| Local | 1,135 |
| Basic | 771 |
| Regional | 414 |
| Nonhub primary | 252 |
| Reliever | 244 |
| Unclassified | 178 |
| Nonprimary commercial service | 112 |
| Small hub | 74 |
| National | 40 |
| Medium hub | 32 |
| Large hub | 31 |

NASR's own `nasp_code` flags 3,290 facilities with `N`; `in_npias_code` reports that flag. Of those,
3,279 are in the Appendix A list and 11 are flagged but not in the list (`in_npias_code AND NOT in_npias_list`).
The other 4 of the 3,283 list matches (`in_npias_list AND NOT in_npias_code`) are in the list but not flagged `N` in NASR.
Use `in_npias_list` for plan membership; `in_npias_code` is NASR's own, older flag.

**FAA CY2025 enplanements** ([FAA](https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger), the all-airports workbook) joins on `arpt_id` = `Locid`: 1,676 of the
1,676 airport rows match (the sheet's six trailing summary rows are dropped; those with no rank). 1,676 matched airports carry
973,860,253 boardings in total. The largest are ATL (51,459,786), DFW (41,297,009), ORD (40,680,735).
Facilities not in the workbook have null enplanements; null does not mean zero traffic.

## Link to OurAirports

`ourairports_id` is derived by this catalog, not published by either source. Rules, in order, per NASR facility
against the OurAirports airports snapshot of 2026-12-03 (86,416 rows): (1) `local_code` = `arpt_id`; otherwise
(2) `ident` = `icao_id`; (3) `gps_code` = `icao_id`; (4) `ident` = `arpt_id`; every rule only where the two points are
within 1 degree in both axes. The gate removes 90 facilities whose `local_code` matches an OurAirports row that lies farther away (probably a reused code, not the same place) and which no other rule rescues. Where several OurAirports rows qualify, the lowest rule, then a row that is not `closed`,
then the nearest point wins.

| Rule | Facilities matched |
|---|---:|
| `local_code = arpt_id` | 18,942 |
| `ident = icao_id` | 104 |
| `ident = arpt_id` | 52 |

**19,098 of 19,451 facilities (98.2%) have an `ourairports_id`**, pointing at 19,095 different OurAirports rows.
Among operational public-use airports the rate is 4,846 of 4,854 (99.8%). 315 operational facilities have no match.
98 matches are more than 5 km apart (`ourairports_dist_km`); check those before trusting a link.
76 US `local_code` values occur in more than one OurAirports row, so `local_code` is not a unique key there.

## Coverage and limits

- NASR is the FAA's register, so it has the most complete US coverage of any open source here, including private
  strips and 5,720 heliports; it is not a list of every place a pilot has landed.
- 147 rows have `country_code` other than `US` (CA 82, BS 26, MH 14, FM 5, TC 5, PR 3, PW 3, AN 2, AI 1, BM 1, GL 1, IO 1, MF 1, SH 1, VG 1) and
  147 rows have no `state_code` (147 of them the non-US rows). The other 19,304 rows carry 59 distinct `state_code` values (states, the District of Columbia and territories; `country_code` `US`). Filter `country_code = 'US'` for US-only analysis.
- `site_no` is not unique on its own: 1 value(s) repeat; for example `23747.31` is shared by 16XA (H, TX) and 9XS4 (A, TX). The pair (`site_no`, `site_type_code`) is unique across all 19,451 rows; join and key on the pair.
- 2,727 rows (14.0%) have an `icao_id`. There is no IATA code in NASR; use `ourairports_id` to reach one.
- 737 facilities have a control tower (`twr_type_code` other than NON-ATCT); 520 hold a full and
  0 a limited Part 139 certificate.
- Phone numbers (`PHONE_NO`, `TOLL_FREE_NO`) and the `APT_CON` contact file are deliberately not republished.
- Fuel codes missing from the layout's list are left as written; in this cycle: none.

## Licence scope

The public-domain reading (17 U.S.C. 105, works of the US government) applies to data the FAA authored. The FAA's own
layer notice says the non-US facilities, "in particular the Canadian facilities, are included to facilitate cartographic
requirements in border regions" and "should not be considered official source for non-US facilities" (see the
[research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/us-faa.md)). The 147 rows with
`country_code` other than `US` are therefore included for convenience, are not guaranteed complete or official, and
should not be treated as FAA-authored authoritative data.

## Further reading

- [NASR 28-day subscription](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/) and the [APT CSV bundle](https://nfdc.faa.gov/webContent/28DaySub/extra/26_Nov_2026_APT_CSV.zip) with its data layout PDF
- [NPIAS 2025-2029](https://www.faa.gov/airports/planning_capacity/npias/current) and [FAA passenger boarding data](https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger)
- This catalog's [research dossier on FAA data](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/us-faa.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`us-faa-airports.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.parquet) | 1.5 MB |
| PMTiles | [`us-faa-airports.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-airports/us-faa-airports.pmtiles) | 18.2 MB |

Row count: 19,451 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Facility type (default) | FAA facility type: navy airports, coral heliports, teal seaplane bases, yellow gliderports, mauve ultralight parks and orange balloonports. NPIAS airports are drawn larger and on top; closed facilities are faded. |
| Public or private use | Pink facilities are open to the public, slate-blue ones are private use. Public-use facilities are drawn on top. |
| NPIAS role and hub size | Viridis ramp from purple large hubs through nonhub, reliever, National, Regional and Local to yellow Basic airports; facilities outside the National Plan of Integrated Airport Systems are pale grey. |
| Passenger boardings, CY2025 | Blue-to-green steps by 2025 enplanements: 1-9,999, 10,000-99,999, 100,000-999,999, 1 million to 4.99 million, 5 million to 19.99 million and 20 million or more. Facilities with no enplanements are a faint grey layer. |
| Ownership | Green public, mauve private, bright blue Air Force, navy Navy, brown Army and red Coast Guard ownership. |
| Part 139 certificate class | Airports certificated under 14 CFR Part 139 by class: amber class I, orange class II, red class III and dark maroon class IV (the larger the class, the larger the aircraft served); everything else is a small grey dot. |
| Control tower type | Towered airports by type: dark red tower, red tower with TRACON, orange tower with approach control, bright blue Air Force RAPCON, navy Navy RATCF; airports without a tower are a small grey layer. |
| Closed facilities | Orange facilities are closed indefinitely and red ones closed permanently; operational facilities are a faint grey layer underneath. |
| Primary airports with codes | Only airports with scheduled-service hub classes (large, medium, small, nonhub), coloured as in the NPIAS style and labelled with the ICAO or FAA code from zoom 4 and the name from zoom 8. |

## Source and license

Producer: [Federal Aviation Administration, Aeronautical Information Services](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/).
Original source: [FAA NASR 28-Day Subscription (APT CSV files)](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/).
Original files:

- [APT CSV bundle, NASR cycle 2026-11-26 (original)](https://nfdc.faa.gov/webContent/28DaySub/extra/26_Nov_2026_APT_CSV.zip)
- [NASR subscription README for this cycle](https://nfdc.faa.gov/webContent/28DaySub/2026-11-26/README.txt)

Mirrored release: **NASR cycle effective 2026-11-26**.

License: [Public domain (work of the US Government, 17 U.S.C. § 105)](https://www.law.cornell.edu/uscode/text/17/105). The NASR subscription page offers the data free of charge and states no licence; as a work of the US federal government it is not subject to US copyright (17 U.S.C. § 105). The BTS republication of the same table (NTAD Aviation Facilities) states it is 'available for unrestricted public use'.

Attribution: *Federal Aviation Administration, NASR 28-Day Subscription*

Cite as: *Federal Aviation Administration. National Airspace System Resources (NASR) 28-Day Subscription, APT_BASE.csv, cycle effective 2026-11-26.*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
