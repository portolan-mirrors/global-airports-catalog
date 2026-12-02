# Humanitarian airstrips (HDX: MAF, WFP, UNHAS, Logistics Cluster)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

3,208 airports, airstrips and helicopter landing sites from 9 files of the 8 open humanitarian airstrip datasets on the Humanitarian Data Exchange (HDX), as points in 23 countries: the Mission Aviation Fellowship (MAF) airstrip list of Papua New Guinea, the WFP/UNHAS airstrip lists of South Sudan, Somalia, Haiti, Nepal and Ethiopia, the global UNHAS airport list and the Logistics Cluster list for Syria. Every row keeps its original attributes in `source_attributes`; the common columns are filled only where the mapping is plain. `in_ourairports` flags which strips are also in OurAirports: 1,840 of 3,208 are not.

OurAirports snapshot used for the match: **2026-12-02**.

## What a row is

One row per facility in one source file. The same airfield can therefore appear more than once when two datasets
list it (the UNHAS global list overlaps the country datasets: 590 UNHAS rows lie within 2 km of a row of another dataset here),
and nothing is merged or deduplicated: `source_dataset`, `source_resource` and `source_row` say where each row came from.
Counts are computed at build time: **3,208 rows, 3,207 with geometry, 3,207 in the tiles** at the highest zoom
(the rest of the 3,208 are the 1 without coordinates: `papua-new-guinea-airports` row 561 (WETAP)).

