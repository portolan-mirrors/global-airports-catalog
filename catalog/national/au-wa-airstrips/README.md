# Western Australia community aerodromes and airstrips (DOT-039)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/au-wa-airstrips/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

176 community airports and aerodromes in Western Australia from the Department of Transport's layer "Community Aerodrome Locations (DOT-039)", as points. The record describes them as "Community airport or aerodrome locations depicting the Regional Airports Development Scheme funded by the Department of Transport, Western Australia", including "indigenous airstrip locations, as well as Local, State and Commonwealth Government airport locations". 41 rows have the type ABORIGINAL AIRSTRIP, a category OurAirports does not carry. There are no ICAO, IATA or national codes in the layer, so the link to OurAirports (`ourairports_id`) is by position. State scope: CC BY 3.0 AU.

Retrieved: 2026-12-02 (the date of the download used for this build; the layer itself carries no per-row date).

## What a row is

One row per community airport or aerodrome in the Department of Transport layer. The data.gov.au record says the sites
are "Community airport or aerodrome locations depicting the Regional Airports Development Scheme funded by the
Department of Transport, Western Australia. The sites include indigenous airstrip locations, as well as Local, State and
Commonwealth Government airport locations." ([record](https://data.gov.au/data/dataset/department-of-transport-aviation)). All 176 rows have a point and all
176 reach the tiles. `objectid` is the row key. This is a **state** list of community aerodromes funded under
that scheme, not a register of every Western Australian airfield: it is not a list of all aerodromes, and Airservices
Australia's register is not open (see the [catalog README](../../README.md)).

## The aerodrome types, including Aboriginal airstrips

`type` has six values; the layer gives no further definition of them. The record's description above names indigenous,
local, state and Commonwealth government sites, and the `type` values are:

| `type` | Rows | In OurAirports |
|---|---:|---:|
| LOCAL GOVT | 71 | 60 |
| ABORIGINAL AIRSTRIP | 41 | 29 |
| REGULAR PASSENGER TRANSPORT | 25 | 24 |
| PRIVATE | 22 | 12 |
| STATE GOVT | 10 | 9 |
| COMMONWEALTH | 7 | 7 |

41 rows are ABORIGINAL AIRSTRIP; 29 of them were matched to OurAirports.

## Columns the layer does not define

The ArcGIS [layer definition](https://public-services.slip.wa.gov.au/public/rest/services/SLIP_Public_Services/Transport/MapServer/0) gives field names and aliases (AERODROME NAME, ALTERNATE NAME, TYPE, OWNER OR
OPERATOR, SHIRE, REGION, LATITUDE, LONGITUDE, REMS, RASS) and no descriptions. **`rems` and `rass` are not explained
anywhere that this catalog found**: they are Y or null (34 and 65 non-null rows). Their values by type:

| `type` | `rems` = Y | `rass` = Y |
|---|---:|---:|
| ABORIGINAL AIRSTRIP | 32 | 33 |
| REGULAR PASSENGER TRANSPORT | 2 | 2 |
| COMMONWEALTH | 0 | 0 |
| LOCAL GOVT | 0 | 12 |
| PRIVATE | 0 | 15 |
| STATE GOVT | 0 | 3 |

The expansions of REMS and RASS are not stated by the producer, so none is given here. The `service_flags` column and the
flags style only show which of the two fields is set. `shire` holds the local government area ("SHIRE OF ...") and
`region` one of 10 Department of Transport regions (KIMBERLEY 59, WHEATBELT 27, GOLDFIELDS-ESPERANCE 23, PILBARA 23, MID WEST 17, SOUTH WEST 8, GASCOYNE 7, GREAT SOUTHERN 6, PERTH 5, PEEL 1); both are as published.
`alternate_name` is set for 36 rows and `owner_or_operator` for 23.

## Position

The point is the layer's own geometry, requested from the service in EPSG:4326. The layer definition lists EPSG:7844
(GDA2020) as its spatial reference; this catalog applies no datum transformation of its own, so any difference from the
service's reprojection is the service's. The layer also has `latitude` and
`longitude` attribute columns. They agree with the geometry to a median 1.8 m (`attribute_offset_m`), with
1 exception beyond 100 m: MOUNT BARNETT (11.0 km). For that row the geometry is the one that sits on the
OurAirports point (MOUNT BARNETT: 0.057 km), so the geometry is used and the attribute
columns are kept as published.

## Coverage and match to OurAirports

The layer has no codes, so rows are matched to [OurAirports](../../ourairports/airports/README.md) airports in Australia by
position only: the nearest unclaimed OurAirports point **within 1 km**, then the nearest unclaimed point within
3 km that shares a significant word with the name. Each OurAirports row is claimed by at most one row.
Before that one-to-one rule, 122 rows have any OurAirports point within 1 km, 137 within 2 km, 144 within 3 km
and 150 within 5 km. Pairs between 1 and 3 km are accepted only with a shared name word, so that a neighbouring
strip is not taken for the same place.
**141 of 176 rows (80.1%) match.**

