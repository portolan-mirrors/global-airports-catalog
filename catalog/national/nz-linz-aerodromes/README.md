# Airports and helipads of New Zealand (LINZ NZ Topo)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-aerodromes/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

87 airport outlines and 49 helipad points from the New Zealand topographic database (NZTopo), published by Land Information New Zealand. Covers New Zealand and the four territories LINZ maps: the Chatham Islands, Niue, the Cook Islands and the Ross Dependency in Antarctica. An airport outline is the perimeter of the facility, not its runways, which LINZ holds separately and this catalog publishes as nz-linz-runways. The source has no ICAO or IATA code, so rows are matched to OurAirports by position. CC BY 4.0.

Source: the LINZ Data Service, 6 vector layers read over WFS 2.0 ([layer pages](https://data.linz.govt.nz/data/category/aviation/)).
Downloads need a free [LINZ API key](https://data.linz.govt.nz/); the layer metadata is public. The layers were
published between 2022-06-28 and 2026-09-30.

## What a row is

One row per feature in a LINZ `airport_poly` or `helipad_pnt` layer. 136 rows, 136 with geometry,
136 in the tiles. 87 are airport polygons and 49 are helipad points, so the
geometry column holds both polygons and points; `feature_type` says which.

The data dictionary defines an [`airport_poly`](https://docs.topo.linz.govt.nz/data-dictionary/tdd-class-airport_poly.html) as 'A facility where aircraft can take off and land; usually consists of hard-surfaced landing strips, a control tower, hangars and accommodation for passengers and cargo', and adds for Topo50:
'All known airports are held in the data and shown on the printed maps; airstrips and large airport runways are held as 'runway_poly''. A [`helipad_pnt`](https://docs.topo.linz.govt.nz/data-dictionary/tdd-class-helipad_pnt.html) is 'An area set aside for the landing of helicopters'; LINZ holds 'only those that are
permanent surface features/structures established specifically for the purpose of landing helicopters', and says
helipads on top of buildings are generally not held.

Airport outline areas run from 3.2 to 406.5 ha (median 43.2).

## Layers and territories

| Layer | Title | Rows |
|---|---|---:|
| [50063](https://data.linz.govt.nz/layer/50063) | NZ Chatham Island Airport Polygons (Topo, 1:50k) | 1 |
| [50237](https://data.linz.govt.nz/layer/50237) | NZ Airport Polygons (Topo, 1:50k) | 83 |
| [50285](https://data.linz.govt.nz/layer/50285) | NZ Helipad Points (Topo, 1:50k) | 46 |
| [51164](https://data.linz.govt.nz/layer/51164) | NZ Ross Dependency Helipad Points (ANT, 1:50k) | 3 |
| [52168](https://data.linz.govt.nz/layer/52168) | Niue Airport Polygons (Topo, 1:50k) | 1 |
| [52231](https://data.linz.govt.nz/layer/52231) | Cook Islands Airport Polygons (Topo, 1:25k, Zone4) | 2 |

| Territory | Feature type | Rows |
|---|---|---:|
| Chatham Islands | airport | 1 |
| Cook Islands | airport | 2 |
| New Zealand | airport | 83 |
| New Zealand | helipad | 46 |
| Niue | airport | 1 |
| Ross Dependency | helipad | 3 |

## Coverage and completeness

This is a topographic record, not an aviation register: LINZ maps what is visible on the ground. OurAirports lists
222 land airports and 94 heliports in New Zealand, against 87 airport outlines here, because
LINZ holds the remote strips as runway polygons instead. For those, use
[nz-linz-runways](../nz-linz-runways/README.md), which has 119 of its runways inside one of these outlines
and the rest standing alone. 0 of the 87 outlines contain no runway polygon at all.

There is no ICAO code, no IATA code and no CAA licence number. The New Zealand CAA aerodrome register and the
Airways AIP were not found as open data, so this is the best open national record of which aerodromes exist.

## Join to OurAirports

Derived by this catalog, positional, because the source has no code: an OurAirports point inside the polygon (within
150 m for a helipad), else the nearest within 5 km, best pair first, each OurAirports row used once.
**113 of 136 rows (83.1%) match**: 87 of 87 airports and
26 of 49 helipads. By rule: inside polygon 79, no match 23, within 150 m 21, nearest within 5 km 13.
By OurAirports type: small_airport 48, medium_airport 35, heliport 25, no match 23, large_airport 5.

A positional match can be wrong. Check it against the name before you rely on it; the largest outlines are:

| `name` | Territory | ha | Runways | OurAirports ident | OurAirports name |
|---|---|---:|---:|---|---|
| Auckland Airport | New Zealand | 406.5 | 1 | NZAA | Auckland International Airport |
| Christchurch Airport | New Zealand | 369.1 | 1 | NZCH | Christchurch International Airport |
| RNZAF Base Ohakea Airport | New Zealand | 353.5 | 1 | NZOH | RNZAF Base Ohakea |
| RNZAF Base Whenuapai Airport | New Zealand | 160.5 | 1 | NZWP | RNZAF Base Auckland-Whenuapai |
| Gisborne Airport | New Zealand | 137.8 | 1 | NZGS | Gisborne Airport |
| Palmerston North Airport | New Zealand | 135.4 | 1 | NZPM | Palmerston North Airport |
| Hamilton Airport | New Zealand | 123.7 | 4 | NZHN | Hamilton International Airport |
| Woodbourne Aerodrome/Blenheim Airport | New Zealand | 122.0 | 1 | NZWB | Woodbourne Airport |
| Hawke's Bay Airport | New Zealand | 111.3 | 3 | NZNR | Hawke's Bay Airport |
| Tauranga Airport | New Zealand | 109.4 | 4 | NZTG | Tauranga Airport |
| Kapiti Coast Airport | New Zealand | 105.5 | 1 | NZPP | Paraparaumu Airport |
| Nelson Airport | New Zealand | 104.7 | 2 | NZNS | Nelson Airport |

Airport outlines with no OurAirports match:

| `name` | Territory | ha | Runways |
|---|---|---:|---:|
| (none) | | | |

## Fixing the data

Report errors to LINZ, the producer, through the [LINZ Data Service](https://data.linz.govt.nz/layer/50237) or
[LINZ customer support](https://www.linz.govt.nz/contact-us). Do not file data corrections against this mirror.

## Further reading

- LINZ Topo data dictionary: [`airport_poly`](https://docs.topo.linz.govt.nz/data-dictionary/tdd-class-airport_poly.html), [`helipad_pnt`](https://docs.topo.linz.govt.nz/data-dictionary/tdd-class-helipad_pnt.html)
- [LINZ Data Service aviation category](https://data.linz.govt.nz/data/category/aviation/)
- [CC BY 4.0 as LINZ states it](https://data.linz.govt.nz/license/attribution-4-0-international/)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-americas-oceania.md), section 5

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`nz-linz-aerodromes.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-aerodromes/nz-linz-aerodromes.parquet) | 0.1 MB |
| PMTiles | [`nz-linz-aerodromes.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-aerodromes/nz-linz-aerodromes.pmtiles) | 0.1 MB |

Row count: 136 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Airports and helipads (default) | Teal polygons are airport outlines (`airport_poly`), orange dots are helipads (`helipad_pnt`). The two object classes answer different questions, so this style shows which is which. |
| Airport outline area (hectares) | Light-to-dark red steps by polygon area: under 25 ha, 25-74, 75-149, 150-399 and 400 ha or more. Helipads are points with no area and are drawn grey. |
| Runways inside the outline | Green-to-blue steps by how many LINZ runway polygons fall inside the airport outline: none, one, two, three or more. Helipads always count none. |
| Type of the matched OurAirports airport | Colour is the OurAirports type of the airport the row was matched to by position: red large, orange medium, blue small, purple heliport. Rows with no match are pale grey. |
| Match to OurAirports | Dark green where an OurAirports point lies inside the outline, light green where one lies within 150 m of a helipad, orange where the nearest point within 5 km was taken, grey where nothing matched. |
| Territory | One colour per LINZ map series: blue New Zealand, light blue Chatham Islands, orange Cook Islands, red Niue, purple Ross Dependency. LINZ publishes a separate layer for each. |

## Source and license

Producer: [Land Information New Zealand (Toitū Te Whenua)](https://www.linz.govt.nz/).
Original source: [LINZ Data Service, NZ Topo airport and helipad layers](https://data.linz.govt.nz/data/category/aviation/).
Original files:

- [NZ Airport Polygons (Topo, 1:50k), layer 50237](https://data.linz.govt.nz/layer/50237-nz-airport-polygons-topo-150k/)
- [NZ Helipad Points (Topo, 1:50k), layer 50285](https://data.linz.govt.nz/layer/50285-nz-helipad-points-topo-150k/)
- [NZ Chatham Island Airport Polygons (Topo, 1:50k), layer 50063](https://data.linz.govt.nz/layer/50063-nz-chatham-island-airport-polygons-topo-150k/)
- [NZ Ross Dependency Helipad Points (ANT, 1:50k), layer 51164](https://data.linz.govt.nz/layer/51164-nz-ross-dependency-helipad-points-ant-150k/)
- [Niue Airport Polygons (Topo, 1:50k), layer 52168](https://data.linz.govt.nz/layer/52168-niue-airport-polygons-topo-150k/)
- [Cook Islands Airport Polygons (Topo, 1:25k, Zone4), layer 52231](https://data.linz.govt.nz/layer/52231-cook-islands-airport-polygons-topo-125k-zone4/)
- [LINZ Topo data dictionary: object class airport_poly](https://docs.topo.linz.govt.nz/data-dictionary/tdd-class-airport_poly.html)
- [LINZ Topo data dictionary: object class helipad_pnt](https://docs.topo.linz.govt.nz/data-dictionary/tdd-class-helipad_pnt.html)

Mirrored release: **LINZ Data Service layers, published 2022-06-28 to 2026-09-30; read over WFS 2.0 on 2026-12-02**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Every layer this collection reads returns licence 171 from the LINZ Data Service API (https://data.linz.govt.nz/services/api/v1/licenses/171/), with `title` 'Creative Commons Attribution 4.0 International', `type` 'cc-by' and `version` '4.0'. The licence page LINZ gives, https://data.linz.govt.nz/license/attribution-4-0-international/, redirects (HTTP 302) to https://creativecommons.org/licenses/by/4.0/, so the terms are the unmodified CC BY 4.0 deed. LINZ's own guidance page on attributing LINZ data returns HTTP 404 after a website rebuild, so no LINZ-specific attribution wording is quoted here; the attribution below names the producer, the dataset and the licence, which CC BY 4.0 requires.

Attribution: *Sourced from the LINZ Data Service, NZ Topo. Land Information New Zealand (Toitū Te Whenua). CC BY 4.0*

Cite as: *Land Information New Zealand. NZ Topo airport polygons and helipad points (layers 50237, 50063, 52168, 52231, 50285, 51164). LINZ Data Service. https://data.linz.govt.nz/data/category/aviation/*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
