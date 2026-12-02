# Runways (OurAirports)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

The 49,928 runways, helipads and water lanes in [OurAirports](https://ourairports.com/), one row each, with the 18,688 that have coordinates for both ends (no more than 20 km apart) drawn as lines (37.4%); the other 31,240 rows are kept with a null geometry. OurAirports is a community-edited database run by David Megginson and released to the public domain; it is rebuilt every night. Each row has the stated length, width and surface, whether the runway is lit or closed, and per-end identifiers, elevations, headings and displaced thresholds. This catalog adds the airport's name, type and country, metric lengths and widths, a normalised surface class (derived from free text, partly inferred), the length measured between the end points for quality control, and a compass sector for the runway axis. Join to the [airports](../airports/README.md) collection on `airport_ref = id`. Read the [AGENTS.md](AGENTS.md) guide for quirks and tested queries.

Snapshot: OurAirports nightly dump downloaded **2026-12-02**. The CSVs carry no
per-row timestamps, so the download date is the version.

## What a row is, and which rows are lines

One row per OurAirports runway record: a runway, a helipad (such as `H1`) or a water lane
(the [data dictionary](https://ourairports.com/help/data-dictionary.html) says the table covers every landing surface of an airport). The
file keeps **all 49,928 rows**.

| Measure | Rows |
|---|---:|
| Rows in the table | 49,928 |
| Rows with a line (both ends have latitude and longitude, at most 20 km apart) | 18,688 (37.4%) |
| Rows with a null geometry | 31,240 |
| of which: exactly one end has coordinates | 143 |
| of which: neither end has coordinates | 31,095 |
| of which: both ends have coordinates more than 20 km apart (not drawn) | 2 |
| Rows with a line whose two ends are the same point (zero length) | 18 |
| Distinct runways in the PMTiles at z12 | 18,687 |
| Airports with at least one runway row | 42,476 |
| Airports with at least one drawn line | 14,203 |

The tiles hold only rows that have a line: 18,687 of the 18,688 lines are present at z12, 11,088 at z6, 18,321 at z8; lines too short to see at a zoom are dropped from it. Runways are metres to kilometres long, so at
world scale they are specks, so the map shows them only once you zoom in, and the thumbnail shows one region.
Tiles start at z3. tylertoo drops a line shorter than two ground pixels at each zoom
(its `--line-visibility` default), so short strips appear at higher zooms than long runways.

Rows lack a line because OurAirports holds end coordinates for only 37.4% of
runways; 52.0% of the drawn lines are in the United States, and 236 countries have at least one.

| Country | Rows with a line | All rows |
|---|---:|---:|
| US | 9,714 | 27,135 |
| FR | 825 | 1,185 |
| CA | 713 | 1,596 |
| AU | 661 | 2,228 |
| DE | 416 | 669 |
| GB | 270 | 618 |
| IN | 248 | 300 |
| BR | 236 | 6,045 |

## Surface

`surface` is the raw text. `surface_class` is this catalog's reading of it and **partly inferred**:
OurAirports calls the field "not yet a controlled vocabulary" and does not define its codes. Of the
22,641 runways classed `paved`, 15,140 (66.9%) rest on the
undefined abbreviations ASP and CON (`surface_class_basis = 'inferred abbreviation'`). Filter on `surface_class_basis = 'spelled-out word'` for the high-confidence subset.

| surface_class | All rows | Rows with a line |
|---|---:|---:|
| paved | 22,641 | 12,480 |
| unpaved | 21,212 | 4,558 |
| water | 882 | 150 |
| mixed | 331 | 86 |
| unmapped | 3,648 | 658 |
| unknown | 1,214 | 756 |

## Length, and the length check

`length_ft` is the stated surface length. `length_from_ends_m` is the great-circle distance between the two
end points. Across 18,610 lines with a stated length the median ratio of drawn to stated length is
1.0, and 18,264 (98.1%) are within 20% of it. `length_mismatch` is true on
62 rows where the ratio is above 2 (28) or below 0.5 (34); the
longest drawn line is 9.5 km and 5 drawn lines exceed 5 km, so some end coordinates are wrong.
The mismatched lines stay in the file and the tiles, flagged, and are not corrected. The 2 rows whose ends are more than
20 km apart are the exception: a line that long is certainly an error and would cross whole maps, so those rows have a null geometry.

Longest open runways by stated length:

- `US-11694` Gunflint Seaplane Base, E/W: 30,000 ft (9,144 m)
- `ME86` Libby Camps Seaplane Base, 09/27: 26,000 ft (7,925 m)
- `92B` Long Lake Seaplane Base, 15/33: 25,000 ft (7,620 m)

## Airport type of the runways

| Airport type | All rows | Rows with a line |
|---|---:|---:|
| `large_airport` | 1,946 | 1,847 |
| `medium_airport` | 5,650 | 4,999 |
| `small_airport` | 29,315 | 11,119 |
| `seaplane_base` | 759 | 161 |
| `heliport` | 7,902 | 44 |
| `balloonport` | 16 | 1 |
| `closed` | 4,340 | 517 |

## Orientation

`orientation_sector` is populated on 14,597 of the 18,688 lines; it is taken from `le_heading_degt` and
falls back to `he_heading_degt`.

| Sector | Lines |
|---|---:|
| N-S | 2,608 |
| NNE-SSW | 1,325 |
| NE-SW | 1,996 |
| ENE-WSW | 1,534 |
| E-W | 2,358 |
| ESE-WNW | 1,319 |
| SE-NW | 2,028 |
| SSE-NNW | 1,429 |

Where both headings are given (14,922 rows), their axes differ by more than
10 degrees on 348 rows. Headings are degrees true, not magnetic.

## Data quality in short

- OurAirports gives "no guarantee of accuracy or fitness for use"; positions and lengths are volunteer-entered.
- 1,085 runways are flagged closed, 861 of them at airports that are not themselves typed `closed`.
- 12,403 runways are flagged lighted.
- 6 rows have `length_ft` 0 and 366 have no length at all.

## Fixing the data

OurAirports is edited by its users. Open the airport's page (`https://ourairports.com/airports/<airport_ident>/`),
where anyone with a free account can edit runways, and use the problem-report button for what users cannot change.
Fixes reach this catalog on its next rebuild. Do not file data corrections against this mirror.

## Further reading

- OurAirports [data downloads page](https://ourairports.com/data/), [data dictionary](https://ourairports.com/help/data-dictionary.html), [map legend and help](https://ourairports.com/help/)
- [OurAirports data repository on GitHub](https://github.com/davidmegginson/ourairports-data)
- This catalog's [research dossier on OurAirports](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/ourairports.md), with the profiling queries behind every number here

## About the map styles

The browser builds its legend only from a `match` or `step` expression on a `fill-color` or `circle-color`
([portolanStyles.js](https://github.com/portolan-sdi/portolan-browser/blob/main/src/utils/portolanStyles.js));
a `line-color` gets no legend. Every style here therefore starts with an invisible `fill` layer (filtered to
polygons, of which the tiles have none, with opacity 0) that holds the same colour expression as the line layers,
so the legend appears while only the lines are drawn.

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`runways.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.parquet) | 3.0 MB |
| PMTiles | [`runways.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/ourairports/runways/runways.pmtiles) | 25.5 MB |

Row count: 49,928 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Runway surface class (default) | Dark navy paved runways, green unpaved (turf, grass, gravel, dirt, sand), cyan water lanes, amber mixed surfaces, rose surfaces the catalog could not classify and light grey where no surface is given. The class is derived from free text and partly inferred from the abbreviations ASP and CON, which OurAirports does not define. The browser legend comes from an invisible helper layer, because it builds none from line colours. |
| Runway length (metres) | Yellow-to-navy steps by runway length: under 500 m, 500-999, 1,000-1,499, 1,500-1,999, 2,000-2,999, 3,000-3,999 and 4,000 m or more, with longer runways drawn thicker. Lines with no stated length are thin grey. |
| Lit and unlit runways | Amber lines are runways OurAirports flags as lighted for night use, slate lines are unlit. Lit runways are drawn on top. |
| Open and closed runways | Teal solid lines are open runways; red dashed lines are runways OurAirports flags as currently closed, including closed runways at airports that are still open. |
| Runway orientation (true heading) | Eight hues round a colour wheel, one per compass sector of the runway axis from N-S to SSE-NNW, from the true heading OurAirports gives for either end. Runways with no heading are thin grey. |
| Runway width (metres) | Pink-to-purple steps by runway width: under 10 m, 10-19, 20-29, 30-44, 45-59 and 60 m or more, with wider runways drawn thicker. Lines with no width are thin grey. |
| Type of the parent airport | Each runway coloured by the OurAirports type of its airport: vermilion large airports, orange medium, blue small, green seaplane bases, pink heliports, sky blue balloonports and grey closed airports. |

## Source and license

Producer: [OurAirports](https://ourairports.com/).
Original source: [OurAirports open data downloads](https://ourairports.com/data/).
Original files:

- [runways.csv, OurAirports nightly dump (original)](https://davidmegginson.github.io/ourairports-data/runways.csv)
- [OurAirports data dictionary](https://ourairports.com/help/data-dictionary.html)

Mirrored release: **see collection.json `updated`**.

License: [Public domain (OurAirports terms of use)](https://ourairports.com/data/). OurAirports states on its data page that all data is released to the public domain and comes with no guarantee of accuracy or fitness for use.

Attribution: *OurAirports (https://ourairports.com/), public domain*

Cite as: *Megginson, D. and contributors. OurAirports open data, runways.csv. https://ourairports.com/data/*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
