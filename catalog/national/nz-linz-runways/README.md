# Runways and airstrips of New Zealand (LINZ NZ Topo)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-runways/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

3,057 runway and airstrip polygons from the New Zealand topographic database (NZTopo), published by Land Information New Zealand. 2,929 of them are airstrips: grass or limestone strips in remote country that no aviation register lists. Covers New Zealand and the five territories LINZ maps, including the Ross Dependency in Antarctica. The polygon is the usable landing surface, so it carries a length and a width, not only a point. CC BY 4.0.

Source: the LINZ Data Service, 8 vector layers read over WFS 2.0 ([layer pages](https://data.linz.govt.nz/data/category/aviation/)).
Downloads need a free [LINZ API key](https://data.linz.govt.nz/); the layer metadata is public. The layers were published
between 2022-06-28 and 2026-10-22.

## What a row is

One row per feature in a LINZ `runway_poly` layer: a polygon of the landing surface. 3,057 rows, 3,057 with
geometry, 3,057 in the tiles. The [data dictionary](https://docs.topo.linz.govt.nz/data-dictionary/tdd-class-runway_poly.html) defines the class as 'The usable surface where aircraft land and take-off.' and says
for Topo50: 'All known instances captured; note that the oustide perimeter of large airports are held as 'airport_poly'. In the case of airstrips, the availability cannot be relied upon as farmers may graze the land and/or erect temporary fences'.

Read that warning before you use the airstrips: LINZ is recording what is visible on the ground, not what a pilot may
land on. The dictionary also documents a `name` attribute for this class and notes that 'Runwaus [sic] within airports
are, currently, not named'; the published layers carry no `name` column at all, so this collection has none. Use
`aerodrome_name` instead, which this catalog derives from the airport outline.

Lengths run from 31 to 3,794 m (median 364).

| `runway_use` | Rows | Shortest m | Median m | Longest m | Median width m |
|---|---:|---:|---:|---:|---:|
| airstrip | 2,929 | 31 | 359 | 3,559 | 39.9 |
| aerodrome | 71 | 33 | 915 | 1,620 | 82.2 |
| airport | 54 | 161 | 1,291 | 3,794 | 215.1 |
| not stated | 3 | 381 | 435 | 2,335 | 137.5 |

`runway_use` carries LINZ's own definitions: **airstrip** an area that consists only of a grass (sometimes limestone) runway in a remote location, **aerodrome** other airfields licensed by the Civil Aviation Authority of New Zealand, and also military airfields, **airport** those used for scheduled air services.
`surface` is sealed on 72 rows; the dictionary defines the empty value as 'Any other surface other than sealed', which is why
this file writes `surface_class` as 'not sealed' and not as 'grass'. `status` records 5 rows as disused.

## Layers and territories

| Layer | Title | Rows |
|---|---|---:|
| [50333](https://data.linz.govt.nz/layer/50333) | NZ Runway Polygons (Topo, 1:50k) | 3,039 |
| [52268](https://data.linz.govt.nz/layer/52268) | Cook Islands Runway Polygons (Topo, 1:25k, Zone4) | 8 |
| [50103](https://data.linz.govt.nz/layer/50103) | NZ Chatham Island Runway Polygons (Topo, 1:50k) | 3 |
| [51168](https://data.linz.govt.nz/layer/51168) | NZ Ross Dependency Runway Polygons (ANT, 1:50k) | 3 |
| [52211](https://data.linz.govt.nz/layer/52211) | Cook Islands Runway Polygons (Topo, 1:50k, Zone4) | 1 |
| [52190](https://data.linz.govt.nz/layer/52190) | Niue Runway Polygons (Topo, 1:50k) | 1 |
| [50914](https://data.linz.govt.nz/layer/50914) | NZ Kermadec Is Runway Polygons (Topo, 1:25k) | 1 |
| [52302](https://data.linz.govt.nz/layer/52302) | Cook Islands Runway Polygons (Topo, 1:25k, Zone3) | 1 |

| Territory | Runways | Median length m |
|---|---:|---:|
| New Zealand | 3,039 | 363 |
| Cook Islands | 10 | 1,618 |
| Ross Dependency | 3 | 3,411 |
| Chatham Islands | 3 | 1,275 |
| Niue | 1 | 2,335 |
| Kermadec Islands | 1 | 435 |

## Link to the airport outlines

LINZ holds the perimeter of a large airport as `airport_poly` and its runways as `runway_poly`, so the two are linked
here: a runway is matched to the outline it lies inside, else to the nearest within 1 km.
**120 of 3,057 runways have an outline** (119 of them inside it), because LINZ publishes
only 87 outlines. The rest stand alone, which is what an airstrip in open country is. The outlines are
[nz-linz-aerodromes](../nz-linz-aerodromes/README.md).

## Join to OurAirports

Derived by this catalog, positional, because the source has no code: the match of the linked airport outline, else an
OurAirports point inside the runway polygon, else the nearest within 2 km. Several runways of one airport share its
OurAirports id, so **259 of 3,057 rows (8.5%) match, to 219 distinct
OurAirports airports**. By rule: no match 2,798, via airport outline 120, inside runway polygon 100, nearest within 2 km 39.

For comparison, OurAirports lists 222 land airports in New Zealand and 241 runway records for them, none with
geometry. That is the gap this collection fills: 3,057 mapped surfaces against 241 tabular records.

The longest runways here:

| Length m | Width m | Use | Surface | Territory | Airport outline | OurAirports |
|---:|---:|---|---|---|---|---|
| 3,794 | 1,022.9 | airport | sealed | New Zealand | Auckland Airport | NZAA |
| 3,559 | 180.4 | airstrip | not sealed | Ross Dependency |  | AQ-0014 |
| 3,411 | 607.5 | airstrip | not sealed | Ross Dependency |  |  |
| 3,114 | 1,820.0 | airport | sealed | New Zealand | Christchurch Airport | NZCH |
| 3,101 | 76.2 | airstrip | not sealed | Ross Dependency |  | NZWD |
| 2,367 | 338.3 | airport | sealed | Cook Islands | Rarotonga International Airport | NCRG |
| 2,335 | 205.9 | not stated | sealed | Niue | Niue International | NIUE |
| 2,324 | 1,342.9 | airport | sealed | New Zealand | RNZAF Base Ohakea Airport | NZOH |
| 2,283 | 78.8 | airstrip | not sealed | Cook Islands |  | NCPY |
| 2,215 | 427.0 | airport | sealed | New Zealand | Invercargill Airport | NZNV |

## Fixing the data

Report errors to LINZ, the producer, through the [LINZ Data Service](https://data.linz.govt.nz/layer/50333) or
[LINZ customer support](https://www.linz.govt.nz/contact-us). Do not file data corrections against this mirror.

## Further reading

- LINZ Topo data dictionary: [`runway_poly`](https://docs.topo.linz.govt.nz/data-dictionary/tdd-class-runway_poly.html)
- [LINZ Data Service aviation category](https://data.linz.govt.nz/data/category/aviation/)
- [CC BY 4.0 as LINZ states it](https://data.linz.govt.nz/license/attribution-4-0-international/)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-americas-oceania.md), section 5

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`nz-linz-runways.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-runways/nz-linz-runways.parquet) | 0.5 MB |
| PMTiles | [`nz-linz-runways.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/nz-linz-runways/nz-linz-runways.pmtiles) | 0.6 MB |

Row count: 3,057 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| What the runway is used for (default) | LINZ's `runway_use`: red for an airport (scheduled air services), orange for an aerodrome (other CAA-licensed and military airfields), blue for an airstrip (a grass or limestone runway in a remote location). Grey where the layer states none. |
| Sealed or not | Black where LINZ records the surface as sealed, green where it does not. The dictionary defines the empty value as any surface other than sealed, so green is not a claim that the surface is grass. |
| Disused runways | Red where LINZ records the runway as disused, green otherwise. The dictionary allows only those two states. |
| Runway length (metres) | Light-to-dark red steps by the longer side of the polygon's minimum rotated rectangle: under 400 m, 400-699, 700-999, 1,000-1,799, 1,800-2,499 and 2,500 m or more. |
| Match to OurAirports | Dark green where the runway's airport outline carries the match, light green where an OurAirports point lies inside the runway polygon, orange where the nearest point within 2 km was taken, grey where nothing matched. |
| Territory | One colour per LINZ map series: blue New Zealand, light blue Chatham Islands, orange Cook Islands, pink Kermadec Islands, red Niue, purple Ross Dependency. |

## Source and license

Producer: [Land Information New Zealand (Toitū Te Whenua)](https://www.linz.govt.nz/).
Original source: [LINZ Data Service, NZ Topo runway polygon layers](https://data.linz.govt.nz/data/category/aviation/).
Original files:

- [NZ Runway Polygons (Topo, 1:50k), layer 50333](https://data.linz.govt.nz/layer/50333-nz-runway-polygons-topo-150k/)
- [NZ Chatham Island Runway Polygons (Topo, 1:50k), layer 50103](https://data.linz.govt.nz/layer/50103-nz-chatham-island-runway-polygons-topo-150k/)
- [NZ Kermadec Is Runway Polygons (Topo, 1:25k), layer 50914](https://data.linz.govt.nz/layer/50914-nz-kermadec-is-runway-polygons-topo-125k/)
- [NZ Ross Dependency Runway Polygons (ANT, 1:50k), layer 51168](https://data.linz.govt.nz/layer/51168-nz-ross-dependency-runway-polygons-ant-150k/)
- [Niue Runway Polygons (Topo, 1:50k), layer 52190](https://data.linz.govt.nz/layer/52190-niue-runway-polygons-topo-150k/)
- [Cook Islands Runway Polygons (Topo, 1:50k, Zone4), layer 52211](https://data.linz.govt.nz/layer/52211-cook-islands-runway-polygons-topo-150k-zone4/)
- [Cook Islands Runway Polygons (Topo, 1:25k, Zone4), layer 52268](https://data.linz.govt.nz/layer/52268-cook-islands-runway-polygons-topo-125k-zone4/)
- [Cook Islands Runway Polygons (Topo, 1:25k, Zone3), layer 52302](https://data.linz.govt.nz/layer/52302-cook-islands-runway-polygons-topo-125k-zone3/)
- [LINZ Topo data dictionary: object class runway_poly](https://docs.topo.linz.govt.nz/data-dictionary/tdd-class-runway_poly.html)

Mirrored release: **LINZ Data Service layers, published 2022-06-28 to 2026-10-22; read over WFS 2.0 on 2026-12-02**.

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Every layer this collection reads returns licence 171 from the LINZ Data Service API (https://data.linz.govt.nz/services/api/v1/licenses/171/), with `title` 'Creative Commons Attribution 4.0 International', `type` 'cc-by' and `version` '4.0'. The licence page LINZ gives, https://data.linz.govt.nz/license/attribution-4-0-international/, redirects (HTTP 302) to https://creativecommons.org/licenses/by/4.0/, so the terms are the unmodified CC BY 4.0 deed. LINZ's own guidance page on attributing LINZ data returns HTTP 404 after a website rebuild, so no LINZ-specific attribution wording is quoted here; the attribution below names the producer, the dataset and the licence, which CC BY 4.0 requires.

Attribution: *Sourced from the LINZ Data Service, NZ Topo. Land Information New Zealand (Toitū Te Whenua). CC BY 4.0*

Cite as: *Land Information New Zealand. NZ Topo runway polygons (layers 50333, 50103, 50914, 51168, 52190, 52211, 52268, 52302). LINZ Data Service. https://data.linz.govt.nz/data/category/aviation/*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
