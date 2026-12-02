# National / regional airport & aerodrome datasets: Americas (ex-US) and Oceania

Research date: 2026-12-02. Scratch downloads: `/home/claude/global-airports-catalog/sources/national/<country>/` (gitignored).
OurAirports snapshot used for join tests: `sources/national/oa_airports.csv` (from https://davidmegginson.github.io/ourairports-data/airports.csv, 12,767,386 bytes, fetched 2026-12-02).

## Provenance legend

- **[A]** attested: stated on a publisher page or API (URL given).
- **[R]** researched: stated on a third-party page (URL given).
- **[D]** derived: I computed it (code in this file or the scripts section).
- **[U]** not verified: I could not fetch or confirm it. Treat as a lead only.

## Summary table

| # | Dataset | Producer | Rows | Geometry | License (as published) | Join keys to OurAirports | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | Brazil private aerodromes (V2) | ANAC | 3,963 [D] | point (decimal + DMS) | none stated on dataset pages; federal open-data decree applies (see 1.4) | OACI -> `gps_code`; CIAD -> `local_code` | **include** (license confirmation pending) |
| 2 | Brazil public aerodromes (V2) | ANAC | 496 [D] | point | same as above | OACI -> `gps_code` (495/496) | **include** |
| 3 | Argentina "Lista de Aeropuertos" (aeropuertos_detalle.csv) | Secretaria de Transporte (ANAC data) | 693 [D] | point (lat/lon columns swapped) | CC-BY-4.0 [A] | `local` -> `local_code` (668/693) | **include** |
| 4 | BC Airports (GSR_AIRPORTS_SVW) | Province of British Columbia | 451 [D] | point | OGL-BC [A] | TC_LID -> `local_code`; ICAO -> `gps_code` | **include** (provenance caveat: partly derived from CFS) |
| 5 | Western Australia community aerodromes (DOT-039) | WA Dept of Transport | 176 [D] | point | CC BY 3.0 AU [A] | none; spatial join only | **include** (state scope) |
| 6 | GA Major Aviation Terminals | Geoscience Australia | 113 [D] | point | CC BY 4.0 on ecat [A]; "notspecified" on data.gov.au [A] | IATA `AIRPORTCODE` -> `iata_code` (108/113) | **maybe** (small, 2012-2016 vintage) |
| 7 | NZ Topo50 runway / airport / helipad layers | LINZ | 3,057 / 87 / 49 [D] | polygon / polygon / point | CC BY 4.0 [A] | none (name only); matched by position | **include**, built; download needs a free LINZ API key |
| 8 | Canada CanVec runway / aerodrome | NRCan | tiled by region | point + polygon | OGL-Canada [A] | none (no name, no code) | **maybe** (geometry only) |
| 9 | Canada TC "Airports" (ANS airports) | Transport Canada | 93 [D] | point (minute-rounded) | OGL-Canada [A] | ICAO -> `gps_code` (91/93) | **exclude** (tiny subset, includes closed airports) |
| 10 | Mexico INEGI Red Nacional de Caminos (airport points) | INEGI | [U] | point | INEGI free-use terms [A] | none known | **maybe** (not downloaded) |
| 11 | Chile DAP "Caracteristicas Tecnicas de la Red Aeroportuaria" | MOP Direccion de Aeropuertos | regional counts | none | cc-nc [A] | none | **exclude** |
| 12 | NAV CANADA CFS / Airservices ERSA | NAV CANADA / Airservices Australia | n/a | n/a | restricted [A] | n/a | **exclude** |
| 13 | BITRE airport traffic | BITRE | 20 airports | none | CC BY 3.0 AU [A] | names/codes | **exclude** as a geometry source; use only as an attribute enrichment |

Not found (no open point dataset located): Colombia, Peru, Ecuador, Uruguay, Caribbean, Central America (see section 14).

---

## 1. Brazil: ANAC "Lista de aerodromos publicos / privados V2"

### 1.1 Pages and files

- Theme page: https://www.anac.gov.br/acesso-a-informacao/dados-abertos/areas-de-atuacao/aerodromos [A]. It lists: "Lista de aerodromos publicos V2", "Lista de aerodromos privados V2", "Lista de PZRs Registrados", the older V1 lists, and public-aerodrome sub-datasets (posicoes de estacionamento, patios, pistas de pouso e decolagem, pistas de taxi, caracteristicas gerais) [A].
- Public V2 metadata/dictionary page: https://www.anac.gov.br/acesso-a-informacao/dados-abertos/areas-de-atuacao/aerodromos/lista-de-aerodromos-publicos-v2/70-lista-de-aerodromos-publicos-v2 [A]. Publisher contact: "Gerencia Tecnica do Cadastro Aeroportuario - GTCA; cadastro.aeroportuario@anac.gov.br". Update cadence: "Aproximadamente a cada 40 dias (conforme ciclos de atualizacao de publicacoes aeronauticas)" [A].
- Private V2 page: https://www.anac.gov.br/acesso-a-informacao/dados-abertos/areas-de-atuacao/aerodromos/lista-de-aerodromos-privados-v2 [A].
- The "formato CSV/JSON" page renders a directory index whose links are relative, and my attempts to resolve them under anac.gov.br returned 404 [D]. The working URLs are the ones used by the `flightsbr` R package source (https://raw.githubusercontent.com/ipeaGIT/flightsbr/master/R/read_airports.R) [R]:

| File | Direct URL | HTTP | Bytes | Last-Modified / "Atualizado em" |
|---|---|---|---|---|
| Public CSV | `https://sistemas.anac.gov.br/dadosabertos/Aerodromos/Aer%C3%B3dromos%20P%C3%BAblicos/Lista%20de%20aer%C3%B3dromos%20p%C3%BAblicos/AerodromosPublicos.csv` | 200 | 102,277 | header says `Atualizado em: 2026-11-15`; HTTP `Last-Modified: Sun, 15 Nov 2026 06:01:25 GMT` [D] |
| Private CSV | `https://sistemas.anac.gov.br/dadosabertos/Aerodromos/Aer%C3%B3dromos%20Privados/Lista%20de%20aer%C3%B3dromos%20privados/Aerodromos%20Privados/AerodromosPrivados.csv` | 200 | 930,433 | header says `Atualizado em: 2026-12-02` [D] |

The anac.gov.br index page also lists `AerodromosPublicos.json` (348,643 bytes) and `.xls` (102,277 bytes, identical size to the CSV, so likely the same text) next to the CSV [A].

### 1.2 Format quirks [D]

- Encoding is ISO-8859-1; separator is `;`; CRLF line endings.
- **Line 1 is not a header.** It is `Atualizado em: YYYY-MM-DD`. Use `skiprows=1`.
- Public CSV has dot decimals in `LATGEOPOINT`/`LONGEOPOINT` (`-9.8683333`). Private CSV has **decimal commas** in those columns (`-13,866389`). Altitude uses a decimal comma in both (`193,0`).
- The private file's column order differs from the public one: `Longitude` comes before `Latitude`, and `LATGEOPOINT`/`LONGEOPOINT` are the last two columns.
- DMS strings: `09°52'06"S` in the public file; the private file uses decimal seconds (`047°04'39,42"E`), so a naive `\d+` seconds regex fails on 1,171 rows.

### 1.3 Fields and meanings

Dictionary source: the metadata page above [A]. Fields seen in the files [D]:

Public V2 (18 columns): `Codigo OACI`, `CIAD`, `Nome`, `Municipio`, `UF` (full state name), `Municipio Servido`, `UF Servido`, `LATGEOPOINT`, `LONGEOPOINT`, `Latitude` (DMS), `Longitude` (DMS), `Altitude`, `Operacao Diurna`, `Operacao Noturna`, `Situacao`, `Validade do Registro`, `Portaria de Registro`, `Link Portaria`.

Private V2 (24 columns): `Codigo OACI`, `CIAD`, `Nome`, `Municipio`, `UF` (2-letter), `Longitude`, `Latitude`, `Altitude`, `Operacao Diurna`, `Operacao Noturna`, `Designacao 1/2`, `Comprimento 1/2`, `Largura 1/2`, `Resistencia 1/2`, `Superficie 1/2`, `Portaria de Registro`, `Link Portaria`, `LATGEOPOINT`, `LONGEOPOINT`.

Meanings from the ANAC dictionary [A]:
- `CIAD`: "Codigo de Identificacao do Aerodromo ... identificador unico de aerodromos civis ... dois caracteres e quatro digitos" (format `UF0000`, e.g. `BA0417`).
- `Codigo OACI`: 4-letter ICAO code; "No Brasil, sao utilizados os codigos que iniciam com as letras SB, SD, SI, SJ, SN, SS e SW."
- `Altitude`: "Altitude do ponto de referencia mais elevado na area de pouso, em metros."
- `Situacao`: "Indicacao de eventual medida administrativa aplicada pela ANAC ao aerodromo".
- Coordinates: "A coordenada geografica e fornecida em graus, minutos e segundos, o sistema de referencia e WGS-84."
- `Designacao 1`: runway end identifiers; `Resistencia`: ACN-PCN or max weight/tyre pressure; `Superficie`: surface material.

Note: the page text for V2 public carries a copy-pasted description that says "Dados cadastrais de aerodromos privados" [A]; treat as a typo on the publisher page.

### 1.4 License

- I found **no license statement** on the theme page, the V2 dataset pages, or the metadata page (searched the saved HTML for "licen", "Creative", "CC-BY", "Open Data": no hits) [D]. The gov.br copies of these pages are served behind a human-verification challenge to WebFetch, so I could not read them. dados.gov.br's API returned HTTP 401 without a token [D].
- Governing rule: Decreto 8.777/2016 (https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) [R]. The summary returned by WebFetch says Art. 2 III defines open data as released "sob licenca aberta que permita sua livre utilizacao, consumo ou cruzamento", Art. 3 IV sets "permissao irrestrita de reuso das bases de dados publicadas em formato aberto", and Art. 4 (as amended by Decreto 9.903/2019) says federal executive data are "de livre utilizacao pelos Poderes Publicos e pela sociedade". I did not read the decree text directly, so verify the article numbers before quoting.
- Action: email cadastro.aeroportuario@anac.gov.br (or the dados.gov.br record) to get an explicit license; until then record the license as "Brazil federal open data (Decreto 8.777/2016); no per-dataset license published".

### 1.5 Counts and quality [D]

- Public: 496 rows, 496 unique CIAD, 496 with OACI code; `Situacao`: Cadastrado 465, Interditado 31. OACI prefix mix: SB 132, SN 125, SS 95, SD 67, SW 57, SJ 13, SI 7.
- Private: 3,963 rows, 3,963 unique CIAD, 3,935 with an OACI code (28 null). By UF: MT 1,004, MS 649, PA 300, BA 294, SP 247, GO 247, MG 230, TO 141.
- Runway surface (private `Superficie 1`): Terra 1,256; Cascalho 1,136; Asfalto 709; Grama 589; Picarra 230; Saibro 21; Concreto 16; Areia 3.
- **One source error:** CIAD `GO0381` (Fazenda Jeovazao, code SJ1Z) has `LONGEOPOINT = 47,2108333` and DMS `047°04'39,42"E`. Every other row has hemisphere W (3,962 of 3,963). The point falls in the Indian Ocean side of Africa, not Brazil [D]. Rule: for Brazil force `lon = -abs(lon)`.
- Public `Operacao Diurna` is null for 209 of 496 rows; values: VFR 220, VFR / IFR Nao Precisao 54, VFR / IFR - CAT I 10, VFR / IFR - CAT II 2, VFR / IFR - CAT III A 1 [D].
- Public V2 has **no runway columns**. Runways for public aerodromes are in the separate dataset "Aerodromos Publicos - Pistas de Pouso e Decolagem" [A: listed on theme page]; I did not download it.

### 1.6 Join to OurAirports (Brazil has 8,144 rows: small 5,615, heliport 2,060, closed 331, medium 110, large 28) [D]

| ANAC file | rows | match `Codigo OACI` = OA `gps_code` | match `CIAD` = OA `local_code` | either | neither |
|---|---|---|---|---|---|
| Public | 496 | 495 | 406 | 495 | 1 |
| Private | 3,963 | 3,836 | 3,545 | 3,851 | 112 |

CIAD-joined pairs sit within 0.05 km median / 0.57-0.63 km p95 of the OurAirports point; 37 private pairs exceed 5 km, including two that differ by about 1,100-1,290 km (MT1052, GO0391), where one side has a latitude typo [D]. OurAirports `local_code` holds CIAD values for Brazil (examples: `SP0598`, `ES0024`, `MT1059`) [D].

Join order: (1) CIAD = `local_code`; (2) OACI = `gps_code`; (3) leftover rows get a spatial candidate within 1 km plus name similarity, flagged as low-confidence.

### 1.7 Verdict

**Include both** as separate collections (public = 496 with runway-less attributes, private = 3,963 with runway columns). The private list is the main value: it adds about 112 strips OurAirports lacks. License confirmation is the one open item.

---

## 2. Argentina: "Lista de Aeropuertos" (Secretaria de Transporte, CKAN at datos.gob.ar)

### 2.1 Datasets

All three come from the CKAN API `https://datos.gob.ar/api/3/action/package_show?id=<name>` [A]:

| Dataset | Page | License field | Notes |
|---|---|---|---|
| Lista de Aeropuertos (`transporte-lista-aeropuertos`) | https://datos.gob.ar/dataset/transporte-lista-aeropuertos | `CC-BY-4.0`, "Creative Commons Attribution 4.0", https://creativecommons.org/licenses/by/4.0/ | "Aerodromos, aerodromos pertenecientes al Sistema nacional de Aeropuertos (SNA) y helipuertos." |
| Aerodromos (`transporte-aerodromos`) | https://datos.gob.ar/dataset/transporte-aerodromos | `other-open` ("Otra (Abierta)") | "relevados por la Universidad Nacional de La Plata"; WFS from ide.transporte.gob.ar, layer `_3.4.4.1.5_aerodromos_anac_2018.view` |
| Aeropuertos (`transporte-aeropuertos`) | https://datos.gob.ar/dataset/transporte-aeropuertos | `other-open` | "relevados por ORSNA ... Fecha de actualizacion: Abril 2017" |

`other-open` is a CKAN category, not a license text, so I would **not** ingest those two without a quote; the first dataset is clean.

### 2.2 Download (Lista de Aeropuertos)

- URL: `https://datos.transporte.gob.ar/dataset/62b3fe5f-ffe6-4d8f-9d59-bfabe75d1ee8/resource/eb54e49e-9a5a-4614-91f4-526c650d0105/download/aeropuertos_detalle.csv`
- HTTP 200, `text/csv`, 136,007 bytes, `Last-Modified: Wed, 15 Jun 2022 02:19:26 GMT` [D]. CKAN resource `last_modified` is 2022-06-15 [A]. So the data is about 4.5 years stale as of today; update cadence is not declared (`accrual_periodicity` null) [A].
- Encoding UTF-8 with BOM, separator `;`, quoted strings.
- The WFS URL for `transporte-aerodromos` failed TLS verification (`curl: (60) SSL certificate problem: unable to get local issuer certificate`) and the ORSNA GeoJSON redirected in a loop (50 redirects) [D]. I did not bypass verification; neither was downloaded.

### 2.3 Fields [D] (the CKAN record carries no data dictionary; meanings below are inferred from values and marked as such)

`local` (3-letter national code, unique in all 693 rows), `oaci` (124 non-null), `iata` (90 non-null), `tipo` (Aerodromo 566, Helipuerto 127), `denominacion`, `coordenadas` (DMS text), `latitud`, `longitud`, `elev`, `uom_elev` (Metros 691, Pies 2), `ref` (reference town), `distancia_ref`, `direccion_ref`, `condicion` (PRIVADO 402, PUBLICO 291), `control` (NOCONTROL 601, CONTROL 52, AERADIO 40), `region` (RACE 397, RANO 164, RASU 73, RANE 59), `fir` (SAEF 394, SACF 141, SAVF 69, SARR 60, SAMF 29), `uso` (CIVIL 357, AEROAPP 98, MIL 7, JOINT 5, ULM 3, null 223), `trafico` (Nacional 670, Internacional 23), `sna` (NO 637, SI 56), `concesionado` (NO 654, SI 39), `provincia`, `inhab` (NO in all 693).

### 2.4 Critical gotcha: `latitud` and `longitud` are swapped [D]

Row `ACB`: `latitud = -60.57066`, `longitud = -33.27226`, `coordenadas = 33°16'20"S 60°34'14"W`. The `latitud` column holds longitude. After swapping, latitude spans -64.24 to -22.12 and longitude -72.22 to -53.67 (Argentina incl. Antarctic bases), and the DMS `coordenadas` string agrees with the swapped columns to 0.0001 degrees [D]. Recipe below handles it.

### 2.5 Join to OurAirports (AR: 1,009 rows) [D]

`local` = OA `local_code`: 668 of 693 match; after swapping, median distance 0.04 km, p95 0.96 km, 6 pairs over 5 km. `oaci` = `gps_code`: 119 of 124; `iata` = `iata_code`: 87 of 90. 25 rows match nothing in OurAirports (candidates for new additions).

### 2.6 Verdict

**Include** (CC-BY-4.0, stable ids, clean CSV). Caveat: 2022 vintage, so do not claim currency. Attribution: Secretaria de Transporte / Ministerio de Transporte, Argentina.

---

## 3. Canada

### 3.1 NAV CANADA CFS / Canada Water Aerodrome Supplement: NOT open (confirmed)

https://www.navcanada.ca/en/aeronautical-information/data-sales.aspx [A]: NAV CANADA "assesses individual aeronautical data requests" before issuing a quote and licence agreement; aerodrome data is sold in "Pack A" (airport list/locations) and "Pack B" (aerodrome data); "The data is protected under the Copyright Act of Canada." (wording as returned by WebFetch; confirm on the page.) **Exclude.**

### 3.2 BC Airports (province of British Columbia): include

- Catalogue record: https://open.canada.ca/data/api/action/package_show?id=76b1b7a3-2112-4444-857a-afccf7b20da8 [A]; original: https://catalogue.data.gov.bc.ca/dataset/bc-airports [A]. `license_id: bc-oglbc`, "Open Government Licence - British Columbia", `license_url` https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc [A]. Metadata modified 2026-01-28; `frequency: as_needed` [A].
- License text, quoted from the licence page [A]: "The Information Provider grants you a worldwide, royalty-free, perpetual, non-exclusive licence to use the Information, including for commercial purposes ... You are free to: Copy, modify, publish, translate, adapt, distribute or otherwise use the Information in any medium, mode or format for any lawful purpose ... Acknowledge the source of the Information ... 'Contains information licensed under the Open Government Licence - British Columbia.'"
- Description [A]: "BC Airports identifies locations where aircraft may take-off and land. No guarantee is given that an identified point will be maintained to sufficient standards ... It includes airports, aerodromes, water aerodromes, heliports, and airstrips."
- Direct download (WFS GeoJSON, no key): `https://openmaps.gov.bc.ca/geo/pub/WHSE_IMAGERY_AND_BASE_MAPS.GSR_AIRPORTS_SVW/ows?service=WFS&version=2.0.0&request=GetFeature&typeName=pub:WHSE_IMAGERY_AND_BASE_MAPS.GSR_AIRPORTS_SVW&outputFormat=application/json&srsName=EPSG:4326` returned HTTP 200, `application/json`, 630,898 bytes, 451 Point features [D]. Attribute dictionary spreadsheet: `BC_Airports_Attribute_Values` xlsx linked from the record [A] (not downloaded).
- Fields [D] (41): `AIRPORT_NAME`, `DESCRIPTION` (water aerodrome 110, aerodrome 89, airstrip 72, heliport 55, hospital heliport 38, helipad 38, airport 37, seaplane anchorage 11), `AERODROME_STATUS` (Registered 166, Certified 37, null 248), `IATA_CODE` (83), `ICAO_CODE` (59), `TC_LID_CODE` (231), `ELEVATION`, `MAX_RUNWAY_LENGTH`, `NUMBER_OF_RUNWAYS`, `RUNWAY_SURFACE` (water 120, asphalt 97, concrete 41, gravel 28, turf 17 ...), `FUEL_AVAILABILITY_IND`, `HELICOPTER_ACCESS_IND`, `SEAPLANE_ACCESS_IND`, `DATA_SOURCE`, `DATA_SOURCE_YEAR`, `DATE_UPDATED` (all 2025), `LATITUDE`, `LONGITUDE`, plus contact/address fields.
- **Provenance caveat [D]:** `DATA_SOURCE` = "Canadian Flight Supplement" for 203 of 451 rows (`DATA_SOURCE_YEAR` 2014); the rest are TRIM, DRP_PUBLIC_BUILDINGS, etc. The province publishes under OGL-BC, but 45% of rows were keyed from NAV CANADA's copyrighted CFS. Flag this in the collection description and ask GeoBC; do not claim CFS-free provenance.
- Join [D]: `TC_LID_CODE` = OA `local_code`: 202 of 231 (median 0.17 km, p95 1.26 km, 3 over 5 km); `ICAO_CODE` = `gps_code`: 59 of 59. 161 rows have no code; 82 of those lie within 1 km of an OurAirports point (spatial join candidates). OurAirports Canada has 3,369 rows; many unnamed ones use `ident` `CA-0001` style with null `local_code`, so null keys must be dropped before merging (pandas merges NaN keys).
- Verdict: **include**. Other provinces publish similar layers (Quebec "Airport" and "Airport - Runway", CC-BY; open.canada.ca ids 06b37043-e3d8-46e5-8ffc-759bcc8ccecf and ea44f51b-2866-4641-9ee7-8b05ebc1b124, `license_id: qc-cc-by` [A]); I did not download them. Montreal "Aerodrome" is a single-site polygon (CC-BY, da95489c-...) [A].

### 3.3 Transport Canada "Airports" (ANS airports): exclude

- Record: https://open.canada.ca/data/api/action/package_show?id=3a1eb6ef-6054-4f9d-b1f6-c30322cd7abf [A]. License `ca-ogl-lgo`, "Open Government Licence - Canada" [A]. Notes: "Canadian airports served by NAV CANADA control towers or flight service station." Metadata modified 2021-05-19 [A].
- CSV: `https://ftp.cartes.canada.ca/pub/tc_tc/Airports_Aeroport/canadian_airports_w_air_navigation_services/Airports_Aeroports.csv`, HTTP 200, `text/csv`, 12,321 bytes, 93 data rows [D]. ISO-8859-1.
- Fields [D]: `TC_ID`, `IATA`, `ICAO_OACI`, `AIRPORT_T`/`AEROPORT_T` (Flight Service Station 50, Control Tower 41, both 2), `TYPE_CODE`, `AIRPORT_AEROPORT`, `CITY_VILLE`, `PROVINCE_EN/FR`, `LATTITUDE` (sic), `LONGITUDE`. Coordinates are rounded to 1/60 degree (e.g. 60.716666); median offset from OurAirports 0.61 km, max 1.87 km [D]. IATA is the string `NULL` where missing.
- It includes closed fields (CYKZ Buttonville, CYXD Edmonton City Centre are not in OurAirports as active) [D]. Too small and too coarse to justify a collection. **Exclude**; ICAO-to-ANS-facility flag could be an enrichment later.
- OGL-Canada text, quoted from https://open.canada.ca/en/open-government-licence-canada [A]: "Copy, modify, publish, translate, adapt, distribute or otherwise use the Information in any medium, mode or format for any lawful purpose" with attribution "Contains information licensed under the Open Government Licence - Canada."

### 3.4 NRCan CanVec "Transport Features" (runways/aerodromes): maybe

- Record: https://open.canada.ca/data/api/action/package_show?id=2dac78ba-8543-48a6-8f07-faeef56f9895 [A]. `ca-ogl-lgo`; `frequency: not_planned`; metadata modified 2025-12-22 [A]. Download directory https://ftp.maps.canada.ca/pub/nrcan_rncan/vector/canvec/shp/Transport/ lists per-province packages (e.g. `canvec_50K_YT_Transport_shp.zip` 5.4 MB; ON 253 MB; QC 188 MB), all dated 2019-07-24 [D].
- I downloaded the Yukon 1:50k package and found `runway_0.shp` (9 points: Seaplane Base 7, Heliport 1, Other Airport 1) and `runway_2.shp` (67 polygons, all "Other Airport"; status Non Official 30, Official 21, Not Identified 16) [D]. The 1:250k Yukon package has 101 runway points [D]. Fields: `feature_id`, `datemin/datemax`, `haccmin/haccmax`, `airpolty` + `airpoltyen/fr`, `status` + `status_en/fr`, `map_sel`. **No name and no identifier.**
- CanVec definitions of "official" [R] (https://wiki.openstreetmap.org/wiki/CanVec:_Transportation_(TR)_Air): "The runway is listed in the 'Canada Flight Supplement' or the 'Canada Water Aerodrome Supplement'." So "Official" is itself a CFS-derived flag. Data are frozen (2019 package date).
- Verdict: **maybe**, useful only as runway/airstrip geometry for polygon rendering and to find unnamed strips; needs spatial matching and has no stable key.

### 3.5 Other Canada leads

- NRCan atlas rasters "Aerodromes and Airports (2006)" etc. (OGL-Canada) are images, not vector data [A]: exclude.
- Statistics Canada tables are traffic statistics without geometry: exclude.

---

## 4. Australia

### 4.1 Airservices Australia (ERSA / AIP / DAH): exclude

https://www.airservicesaustralia.com/aip/aip.asp?pg=40 [A], as returned by WebFetch: publications "are the copyright of, or are licensed by, Airservices Australia"; viewing is for "personal, non-commercial purposes only"; without permission no part may be "reproduced, stored in a retrieval system, transmitted, redistributed, republished or commercially exploited"; "You are not permitted to cache the AIS Publications on a local server." A paid/licensed electronic data route exists (https://www.airservicesaustralia.com/industry-info/aeronautical-information-management/electronic-data/copyright-licence-request-process/) [R].

### 4.2 Geoscience Australia "Major Aviation Terminals": maybe

- data.gov.au record: https://data.gov.au/data/dataset/major-aviation-terminals [A]; the CKAN `license_id` is `notspecified` there, but GA's own catalogue record (https://ecat.ga.gov.au/geonetwork/js/api/records/cc365600-2952-597d-e044-00144fdd4fa6) states licence "Creative Commons Attribution 4.0 International Licence" (alternate "CC-BY") [A]. Publication 2012-01-01, revision 2016-08-24, update frequency "As needed" [A]. Record the conflict; cite the ecat record.
- CSV: `https://d28rz98at9flks.cloudfront.net/74775/MajorAviationTerminals_v1.csv`, HTTP 200, 21,089 bytes, 113 rows [D]. Fields: `OBJECTID, FEATURETYPE, DESCRIPTION, CLASS, FID, NAME, STRUCTURETYPE, AIRPORTCODE, ADDRESS, SUBURB, STATE, SPATIALCONFIDENCE, REVISED, COMMENT, LATITUDE, LONGITUDE` (decimal degrees). `CLASS`: Domestic 100, Domestic and International 8, International 5 [D]. `REVISED` e.g. 20120919.
- `AIRPORTCODE` is IATA: 108 of 113 match OurAirports `iata_code`; for matched rows median distance 0.54 km but max 487 km (one bad row) [D]. These are terminal buildings, not aerodrome reference points.
- The same GA ArcGIS service (https://services.ga.gov.au/gis/rest/services/Aviation_Facilities/MapServer) also exposes control towers, ATS centres, hangars, fuel depots and ARFF facilities (layers 0-5) [A]. The `data.gov.au` WFS entry is `notspecified` for license too.
- Verdict: **maybe**: a useful terminal/tower overlay for the 113 major airports, but it is not an aerodrome list. Australia has no national open aerodrome register (ERSA is restricted), so the open fill-in is state data (4.3) plus OurAirports/OSM.

### 4.3 Western Australia "Community Aerodrome Locations (DOT-039)": include

- Record: https://data.gov.au/data/dataset/department-of-transport-aviation [A]. `license_id: cc-by`, "Creative Commons Attribution 3.0 Australia", http://creativecommons.org/licenses/by/3.0/au/ [A]. Metadata modified 2026-09-30 [A]. Description: "Community airport or aerodrome locations depicting the Regional Airports Development Scheme funded by the Department of Transport, Western Australia. The sites include indigenous airstrip locations, as well as Local, State and Commonwealth Government airport locations." [A]
- The zip (`dot_aviation_20241211.zip` on catalogue.data.wa.gov.au) timed out after 90 s with 0 bytes [D]. The ArcGIS layer worked: `https://public-services.slip.wa.gov.au/public/rest/services/SLIP_Public_Services/Transport/MapServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson&resultRecordCount=2000` returned 67,207 bytes, 176 Point features [D].
- Fields [D]: `objectid, aerodrome_name, alternate_name, type, owner_or_operator, shire, region, latitude, longitude, rems, rass`. `type`: LOCAL GOVT 71, ABORIGINAL AIRSTRIP 41, REGULAR PASSENGER TRANSPORT 25, PRIVATE 22, STATE GOVT 10, COMMONWEALTH 7. `region`: KIMBERLEY 59, WHEATBELT 27, GOLDFIELDS-ESPERANCE 23, PILBARA 23, MID WEST 17, SOUTH WEST 8, GASCOYNE 7, GREAT SOUTHERN 6, PERTH 5, PEEL 1. `rems`/`rass`: "Y" or null (my reading: REMS = remote emergency medical service access, RASS = Remote Airstrip... unconfirmed; the layer metadata at https://public-services.slip.wa.gov.au/public/rest/services/SLIP_Public_Services/Transport/MapServer/0 should be read before labelling them).
- No ICAO/IATA/local code. Spatial join: 143 of 176 have an OurAirports (AU) point within 3 km [D].
- Verdict: **include** as a state-scoped collection; the `type` column (Aboriginal airstrips) is not in OurAirports.
- Other state sources, license confirmed via data.gov.au CKAN but not downloaded [A]: NSW FSDF Aviation (Airports) f2a0de24-3b8b-4ffb-a7a5-8fc0b475ef63 and (Runway) 8d4fc7c9-5b0d-4bbb-8e4b-968903f075f8, both `cc-by` "Creative Commons Attribution 3.0 Australia"; Vicmap Lite Airport Point 2505c3ce-20e8-4c80-baf4-f8ef974e2b1c (cc-by 3.0 AU, resources point to a datashare search page, no direct file); Leased Federal Airports (polygons, 3bb50899-5481-4464-ae57-83c0090e4b19, cc-by 3.0 AU, GeoJSON via data.gov.au geoserver) [A].

### 4.4 BITRE "Airport traffic data": exclude as a geometry source

- Record: https://data.gov.au/data/dataset/airport-traffic-data [A]. License is **"Creative Commons Attribution 3.0 Australia"** (not 4.0) [A]. CSVs of passenger/aircraft movements for about 20 airports, monthly and annual (e.g. `mon_pax_web.csv`) [A]. No coordinates, no codes beyond airport names. Use only to enrich the top 20 airports with traffic.

---

## 5. New Zealand: LINZ Data Service (Topo50)

**Built, 2026-12-02, as `national/nz-linz-aerodromes` and `national/nz-linz-runways`.** The first
pass could not download the data; this section now records what the downloaded rows show. Counts
marked [D] were read from the GeoJSON this catalog fetched over WFS 2.0.

- License on every layer read, from the LDS public API (`https://data.linz.govt.nz/services/api/v1/layers/<id>/`) [A]: licence 171, `Creative Commons Attribution 4.0 International`, type `cc-by`, version 4.0. The page LINZ gives, https://data.linz.govt.nz/license/attribution-4-0-international/, redirects (HTTP 302) to https://creativecommons.org/licenses/by/4.0/ [D], so the terms are the plain CC BY 4.0 deed.
- The LDS metadata API is open: `https://data.linz.govt.nz/services/api/v1/layers/<id>/` answers HTTP 200 with no key [D]. Only the data services need one.
- **Downloads need a free LINZ API key.** The key goes in the request path, `https://data.linz.govt.nz/services;key=<key>/wfs` [D]. The header form `Authorization: key <key>` returned HTTP 401 on the metadata API [D]. `SRSNAME=EPSG:4326` returns longitude, latitude in that order [D].

### Layers built

| Layer id | Title | Features [D] | Geometry | Attributes |
|---|---|---|---|---|
| 50333 | NZ Runway Polygons (Topo, 1:50k) | 3,039 | polygon | `t50_fid, status, surface, runway_use` |
| 50103 | NZ Chatham Island Runway Polygons | 3 | polygon | same |
| 50914 | NZ Kermadec Is Runway Polygons (1:25k) | 1 | polygon | same |
| 51168 | NZ Ross Dependency Runway Polygons (ANT) | 3 | polygon | `status, surface, runway_use` (no `t50_fid`) |
| 52190 | Niue Runway Polygons | 1 | polygon | `status, surface, runway_use` |
| 52211/52268/52302 | Cook Islands Runway Polygons | 1 / 8 / 1 | polygon | as above, `t50_fid` on the 1:25k layers |
| 50237 | NZ Airport Polygons (Topo, 1:50k) | 83 | polygon | `t50_fid, name, name_ascii, macronated` |
| 50063 | NZ Chatham Island Airport Polygons | 1 | polygon | same |
| 52168 | Niue Airport Polygons | 1 | polygon | `name, name_ascii, macronated` (no `t50_fid`) |
| 52231 | Cook Islands Airport Polygons (1:25k) | 2 | polygon | same as 50237 |
| 50285 | NZ Helipad Points (Topo, 1:50k) | 46 | point | `t50_fid` only |
| 51164 | NZ Ross Dependency Helipad Points (ANT) | 3 | point | none at all |

Every count matched the `feature_count` the LDS API reports [D], which the builder checks on each run.
Totals: 3,057 runway polygons, 87 airport polygons, 49 helipad points.

### Values observed

- `runway_use` [D]: `airstrip` 2,929, `aerodrome` 71, `airport` 54, null 3 (the Ross Dependency rows). The dictionary's definitions [A]: airstrip "an area that consists only of a grass (sometimes limestone) runway in a remote location"; aerodrome "other airfields licensed by the Civil Aviation Authority of New Zealand, and also military airfields"; airport "those used for scheduled air services".
- `status` [D]: `disused` on 5 rows, empty on 3,052. `surface` [D]: `sealed` on 72 rows, empty on 2,985; the dictionary defines empty as "Any other surface other than sealed" [A], so it is not a claim of grass.
- `macronated` is 'N' on all 87 airport polygons [D]; no macronated name occurs in this release.
- The dictionary documents a `name` attribute on `runway_poly` and says "Runwaus [sic] within airports are, currently, not named" [A]. The published runway layers carry **no** `name` column at all [D].
- `t50_fid` is absent on 5 runway rows and 4 aerodrome rows [D], so the builder derives `record_key` as `<layer id>:<t50_fid or row>`.

### Layers assessed and excluded

- **NZ Airport Points, Topo 1:250k (50149, 86 features) and Chatham (50119, 1)** [A]: a coarser generalisation of the 1:50k polygons. Its one extra attribute, `airprt_use`, repeats `runway_use`. Excluded to avoid a duplicate row per airport in the crosswalk.
- **NZ Airport Points, Topo 1:500k (50201, 32)** [A]: LINZ marks it "(Deprecated)" in the layer title.
- **Hydrographic airport/airfield/runway layers (50056, 50057, 50494, 50525, 50601, 50638, 50639, 50732, 51594, 104758, 110470)** [A]: 1 to 35 features each, banded by chart scale, derived from Electronic Navigational Charts with IHO S-57 attribute codes. LINZ's own Q&A says this data "should not be used for navigation" and is "not corrected for Notices to Mariners" [A]. All are coastal airfields already in the Topo layers. Excluded.

### Matching

There are no ICAO or IATA codes; the airport polygon has only a name. The builders match by position: an
OurAirports point inside the polygon, else the nearest within 5 km for aerodromes, 2 km for runways.
Result [D]: 113 of 136 aerodrome rows and 259 of 3,057 runway rows match. The low runway rate is the
point of the collection, not a defect: 2,929 rows are farm airstrips that no aviation register lists.

- Verdict: **include**, built. The CAA NZ aerodrome register and NZ AIP (Airways) were not found as open data [U].

---

## 6. Mexico

- **INEGI Red Nacional de Caminos (RNC)**: the data dictionary (https://inegi.org.mx/contenidos/programas/RNC/doc/dicc_de_datos_rnc.pdf, 2024 edition; pdftotext lines 1779 and 1897) [A] has a "Terminal" class with `Aeropuerto` subtypes Internacional, Local, Militar, Nacional, plus "Pista deportiva aerea" in the technical document [A] (https://inegi.org.mx/contenidos/programas/RNC/doc/doc_tec_descrip_rnc.pdf). These are service points snapped to the road network, so coverage is major airports only; I did not download the shapefile (nationwide product is large) and did not count features [U].
- License: INEGI "Terminos de libre uso", https://www.inegi.org.mx/inegi/terminos.html [A]. As returned by WebFetch: "Puede explotar comercialmente la informacion, utilizandola como insumo para generar otros productos o servicios" and "Debe otorgar los creditos correspondientes al INEGI como autor", suggested format "Fuente: INEGI, nombre del producto de donde se extrae la informacion."
- datos.gob.mx also lists the RNC as `red_nacional_caminos_representacion_cartografica_formato_digital_georreferenciada` with `CC-BY-4.0` (publisher IMT) [A] (https://datos.gob.mx/api/3/action/package_search?q=aeropuertos). A CC-BY-4.0 `infraestructura_aeroportuaria_historico` (SICT) exists but its listed resource is flight-operations statistics, not locations [A].
- `idegeo.centrogeo.org.mx` layer `ine2010_aeropuertos_gw` ("Aeropuertos de Mexico (INE), 2010"; airports and airstrips; fields NOMBRE, ID, TIPO 1/2/3) has **no explicit license** ("The metadata does not state any usage terms") and 2010 vintage [A]: exclude.
- No AFAC/SICT open aerodrome register with coordinates was found [U].
- Verdict: **maybe / low priority**. Mexico is best served by OurAirports + OSM; revisit RNC if a point-level check is wanted.

## 7. Chile

- DAP (MOP Direccion de Aeropuertos) "Caracteristicas Tecnicas de la Red Aeroportuaria Nacional" on https://datos.gob.cl (ids 6004 and 28917) [A]: CSVs are **regional counts** ("expresado en unidades por region"), as of 31 Dec 2013, no geometry; `license_id: cc-nc`, "Creative Commons Non-Commercial (Any)", http://creativecommons.org/licenses/by-nc/2.0/ [A]. **Exclude** (non-commercial, no geometry, stale).
- JAC (Junta de Aeronautica Civil) datasets are `cc-zero` but are operations statistics, not locations [A].
- IDE Chile / DGAC point layer: searches found none [U].

## 8. Colombia, Peru, Ecuador, Uruguay

- Colombia: the Socrata catalogue (https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=aeropuertos) returns "Operaciones aereas acumuladas en Colombia" (Aerocivil, jh8x-n6h6, "Creative Commons Attribution | Share Alike 4.0 International") and "Aerodromo. POT Bogota D.C." (fh2b-wmh9, license null) [A]. No national aerodrome point list found. Aerocivil's AIP (AD 1.3/1.4 PDFs) is the authoritative list but is PDF with unclear reuse terms [R]. **No dataset to include.**
- Peru: https://www.gob.pe/aeropuertosperu ("Directorio Nacional de Aeropuertos") could not be fetched (client error) and `datosabiertos.gob.pe` API returned 404 [D]. CORPAC publishes maps as PDFs [R: https://www.gob.pe/institucion/corpac/informes-publicaciones/3600529-mapas-aerodromos-aeropuertos-del-peru]. [U]
- Ecuador: datosabiertos.gob.ec returned 403 [D]. [U]
- Uruguay: catalogodatos.gub.uy has DINACIA traffic statistics (`odc-uy` license) but no location list [A].

## 9. Caribbean and Central America

Nothing found in this pass; I did not run country-by-country searches beyond the portals above [U]. Treat OurAirports + OSM as the sources there.

---

## Recommendations for this catalog

### Ranked collections to build

1. **Brazil private aerodromes (ANAC V2)**, 3,963 pts. Biggest new coverage; runway surface/length attributes. Confirm the license by email first.
2. **Brazil public aerodromes (ANAC V2)**, 496 pts, with `Situacao` and IFR categories.
3. **Argentina Lista de Aeropuertos**, 693 pts, CC-BY-4.0, 25 rows not in OurAirports. Built.
4. **NZ Topo50 runway + airport polygons + helipads (LINZ)**, CC BY 4.0, polygons. Built, 2026-12-02: 3,057 runways, 87 airport outlines, 49 helipads. See section 5.
5. **BC Airports**, 451 pts, OGL-BC; carry the CFS-provenance caveat in the description. Built.
6. **Western Australia community aerodromes**, 176 pts, CC BY 3.0 AU. Built.
7. Maybe: CanVec runway polygons (OGL-Canada, no names), GA Major Aviation Terminals (113 pts), Quebec Airport/Runway (CC-BY, not downloaded).

### Parse recipes (lon/lat points)

```python
import pandas as pd, numpy as np, geopandas as gpd
D = "/home/claude/global-airports-catalog/sources/national/"

# --- Brazil (public and private). Line 1 is "Atualizado em: ..." ; decimal comma in private file.
def read_anac(path):
    df = pd.read_csv(path, sep=";", encoding="latin-1", skiprows=1, dtype=str)
    df["lat"] = pd.to_numeric(df.LATGEOPOINT.str.replace(",", "."))
    df["lon"] = pd.to_numeric(df.LONGEOPOINT.str.replace(",", "."))
    df["lon"] = -df["lon"].abs()          # fixes GO0381 (source typo: E instead of W)
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lon, df.lat), crs=4326)
pub = read_anac(D + "brazil/AerodromosPublicos.csv")
prv = read_anac(D + "brazil/AerodromosPrivados.csv")

# --- Argentina. NOTE: columns 'latitud' and 'longitud' are swapped in the source.
ar = pd.read_csv(D + "argentina/aeropuertos_detalle.csv", encoding="utf-8-sig", sep=";", dtype=str)
ar["lat"] = ar.longitud.astype(float)     # holds latitude
ar["lon"] = ar.latitud.astype(float)      # holds longitude
ar = gpd.GeoDataFrame(ar, geometry=gpd.points_from_xy(ar.lon, ar.lat), crs=4326)

# --- BC Airports (WFS already returns EPSG:4326 points)
bc = gpd.read_file(D + "canada/bc_airports.json")

# --- Western Australia (ArcGIS REST f=geojson)
wa = gpd.read_file(D + "australia/wa/dot.geojson")

# --- GA Major Aviation Terminals
t = pd.read_csv(D + "australia/MajorAviationTerminals_v1.csv")
t = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.LONGITUDE, t.LATITUDE), crs=4326)

# --- NZ LINZ layers: export from LDS (needs API key), CRS is EPSG:2193
# nz = gpd.read_file("runway_polygons.gpkg").to_crs(4326); nz["geometry_pt"] = nz.geometry.representative_point()

# --- CanVec (Shapefile, EPSG:4617 = NAD83(CSRS)); treat as WGS84-equivalent at catalogue accuracy
cv = gpd.read_file(D + "canada/canvec_yt50/canvec_50K_YT_Transport/runway_2.shp").to_crs(4326)
```

DMS fallback (public ANAC file only, if decimals are missing): `deg + min/60 + sec/3600`, sign from hemisphere letter, with `sec` allowing a comma decimal. Not needed because `LATGEOPOINT/LONGEOPOINT` are populated in all 496 + 3,963 rows [D].

### Join strategy to OurAirports

Use a ladder and store the winning rung in a `match_method` column:

1. Exact code: Brazil `CIAD = local_code`, then `Codigo OACI = gps_code`; Argentina `local = local_code`, then `oaci = gps_code`, then `iata = iata_code`; BC `TC_LID_CODE = local_code`, then `ICAO_CODE = gps_code`; Australia terminals `AIRPORTCODE = iata_code`.
2. Spatial nearest within 1 km (3 km for polygons or coarse points) with a name token overlap check.
3. Otherwise mark `match_method = none` and keep the national row as a standalone feature.
4. **Always drop null keys before merging** (pandas matches NaN to NaN; OurAirports Canada has many null `local_code` rows) and reject pairs farther than 5 km, which in my tests flagged real coordinate typos (Brazil MT1052, GO0391).
5. Keep national ids (`CIAD`, `local`, `TC_LID_CODE`) as first-class columns; they are the stable cross-source keys that OurAirports itself uses (`local_code`).

### Style ideas (each tied to a column whose values I saw)

1. **Brazil private, `Superficie 1`**: categorical fill: Terra, Cascalho, Asfalto, Grama, Picarra, Saibro, Concreto, Areia (counts 1,256 / 1,136 / 709 / 589 / 230 / 21 / 16 / 3); makes the paved-versus-dirt network of the Cerrado visible.
2. **Brazil public, `Situacao`** (Cadastrado 465, Interditado 31): grey hollow circle for Interditado; combine with `Operacao Diurna` (VFR, VFR / IFR Nao Precisao, VFR / IFR - CAT I/II/III A) for circle radius.
3. **Argentina, `condicion` (PRIVADO/PUBLICO) x `tipo` (Aerodromo/Helipuerto)**: color by condicion, icon by tipo; ring for `control = CONTROL` (52) and a halo for `sna = SI` (56).
4. **BC Airports, `DESCRIPTION`** (water aerodrome, aerodrome, airstrip, heliport, hospital heliport, helipad, airport, seaplane anchorage) for symbol, and `AERODROME_STATUS` (Certified/Registered) for stroke weight; `RUNWAY_SURFACE` = water gets a blue fill.
5. **Western Australia, `type`**: highlight ABORIGINAL AIRSTRIP (41) in a distinct hue against LOCAL GOVT (71) and REGULAR PASSENGER TRANSPORT (25); `region` as a filter.
6. **CanVec, `status_en`** (Official / Non Official / Not Identified, seen in the Yukon package): solid outline for Official, dashed for the others, since "Official" means listed in the CFS.

## Reproducibility notes

- Join and quality checks above were produced by scripts I kept in `/tmp/join_checks2.py`, `/tmp/dbg2.py` and `/tmp/br_parse.py` (not saved in the repo). Core tests: share of rows matching on keys after dropping nulls; haversine distance of matched pairs; DMS versus decimal comparison; out-of-bbox scan.
- Two mistakes I made and fixed during the work, so nobody repeats them: pandas merged NaN keys (inflated Canada and Brazil match counts until nulls were dropped), and I first treated Argentina's `latitud`/`longitud` as correct (median "distance" 3,646 km before swapping).
- Items I could not verify: ANAC's explicit license; LINZ row counts by download; Mexico RNC airport point count; Peru, Ecuador and Caribbean sources; CAA NZ register.
