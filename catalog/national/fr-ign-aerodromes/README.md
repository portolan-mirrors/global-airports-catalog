# Aerodromes of France (IGN BD TOPO)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-aerodromes/collection.json) · [Source repository](https://github.com/portolan-mirrors/global-airports-catalog) · [Report a problem](https://github.com/portolan-mirrors/global-airports-catalog/issues) · [Hosting repository](https://source.coop/portolan-mirrors/global-airports-catalog)

The 1,367 aerodrome, heliport, altiport and seaplane-base polygons of France in the IGN's BD TOPO® topographic database (class `aerodrome`, theme Transport), read from the Géoplateforme WFS. 703 are heliports and 586 aerodromes; 672 rows have no mapped outline, only a 5 m placeholder square. Each row has IGN's `nature`, `categorie` (international, national, other), `usage` and operating state, decoded into English `*_desc` columns from IGN's descriptif de contenu, plus the ICAO and IATA codes where IGN holds them and a join to OurAirports. The runway polygons are in the companion collection [fr-ign-runways](../fr-ign-runways/README.md). Licence Ouverte 2.0: reuse, including commercial, is free if the source and its update date are credited.

Read from the IGN Géoplateforme WFS (`https://data.geopf.fr/wfs/ows`, layer `BDTOPO_V3:aerodrome`) on the date in the
release line below. The newest `date_modification` in the data is **2026-09-17**.

## What a row is

One row per BD TOPO® `aerodrome` object: a 2D multipolygon (lon/lat) for
an aerodrome with its annexes. 1,367 rows, 1,367 with geometry, 1,367 in the tiles. The key is `cleabs`
(unique here).

| `nature` | Rows |
|---|---:|
| Héliport | 703 |
| Aérodrome | 586 |
| Altiport | 74 |
| Hydrobase | 4 |

