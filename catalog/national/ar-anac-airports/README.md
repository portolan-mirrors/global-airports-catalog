# Argentina aerodromes and heliports (Lista de Aeropuertos)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/ar-anac-airports/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

The 693 aerodromes and heliports in Argentina's open "Lista de Aeropuertos" (aeropuertos_detalle.csv, Secretaría de Transporte), as points. Each row has the national three-letter code (`local`), an ICAO code for 124 rows and an IATA code for 90, the name, the nearest town, elevation, province and a set of coded fields that the publisher does not define. The file is dated: it was last modified on 2022-06-15. Its `latitud` and `longitud` columns are swapped in the source; this collection fixes that. Rows are matched to OurAirports by `ourairports_id`. CC BY 4.0.

## What a row is

One row per aerodrome or heliport in the publisher's list. The CKAN record describes the dataset as
"Aeródromos, aeródromos pertenecientes al Sistema nacional de Aeropuertos (SNA) y helipuertos"
([record](https://datos.gob.ar/dataset/transporte-lista-aeropuertos)). `local` is unique in all 693 rows and is the row key. All 693 rows
have a position, and all 693 reach the tiles.

## The file is 4.5 years old

The CKAN resource `last_modified` is **2022-06-15**, and the record declares no update schedule beyond
"eventual" (`accrualPeriodicity`). New aerodromes, closures and changes of owner since then are not in it. Do not
use it as a current register; use it as a 2022 snapshot, and cross-check with
[OurAirports](../../ourairports/airports/README.md), which this collection links to row by row.

## Latitude and longitude are swapped in the source

In `aeropuertos_detalle.csv` the column `latitud` holds the **longitude** and `longitud` holds the **latitude**.
This builder detects the swap on every run and stops if it no longer holds. Evidence, computed at build time:

- The first row, `ACB`, has `coordenadas = 33°16'20"S  60°34'14"W`, `latitud = -60.57066000`, `longitud = -33.27226000`.
- The DMS text in `coordenadas` agrees with the swapped columns to within 0.0001 degrees on all
  693 rows; read as published, the largest disagreement is 43.4 degrees.
- Against OurAirports, on the 670 rows whose `local` code equals an OurAirports `local_code`, the median
  offset is **3,646 km as published** and **0.045 km after swapping**
  (95th percentile 0.95 km).
- As published, `latitud` runs from -72.22 to -53.67 and `longitud` from
  -64.24 to -22.12: both are valid-looking latitudes, which is why no range
  check catches it.

This collection stores the corrected values in `latitude` and `longitude` and does not carry the two misleading
source columns. The geometry is built from them: latitude -64.24 to -22.12
(this includes Antarctic stations), longitude -72.22 to -53.67.

## The coded columns are not documented

The CKAN record's only column documentation (`attributesDescription` on the resource) describes two names:
`localidad` ("Localidad donde se encuentra el aeropuerto.") and `oaci` ("abreviación del aeropuerto."). The file has
no `localidad` column. No data dictionary, legend or definition for any other column was found on the CKAN record or the portal, so **none of the
codes below is decoded**. The columns are published as they are, with the values observed in the file:

| Column | Values and row counts |
|---|---|
| `tipo` | Aeródromo 566, Helipuerto 127 |
| `condicion` | PRIVADO 402, PUBLICO 291 |
| `control` | NOCONTROL 601, CONTROL 52, AERADIO 40 |
| `region` | RACE 397, RANO 164, RASU 73, RANE 59 |
| `fir` | SAEF 394, SACF 141, SAVF 69, SARR 60, SAMF 29 |
| `uso` | CIVIL 357, (null) 223, AEROAPP 98, MIL 7, JOINT 5, ULM 3 |
| `trafico` | Nacional 670, Internacional 23 |
| `sna` | NO 637, SI 56 |
| `concesionado` | NO 654, SI 39 |
| `inhab` | NO 693 |
| `uom_elev` | Metros 691, Pies 2 |

`condicion` has Spanish words that read "public" and "private", but the file does not say whether that is ownership,
legal status or access. `sna` is presumably membership of the "Sistema nacional de Aeropuertos" that the dataset
description names, but the file does not say so. `region`, `fir`, `control` and `uso` have no published meaning
that this catalog could cite. `inhab` is "NO" in every row. Ask the publisher before building on any of them.

## Coverage and match to OurAirports

Each row was matched to an [OurAirports](../../ourairports/airports/README.md) airport in Argentina, in this order:
`local` = `local_code`, `oaci` = `gps_code`, `oaci` = `icao_code`, `iata` = `iata_code` (empty codes are never
compared), then the nearest unclaimed OurAirports point within 1 km. **682 of 693 rows
(98.4%) match.**

| `ourairports_match` | Rows |
|---|---:|
| local = local_code | 668 |
| nearest within 1 km | 13 |
| no match | 11 |
| oaci = icao_code | 1 |

Matched pairs lie a median 0.045 km apart (95th percentile 0.89 km); 5 pairs
are more than 5 km apart, which points to a coordinate error on one side. The 11 unmatched rows
(Aeródromo 7, Helipuerto 4) are aerodromes that OurAirports lacks, or holds under another code and position.

## Fixing the data

Corrections belong with the publisher, not this mirror. The only channel found is the dataset's record on the national
open data portal ([record](https://datos.gob.ar/dataset/transporte-lista-aeropuertos)); the record lists no maintainer or contact address.

## Further reading

- [Lista de Aeropuertos on datos.gob.ar](https://datos.gob.ar/dataset/transporte-lista-aeropuertos) (CKAN record with licence and dates)
- [CKAN API record](https://datos.gob.ar/api/3/action/package_show?id=transporte-lista-aeropuertos)
- Two other aerodrome datasets on the same portal are not mirrored because their licence is only the CKAN category `other-open`: [Aeródromos](https://datos.gob.ar/dataset/transporte-aerodromos) and [Aeropuertos](https://datos.gob.ar/dataset/transporte-aeropuertos)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-americas-oceania.md), section 2

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`ar-anac-airports.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ar-anac-airports/ar-anac-airports.parquet) | 0.1 MB |
| PMTiles | [`ar-anac-airports.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ar-anac-airports/ar-anac-airports.pmtiles) | 0.4 MB |

Row count: 693 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Public or private (condicion) (default) | The file's `condicion` field: teal for PUBLICO, orange for PRIVADO. The file does not define the field, so read it as the file's own label. |
| Aerodrome or heliport (tipo) | The file's `tipo` field: green aerodromes (Aeródromo) and purple heliports (Helipuerto). |
| Control (control) | The file's `control` field: crimson CONTROL, blue AERADIO and light grey NOCONTROL. The file does not define the three values. |
| Region code (region) | The file's `region` field: RACE amber, RANO pink, RASU blue, RANE green. The file does not define the four codes. |
| FIR code (fir) | The file's `fir` field, five four-letter codes: SAEF indigo, SACF orange, SAVF teal, SARR plum, SAMF olive. The file does not define them. |
| Use (uso) | The file's `uso` field: CIVIL teal, AEROAPP amber, MIL grey, JOINT violet, ULM pink. Rows with no `uso` value are a faint grey dot underneath. The file does not define the codes. |
| National or international traffic (trafico) | The file's `trafico` field: orange Internacional, light blue Nacional. International rows are drawn larger and on top. |
| Elevation (metres) | Green-to-brown steps by elevation in metres: below 100 m, 100-299, 300-599, 600-999, 1,000-1,999, 2,000-2,999 and 3,000 m or more. Feet values are converted. |
| Present in OurAirports | Teal where the row was matched to an OurAirports airport (by code or by position within 1 km), red where it was not. The red dots are rows OurAirports lacks, or has under a different code and position. |

## Source and license

Producer: [Secretaría de Transporte, Ministerio de Transporte (Argentina)](https://datos.gob.ar/dataset/transporte-lista-aeropuertos).
Original source: [Lista de Aeropuertos (aeropuertos_detalle.csv), Secretaría de Transporte, Argentina](https://datos.gob.ar/dataset/transporte-lista-aeropuertos).
Original files:

- [aeropuertos_detalle.csv (original)](https://datos.transporte.gob.ar/dataset/62b3fe5f-ffe6-4d8f-9d59-bfabe75d1ee8/resource/eb54e49e-9a5a-4614-91f4-526c650d0105/download/aeropuertos_detalle.csv)
- [CKAN record of the dataset (licence, dates, resource metadata)](https://datos.gob.ar/api/3/action/package_show?id=transporte-lista-aeropuertos)

Mirrored release: **aeropuertos_detalle.csv, last modified 2022-06-15**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). The dataset's CKAN record (https://datos.gob.ar/api/3/action/package_show?id=transporte-lista-aeropuertos) gives `license_id` CC-BY-4.0 and `license_title` "Creative Commons Attribution 4.0". The licence deed says: "Share — copy and redistribute the material in any medium or format for any purpose, even commercially. Adapt — remix, transform, and build upon the material for any purpose, even commercially." and "Attribution — You must give appropriate credit, provide a link to the license, and indicate if changes were made." The record is dated: the CSV resource was last modified on 2022-06-15.

Attribution: *Secretaría de Transporte, Ministerio de Transporte de la Nación Argentina. Lista de Aeropuertos. CC BY 4.0*

Cite as: *Secretaría de Transporte, Ministerio de Transporte de la Nación Argentina. Lista de Aeropuertos (aeropuertos_detalle.csv), resource last modified 2022-06-15. https://datos.gob.ar/dataset/transporte-lista-aeropuertos*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