| `ourairports_match` | Rows |
|---|---:|
| nearest within 1 km | 121 |
| no match | 35 |
| nearest within 3 km with a shared name word | 20 |

Matched pairs lie a median 0.457 km apart (95th percentile 1.97 km). The 35
unmatched rows are strips OurAirports does not hold at that position or under a similar name.

## Fixing the data

Corrections go to the Department of Transport, Western Australia, the publisher named on the data.gov.au
[record](https://data.gov.au/data/dataset/department-of-transport-aviation).

## Further reading

- [Community Aerodrome Locations (DOT-039) on data.gov.au](https://data.gov.au/data/dataset/department-of-transport-aviation) and the [ArcGIS layer](https://public-services.slip.wa.gov.au/public/rest/services/SLIP_Public_Services/Transport/MapServer/0)
- [Aboriginal Community Airstrips Renewal Program](https://transport.wa.gov.au/aviation/aboriginal-community-airstrips-renewal-program.asp) (a Department of Transport page found by search; not read for this collection, and not a source for any column)
- [Creative Commons Attribution 3.0 Australia](http://creativecommons.org/licenses/by/3.0/au/)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-americas-oceania.md), section 4.3

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`au-wa-airstrips.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/au-wa-airstrips/au-wa-airstrips.parquet) | 0.0 MB |
| PMTiles | [`au-wa-airstrips.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/au-wa-airstrips/au-wa-airstrips.pmtiles) | 0.2 MB |

Row count: 176 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Type of aerodrome (type) (default) | The layer's `type` field: orange Aboriginal airstrips, blue local government, purple regular passenger transport, green private, amber state government and dark grey Commonwealth aerodromes. Aboriginal airstrips and passenger-transport aerodromes are drawn on top. |
| Aboriginal community airstrips | Aboriginal airstrips in orange, every other aerodrome in light grey. The layer's description says the sites "include indigenous airstrip locations"; the `type` value is ABORIGINAL AIRSTRIP. |
| Region (region) | The layer's `region` field, ten values: Kimberley orange, Pilbara crimson, Gascoyne plum, Mid West indigo, Goldfields-Esperance blue, Wheatbelt teal, Great Southern green, South West olive, Perth amber, Peel grey. |
| REMS and RASS flags | Violet where both the `rems` and `rass` fields are Y, pink REMS only, cyan RASS only, light grey neither. The layer does not define what REMS and RASS mean; the colours show only which fields are set. |
| Present in OurAirports | Teal where the row was matched to an OurAirports airport (within 1 km, or within 3 km with a shared name word), red where it was not. There are no shared codes to match on. |

## Source and license

Producer: [Department of Transport, Government of Western Australia](https://catalogue.data.wa.gov.au/dataset/department-of-transport-aviation).
Original source: [Community Aerodrome Locations (DOT-039), Department of Transport, Western Australia](https://data.gov.au/data/dataset/department-of-transport-aviation).
Original files:

- [ArcGIS REST query, GeoJSON (original)](https://public-services.slip.wa.gov.au/public/rest/services/SLIP_Public_Services/Transport/MapServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson&resultRecordCount=2000)
- [ArcGIS layer definition (field names and aliases)](https://public-services.slip.wa.gov.au/public/rest/services/SLIP_Public_Services/Transport/MapServer/0?f=pjson)
- [dot_aviation_20241211.zip (shapefile, geodatabase, MapInfo; not used by the builder)](https://catalogue.data.wa.gov.au/dataset/fee2551e-a278-40ad-a115-01a173bffad6/resource/acb1238c-db03-4064-bef1-7566d0e0a8ad/download/dot_aviation_20241211.zip)

Mirrored release: **DOT-039 ArcGIS layer; catalogue record modified 2026-09-30; zip dated 2024-12-11**.

License: [Creative Commons Attribution 3.0 Australia](http://creativecommons.org/licenses/by/3.0/au/). The data.gov.au record gives `license_id` cc-by, "Creative Commons Attribution 3.0 Australia". The deed at the licence URL says: "Share — copy and redistribute the material in any medium or format for any purpose, even commercially. Adapt — remix, transform, and build upon the material for any purpose, even commercially." and "Attribution — You must give appropriate credit, provide a link to the license, and indicate if changes were made." The ArcGIS service that serves the layer carries the copyright text "LANDGATE/SLIP".

Attribution: *Department of Transport (Western Australia), Community Aerodrome Locations (DOT-039), via Landgate SLIP. CC BY 3.0 AU*

Cite as: *Department of Transport, Government of Western Australia. Community Aerodrome Locations (DOT-039). https://data.gov.au/data/dataset/department-of-transport-aviation*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
