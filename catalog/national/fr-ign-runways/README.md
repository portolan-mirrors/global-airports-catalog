# Runway polygons of France (IGN BD TOPO)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-runways/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

The 2,031 runway, taxiway and apron polygons of French aerodromes in the IGN's BD TOPO® (class `piste_d_aerodrome`, theme Transport), read from the Géoplateforme WFS. Each polygon has IGN's surface (`nature`: hard or grass), `fonction` (mostly empty), operating state and capture method, plus derived length, width, area and mean elevation, and a spatial link to its aerodrome in [fr-ign-aerodromes](../fr-ign-aerodromes/README.md), which carries the name, reach and OurAirports id. Licence Ouverte 2.0: reuse, including commercial, is free if the source and its update date are credited.

Read from the IGN Géoplateforme WFS (`https://data.geopf.fr/wfs/ows`, layer `BDTOPO_V3:piste_d_aerodrome`) on the date in the
release line below. The newest `date_modification` in the data is **2026-09-17**.

## What a row is

One row per BD TOPO® `piste_d_aerodrome` object: the outline of a runway, or of a taxiing or parking area, on an aerodrome
('Contour de l'ensemble des pistes et des aires de roulement, au sol', DC section 13.6). 2,031 rows, 2,031 with
geometry, 2,031 in the tiles; the key is `cleabs` (unique here). The source geometry is 3D; this file keeps 2D polygons and
moves the Z into `elevation_m`.

| `nature` | Rows |
|---|---:|
| Piste en dur | 1,419 |
| Piste en herbe | 612 |

IGN's selection rules ([BD TOPO® descriptif de contenu v3.5, July 2026](https://data.geopf.fr/annexes/ressources/documentation/DC_BDTOPO_3-5.pdf), section 13.6): all runways inside an aerodrome are included, hard or grass; runways reserved
for ULM (microlight) aircraft and model-aircraft strips are **not**; disused runways are kept and flagged 'Non exploité';
heliports with a pad under 1,000 m² have no runway polygon, only an aerodrome object.

### Function and state

`fonction` separates the surfaces of an aerodrome. The DC marks it as not mandatory, and it is empty for most rows:

| `fonction` | Rows |
|---|---:|
| Not specified | 1,920 |
| Piste d'envol | 72 |
| Aire de stationnement | 20 |
| Aire de circulation | 19 |

| `etat_de_l_objet` | Rows |
|---|---:|
| En service | 2,000 |
| Non exploité | 28 |
| En projet | 3 |

Taxiways and aprons are therefore mixed with runways in this layer; filter on `fonction` or use `length_m` and `width_m`.

## Derived measures

`length_m` and `width_m` are the sides of the polygon's minimum rotated rectangle, `area_m2` its area, all on a local
projection. They describe the shape, not a declared runway length: the median `length_m` of polygons with `fonction` = 'Piste d'envol'
is 528 m, and the longest polygons are Aérodrome d'Istres-le Tubé (LFMI): 5,387 m; Aérodrome de Mont-de-Marsan (LFBM): 4,181 m; Aéroport de Paris-Orly (LFPO): 3,986 m. `elevation_m` is the mean source Z, null for
38 rows (1.9%) whose altimetric method is 'Pas de Z' (the DC says that Z is unreliable).
Range 0 to 2,458. `precision_planimetrique` runs from 2.5 to 10.0 m.

## Link to the aerodrome

IGN's runway layer has no field naming the aerodrome, so the link is spatial and derived by this catalog: the
`fr-ign-aerodromes` polygon with the largest overlap, mapped outlines before placeholder squares; otherwise the nearest
aerodrome polygon within 1 km. **1,751 of 2,031 polygons (86.2%) are linked**, to 726 of the
1,367 aerodromes; 1,653 inherit an OurAirports id from the aerodrome (see that collection for the matching rule).

| `aerodrome_link` | Rows |
|---|---:|
| inside aerodrome outline | 1,361 |
| null | 280 |
| on placeholder square | 229 |
| nearest within 1 km | 161 |

| `aerodrome_categorie` | Rows |
|---|---:|
| Nationale | 769 |
| Internationale | 591 |
| Autre | 391 |
| null | 280 |

Unlinked polygons are runways with no aerodrome object within 1 km in BD TOPO, mostly small fields whose aerodrome IGN does not
hold; the 'nearest within 1 km' links are suggestions.

## Styles and legends

All styles are fill layers, so the browser draws a legend from each. Line layers would get none.

## Fixing the data

Corrections belong with IGN, the producer, through its BD TOPO® pages linked below; this build did not find a dedicated
correction channel for single objects. Do not file data corrections against this mirror.

## Further reading

- [BD TOPO® on data.gouv.fr](https://www.data.gouv.fr/datasets/bd-topo): licence and update dates
- [BD TOPO® descriptif de contenu v3.5, July 2026](https://data.geopf.fr/annexes/ressources/documentation/DC_BDTOPO_3-5.pdf): section 13.6 Piste d'aérodrome and section 5 common attributes
- [Licence Ouverte 2.0 (Etalab)](https://www.etalab.gouv.fr/licence-ouverte-open-licence/)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-europe-asia-africa.md), section 4

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`fr-ign-runways.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-runways/fr-ign-runways.parquet) | 1.8 MB |
| PMTiles | [`fr-ign-runways.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-runways/fr-ign-runways.pmtiles) | 1.5 MB |

Row count: 2,031 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Hard or grass surface (default) | BD TOPO's `nature`: dark slate polygons are runways on a hard surface, green ones are grass runways. Taxiways and aprons are included under the same two colours. |
| Function (take-off runway, taxiway, apron) | BD TOPO's `fonction`: red take-off runways, blue taxiing areas, amber parking aprons; grey where IGN gives no function, which is most polygons. |
| In service or disused | Teal runways are in service, brick red ones are marked 'Non exploité' (disused) and violet ones are planned. |
| Length of the polygon (metres) | Light-to-dark red steps by the longer side of the polygon's minimum rotated rectangle: under 300 m, 300-599, 600-999, 1,000-1,999, 2,000-2,999, 3,000-3,999 and 4,000 m or more. A derived measure of shape, not a declared runway length. |
| Reach of the aerodrome it belongs to | Dark red runways belong to an aerodrome with scheduled international links, orange to one with scheduled domestic links, slate blue to any other aerodrome; pale grey polygons could not be linked to an aerodrome. |
| Elevation of the polygon (metres) | Green-to-brown steps by the mean Z of the polygon: below 50 m, 50-149, 150-299, 300-599, 600-999, 1,000-1,499 and 1,500 m or more. Polygons with no reliable Z are pale grey underneath. |
| How the outline was captured | BD TOPO's `methode_d_acquisition_planimetrique`: green photogrammetry, amber BD TOPO v1, violet orthophoto, blue satellite image; anything rarer is pale grey. |

## Source and license

Producer: [Institut national de l'information géographique et forestière (IGN)](https://www.ign.fr/).
Original source: [IGN BD TOPO® V3 (Géoplateforme WFS)](https://www.data.gouv.fr/datasets/bd-topo).
Original files:

- [BDTOPO_V3:piste_d_aerodrome, WFS GetFeature (original, paged by this builder)](https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=BDTOPO_V3:piste_d_aerodrome&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326)
- [BD TOPO® version 3.5, descriptif de contenu (revision July 2026): code lists and attribute definitions](https://data.geopf.fr/annexes/ressources/documentation/DC_BDTOPO_3-5.pdf)
- [Géoplateforme WFS GetCapabilities](https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities)

Mirrored release: **BD TOPO® V3, current edition from the Géoplateforme WFS, read 2026-12-02**.

License: [Licence Ouverte / Open Licence version 2.0 (Etalab)](https://www.etalab.gouv.fr/licence-ouverte-open-licence/). data.gouv.fr gives the licence of BD TOPO® as 'Licence Ouverte / Open Licence version 2.0'. The licence lets anyone copy, adapt, redistribute and exploit the information commercially, 'Sous réserve de : mentionner la paternité de l'« Information » : sa source (a minima le nom du « Concédant ») et la date de la dernière mise à jour de l'« Information » réutilisée' (English text: 'An acknowledgement of the authorship of the “Information”: its source (at least, the name of the “Grantor”) and the date of the most recent update of the reused “Information”'). The acknowledgement must not suggest endorsement by the grantor. Full text: https://www.etalab.gouv.fr/licence-ouverte-open-licence/. IGN's own licence page could not be read in this build (it redirects to a JavaScript application), so the 'IGN – BD TOPO®' wording is the catalog's own application of the Etalab condition, not a string quoted from IGN.

Attribution: *IGN – BD TOPO®, WFS Géoplateforme read 2026-12-02 (Licence Ouverte 2.0 / Etalab)*

Cite as: *Institut national de l'information géographique et forestière (IGN). BD TOPO® V3, classe piste_d_aerodrome (BDTOPO_V3:piste_d_aerodrome), Géoplateforme WFS https://data.geopf.fr/wfs/ows, read 2026-12-02. Licence Ouverte 2.0.*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
