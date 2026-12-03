# British Columbia airports (BC Airports)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/ca-bc-airports/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

451 airports, aerodromes, water aerodromes, heliports, helipads and airstrips in British Columbia, from the province's BC Airports layer (WHSE_IMAGERY_AND_BASE_MAPS.GSR_AIRPORTS_SVW), as points. Each row has the BC kind of site, the Transport Canada status (certified, registered or neither), codes where known, elevation and runway summary, and the source BC cites for the row. 203 rows (45.0%) cite the Canadian Flight Supplement as their source: read the provenance note in the README before reusing them. Open Government Licence - British Columbia.

## What a row is

One row per site in the BC Geographic Warehouse layer. The record says: "BC Airports identifies locations where
aircraft may take-off and land. No guarantee is given that an identified point will be maintained to sufficient
standards for landing and take-off of any/all aircraft. It includes airports, aerodromes, water aerodromes,
heliports, and airstrips." ([record](https://catalogue.data.gov.bc.ca/dataset/bc-airports)). All 451 rows have a point and all 451 reach the
tiles. `sequence_id` is unique in every row and is the row key; `airport_name` is not (it repeats for
Landing Strip (25), Helipad (2)).

## Provenance warning: 45.0% of rows cite the Canadian Flight Supplement

**203 of 451 rows (45.0%) have `DATA_SOURCE` = "Canadian Flight Supplement"**
(a further 88 rows name no source). The province publishes the layer under the Open Government Licence -
British Columbia, but the record itself says where these rows come from:

> This dataset was derived from a review of existing point and polygon feature classes within the BCGW that contained features pertinent to air transport. Additionally, a considerable amount of information was pulled from the Canadian Flight Supplement. Where individual features resided in multiple datasets, including the Canadian Flight Supplement, the Canadian Flight Supplement was taken to be the authoritative source. All points not listing the Canadian Flight Supplement as DATA_SOURCE had their positions verified against aerial imagery to ensure accurate locations. Coordinates were subsequently derived from these locations. Points listing the Canadian Flight Supplement as DATA_SOURCE were generated from their published coordinates.

The datasets named in the record's lineage statement:

  - `WHSE_ENVIRONMENTAL_MONITORING.CHRA_AIRPORTS_POINT`
  - `REG_IMAGERY_AND_BASEMAPS.AIRPORTS_AIRFIELDS_SBC_POINT`
  - `WHSE_BASEMAPPING.TRIM_EBM_AIRFIELDS`
  - `WHSE_IMAGERY_AND_BASE_MAPS.GSR_APRVD_ATTRACTIONS_ISP`
  - `WHSE_BASEMAPPING.NTS_BC_TRANSPORT_POINTS_125M`
  - `Digital Road Atlas Sites`
  - `Digital Road Atlas Localites`
  - `Canadian Flight Supplement  (February 6, 2014 - April 3, 2014)`

