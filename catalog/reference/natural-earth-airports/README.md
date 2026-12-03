# Natural Earth airports (1:10m)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/reference/natural-earth-airports/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

Natural Earth's airports layer for small-scale maps: 893 points, a fixed selection of airports drawn from the Mile High Club compilation, from the public-domain Natural Earth 1:10m cultural vectors (version 5.0.0). Each row carries Natural Earth's own rank, size and position-accuracy columns, ICAO-style and IATA codes, a Wikidata item, names in 26 languages, and this catalog's link to the matching [OurAirports](../../ourairports/airports/README.md) row. Use it as a ready-made set of major airports for labelling and as a key table (Wikidata QID to OurAirports id); it is not a complete list of airports.

Release: Natural Earth **5.0.0** (files dated 2021-12-07 inside the zip).

## What a row is

One airport, as a single point. Natural Earth's [dataset page](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/airports/) says: "Derives from Mile High Club, a detailed GIS compilation of world wide airports that is in the public domain" ([Mile High Club](https://github.com/nvkelso/mile-high-club)). The 1:10m layer is a
fixed selection of 893 airports, not a global register: OurAirports lists far more. Where each point sits is in `location`:

| `location` | Rows |
|---|---:|
| `terminal` | 784 |
| `ramp` | 56 |
| `runway` | 37 |
| `approximate` | 8 |
| `parking` | 7 |
| `freight` | 1 |

The dataset page defines these values (see the column description) and warns that `approximate` points "could be up to 20 miles away
from the actual airport location".

## Columns Natural Earth does not document

Natural Earth's dataset page documents `location` only. Everything else below is described from the data:

- `scalerank` is undocumented. It holds the integers 2, 3, 4, 5, 6, 7, 8, 9; rows per value:

| `scalerank` | Rows |
|---|---:|
| 2 | 65 |
| 3 | 25 |
| 4 | 194 |
| 5 | 46 |
| 6 | 151 |
| 7 | 132 |
| 8 | 247 |
| 9 | 33 |

  Against OurAirports it behaves as an importance rank (smaller is more important), but the producer gives no definition
  and no threshold. `natlscale` holds one value per rank (two for rank 3) and is also undocumented. `type` has 9 distinct
  text values (44 contain the word "military") and is undocumented. `wdid_score` is undocumented; `comments` is the
  editors' scratch notes (36 rows).
- Natural Earth's 5.0.0 changelog says the `gps_code` column was renamed `icao_code`. The files this collection reads still say
  `gps_code`, so that is the name here.

## Link to OurAirports

`ourairports_id` is derived. Candidates come from code equality (ICAO, FAA LID, IATA) and from equality of the English Wikipedia URL, in this order: `icao_code` (source ICAO = OurAirports icao_code); `ident` (source ICAO = OurAirports ident); `gps_code` (source ICAO = OurAirports gps_code); `local_code` (source FAA LID = OurAirports local_code); `faa_ident` (source FAA LID = OurAirports ident); `faa_k_gps_code` ('K' + source FAA LID = OurAirports gps_code); `faa_k_icao` ('K' + source FAA LID = OurAirports icao_code or ident); `iata_code` (source IATA = OurAirports iata_code); `wikipedia_link` (source English Wikipedia URL = OurAirports wikipedia_link). A candidate is accepted when the two points are within 5 km (`high`), or within 20 km with a normalised-name Jaro-Winkler similarity of at least 0.70 (`medium`); where the source has no coordinate the candidate is accepted unchecked (`unchecked`). Where several OurAirports rows are accepted, the one on which most rules agree wins, then the best confidence, then the best rule, then the nearest, then a row that is not closed. A record with no accepted candidate falls back to the nearest OurAirports row of a compatible family (airport, heliport, seaplane base) within 500 m with similarity at least 0.85, or within 1 km with similarity at least 0.90 (`spatial_name`, `medium`). Names are lower-cased, stripped of accents and of words such as international, airport, airfield, regional and municipal before comparing. The thresholds are the research dossier's proposals from one snapshot and are not validated against labelled pairs.

Result: **886 of 893** rows (99.2%) matched, **7** did not. Unmatched examples: Wang-Chia Tun Airbase (no code); Augusto Severo Int'l (SJJQ); Baikonur Cosmodrome (no code); Centre Spatial Guyanais (no code); Kennedy Space Center (no code); Rostov S.W. (no code); Yantai (ZSYT).
By winning rule:

| Rule | Rows |
|---|---:|
| `icao_code` | 834 |
| `ident` | 23 |
| `wikipedia_link` | 12 |
| `iata_code` | 9 |
| `spatial_name` | 7 |
| `none` | 7 |
| `gps_code` | 1 |