| HDX dataset | Producer (HDX `Source`) | Published on HDX by | Licence on HDX | HDX metadata modified | Files read | Rows |
|---|---|---|---|---|---|---:|
| [`papua-new-guinea-airports`](https://data.humdata.org/dataset/papua-new-guinea-airports) | UN in Papua New Guinea and Mission Aviation Fellowship | UN in Papua New Guinea | Creative Commons Attribution International (CC BY) | 2025-05-05 | `MAF_PNG_Rural_Airstrip_Status_20222.geojson` | 602 |
| [`somalia-airports`](https://data.humdata.org/dataset/somalia-airports) | WFP | OCHA Somalia | Creative Commons Attribution International (CC BY) | 2025-05-05 | `SOM_Airport 2022.zip`, `Somalia_Airstrip.zip` | 93 |
| [`haiti_airports_updated`](https://data.humdata.org/dataset/haiti_airports_updated) | Humanitarian partners | OCHA Haiti | Public Domain / No restrictions (CC0) | 2025-10-14 | `hti_Airports` | 23 |
| [`nepal-airport-and-humanitarian-staging-area-has`](https://data.humdata.org/dataset/nepal-airport-and-humanitarian-staging-area-has) | Civil Aviation Authority of Nepal and WFP | UN in Nepal | Creative Commons Attribution International (CC BY) | 2025-04-15 | `Airport.zip` | 47 |
| [`ethiopian-airdromes`](https://data.humdata.org/dataset/ethiopian-airdromes) | Logistics Cluster, WFP Ethiopia | OCHA Ethiopia | Creative Commons Attribution International (CC BY) | 2025-11-25 | `ETH_Airdromes.zip` | 37 |
| [`south-sudan-airstrips`](https://data.humdata.org/dataset/south-sudan-airstrips) | WFP/UNHAS South Sudan | OCHA South Sudan | Creative Commons Attribution International (CC BY) | 2026-02-12 | `South Sudan_airstrips.xlsx` | 422 |
| [`unhas-airport-locations`](https://data.humdata.org/dataset/unhas-airport-locations) | UNHAS | UN Humanitarian Air Service | Creative Commons Attribution International (CC BY) | 2025-04-15 | `unhas_airports.xlsx` | 1,979 |
| [`syrian-arab-republic-airports`](https://data.humdata.org/dataset/syrian-arab-republic-airports) | Logistics Cluster | OCHA Syria | Creative Commons Attribution International (CC BY) | 2026-04-21 | `Syria_Airports_Nov2023.zip` | 5 |

Each licence and publisher above is read from the HDX API (`package_show`) on every build, which stops if a licence is
no longer CC BY, CC BY-IGO or Public Domain/CC0. The dataset pages show the licence as 'Creative Commons Attribution
International' (CC BY) or 'Public Domain / No restrictions (CC0)' and give no licence text and no required credit line;
CC BY itself requires that you credit the producer, so credit the `source_org` of the rows you use and name HDX.

## What the sources are, and are not

- **Independent of OurAirports and OpenStreetMap.** Only datasets whose HDX publisher or producer is a humanitarian or
  national body were taken. HDX also carries 235 per-country slices of OurAirports and 248 OpenStreetMap extracts by HOT; neither is here
  (counts from the [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-europe-asia-africa.md), section 8). Two cautions: the Haiti dataset's HDX description says it is
  'Based on WFP layer, we cross-checked it with other layers such as OSM, Google Maps and Where We Fly - Mission Aviation Fellowship - Haiti', and
  no source here documents how coordinates were obtained.
- **The WFP/UNHAS schema is undocumented.** Haiti, Nepal and the Somalia airport file share one 30-odd-field layout
  (`nameshort`, `namelong`, `apttype`, `rwpaved`, `humuse`, `locprecisi`, `url_lca`, ...). HDX gives no field description
  for any of them (the field and methodology boxes are empty or generic), and no data dictionary was found. The column
  meanings in this collection are inferred from the field names and the values and are marked as such; only plainly
  readable values (Yes/No, a '-m' length suffix, a code in a field named `icao`) feed the common columns. Everything else is in `source_attributes`.
- **Not read.** The Nepal humanitarian staging areas (depots with storage capacity, not airstrips), the PNG 2018 geocoded list (its columns are
  those of OurAirports records), the Somalia `Airport status data.xlsx` (a status table without coordinates) and the
  Ethiopian CSV (the same table as the shapefile) are not in the collection; the registry's assessed-sources table says why.

## How the common columns are filled

Per-dataset source fields are named in each column's description (`table:columns` in collection.json). In short: WFP/UNHAS
schema (Haiti, Nepal, Somalia airport file) feeds every common column; PNG feeds `name`, `source_identifier` and `status`; Ethiopia feeds
`name` and `facility_type`; South Sudan, UNHAS, Syria and the Somalia_Airstrip file feed `name` only. Derived values: `status_class`
(from exact status texts), `runway_length_m` (0 read as no value), `country_iso3` for rows without a country field, `attr_coord_offset_km`,
and the OurAirports columns.

### Status values

| Dataset | status | status_class | Rows |
|---|---|---|---:|
| `haiti_airports_updated` | Open | open | 16 |
| `haiti_airports_updated` | Closed | closed | 1 |
| `nepal-airport-and-humanitarian-staging-area-has` | Open | open | 34 |
| `nepal-airport-and-humanitarian-staging-area-has` | Closed | closed | 13 |
| `papua-new-guinea-airports` | Closed long term for MAF Operations | closed | 417 |
| `papua-new-guinea-airports` | Open for MAF Operations | open | 163 |
| `papua-new-guinea-airports` | Closed due to Notam for MAF Operations | closed | 22 |
| `somalia-airports` | Open | open | 27 |
| `somalia-airports` | Closed to fixed wing | other | 3 |
| `somalia-airports` | Restricted for Pax | other | 1 |
| `somalia-airports` | Restricted PAX and Cargo | other | 1 |
| `somalia-airports` | Closed | closed | 1 |
| `somalia-airports` | Open to 12AM, closed MWF | other | 1 |

700 rows carry a status. PNG's text is MAF's status for its own operations; the others are as written in the WFP/UNHAS files.

### Coordinates

Geometry is the source geometry (shapefile or GeoJSON point) or, for the Excel lists, the source's latitude/longitude text
(South Sudan `N9 23 29`-style degrees, minutes and seconds, read as such). Ethiopia's shapefile is in EPSG:32637 (UTM 37N) and was reprojected to
WGS 84. `somalia_airstrip.zip` has no CRS file; its coordinates lie within Somalia and were read as WGS 84 longitude/latitude (an assumption).
Where a source gives coordinates both as geometry and as attributes they disagree for some rows; the geometry is used and the attribute pair is kept in `source_attributes`:

| Dataset | Rows with attribute coordinates | Offset over 1 km | Offset over 10 km | Largest offset (km) |
|---|---:|---:|---:|---:|
| `ethiopian-airdromes` | 36 | 4 | 4 | 470.0 |
| `haiti_airports_updated` | 23 | 7 | 0 | 4.9 |
| `nepal-airport-and-humanitarian-staging-area-has` | 46 | 0 | 0 | 0.0 |
| `papua-new-guinea-airports` | 601 | 0 | 0 | 0.0 |
| `somalia-airports` | 31 | 2 | 0 | 5.5 |
| `syrian-arab-republic-airports` | 5 | 0 | 0 | 0.0 |

The sources say nothing about positional accuracy beyond the WFP/UNHAS field `locprecisi` (values Accurate, Approximate, Unprecise, Unknown), which is in `source_attributes`.

### Runway length

| Dataset | `rwlengthm` = 0 | `runway_length_m` given | Feet given, metres missing | Metres and feet differ from 3.28 by more than 0.05 |
|---|---:|---:|---:|---:|
| `haiti_airports_updated` | 15 | 8 | 0 | 0 |
| `nepal-airport-and-humanitarian-staging-area-has` | 5 | 42 | 2 | 3 |
| `somalia-airports` | 25 | 10 | 0 | 0 |

Only 60 rows have a runway length at all. South Sudan's `Dimension` is `HELI` for 265 rows and a pair like `550 X 50` for 155; the unit is not stated and it is left in `source_attributes`. The sources give no elevation that can be read reliably (0 stands for both 'sea level' and 'no value' in the WFP/UNHAS schema), so there is no elevation column.

## Coverage and completeness

- 61 rows have an ICAO code and 54 an IATA code (WFP/UNHAS-schema datasets only).
- PNG: 602 rows have an `Identifier`, 513 of four letters and 89 of three.
- The Somalia airport file has 4 rows with no `iso3`; 3 of its rows have no name.
- The datasets differ in vintage: see the HDX modification dates above and the dataset dates in `collection.json`.

## How many strips are not in OurAirports

Rule, in order: ICAO code, then PNG identifier (same country), then IATA code (same country), then the nearest
OurAirports record of any type within **2 km** (a radius chosen because the sources' coordinates are rough: the attribute
offsets above reach several km). Rows without geometry can only match by code. OurAirports snapshot 2026-12-02.
**1,368 of 3,208 rows (42.6%) match an OurAirports record; 1,840 do not.**
Rows with any OurAirports record within r km (regardless of code): 0.5 km: 941, 1 km: 1,175, 2 km: 1,355, 5 km: 1,486, 10 km: 1,650.
169 OurAirports records are matched by more than one row here (407 rows), because the datasets overlap.
Identifier and IATA matches farther than 10 km are dropped (several PNG three-letter identifiers hit strips 100 to 1,000 km away). ICAO matches are kept at any distance; those farther than 10 km are suspect, per dataset: somalia-airports: 1, nepal-airport-and-humanitarian-staging-area-has: 1.

| Country (ISO3) | Rows | In OurAirports | Not in OurAirports | Share in OurAirports | Of the missing, without coordinates |
|---|---:|---:|---:|---:|---:|
| SSD | 977 | 202 | 775 | 20.7% | 0 |
| PNG | 602 | 547 | 55 | 90.9% | 0 |
| COD | 269 | 65 | 204 | 24.2% | 0 |
| HTI | 217 | 42 | 175 | 19.4% | 0 |
| SOM | 175 | 68 | 107 | 38.9% | 0 |
| MDG | 145 | 40 | 105 | 27.6% | 0 |
| MOZ | 138 | 26 | 112 | 18.8% | 0 |
| CAF | 122 | 58 | 64 | 47.5% | 0 |
| KEN | 79 | 37 | 42 | 46.8% | 0 |
| SDN | 77 | 16 | 61 | 20.8% | 0 |
| ETH | 76 | 56 | 20 | 73.7% | 0 |
| BFA | 52 | 18 | 34 | 34.6% | 0 |
| NPL | 47 | 47 | 0 | 100.0% | 0 |
| AFG | 46 | 29 | 17 | 63.0% | 0 |
| TCD | 34 | 19 | 15 | 55.9% | 0 |
| NGA | 32 | 15 | 17 | 46.9% | 0 |
| MLI | 28 | 17 | 11 | 60.7% | 0 |
| GIN | 26 | 12 | 14 | 46.2% | 0 |
| MRT | 16 | 12 | 4 | 75.0% | 0 |
| NER | 14 | 9 | 5 | 64.3% | 0 |
| CMR | 14 | 12 | 2 | 85.7% | 0 |
| YEM | 12 | 11 | 1 | 91.7% | 0 |
| SYR | 10 | 10 | 0 | 100.0% | 0 |

| Dataset | Rows | Matched by code | Matched by location | No match | Share in OurAirports |
|---|---:|---:|---:|---:|---:|
| `unhas-airport-locations` | 1,979 | 0 | 601 | 1,378 | 30.4% |
| `papua-new-guinea-airports` | 602 | 529 | 18 | 55 | 90.9% |
| `south-sudan-airstrips` | 422 | 0 | 88 | 334 | 20.9% |
| `somalia-airports` | 93 | 9 | 20 | 64 | 31.2% |
| `nepal-airport-and-humanitarian-staging-area-has` | 47 | 44 | 3 | 0 | 100.0% |
| `ethiopian-airdromes` | 37 | 0 | 34 | 3 | 91.9% |
| `haiti_airports_updated` | 23 | 6 | 11 | 6 | 73.9% |
| `syrian-arab-republic-airports` | 5 | 0 | 5 | 0 | 100.0% |

South Sudan: 265 rows are marked `HELI` (32 of them in OurAirports) and
157 are not (56 in OurAirports). A missing match means OurAirports has no
record at that place, not that the strip does not exist; the reverse also holds, because these lists are old and some strips are closed.

## Fixing the data

Corrections belong with the producers: MAF for the PNG list, the Logistics Cluster, WFP and UNHAS for the others, through the
HDX dataset pages linked above (HDX shows each dataset's contact). A strip missing from OurAirports can be added by any user on
[ourairports.com](https://ourairports.com/). Do not file data corrections against this mirror.

## Not included, and why

The registry's assessed-sources table in the [catalog README](../../README.md) lists every HDX airport dataset examined,
including those excluded for a non-open licence ('Other'), for being copies of OurAirports or OpenStreetMap, or for having no coordinates.

## Further reading

- [HDX datasets in this collection](#what-a-row-is) (linked in the table above), each with its own HDX page
- [Logistics Capacity Assessments](https://lca.logcluster.org/) (the `url_lca` field of the WFP/UNHAS schema points there; the site returned HTTP 403 to automated requests, so its terms could not be read)
- [UNHAS at WFP](https://www.wfp.org/unhas), [Mission Aviation Fellowship Papua New Guinea](https://papuanewguinea.mafint.org/)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-europe-asia-africa.md), section 8, with the profiling behind the dataset choice

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`humanitarian-airstrips.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/humanitarian-airstrips.parquet) | 0.2 MB |
| PMTiles | [`humanitarian-airstrips.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/humanitarian-airstrips/humanitarian-airstrips.pmtiles) | 0.9 MB |

Row count: 3,208 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Source dataset (default) | Each HDX dataset in its own colour: orange Papua New Guinea (MAF), green South Sudan, purple UNHAS global list, pink Somalia, light green Haiti, yellow Nepal, brown Ethiopia, grey Syria. Where datasets overlap the one drawn last (smaller datasets on top) hides the other. |
| Status (open, closed, other) | Green where the source status is Open, red where it is Closed, orange for other statuses such as restrictions or partial closure; a small grey dot where the dataset gives no status. PNG's status is MAF's operating status ('Closed long term for MAF Operations'), not necessarily a physical closure. |
| Runway paved (Yes / No / Unknown) | Only the WFP/UNHAS-schema datasets (Haiti, Nepal, Somalia airport file) carry a paved field: indigo for Yes, brown for No, lilac for Unknown. Every other airstrip is a small grey dot because its dataset has no such field. |
| Missing from OurAirports | Magenta strips have no OurAirports record (no code match and none within 2 km) and are drawn on top; light blue ones were matched by location, dark blue ones by ICAO, IATA or the PNG identifier. |
| Runway length (m) | Light-to-dark red steps by the source's runway length in metres: under 800, 800-1,199, 1,200-1,999, 2,000-2,999 and 3,000 m or more. Only the WFP/UNHAS-schema rows that give a length are coloured; all other airstrips are a small grey dot. |
| Humanitarian use (WFP/UNHAS schema) | The undocumented `humuse` field of the WFP/UNHAS-schema datasets: red Hub, orange Connection, blue Upon Request, grey No. Other datasets are hidden. Meanings are not defined by the sources. |

## Source and license

Producer: [Mission Aviation Fellowship (MAF)](https://papuanewguinea.mafint.org/), [World Food Programme (WFP)](https://www.wfp.org/), [UN Humanitarian Air Service (UNHAS)](https://www.wfp.org/unhas), [Logistics Cluster](https://logcluster.org/), [Civil Aviation Authority of Nepal (CAAN)](https://data.humdata.org/dataset/nepal-airport-and-humanitarian-staging-area-has), [Humanitarian partners (Haiti)](https://data.humdata.org/dataset/haiti_airports_updated).
Original source: [Humanitarian Data Exchange (HDX): MAF, WFP, UNHAS and Logistics Cluster airstrip datasets](https://data.humdata.org/).
Original files:

- [papua-new-guinea-airports: MAF_PNG_Rural_Airstrip_Status_20222.geojson (original)](https://data.humdata.org/dataset/bcff2af7-72cc-473d-8dbf-be28501287c1/resource/b2380bee-3718-4ade-9dfc-e119517a4bbb/download/maf_png_rural_airstrip_status_20222.geojson)
- [HDX dataset page: papua-new-guinea-airports](https://data.humdata.org/dataset/papua-new-guinea-airports)
- [somalia-airports: SOM_Airport 2022.zip (original)](https://data.humdata.org/dataset/f44c8333-ace4-4efd-b5b3-8999aa75008b/resource/2b723706-fb4d-4dce-acdd-c728984f6220/download/som_airportst-2022.zip)
- [somalia-airports: Somalia_Airstrip.zip (original)](https://data.humdata.org/dataset/f44c8333-ace4-4efd-b5b3-8999aa75008b/resource/ea8adeed-7781-46e2-9017-83d238f07b60/download/somalia_airstrip.zip)
- [HDX dataset page: somalia-airports](https://data.humdata.org/dataset/somalia-airports)
- [haiti_airports_updated: hti_Airports (original)](https://data.humdata.org/dataset/e3594058-3737-4d68-a769-8ecf0e304599/resource/1cbfc56f-a72c-405a-b193-df7ef3a07e72/download/hti_airports_updated.zip)
- [HDX dataset page: haiti_airports_updated](https://data.humdata.org/dataset/haiti_airports_updated)
- [nepal-airport-and-humanitarian-staging-area-has: Airport.zip (original)](https://data.humdata.org/dataset/228c2bb0-e5c8-4e9f-bbb7-c48e541142e0/resource/5404245d-aadb-43b8-b11b-157d0b263466/download/airport.zip)
- [HDX dataset page: nepal-airport-and-humanitarian-staging-area-has](https://data.humdata.org/dataset/nepal-airport-and-humanitarian-staging-area-has)
- [ethiopian-airdromes: ETH_Airdromes.zip (original)](https://data.humdata.org/dataset/af9e6947-b3b9-4210-8336-d9d7dc1ed3e9/resource/bbfbf499-770e-41a9-9a62-d904a6b8a806/download/eth_airdromes.zip)
- [HDX dataset page: ethiopian-airdromes](https://data.humdata.org/dataset/ethiopian-airdromes)
- [south-sudan-airstrips: South Sudan_airstrips.xlsx (original)](https://data.humdata.org/dataset/bd2e7cdf-4e8a-4eac-be66-eb6a1560af76/resource/1c527848-d0e7-463a-81a4-a464ff4b9105/download/south-sudan_airstrips_wfp_unhas-2022.xlsx)
- [HDX dataset page: south-sudan-airstrips](https://data.humdata.org/dataset/south-sudan-airstrips)
- [unhas-airport-locations: unhas_airports.xlsx (original)](https://data.humdata.org/dataset/31eb31dd-4ea6-4965-af3d-54f5337aee5c/resource/4538d74f-43ea-49f7-ad4e-1f08ac2a7e60/download/unhas_airports.xlsx)
- [HDX dataset page: unhas-airport-locations](https://data.humdata.org/dataset/unhas-airport-locations)
- [syrian-arab-republic-airports: Syria_Airports_Nov2023.zip (original)](https://data.humdata.org/dataset/635679c8-e193-418b-b0f1-5446fb980fb8/resource/46381960-b6b7-4032-b3a5-f832f19d63ad/download/syria_airports_nov2023.zip)
- [HDX dataset page: syrian-arab-republic-airports](https://data.humdata.org/dataset/syrian-arab-republic-airports)

Mirrored release: **HDX dataset versions of the download date; per-dataset HDX metadata dates are in the README**.

License: [Per dataset: CC BY (7 datasets) and Public Domain / CC0 (1 dataset), as stated on HDX](http://www.opendefinition.org/licenses/cc-by). Per dataset, as shown on each dataset's HDX page and read from the HDX API at build time: CC BY ('Creative Commons Attribution International (CC BY)', HDX licence id cc-by) for papua-new-guinea-airports, somalia-airports, nepal-airport-and-humanitarian-staging-area-has, ethiopian-airdromes, south-sudan-airstrips, unhas-airport-locations and syrian-arab-republic-airports; 'Public Domain / No restrictions (CC0)' (id other-pd-nr) for haiti_airports_updated. HDX gives no licence text, no version and no credit wording for any of them; CC BY requires credit to the producer, so credit the producer named in each row's `source_org` and name the Humanitarian Data Exchange. Datasets with a non-open HDX licence were left out (see the sources assessed table). STAC has no identifier for a mix of licences, so `license` is `other`.

Attribution: *Credit each row's producer (source_org: MAF, WFP, UNHAS, Logistics Cluster, CAAN or partners) and the Humanitarian Data Exchange (https://data.humdata.org/); CC BY, except the Haiti dataset (CC0).*

Cite as: *Mission Aviation Fellowship; World Food Programme; UN Humanitarian Air Service; Logistics Cluster; Civil Aviation Authority of Nepal and others, airstrip datasets on the Humanitarian Data Exchange (OCHA), https://data.humdata.org/, downloaded 2026-12-02; dataset-by-dataset sources are listed in the collection README.*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