The attribute-values spreadsheet describes the value as "Publication by Transport Canada detailing all certified and registerd aerodromes in Canada (doesn't include water aerodromes)". The
[NAV CANADA data-sales page](https://www.navcanada.ca/en/aeronautical-information/data-sales.aspx) lists the "Canada
Flight Supplement (CFS)" among its aeronautical information products, says NAV CANADA owns "the intellectual proprietary
rights of Canadian aeronautical data" and that "The data is protected under the Copyright Act of Canada." The
spreadsheet's "Transport Canada" and NAV CANADA's page therefore disagree about who publishes it. This catalog cannot say
whether coordinates "generated from their published coordinates" in the supplement carry the supplement's
copyright. The licence the province attaches is what it states, and it is reproduced below, but treat the
203 supplement-sourced rows as provenance-uncertain and ask GeoBC (GeoBC Inquiries is the contact named on the
open.canada.ca copy of the record) before using them in a product. All of them carry `cfs_sourced = true` for
filtering. The supplement-sourced rows by kind: aerodrome 89, heliport 45, airport 37, hospital heliport 31, water aerodrome 1.

Two further oddities in the same source: the dictionary says the supplement "doesn't include water aerodromes",
yet 1 water aerodrome cites it; and the supplement-sourced rows all carry `DATA_SOURCE_YEAR`
2014 (203 rows), while every row has the same `DATE_UPDATED`
(2025-08-20), so `DATE_UPDATED` says nothing about when a site was last checked.

| `DATA_SOURCE` | Meaning (BC dictionary) | Rows |
|---|---|---:|
| `Canadian Flight Supplement` | Publication by Transport Canada detailing all certified and registerd aerodromes in Canada (doesn't include water aerodromes) | 203 |
| `(null)` | no source stated | 88 |
| `TRIM` | Terrain Resource Information Management | 49 |
| `DRP_PUBLIC_BUILDINGS` | not listed in the dictionary | 31 |
| `JOHN` | Johnstone Strait - feature collection project completed in parts of 1995 and 1996 | 25 |
| `MIDC` | Mid Coast - feature collection project completed in 1997 | 15 |
| `NSOG` | Northern Strait of Georgia - feature collection project completed in 1991 | 11 |
| `WCVI` | West Coast of Vancouver Island - feature collection project completed in parts of 1993 and 1994 | 9 |
| `JDF` | Strait of Juan de Fuca - feature collection project completed in 1990 | 6 |
| `NORTHC` | North Coast - feature collection project completed in parts of 1998 and 2000 | 6 |
| `WCVIN` | West Coast of Vancouver Island North - feature collection project completed in parts of 1993, 1994 and 1999 | 3 |
| `QCI` | Queen Charlotte Islands - feature collection project completed in parts of 1996, 1997 and 1998 | 2 |
| `SGI` | Southern Gulf Islands - feature collection project completed in 2006 | 2 |
| `GWAHA` | Gwaii Haanas - feature collection project completed in parts of 1998 and 2000 | 1 |

Values with no entry in the dictionary: `DRP_PUBLIC_BUILDINGS`.

## Coded columns, decoded from the producer's dictionary

The producer's [BC_Airports_Attribute_Values](https://catalogue.data.gov.bc.ca/dataset/76b1b7a3-2112-4444-857a-afccf7b20da8/resource/fcccba36-b528-4731-8978-940b3cc04f69/download/wilmbvicgeobccriticalinfrastructuredocumentsbcairportsattributevalues.xlsx) spreadsheet defines `DESCRIPTION`,
`AERODROME_STATUS` and `DATA_SOURCE`. The companion columns `description_desc`, `aerodrome_status_desc` and
`data_source_desc` carry its wording verbatim.

| `DESCRIPTION` | Meaning (BC dictionary) | Rows |
|---|---|---:|
| water aerodrome | Any water surface intended to be used for the arrival, departure, and surface movement of equipped aircraft | 110 |
| aerodrome | Transport Canada registered airports | 89 |
| airstrip | Cleared landing space with no associated structures | 72 |
| heliport | A small airport suitable only for use by helicopters (can be Transport Canada certified, registered or neither) | 55 |
| helipad | Landing area or platform for helicopters | 38 |
| hospital heliport | Any helipad located at a hospital | 38 |
| airport | Transport Canada certified airports | 37 |
| seaplane anchorage | An area in which seaplanes may can anchor | 11 |
| (null) | no kind stated | 1 |

| `AERODROME_STATUS` | Meaning (BC dictionary) | Rows |
|---|---|---:|
| (null) | All aerodromes not certified or registered by Transport Canada | 248 |
| Registered | Aerodromes not subject to ongoing inspection by Transport Canada | 166 |
| Certified | Airports operated and maintained in accordance with Transport Canada standards | 37 |

The dictionary does not define the other coded fields. `FUEL_AVAILABILITY_IND`, `OIL_AVAILABILITY_IND`,
`HELICOPTER_ACCESS_IND`, `SEAPLANE_ACCESS_IND` and `AIRCRAFT_ACCESS_IND` hold Y or N and are published as found; the
styles read them by column name. `RUNWAY_SURFACE` is free text (water 120, asphalt 97, no surface stated 93, combination 43, concrete 41, gravel 28, turf 17, grass 6, other single word 3, wood 3 in the derived
`runway_surface_class`), and `NUMBER_OF_RUNWAYS` is 0 for 323 rows.

**Units.** Neither the dictionary nor the record states the units of `ELEVATION` and `MAX_RUNWAY_LENGTH`. Against the
matched OurAirports rows, `ELEVATION` divided by OurAirports' elevation in metres has a median of
1.000 (n = 163) and `MAX_RUNWAY_LENGTH` divided by the longest OurAirports runway in metres
has a median of 1.000 (n = 117), so both are read as **metres**. `ELEVATION` is 0 for
202 rows and `MAX_RUNWAY_LENGTH` is 0 for 324 rows; for the second, that is mostly sites
with no runway.

## Coverage and match to OurAirports

Codes: ICAO 59 rows, IATA 83, Transport Canada location identifier (`TC_LID_CODE`) 231;
157 rows have none of the three.

Each row was matched to an [OurAirports](../../ourairports/airports/README.md) airport in Canada, in this order:
`icao_code` = `gps_code`, `icao_code` = `icao_code`, `iata_code` = `iata_code`, `tc_lid_code` = `local_code` (empty codes are
never compared); then the nearest unclaimed OurAirports point within 1 km; then the nearest within
3 km that shares a significant word with the name. **371 of 451 rows
(82.3%) match** (201 of the 203 supplement-sourced rows).

| `ourairports_match` | Rows |
|---|---:|
| tc_lid_code = local_code | 176 |
| nearest within 1 km | 96 |
| no match | 80 |
| icao_code = gps_code | 59 |
| iata_code = iata_code | 30 |
| nearest within 3 km with a shared name word | 10 |

Matched pairs lie a median 0.209 km apart (95th percentile 1.39 km); 4 pairs are
more than 5 km apart. The 80 unmatched rows (airstrip 30, helipad 20, water aerodrome 15, heliport 6, seaplane anchorage 6, hospital heliport 1, None 1, airport 1) are sites OurAirports lacks, or
holds at another position.

## Columns left out

The layer carries 41 attributes. This collection drops the ones that are administrative or personal contact details:
the WFS feature id, `CUSTODIAN_ORG_DESCRIPTION`, `BUSINESS_CATEGORY_CLASS`, `BUSINESS_CATEGORY_DESCRIPTION`,
`OCCUPANT_TYPE_DESCRIPTION`, `SOURCE_DATA_ID`, `SUPPLIED_SOURCE_ID_IND`, `SITE_GEOCODED_IND`, `SE_ANNO_CAD_DATA`, the
address and postal-code fields, and `CONTACT_PHONE`, `CONTACT_EMAIL`, `CONTACT_FAX` and `IMAGE_URL`. They are in the
original WFS download.

## Fixing the data

Corrections go to the province. The BC Data Catalogue [record](https://catalogue.data.gov.bc.ca/dataset/bc-airports) names GeoBC as the custodian; the
catalogue's record was last modified 2025-08-21.

## Further reading

- [BC Airports in the BC Data Catalogue](https://catalogue.data.gov.bc.ca/dataset/bc-airports) and its [attribute values spreadsheet](https://catalogue.data.gov.bc.ca/dataset/76b1b7a3-2112-4444-857a-afccf7b20da8/resource/fcccba36-b528-4731-8978-940b3cc04f69/download/wilmbvicgeobccriticalinfrastructuredocumentsbcairportsattributevalues.xlsx)
- [Open Government Licence - British Columbia](https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc)
- [NAV CANADA data sales](https://www.navcanada.ca/en/aeronautical-information/data-sales.aspx), on the supplement's copyright
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-americas-oceania.md), section 3

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`ca-bc-airports.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ca-bc-airports/ca-bc-airports.parquet) | 0.1 MB |
| PMTiles | [`ca-bc-airports.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ca-bc-airports/ca-bc-airports.pmtiles) | 0.5 MB |

Row count: 451 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Kind of site (DESCRIPTION) (default) | BC's own category: navy airports, blue aerodromes, ochre airstrips, red heliports, orange hospital heliports and helipads, teal water aerodromes and pale blue seaplane anchorages. The producer's definitions of each kind are in the README. |
| Certified or registered with Transport Canada | Dark green-black for certified airports, yellow for registered aerodromes, light grey for sites that are neither (the source's NULL status). Certified sites are drawn on top. |
| Where the row came from (DATA_SOURCE) | Red rows cite the Canadian Flight Supplement as their data source, green rows another named source, grey rows none. Red is the share the README flags: that source is a publication outside the province's licence. |
| Runway surface | The source's `RUNWAY_SURFACE` text: water cyan, asphalt indigo, concrete violet, gravel brown, turf green, grass light green, wood tan, any combination such as asphalt/gravel pink, any other single word (aluminum, metal, paved) orange, and grey where none is stated. |
| Longest runway (metres) | Light-to-dark red steps by `MAX_RUNWAY_LENGTH` in metres (units checked against OurAirports, see the README): under 500 m, 500-999, 1,000-1,499, 1,500-1,999, 2,000-2,499 and 2,500 m or more. Sites with no runway length (0 or none) are a faint grey dot underneath. |
| Helicopter and seaplane access | Red where the source flags helicopter access only, teal seaplane only, grey neither, pale where either flag is empty. The source does not define the Y/N flags; they are read by column name. |
| Elevation (metres) | Green-to-brown steps by `ELEVATION` in metres: below 50 m, 50-199, 200-499, 500-999 and 1,000 m or more. Rows with elevation 0 are in the lowest step, which includes the sea-level water aerodromes. |
| Present in OurAirports | Teal where the row was matched to an OurAirports airport (by code, or by position within 1 km, or within 3 km with a shared name word), red where it was not. |

## Source and license

Producer: [Province of British Columbia (GeoBC)](https://catalogue.data.gov.bc.ca/dataset/bc-airports).
Original source: [BC Airports (WHSE_IMAGERY_AND_BASE_MAPS.GSR_AIRPORTS_SVW), Province of British Columbia](https://catalogue.data.gov.bc.ca/dataset/bc-airports).
Original files:

- [WFS GetFeature, GeoJSON (original)](https://openmaps.gov.bc.ca/geo/pub/WHSE_IMAGERY_AND_BASE_MAPS.GSR_AIRPORTS_SVW/ows?service=WFS&version=2.0.0&request=GetFeature&typeName=pub:WHSE_IMAGERY_AND_BASE_MAPS.GSR_AIRPORTS_SVW&outputFormat=application/json&srsName=EPSG:4326)
- [BC_Airports_Attribute_Values (code list for DESCRIPTION, AERODROME_STATUS, DATA_SOURCE)](https://catalogue.data.gov.bc.ca/dataset/76b1b7a3-2112-4444-857a-afccf7b20da8/resource/fcccba36-b528-4731-8978-940b3cc04f69/download/wilmbvicgeobccriticalinfrastructuredocumentsbcairportsattributevalues.xlsx)
- [BC Data Catalogue record (data quality and lineage statements)](https://catalogue.data.gov.bc.ca/api/3/action/package_show?id=bc-airports)

Mirrored release: **WFS download; catalogue record modified 2025-08-21 (BC) / 2026-01-28 (open.canada.ca copy)**.

License: [Open Government Licence - British Columbia](https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc). Licence text: "The Information Provider grants you a worldwide, royalty-free, perpetual, non-exclusive licence to use the Information, including for commercial purposes, subject to the terms below. You are free to: Copy, modify, publish, translate, adapt, distribute or otherwise use the Information in any medium, mode or format for any lawful purpose. You must, where you do any of the above: Acknowledge the source of the Information by including any attribution statement specified by the Information Provider(s) and, where possible, provide a link to this licence." If no specific statement is given, "you must use the following attribution statement: Contains information licensed under the Open Government Licence – British Columbia." The catalogue record names no other attribution statement. STAC has no SPDX identifier for OGL-BC, so `license` is `other`. About 45% of rows cite the Canadian Flight Supplement as their source; see the README.

Attribution: *Contains information licensed under the Open Government Licence – British Columbia.*

Cite as: *Province of British Columbia (GeoBC). BC Airports, WHSE_IMAGERY_AND_BASE_MAPS.GSR_AIRPORTS_SVW. https://catalogue.data.gov.bc.ca/dataset/bc-airports*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