What IGN says each `nature` covers ([BD TOPO® descriptif de contenu v3.5, July 2026](https://data.geopf.fr/annexes/ressources/documentation/DC_BDTOPO_3-5.pdf), section 13.2):

- **Aérodrome**: Aerodrome: any land or water area equipped for landing, take-off and manoeuvring of aircraft, with annexes. The DC groups airports, military aerodromes and civil aerodromes here.
- **Héliport**: Heliport: aerodrome or aerodrome zone reserved for rotary-wing aircraft. The DC keeps all heliports except private and restricted-use ones and helisurfaces.
- **Altiport**: Altiport: high-mountain landing area with minimal equipment (building, hangar). The DC also puts 'altisurfaces', roughly equipped high-mountain landing zones, here.
- **Hydrobase**: Seaplane base: air base on a water body for seaplane take-off and alighting (civil or military).

IGN's selection rules matter for coverage: private and restricted-use heliports and helisurfaces are
**not** collected; ULM (microlight) strips and model-aircraft strips are not collected as runways. Disused
airports are kept, flagged 'Non exploité'.

### Reach, use and state

| `categorie` | Rows |
|---|---:|
| Autre | 934 |
| Nationale | 337 |
| Internationale | 96 |

`categorie` is IGN's: 'Internationale' means regular commercial links to international destinations, 'Nationale'
regular commercial links for domestic traffic, and 'Autre' everything without regular air links, which
the DC says includes military aerodromes, civil aerodromes without regular passenger service, heliports and altiports.

| `usage` | Rows |
|---|---:|
| Civil | 1,210 |
| Militaire | 79 |
| Privé | 65 |
| Civil et militaire | 13 |

| `etat_de_l_objet` | Rows |
|---|---:|
| En service | 1,352 |
| Non exploité | 15 |

## Placeholder squares: the `fictif` column

IGN's definition (descriptif de contenu, section 5, 'Fictif'): for surface classes, the attribute means that the
object's extent 'n'est pas connue, ne peut être définie précisément ou n'est pas significative', and then the
geometry is 'un carré de 5 m de coté (25 m² de surface)'. In this layer 672 of 1,367 rows
(49.2%) are such squares, so their polygon says nothing about the size of the site.
78 of them carry an ICAO code. Filter on `fictif = false` for real outlines, or use
`point_lon`, `point_lat` for a position.

| `nature` | Rows | Placeholder squares | Share |
|---|---:|---:|---:|
| Héliport | 703 | 468 | 66.6% |
| Aérodrome | 586 | 142 | 24.2% |
| Altiport | 74 | 58 | 78.4% |
| Hydrobase | 4 | 4 | 100.0% |

## Coverage and completeness

- ICAO code on 461 rows (33.7%), IATA on 123. The DC requires an ICAO code for every
  Nationale and Internationale aerodrome; 11 of 433 such rows have none.
- Duplicate ICAO codes inside the layer: 2 (LFBL, LFHH).
- Name (`toponyme`) on 830 rows; altitude on 480 (range -1 to 3,550).
- `precision_planimetrique` is 20 m for 746 rows (54.6%), 3 m or better for 537: most outlines are approximate.
- The layer covers metropolitan France and the overseas departments and territories that IGN maps; the bounding
  box is -63.05, -21.35, 55.71, 51.05.

## Join to OurAirports

`ourairports_id` is derived by this catalog, not by IGN. Rules, in order: ICAO code equal to an OurAirports `ident`,
`icao_code` or `gps_code`; IATA code equal to `iata_code`; an OurAirports point of a compatible type inside the
polygon (within 150 m for placeholder squares); the nearest compatible point within 5 km. Each OurAirports row is
used once by the position rules, best pair first. **963 of 1,367 rows (70.4%) match**,
961 distinct OurAirports rows.

| `ourairports_match` | Rows |
|---|---:|
| icao code | 457 |
| null | 404 |
| within 150 m | 275 |
| inside polygon | 127 |
| nearest within 5 km | 104 |

| `nature` | Rows | Matched | Share |
|---|---:|---:|---:|
| Héliport | 703 | 328 | 46.7% |
| Aérodrome | 586 | 562 | 95.9% |
| Altiport | 74 | 71 | 95.9% |
| Hydrobase | 4 | 2 | 50.0% |

The position rules can pair the wrong neighbours in places with several heliports close together; treat
'nearest within 5 km' as a suggestion. Code matches more than 2 km apart: 1 (LFHH Vienne Reventin vs OurAirports LFHH: 8.7 km).

## Fixing the data

Corrections belong with IGN, the producer, through its BD TOPO® pages linked below; this build did not find a dedicated
correction channel for single objects. Do not file data corrections against this mirror.

## Further reading

- [BD TOPO® on data.gouv.fr](https://www.data.gouv.fr/datasets/bd-topo): licence and update dates
- [BD TOPO® descriptif de contenu v3.5, July 2026](https://data.geopf.fr/annexes/ressources/documentation/DC_BDTOPO_3-5.pdf): the attribute and code definitions used here (section 13.2 Aérodrome, section 5 common attributes)
- [Licence Ouverte 2.0 (Etalab)](https://www.etalab.gouv.fr/licence-ouverte-open-licence/)
- This catalog's [research dossier](https://github.com/portolan-mirrors/global-airports-catalog/blob/main/docs/research/national-europe-asia-africa.md), section 4

## Files

| Asset | File | Size |
|---|---|---|
| GeoParquet | [`fr-ign-aerodromes.parquet`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-aerodromes/fr-ign-aerodromes.parquet) | 0.7 MB |
| PMTiles | [`fr-ign-aerodromes.pmtiles`](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/fr-ign-aerodromes/fr-ign-aerodromes.pmtiles) | 4.0 MB |

Row count: 1,367 (`table:row_count` in [collection.json](collection.json)).
Column meanings: `table:columns` in the same file, and the
[agent guide](AGENTS.md) for join keys, quirks and tested queries.

## Map styles

| Style | What it shows |
|---|---|
| Kind of aerodrome (default) | BD TOPO's `nature`: red aerodromes (airports and airfields), purple heliports, orange altiports (high-mountain strips) and blue seaplane bases. |
| Reach (international, national, other) | BD TOPO's `categorie`: dark red aerodromes with scheduled international links, orange those with scheduled domestic links, slate blue everything else (military, general aviation, heliports, altiports). |
| Civil, military or private use | BD TOPO's `usage`: green civil, dark red military, amber mixed civil and military, violet private. |
| In service or disused | Teal aerodromes are in service; brick red ones are flagged 'Non exploité' (not operated). |
| Mapped outline or placeholder square | Green polygons are mapped outlines; amber ones are IGN's 5 m by 5 m placeholder squares, used where the real extent is unknown. Their position is approximate and the polygon says nothing about size. |
| Which codes an aerodrome has | Dark blue aerodromes carry an ICAO and an IATA code, mid blue an ICAO code only, grey neither. |
| Altitude (SIA reference, metres) | Green-to-brown steps by `altitude`: below 100, 100-249, 250-499, 500-999, 1,000-1,499, 1,500-1,999 and 2,000 or more. Aerodromes with no altitude are a pale grey layer underneath. |
| Polygon area (hectares) | Light-to-dark red steps by polygon area: under 1 ha, 1-9, 10-49, 50-199, 200-999 and 1,000 ha or more. Placeholder squares fall in the lightest class. |
| Match to OurAirports | How each polygon was joined to an OurAirports airport: green by ICAO code, blue by position inside the polygon or within 150 m, orange nearest within 5 km. Unmatched polygons are pale grey. |

## Source and license

Producer: [Institut national de l'information géographique et forestière (IGN)](https://www.ign.fr/).
Original source: [IGN BD TOPO® V3 (Géoplateforme WFS)](https://www.data.gouv.fr/datasets/bd-topo).
Original files:

- [BDTOPO_V3:aerodrome, WFS GetFeature (original, paged by this builder)](https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=BDTOPO_V3:aerodrome&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326)
- [BD TOPO® version 3.5, descriptif de contenu (revision July 2026): code lists and attribute definitions](https://data.geopf.fr/annexes/ressources/documentation/DC_BDTOPO_3-5.pdf)
- [Géoplateforme WFS GetCapabilities](https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetCapabilities)

Mirrored release: **BD TOPO® V3, current edition from the Géoplateforme WFS, read 2026-12-02**.

License: [Licence Ouverte / Open Licence version 2.0 (Etalab)](https://www.etalab.gouv.fr/licence-ouverte-open-licence/). data.gouv.fr gives the licence of BD TOPO® as 'Licence Ouverte / Open Licence version 2.0'. The licence lets anyone copy, adapt, redistribute and exploit the information commercially, 'Sous réserve de : mentionner la paternité de l'« Information » : sa source (a minima le nom du « Concédant ») et la date de la dernière mise à jour de l'« Information » réutilisée' (English text: 'An acknowledgement of the authorship of the “Information”: its source (at least, the name of the “Grantor”) and the date of the most recent update of the reused “Information”'). The acknowledgement must not suggest endorsement by the grantor. Full text: https://www.etalab.gouv.fr/licence-ouverte-open-licence/. IGN's own licence page could not be read in this build (it redirects to a JavaScript application), so the 'IGN – BD TOPO®' wording is the catalog's own application of the Etalab condition, not a string quoted from IGN.

Attribution: *IGN – BD TOPO®, WFS Géoplateforme read 2026-12-02 (Licence Ouverte 2.0 / Etalab)*

Cite as: *Institut national de l'information géographique et forestière (IGN). BD TOPO® V3, classe aerodrome (BDTOPO_V3:aerodrome), Géoplateforme WFS https://data.geopf.fr/wfs/ows, read 2026-12-02. Licence Ouverte 2.0.*

Changes from the source: format conversion to GeoParquet 1.1 and PMTiles, snake_case column names and geometry built from the source coordinates. Columns marked *Derived.* are computed by this catalog; every other value is as published.
The producer does not endorse this mirror.
