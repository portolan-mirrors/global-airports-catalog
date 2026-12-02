# Runways (FAA NASR)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

Every runway, water lane and helipad in the FAA's NASR airport file as 23,215 rows, one per `APT_RWY` record, from the NASR 28-day cycle effective 2026-11-26. The 8,888 runways whose two ends both have an FAA-recorded coordinate are drawn as straight lines between the ends; the other 14,327 rows are kept with a null geometry and their end coordinates as columns. Each row has length, width, surface (with a derived paved, unpaved, water or other class), condition, edge lighting, pavement strength, per-end heading, instrument approach and markings, and the ownership, use and status of the parent airport. Join to the [us-faa-airports](../us-faa-airports/README.md) collection on `site_no` and `site_type_code`. Read the [AGENTS.md](AGENTS.md) guide for tested queries.

Snapshot: NASR cycle effective **2026-11-26**. The FAA publishes a new cycle every 28 days.

## What a row is

One row per record in `APT_RWY.csv` of the [APT CSV bundle](https://nfdc.faa.gov/webContent/28DaySub/extra/26_Nov_2026_APT_CSV.zip), keyed by `site_no`, `site_type_code` and `rwy_id`
(0 duplicate keys). Per-end columns come from `APT_RWY_END.csv`, joined on the same key plus the end id,
and the parent airport's name, ownership, use and status from `APT_BASE.csv` (0 rows have no parent record).

| `rwy_type` | Rows | With line geometry | With a first-end coordinate |
|---|---:|---:|---:|
| `runway` | 16,651 | 8,888 | 8,906 |
| `helipad` | 6,546 | 0 | 6,209 |
| `other` | 18 | 0 | 3 |

## Geometry: what is a line and what is not

- **Lines.** A row is a LineString only if `rwy_id` has two ends and both have a coordinate in `APT_RWY_END`:
  **8,888 of 16,651 runways** (53.4%). By parent type: A 8,638, C 190, U 35, G 14, H 11. These 8,888 rows are the ones in
  the PMTiles (8,888 tiled); the lines belong to 6,782 of the 19,451 facilities that have runway rows.
  The FAA records runway-end coordinates for only 24,007 of its 39,866 runway ends.
- **Runways without a line.** 7,744 runways have no end coordinate and 19 have one; both have a null geometry. The
  end columns (`end1_lon`, `end1_lat`, `end2_lon`, `end2_lat`) are null where the FAA gives no coordinate, and hold the located end where
  there is only one, so a single located end is still usable.
- **Helipads.** 6,546 rows are helipads (`rwy_type = 'helipad'`, ids such as `H1`), each with one end record; 6,209 of them have a
  coordinate. A pad is a point, and a file mixing lines and points would complicate tiling and styling, so
  **helipads and other single-ended areas have a null geometry and carry their position in `end1_lon`, `end1_lat`**. The
  facility's own point is in the airports collection. AGENTS.md has a query that turns pads into points.
- 18 rows are other single-ended landing areas (for example `B1` at balloonports).
- Straight line between ends: the FAA gives no centreline or outline. Where the line length can be compared with `rwy_len`, 3 lines differ by more than 20%.
- Coordinates are treated as WGS84 (the FAA does not state a datum; see the airports collection). Longitudes east of the antimeridian are positive in
  the source and stay so: 21 lines are in the eastern hemisphere, none cross 180 degrees (0 lines have ends more than 180 degrees apart in longitude), and
  no longitude above 180 occurs. The bbox, computed from the lines, is
  `[-177.39, -14.34, 174.14, 71.28]`, which spans the antimeridian as the airports collection does.

## Surface and the derived class

`surface_type_code` is published text. The layout PDF lists twelve codes and a set of less common ones, and
two of them combine as `ASPH-CONC`. `surface_type_desc` expands every code from that list. `surface_class` is this
catalog's reading, because the FAA publishes no paved/unpaved flag: hard surfaces (concrete, asphalt, macadam, mats, planking, metal, brick) are
paved; turf, grass, sod, dirt, gravel, sand, coral, caliche and treated earth are unpaved; WATER is water; everything else, including
runways whose sections are of different classes (for example `ASPH-TURF`) and a missing surface, is other. Spellings not in the
layout (ALUM, DIRT-GRVL, GRVL, GRVL-DIRT, GRVL-TRTD, GRVL-TURF, ROOFTOP, TURF-GRVL) are read by this catalog and marked in `surface_class_basis`; codes it cannot read (OR, PFC) become other.

| surface_class | All rows | With a line |
|---|---:|---:|
| paved | 11,732 | 5,573 |
| unpaved | 10,082 | 2,988 |
| water | 770 | 214 |
| other | 631 | 113 |

| surface_class_basis | Rows |
|---|---:|
| single code | 21,461 |
| inferred spelling | 707 |
| combination, same class | 649 |
| sections of different classes | 389 |
| no surface given | 7 |
| unrecognised code | 2 |

7 rows have no surface. Condition is recorded for 10,431 rows; 12,784 have none. Edge lighting
is not recorded for 14,571.

## Lengths

`rwy_len` and `rwy_width` are feet. Helipad rows hold the pad size, so do not rank them with runways: filter `rwy_type = 'runway'`.
7 rows have a length of 0 and 0 have none. Among lines, 664 are 8,000 ft or longer, 2,120 are 5,000-7,999,
3,126 are 3,000-4,999, 2,540 are 1,500-2,999 and 438 are shorter. The longest line is runway NW/SE at 13FD (17,302 ft).

## Further reading

- [NASR 28-day subscription](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/) and the [APT CSV bundle](https://nfdc.faa.gov/webContent/28DaySub/extra/26_Nov_2026_APT_CSV.zip) with its data layout PDF
- This catalog's [research dossier on FAA data](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/us-faa.md)

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`us-faa-runways.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.parquet) | 1.8 MB |
| PMTiles | [`us-faa-runways.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/us-faa-runways/us-faa-runways.pmtiles) | 10.0 MB |

Row count: 23,215 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Surface class (default) | Dark navy paved runways (solid), amber unpaved strips (dashed), blue water lanes and lilac runways of other or unrecorded surface. Longer runways are drawn wider. |
| Runway length (feet) | Light-to-dark red steps by runway length: under 1,500 ft, 1,500-2,999, 3,000-4,999, 5,000-7,999, 8,000-10,999 and 11,000 ft or more. Width grows with length. |
| Edge lighting | Runway edge light intensity: gold high, orange medium, blue low, dark grey non-standard; light grey for runways with no lighting recorded or a lighting type (flood, perimeter, strobe, none) that no drawn runway has. |
| Surface condition | Green excellent, light green good, yellow fair, orange poor, dark red failed. Runways with no recorded condition (about half) are thin grey lines. |
| Ownership of the airport | Runways coloured by who owns the airport they belong to: green public, mauve private, bright blue Air Force, navy Navy, brown Army, red Coast Guard. |
| Public or private use of the airport | Pink runways belong to airports open to the public; slate-blue ones to private-use airports. |
| Runways with identifiers | Surface-coloured runways labelled with their identifier (for example 04L/22R) along the line from zoom 10. |

## Source and license

Producer: [Federal Aviation Administration, Aeronautical Information Services](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/).
Original source: [FAA NASR 28-Day Subscription (APT CSV files)](https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/).
Original files:

- [APT CSV bundle, NASR cycle 2026-11-26 (original)](https://nfdc.faa.gov/webContent/28DaySub/extra/26_Nov_2026_APT_CSV.zip)
- [NASR subscription README for this cycle](https://nfdc.faa.gov/webContent/28DaySub/2026-11-26/README.txt)

Mirrored release: **NASR cycle effective 2026-11-26**.

License: [Public domain (work of the US Government, 17 U.S.C. § 105)](https://www.law.cornell.edu/uscode/text/17/105). The NASR subscription page offers the data free of charge and states no licence; as a work of the US federal government it is not subject to US copyright (17 U.S.C. § 105). The BTS republication of the same table (NTAD Aviation Facilities) states it is 'available for unrestricted public use'.

Attribution: *Federal Aviation Administration, NASR 28-Day Subscription*

Cite as: *Federal Aviation Administration. National Airspace System Resources (NASR) 28-Day Subscription, APT_RWY.csv and APT_RWY_END.csv, cycle effective 2026-11-26.*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