Match distance between the two points: median 0.69 km, 90th percentile 1.38 km, maximum 15.3 km;
2 matches are farther than 5 km apart (8 rows have `location = approximate`).
1 OurAirports row(s) are the match of more than one Natural Earth row.

## Quirks

- Natural Earth's `wikipedia` URLs use `http://`, and 1 row(s) point at a list article ("List of airports in ...") instead of the airport.
- `name` is a short cartographic name, not the official one; `name_en` is the Wikipedia-style English name where there is one.
- `gps_code` here is Natural Earth's ICAO-style code, unrelated to the OurAirports column called `gps_code`.
- Positions are Natural Earth's own, chosen for a small-scale map (see `location`). Do not use them for navigation.

## Fixing the data

Natural Earth takes corrections through its [issue tracker and forum](https://www.naturalearthdata.com/issues/) and the
[GitHub repository](https://github.com/nvkelso/natural-earth-vector). Fixes reach this catalog when Natural Earth makes a new release.
Do not file data corrections against this mirror; file problems with the OurAirports link here.

## Further reading

- [Natural Earth airports dataset page](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/airports/) (location definitions, version history)
- [Natural Earth terms of use](https://www.naturalearthdata.com/about/terms-of-use/) and the [changelog](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/CHANGELOG) (where `wikidataid`, `ne_id` and the name columns came from)
- [Mile High Club](https://github.com/nvkelso/mile-high-club), the compilation this layer derives from
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/identifiers-traffic.md), section 2

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`natural-earth-airports.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/natural-earth-airports/natural-earth-airports.parquet) | 0.3 MB |
| PMTiles | [`natural-earth-airports.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/reference/natural-earth-airports/natural-earth-airports.pmtiles) | 1.3 MB |

Row count: 893 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Importance rank (scalerank) (default) | Dark to pale purple by Natural Earth's `scalerank`: darkest and biggest dots are rank 2, palest and smallest are rank 9. Natural Earth does not define the rank; it behaves as an importance order for small-scale maps. |
| Natural Earth type | Colour by the `type` text: green major, blue mid, pink small, purple spaceport, brown and tan the military variants. Natural Earth does not define these words. |
| Where the point sits (location) | Teal points sit on a terminal or parking area, amber on a ramp, orange on a runway, slate grey on `freight` (a value the page does not define), and purple points are approximate (the dataset page says they can be up to 20 miles from the airport). Use this to judge how far to trust a point. |
| natlscale | Light to dark blue steps by the undocumented `natlscale` value: under 10, 10 to 14, 15 to 19, 20 to 29, 30 to 49, 50 to 99 and 100 or more. Values go with the rank (one per rank, two for rank 3), so this is the rank map in a different palette. |
| Match to OurAirports | Teal: matched to an OurAirports row within 5 km. Amber: matched with a looser test (5 to 20 km with similar names, or by position and name). Red: no match. |
| Military in type | Brown points have the word `military` in Natural Earth's `type` text; teal ones do not. Natural Earth does not define the word, so read it as a flag, not a classification. |
| Airports with codes and names | Points coloured by `scalerank` as in the default style, labelled with the IATA code (ICAO where there is none) from zoom 3 for ranks 2 to 4 and from zoom 5 for all, and with the name from zoom 7. |

## Source and license

Producer: [Natural Earth](https://www.naturalearthdata.com/), [Mile High Club](https://github.com/nvkelso/mile-high-club).
Original source: [Natural Earth 1:10m Cultural Vectors, Airports (ne_10m_airports)](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/airports/).
Original files:

- [ne_10m_airports.zip, Natural Earth 5.0.0 shapefile (original)](https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_airports.zip)
- [Natural Earth changelog (column history)](https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/CHANGELOG)
- [Natural Earth terms of use](https://www.naturalearthdata.com/about/terms-of-use/)

Mirrored release: **Natural Earth 5.0.0**.

License: [Public domain (Natural Earth terms of use)](https://www.naturalearthdata.com/about/terms-of-use/). Natural Earth's terms of use say: "All versions of Natural Earth raster + vector map data found on this website are in the public domain. You may use the maps in any manner, including modifying the content and design, electronic dissemination, and offset printing." and "No permission is needed to use Natural Earth. Crediting the authors is unnecessary." The airports layer derives from the Mile High Club compilation, which Natural Earth's dataset page describes as being in the public domain. STAC has no SPDX identifier for a public-domain dedication, so `license` is `other` with this link.

Attribution: *Made with Natural Earth. Free vector and raster map data @ naturalearthdata.com (suggested wording; crediting is optional)*

Cite as: *Natural Earth. 1:10m Cultural Vectors, Airports, version 5.0.0. https://www.naturalearthdata.com/downloads/10m-cultural-vectors/airports/*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
