# OSM aviation features via Overture Maps (base/infrastructure)

Provenance tags: **[A]** attested (publisher page), **[R]** researched (other cited page), **[D]** derived (own SQL). Fetched 2026-12-02.

## 1. Release and schema
- Latest release **2026-11-18.0**, schema **v2.0.0** [A] https://docs.overturemaps.org/release-calendar/ . Data path `s3://overturemaps-us-west-2/release/2026-11-18.0/theme=base/type=infrastructure/*` [A] https://docs.overturemaps.org/guides/base (16 part files confirmed by S3 glob [D]).
- Base theme: "All of the features are pulled from OpenStreetMap and converted to the Overture schema"; build is tag-based filtering/normalization; remaining relevant tags pass through; features get type/subtype/class "where appropriate" [A] https://docs.overturemaps.org/guides/base
- Infrastructure fields [A] https://docs.overturemaps.org/schema/reference/base/infrastructure/ : id, geometry (LineString, MultiPolygon, Point, Polygon), theme, type, version, sources[], class (req), subtype (req), height (m), surface, names, level, source_tags (map, raw OSM tags), wikidata, bbox. Actual parquet columns match [D] (DESCRIBE of the release).
- Subtype enum (18 values, incl. `airport`) [A] https://docs.overturemaps.org/schema/reference/base/types/infrastructure_subtype/
- Class enum (v2.0.0) aviation values [A] https://docs.overturemaps.org/schema/reference/base/types/infrastructure_class/ : airport, airport_gate, airstrip, apron, helipad, heliport, international_airport, military_airport, municipal_airport, private_airport, regional_airport, runway, seaplane_airport, stopway, taxilane, taxiway, terminal, (launchpad listed, adjacent). The page gives no per-value definitions.
- **OSM tag -> class mapping table: NOT FOUND.** Overture docs say only that subtype/class are "derived from OSM tags" (https://docs.overturemaps.org/guides/base/infrastructure/) and give no rules; no public mapping table was located in docs, llms-full.txt, or searches. What follows is **[D] observed crosstab**, not an official mapping (SQL in section 2):
  - Single-aeroway classes: aeroway=runway/taxiway/taxilane/apron/stopway/helipad/gate(->airport_gate)/airstrip/launchpad map 1:1 to same-named class (all rows of the class carry that aeroway value).
  - aeroway=heliport -> heliport (669); 196 `heliport` rows come from aeroway=aerodrome (presumably heliport-like tagging).
  - aeroway=aerodrome -> `airport` (38,119) or one of international/military/municipal/private/regional/seaplane_airport. The refined class is NOT a simple function of aerodrome:type: e.g. private_airport 797 with no aerodrome:type/aerodrome tag; municipal_airport 1,355 with none (1,089 with no operator:type); `military=airfield` accompanies 1,932 military_airport rows; international_airport rows come from aerodrome:type=international, aerodrome=international, or public+aerodrome=international. Treat class as a heuristic and keep the raw source_tags.
  - No `terminal` rows exist in subtype=airport (class absent in the extract) [D].

## 2. Extract and profile (subtype='airport', release 2026-11-18.0)
File: `sources/overture/airport_infrastructure.parquet`, all columns, **579,780 rows (distinct ids 579,780), 99,705,255 bytes (~95 MiB)** [D]. Extract SQL:
```sql
COPY (SELECT * FROM read_parquet('s3://overturemaps-us-west-2/release/2026-11-18.0/theme=base/type=infrastructure/*',hive_partitioning=1) WHERE subtype='airport') TO 'airport_infrastructure.parquet' (FORMAT parquet, COMPRESSION zstd);
```
(took ~17 min on 2 cores.) Every row: sources[1].dataset='OpenStreetMap', license 'ODbL-1.0'; record_id prefix n/w/r = 58,829 / 518,015 / 2,936 (e.g. `w53844212@5`) [D].

Counts per class x geometry [D] (`SELECT class, ST_GeometryType(geometry), count(*) FROM <file> GROUP BY ALL`):
| class | total | geometry |
|---|---|---|
| taxiway | 295,291 | LINESTRING 293,303; POLYGON 1,985; MULTIPOLYGON 3 |
| helipad | 71,079 | POLYGON 61,287; POINT 9,735; MULTI 57 |
| runway | 66,758 | LINESTRING 63,988; POLYGON 2,769; MULTI 1 |
| apron | 48,791 | POLYGON 48,682; MULTI 109 |
| airport | 38,119 | POINT 20,889; POLYGON 17,181; MULTI 41; LINESTRING 8 |
| airport_gate | 21,707 | POINT |
| taxilane | 19,725 | LINESTRING |
| airstrip | 5,482 | POINT 4,321; POLYGON 1,160; MULTI 1 |
| stopway | 3,864 | LINESTRING |
| military_airport | 2,115 | POLYGON 1,783; POINT 286; MULTI 46 |
| municipal_airport | 1,406 | POLYGON 1,010; POINT 392; MULTI 4 |
| international_airport | 1,336 | POLYGON 1,243; POINT 53; MULTI 40 |
| private_airport | 1,304 | POLYGON 796; POINT 507; MULTI 1 |
| regional_airport | 1,050 | POLYGON 937; POINT 108; MULTI 5 |
| heliport | 865 | POLYGON 828; POINT 31; MULTI 6 |
| seaplane_airport | 810 | POINT 800; POLYGON 10 |
| launchpad | 78 | POLYGON |

Aerodrome-like classes (airport + the 6 typed airport classes + airstrip + heliport) = **52,487** features [D]. Of these: icao tag 15,768; iata 8,966; faa 8,467; icao or iata 16,712; ele 17,792; operator 8,188; website 3,260; wikidata 24,295; primary name 46,530 [D]. Restricted to the 7 aerodrome classes (no airstrip/heliport): 15,561 with icao (15,231 distinct; 14,996 match ^[A-Z]{4}$), 8,936 with iata (8,717 distinct), 8,011 with both [D]. Duplicate icao/iata values exist, so do not assume 1:1. 831 aerodrome-like rows have abandoned/disused=yes and 72 have disused:aeroway [D]; filter these.
Whole subtype: wikidata 28,532; names.primary 76,433; surface 118,200; height 132; level 2,324 [D]. Wikidata by class: airport 17,770/38,119; international 1,305/1,336; municipal 1,294/1,406.

Top source_tags keys (all 579,780 rows) [D]: aeroway, ref 124,464, surface 119,508, source 59,947, width 37,540, ele 26,157, length 25,399, icao 17,666, gnis:feature_id 12,215, addr:state 11,817, operator 11,683, wikipedia 11,235, faa 11,085, iata 9,150, access 7,710, aerodrome:type 4,863, military 2,647, aerodrome 1,421. `ele`, `height`, `wikidata`, `surface` are also normalized to top-level fields; tags survive in source_tags.

Top aerodrome:type (7 aerodrome classes) [D]: public 1,300; airfield 1,066; regional 635; international 604; private 449; gliding 202; military/public 192; seaplane 60; military 58; airstrip 46; civil 41; international;public 28. Top `aerodrome` key: international 576; private 170; public 144; airstrip 143; regional 134; airsport 62; gliding 45; mountain airfield 44; domestic 23. Only ~4.9k of 52k carry aerodrome:type, so it is a weak style driver.

Runway `surface` (top-level) [D]: grass 18,238; null 17,454; asphalt 12,328; unpaved 5,860; paved 3,235; ground 2,470; concrete 2,402; dirt 2,120; gravel 1,831; compacted 349; sand 218 (of 66,758). source_tags.surface also has `turf` 181 (not normalized in top-level). Runway ref tag on 33,589; length 24,677; width 25,540. Taxiway surface: null 251,049; asphalt 23,299; concrete 9,360.

**Places theme: NOT DONE** (full-planet scan of ~88M rows exceeded the time budget and was stopped; no output kept). Facts available: places carries no OSM data and is CDLA-Permissive-2.0 / Apache-2.0 by source [A] https://docs.overturemaps.org/guides/places/ ; the `categories` property was removed in Sept 2026 release in favour of `taxonomy` (primary/hierarchy/alternates) and `basic_category` [A, same page]; joining places to OSM may yield an ODbL derivative database [A, same page]. Attribution page lists CDLA Permissive 2.0 for most providers, Apache 2.0 for Foursquare, CC0 for AllThePlaces [A] https://docs.overturemaps.org/attribution/ . Next step: filter `taxonomy.primary` by airport-ish values (the script used `ILIKE '%airport%'` etc.) on columns id, names.primary, taxonomy, confidence, geometry only.

## 3. OSM tagging docs
- aeroway values [R] https://wiki.openstreetmap.org/wiki/Key:aeroway : aerodrome (area/node, excludes helicopter-only), airstrip, apron, gate, helipad, heliport, runway, stopway, taxilane, taxiway, terminal, hangar, etc. Key status de facto; no value marked deprecated; airstrip is listed as normal.
- aeroway=aerodrome [R] https://wiki.openstreetmap.org/wiki/Tag:aeroway=aerodrome : icao 4-letter (mandatory in some countries, unassigned in big ones); iata 3-char, rare on small/private fields, IATA unassigning unused codes since ~2021; faa 3-4 char, often at small US fields; `ref` is struck through for airport codes; aerodrome:type "never clearly delimited", seaplane fairly consistent; add military=airfield with landuse=military; use aeroway=heliport for helicopter-only; aeroway=airstrip allowed for very small facilities.
- aeroway=airstrip [R] https://wiki.openstreetmap.org/wiki/Tag:aeroway=airstrip : de facto; alternative to aerodrome (not runway); map as node or area; runway as separate way with surface.
- aerodrome:type [R] https://wiki.openstreetmap.org/wiki/Key:aerodrome:type : "de facto", values "not very well defined", requires aeroway=aerodrome; aerodrome:type=military -> prefer military=airfield. `aerodrome=*` is the older alternative, status "in use", stub page https://wiki.openstreetmap.org/wiki/Key:aerodrome . Wiki lists no canonical value set; observed values in section 2 and taginfo.
- Taginfo (queried via API 2026-12-02, https://taginfo.openstreetmap.org/api/4/tag/overview, planet, updated daily) aeroway= counts (all / nodes / ways / relations): aerodrome 46,333 / 22,974 / 21,815 / 1,544; heliport 808 / 133 / 637 / 38; runway 66,949 / 2 / 66,878 / 69; helipad 71,694 / 9,831 / 61,702 / 161; airstrip 5,949 / 4,324 / 1,611 / 14; taxiway 296,111; apron 49,037. Overture counts are close (airstrip 5,482; helipad 71,079; runway 66,758; heliport 865 incl. 196 from aerodrome). aerodrome:type values (taginfo): public 1,339; airfield 1,150; regional 646; international 610; private 515; gliding 216; military/public 199; seaplane 76; military 71. `aerodrome` values: international 583; private 211; public 151; airstrip 146; regional 139.

## 4. Licensing and attribution
- Base theme is ODbL because it includes OSM data [A] https://docs.overturemaps.org/guides/base . Per-feature license in data: 'ODbL-1.0' [D].
- Attribution [A] https://docs.overturemaps.org/attribution/ : "© OpenStreetMap contributors. Available under the Open Database License." (Overture explorer uses "© OpenStreetMap contributors, Overture Maps Foundation."); optional citation "Overture Maps Foundation, overturemaps.org".
- OSMF attribution guideline [R] https://osmfoundation.org/wiki/Licence/Attribution_Guidelines : credit OpenStreetMap plus the ODbL text or a link, placed where users will look (readme, metadata); link to openstreetmap.org/copyright.
- Collective database [R] https://osmfoundation.org/wiki/Community_Guidelines/Collective_Database_Guideline_Guideline : share-alike "only applies to the parts containing or derived from OSM-data"; independence holds when, per regional cut, data for a type is all-OSM or all-non-OSM, datasets are not merged, and "Two data sets need not be physically separated". Merging a non-OSM list with OSM and de-duplicating falls outside the guideline and may pull the merged result under share-alike.
- Horizontal layers [R] https://osmfoundation.org/wiki/Community_Guidelines/Horizontal_Map_Layers_-_Guideline : a Feature Type is exempt only if all its data is non-OSM; mixing OSM and non-OSM for the same feature type triggers share-alike even across layers; improving OSM-layer data or adding "all X not found in OSM" requires sharing.
- Produced work [R] https://osmfoundation.org/wiki/Community_Guidelines/Produced_Work_-_Guideline : the result is a Produced Work or a Derivative Database; publishing a produced work requires making the underlying database available (ODbL 4.6, as cited there).
- Implication (my reading, not legal advice): a crosswalk table that only holds IDs (OSM/Overture id <-> ICAO/OurAirports id) and no OSM-derived attributes is the safest form; any column copied or conflated from OSM (names, coordinates, surface, class) makes that row ODbL derivative data.

## 5. GERS stability for base
- Base features are **not** in the GERS registry. Registry types: building, division, division_area, division_boundary, place, segment, connector. Base and building_part carry deterministic UUIDs that are not GERS IDs; "Overture makes no stability commitment for them"; no bridge files for base [A] https://docs.overturemaps.org/gers/ and https://docs.overturemaps.org/guides/base . Infrastructure schema: `id` "carries a GERS ID only if the feature is part of GERS" [A].
- Practical: store the OSM record id from sources[1].record_id (e.g. `w53844212@5` = way id @ version) as the durable key; keep the Overture id only as a per-release hint. IDs here appear derived from OSM element + version [D, observed pattern, not documented].

## 6. Recommendations for this catalog
1. **Collection layout**: one ODbL collection `osm-aerodromes` (aerodrome-like classes, mixed Point/Polygon) plus `osm-airside` (runway, taxiway, taxilane, apron, stopway, helipad, airport_gate) as separate GeoParquet files by geometry family; STAC license `ODbL-1.0`, attribution in collection description. PMTiles layers: `aerodrome` (polygons+points), `runway`, `taxiway`, `apron`, `helipad`, `gate`. Taxiways (295k) should be minzoom ~12+.
2. **Flatten columns**: id, osm_ref (sources[0].record_id), osm_type (n/w/r), osm_version, update_time, class, names.primary, names.common['en'], wikidata, surface, height, level; from source_tags: icao, iata, faa, ref, ele, operator, operator:type, aerodrome:type, aerodrome, military, access, website, length, width, lit, abandoned, disused, disused:aeroway, closest_town, addr:*. Keep full source_tags as JSON/MAP.
3. **Centroid table**: for aerodrome-like classes, point = geometry if POINT else `ST_PointOnSurface(geometry)` (use PointOnSurface over centroid for odd shapes); also bbox area `ST_Area_Spheroid` to pick the primary row; dedupe by icao (15,231 distinct vs 15,561 rows) preferring polygon; drop abandoned/disused and disused:aeroway rows; optionally attach runway count/max length by `ST_Within`.
4. **Style ideas** (from measured distributions): (a) runway colour by surface: grass 18.2k (green), asphalt/concrete (grey/dark), unpaved/dirt/gravel/ground (brown), null 17.5k (hatched/neutral); (b) aerodrome point radius/color by class: airport 38k (small grey), international 1.3k (large), military 2.1k (olive), private 1.3k (hollow), seaplane 810 (blue), airstrip 5.5k (tiny); (c) badge ring for aerodromes with iata (8,966) versus icao-only versus neither (~35k); (d) wikidata present (24,295 of 52,487) -> bolder label; (e) heliport/helipad as small H symbol (71k helipads: filter by zoom, military=yes subset 557); (f) apron/taxiway fill by geometry only at z>=13; (g) dashed outline for aerodrome:type in (private, gliding, club).
5. **ODbL separation**: publish OSM collections in their own directory/catalog subtree with ODbL license and attribution; never join OSM columns into public-domain collections (OurAirports, etc.). Provide the crosswalk as ID-pairs only, in its own file, and stay on the "collective database" side (per section 4). Document that offering a combined/conflated table with OSM attributes makes that table ODbL.

## Not done / caveats
- Places airport-category counts (scan aborted per coordinator request).
- Official OSM-tag -> class mapping source link (none found); crosstab above is derived.
- Taginfo counts are live values on 2026-12-02, not snapshot-dated to the Overture release.
