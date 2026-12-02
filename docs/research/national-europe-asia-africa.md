# National and regional airport datasets: Europe, Asia, Africa, Middle East, humanitarian

Research date: 2026-12-02. Scratch downloads: `/home/claude/global-airports-catalog/sources/national/<country>/` (gitignored).

**Provenance tags.** `[A]` attested: stated on the publisher's own page (URL given). `[R]` researched: stated on another cited page. `[D]` derived: computed by me, code included. Licences are quoted, never inferred. Where a licence could not be verified I say so.

**How "join to OurAirports" was measured.** The OurAirports copy already in the repo (`sources/ourairports/airports.csv`, 86,416 rows) was used read-only. A "key hit" means the source's code appears in OurAirports `ident`, `icao_code` or `gps_code`. This is the helper used in every `[D]` figure below:

```python
import pandas as pd
oa = pd.read_csv('/home/claude/global-airports-catalog/sources/ourairports/airports.csv', keep_default_na=False)
keys = set(oa.ident) | set(oa.icao_code) | set(oa.gps_code); keys.discard('')
iata = set(oa.iata_code); iata.discard('')
```

## 0. Summary table

| # | Dataset | Producer | Rows (geometry) | Licence (quoted below) | IDs | Verdict |
|---|---|---|---|---|---|---|
| 1 | GISCO Airports 2024 | Eurostat | 13,276 points | Eurostat reuse policy (source must be credited) | ICAO | include |
| 2 | Natural Earth 10m airports v5.0.0 | Natural Earth | 893 points | public domain | ICAO (gps_code), IATA, Wikidata | include (as a rank/label layer) |
| 3 | France BD TOPO V3 `aerodrome` + `piste_d_aerodrome` | IGN | 1,367 polygons + 2,031 polygons | Licence Ouverte 2.0 | ICAO (461), IATA (123) | include |
| 4 | Switzerland FOCA "Civil and military aerodromes" | BAZL/FOCA | 87 points | opendata.swiss "Open use. Must provide the source" | ICAO | include (small) |
| 5 | Japan MLIT C28 airports | MLIT | 108 polygons + 97 ref points + 96 terminals | Terms page says PDL1.0; dataset page says "商用可" | none (no ICAO) | include (with name/spatial join) |
| 6 | Netherlands PDOK INSPIRE `aerodromearea` | Kadaster | 26 polygons | Public Domain Mark 1.0 | none | maybe |
| 7 | Norway Avinor "Lufthavn-punkt" | Avinor | not downloaded | "Åpne data", licence text not given | not verified | maybe |
| 8 | Italy "Aeroporti certificati" | MIT / ENAC | not downloaded (503) | "CC-BY-4.0" | IATA, ICAO, LAT/LON | maybe, retry later |
| 9 | South Korea KAC "공항 위치정보" | Korea Airports Corp. | 14 rows | "이용허락범위 제한 없음" | none | exclude (too small) |
| 10 | HDX WFP / Logistics Cluster / UNHAS-schema airport sets | WFP, OCHA, UNHAS, others | 23 to 47 rows each | CC BY / CC0 / "Other" per dataset | ICAO, IATA (partial) | include (selected) |
| 11 | HDX Papua New Guinea MAF airstrips | UN PNG / Mission Aviation Fellowship | 602 points | CC BY | ICAO-like ident (4 or 3 chars) | include |
| 12 | HDX country sets that are OurAirports copies (235) | OurAirports | n/a | Public Domain | OurAirports | exclude (duplicate) |
| 13 | HDX HOT country sets (248) | HOT | n/a | ODbL | OSM | exclude (duplicate of Overture/OSM) |
| 14 | EUROCONTROL airport traffic / ADRR | EUROCONTROL | n/a | non-commercial, no modification | n/a | exclude |
| 15 | openAIP | openAIP | n/a | CC BY-NC 4.0 | ICAO | exclude |
| 16 | Eurostat `avia_paoa` passenger traffic | Eurostat | 873 airports | Eurostat reuse policy | `CC_ICAO` keys | include (attribute table) |

Not usable or not found: Germany, UK, Spain, Austria, Nordic national agencies other than Norway, India, Indonesia, South Africa, Kenya (see section 9).

---

## 1. Eurostat GISCO Airports 2024

* **Producer / page.** Eurostat GISCO, "Transport networks": https://ec.europa.eu/eurostat/en/web/gisco/geodata/transport-networks `[A]`.
* **Download (verified with curl).**
  * GPKG: https://ec.europa.eu/eurostat/documents/d/gisco/airp-pt-2024-gpkg returned HTTP 200, 2,152,642 bytes, `application/zip` `[D]`.
  * SHP: https://ec.europa.eu/eurostat/documents/d/gisco/airp-pt-2024-sh returned HTTP 200, 1,982,463 bytes `[D]`.
  * Older editions listed on the page: Airports 2013 (`https://ec.europa.eu/eurostat/cache/GISCO/geodatafiles/Airports-2013-SHP.zip`, points and polygons) and Airports 2006 (`.../AIRP_SH.zip`) `[A]`.
* **Edition.** The page lists "Airports 2024 ... 8 June 2026"; the bundled metadata PDF says "Edition 2024, Edition date 2025-01-31" `[A]` (the two dates disagree; I do not know which reflects the file content).
* **Geometry.** Point, EPSG:4258 (ETRS89), layer `AIRP_PT_2024`. 13,276 rows `[D]`.
* **Coverage is worldwide, not EU-only** `[D]`: AU 1,730, US 1,668, DE 550, FR 488, CA 412, CL 334, UK 305, CD 265, ZA 251, ID 183, ES 182, EC 182, NO 181 ... 219 country codes.
* **Licence.** The page says: "There are no specific download rules for the datasets shown below." The GISCO geodata page says: "Eurostat's general copyright notice and licence policy applies." `[A]` The Eurostat copyright page (https://ec.europa.eu/eurostat/about-us/policies/copyright) says material "can be reused without any payment or written licence provided that: the source is indicated as Eurostat; when re-use involves modifications to the data or text, this must be stated clearly to the end user of the information." `[A]` The same page says some material "may not be reused for commercial purposes", including data "on countries outside the EU, EFTA, and EU acceding and candidate countries (for example, the USA, Japan, or China)". `[A]` This clause is written about statistical data; whether it reaches the point locations here is not stated. The GISCO PDF metadata says "No access restrictions". `[A]` **Flag for the catalog owner:** because the dataset is global and the Eurostat exclusion names non-European countries, I recommend using GISCO only as a European and statistical-category layer, or getting an explicit answer from GISCO, and not as a global source of locations.
* **Fields** (meanings from the bundled metadata PDF, `AIRP_PT_2024_metadata.pdf` inside the zip) `[A]`:

| Field | Meaning (quoted or closely paraphrased from PDF) | Values seen `[D]` |
|---|---|---|
| `ICAO_CODE` | "ICAO code used as unique identifier." | 13,276 distinct, all 4 characters |
| `CNTR_CODE` | ISO-3166-1 style country pointer; "Foreign key to CNTR_AT_2024" | 219 values; the UK appears as `UK`, not ISO `GB` |
| `LAT`, `LONG_` | decimal degrees | same as geometry |
| `NAME` | "Name of the airport (ASCI characters), without diacritics." | 13,157 distinct |
| `TENTEC` | "Part of the TEN-T network" Y/N | N 12,856; Y 420 |
| `PASS_2024` | category from the passenger-statistics regulation by 2024 passengers: 0 under 15,000; 1 15,001 to 150,000; 2 150,001 to 1.5 million; 3 over 1.5 million; 9 not in scope; ":" not available | 9: 12,425; ":" 437; 2: 171; 3: 155; 1: 61; 0: 27 |
| `REF` | "Where this field is populated, the airport location could not be determined"; a reference location was used | 1,091 non-blank (blank is a space character, not null) |
| `FIR` | "Flight Information Region code" Y/N | N 13,044; Y 232 |
| `ORIG_FID` | not documented; source row id | |

* **Quality warnings (all `[D]`).**
  * The file is built for an air-distance matrix and "may therefore include historical airports" (metadata PDF `[A]`).
  * 304 rows have NAME matching `Acc|Fic|Unkown|Unknown` (area control centres, FIRs, placeholders such as `EDC0 "Saarland - Other Airports"`, `SK00 "Unknown - Colombia"`, `EH99 "NL_Unkown Airport"`). Rows with `FIR=Y` are control regions, not airports. Filter `FIR == 'N'` and drop placeholder names.
  * 1,091 rows are placed at a reference airport, so their coordinates are wrong. Example: "Airports in France that could not be located are placed at Paris Charles de Gaulle" (PDF `[A]`). Drop or flag `REF.str.strip() != ''`.
* **Join to OurAirports** `[D]`: 12,260 of 13,276 ICAO_CODE values hit OurAirports keys (12,131 of the 13,044 with `FIR=N`). All 414 airports with `PASS_2024` in 0-3 matched. Among 12,056 `ident` matches the median coordinate difference is 0.0 km, the 99th percentile 1.82 km, and 74 matches are more than 10 km apart (probably reused or wrong codes; worth a QA flag).
* **Cadence.** Editions 2006, 2013, 2024. About 11 years between the last two. Treat as static.
* **Verdict: include**, as a reference/statistics layer with the filters above. Its main value is `PASS_2024`, `TENTEC` and the European coverage. Its locations add little over OurAirports.

```python
import geopandas as gpd
g = gpd.read_file('AIRP_PT_2024.gpkg')          # layer AIRP_PT_2024, EPSG:4258
g = g.to_crs(4326)
g = g[(g.FIR == 'N') & ~g.NAME.str.contains(r'Acc|Fic|Unk', case=False)]
g['loc_is_reference'] = g.REF.str.strip() != ''
```

## 2. Eurostat air passenger statistics (`avia_paoa`) and the airport code list

* **Dataset.** `avia_paoa`, "Air passenger transport by type of schedule, transport coverage and main airports" `[D]` (label returned by the API).
* **Dimensions** (from the SDMX datastructure) `[D]`: `freq, unit, tra_meas, rep_airp, schedule, tra_cov, TIME_PERIOD`.
* **API call that worked** `[D]`: `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/avia_paoa?format=JSON&lang=en&freq=A&unit=PAS&tra_meas=PAS_PAS_TOTAL&schedule=TOT&tra_cov=TOTAL&time=2024` returned HTTP 200, 47,656 bytes, `updated` 2026-11-26.
* **Airport list.** `rep_airp` has 873 codes of the form `CC_ICAO`, e.g. `NL_EHAM` labelled "BRUSSELS airport" for `BE_EBBR` `[D]`. Splitting on the first underscore gives an ICAO code: 853 of the 873 appear in GISCO and 799 hit OurAirports keys `[D]`.
* **Licence.** Eurostat copyright policy as quoted in section 1 `[A]`. I did not find a dataset-specific licence.
* **Verdict: include** as an attribute table keyed on ICAO (passengers by year), not as geometry. Covers 873 airports, mainly EU, EFTA and candidate countries.

```python
import json
j = json.load(open('paoa.json'))
cats = j['dimension']['rep_airp']['category']
icao = {k.split('_', 1)[1]: v for k, v in cats['label'].items()}
```

## 3. EUROCONTROL

* **Page** `[A]`: https://aiu-portal.netlify.app/data lists Airport traffic (daily IFR arrivals and departures by airport, Jan 2016 to Oct 2026), delay, taxi-time and other airport performance sets, mostly `.xlsx` under `eurocontrol.int/performance/data/download/xls/`, plus OPDI flight data. There is no standalone airport coordinates list.
* **Terms** `[A]` (https://ansperformance.eu/about/disclaimer/): data "may be copied in whole or in part, provided that EUROCONTROL is mentioned as the source"; the page also says it may not be used for financial gain and "may not be modified without prior written permission from EUROCONTROL" (the fetch tool paraphrased these terms; I did not capture the exact sentence for the commercial restriction, so verify before relying on it). The Aviation Data Repository for Research is "open for all R&D use" with individually signed terms and vetted access (https://www.eurocontrol.int/dashboard/aviation-data-research) `[A]`. I could not open the ADRR terms PDF (fetch failed).
* **Verdict: exclude.** Non-commercial and no-modification terms conflict with a derived, redistributable catalog. No geometry anyway.

## 4. France: IGN BD TOPO and BD CARTO (Géoplateforme WFS)

* **Producer.** IGN. Dataset page on data.gouv.fr: https://www.data.gouv.fr/datasets/bd-topo `[A]`.
* **Licence** `[A]`: "Licence Ouverte / Open Licence version 2.0" (https://www.etalab.gouv.fr/licence-ouverte-open-licence). Data.gouv page says last update 12 November 2026 and mentions quarterly editions plus a weekly BD TOPO Express product.
* **Access used.** WFS 2.0.0 at `https://data.geopf.fr/wfs/ows`. GetCapabilities returned HTTP 200, 5,431,798 bytes `[D]`. Layers found: `BDTOPO_V3:aerodrome`, `BDTOPO_V3:piste_d_aerodrome`, `BDCARTO_V5:aerodrome`, `BDCARTO_V5:piste_d_aerodrome`, and `BDTOPO_V3_DIFF:*` variants `[D]`. Titles in the capabilities: "BD TOPO® : Aérodromes", "BD TOPO® : Pistes d'aérodrome" `[D]`.
* **Counts** (`RESULTTYPE=hits`) `[D]`: BDTOPO aerodrome 1,367; piste_d_aerodrome 2,031; BDCARTO aerodrome 652. Full GeoJSON pulls: aerodrome 1,875,904 bytes; pistes 4,968,582 bytes (both HTTP 200 with `COUNT=10000`).
* **Geometry.** MultiPolygon in all three layers (EPSG:4326 as requested via `SRSNAME`) `[D]`.
* **`aerodrome` fields** (from WFS DescribeFeatureType; meanings are my reading of the French names plus observed values, not copied from IGN's content description, which I could not retrieve because the PDF URL now redirects) `[D]`:
  `cleabs` (IGN persistent key), `categorie`, `nature`, `usage`, `toponyme`, `statut_du_toponyme`, `fictif`, `etat_de_l_objet`, `date_creation`, `date_modification`, `date_d_apparition`, `date_de_confirmation`, `sources`, `identifiants_sources`, `methode_d_acquisition_planimetrique`, `precision_planimetrique`, `altitude`, `code_icao`, `code_iata`.
* **Values seen** `[D]`:
  * `categorie`: Autre 934, Nationale 337, Internationale 96.
  * `nature`: Héliport 703, Aérodrome 586, Altiport 74, Hydrobase 4.
  * `usage`: Civil 1,210, Militaire 79, Privé 65, Civil et militaire 13.
  * `etat_de_l_objet`: En service 1,352, Non exploité 15.
  * `fictif`: False 695, True 672. The meaning of `fictif` is **not verified**. 78 of the `fictif=True` rows carry an ICAO code, so it is not simply "no real aerodrome". I could not locate the definition; treat as unknown until read from IGN's descriptif.
  * `code_icao` populated on 461 rows (460 four-character, 1 three-character); `code_iata` on 123; `altitude` on 480; `toponyme` on 830. Latest `date_modification` 2026-09-17.
* **`piste_d_aerodrome` values** `[D]`: `nature` Piste en dur 1,419, Piste en herbe 612; `fonction` null 1,920, Piste d'envol 72, Aire de stationnement 20, Aire de circulation 19; `etat_de_l_objet` En service 2,000, Non exploité 28, En projet 3. The pistes layer has no link field to the aerodrome (fields: `cleabs, nature, fonction, etat_de_l_objet, dates, sources, identifiants_sources, acquisition and precision fields`), so the link must be spatial.
* **Join to OurAirports** `[D]`: 457 of 461 ICAO codes hit OurAirports keys; 2 duplicate ICAO values inside the layer. Rows without ICAO (906) need a spatial join.
* **Cadence.** Quarterly editions; WFS reflects the current edition `[A]` (data.gouv page).
* **Verdict: include.** Best-quality open polygons for France (aerodromes, heliports, altiports) with runway polygons.

```python
import geopandas as gpd
url = ("https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature"
       "&TYPENAMES={t}&OUTPUTFORMAT=application/json&SRSNAME=EPSG:4326&COUNT=10000")
aero = gpd.read_file(url.format(t="BDTOPO_V3:aerodrome"))
rwy  = gpd.read_file(url.format(t="BDTOPO_V3:piste_d_aerodrome"))
aero['geometry_point'] = aero.representative_point()   # point for the OurAirports join
```

## 5. Switzerland: FOCA "Civil and military aerodromes"

* **Producer.** Federal Office of Civil Aviation (BAZL/FOCA) `[A]` (https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze). The page says the data is "not an official aeronautical data publication" `[A]`.
* **Machine-readable record.** STAC collection `ch.bazl.flugplaetze-heliports` at `https://data.geo.admin.ch/api/stac/v1/collections/ch.bazl.flugplaetze-heliports` (HTTP 200) `[D]`. It lists `"license": "proprietary"` and a license link to `https://opendata.swiss/en/terms-of-use/#terms_by`; extent date 2026-03-19; `updated` 2026-03-18 `[D]`. The BAZL page gives an annual update cycle `[A]` (https://www.bazl.admin.ch/de/zivile-und-militaerische-flugplaetze).
* **Licence.** The opendata.swiss terms page lists the category "Open use. Must provide the source." with the bullets "You may use this dataset for commercial purposes." and "You must provide the source (author, title and link to the dataset)." `[A]` (https://opendata.swiss/en/terms-of-use/). Note: the link target `#terms_by` was not visible on the page as an anchor, so the match between the STAC link and this category is my inference. The dataset's own opendata.swiss page shows no licence field `[A]`.
* **Download (verified).** `https://data.geo.admin.ch/ch.bazl.flugplaetze-heliports/flugplaetze-heliports/flugplaetze-heliports_2056.gpkg` returned HTTP 200, 118,784 bytes, `application/geopackage+sqlite3` `[D]`. A `.shp.zip` is also offered in the STAC item.
* **Geometry / CRS.** 87 points, EPSG:2056 (LV95), layer `Flugplaetze_Heliports_CH_LV95` `[D]`.
* **Fields** `[D]` (meanings not documented in any page I found; inferred from names and values): `ICAO` (all 87 filled), `NAME`, `TYPE_D/F/I/E` (type in German, French, Italian, English), `LOCATION`, `CANTON`, `ELEVATION` (float, partly null; unit not documented, plausibly metres), `ARP_EAST`, `ARP_NORTH` (LV95 coordinates of the aerodrome reference point).
* **`TYPE_E` values** `[D]`: "Airfield (private); Unpaved runway" 24; Heliport 23; "Airfield (private); Paved runway" 19; "Aerodrome, available for public use" 12; "Military; Paved runway" 4; "Civil and military, joint; Paved runway" 3; "Wateraerodrome; Unpaved runway" 1; "Civil and military, joint, available for public use" 1.
* **Join** `[D]`: 75 of 87 ICAO codes hit OurAirports; the 12 misses are all `LSxx` private fields and heliports (e.g. `LSXI` Interlaken, `LSWL` Lauberhorn).
* **Verdict: include.** Small but official; adds public/private and paved/unpaved classification.

```python
g = gpd.read_file('flugplaetze-heliports_2056.gpkg').to_crs(4326)
g['is_heliport'] = g.TYPE_E.eq('Heliport')
```

## 6. Japan: MLIT National Land Numerical Information, Airport data (C28)

* **Producer.** MLIT 国土数値情報. Dataset page: https://nlftp.mlit.go.jp/ksj/gml/datalist/KsjTmplt-C28-v3_0.html `[A]` (latest listed year 令和3年 = 2021, `C28-21_GML.zip`; earlier years 2004, 2007, 2011-2020 also offered).
* **Download (verified).** `https://nlftp.mlit.go.jp/ksj/gml/data/C28/C28-21/C28-21_GML.zip` returned HTTP 200, 713,372 bytes, `application/zip` `[D]`. The zip contains Shift-JIS and UTF-8 folders with SHP and GeoJSON, plus `KS-META-C28-21.xml` (metadata dated 2022-03-25) `[D]`.
* **Layers** `[D]`: `Airport` 108 Polygon; `AirportReferencePoint` 97 Point; `TerminalBuilding` 96 Point; `SurveyContent` 3,904 Point (passenger statistics by year). All EPSG:6668 (JGD2011).
* **Fields (`Airport`)**, meanings from the dataset page and product specification v3.0 (https://nlftp.mlit.go.jp/ksj/gml/product_spec/KS-PS-C28-v3_0.pdf) `[A]`: `C28_001` administrative area code; `C28_003` airport type code; `C28_004` in service / under construction / suspended; `C28_005` name; `C28_006` / `C28_007` installer / manager code; `C28_008` designated-airport status under the aircraft-noise law; `C28_009` / `C28_010` daily operating start / end time; `C28_011` scheduled-flight code; `C28_012` / `C28_013` runway length / width in metres, comma-separated if several. `SurveyContent`: `C28_014` survey year, `C28_015` average daily landings, `C28_016` average daily passengers.
* **Code lists** (spec PDF, converted with `pdftotext`) `[A]`: `C28_003`: 1 hub airport (company-managed), 2 hub (national), 3 hub (specified local), 4 local airport, 5 other, 6 shared (civil/military). Installer/manager: 1 MLIT minister, 2 Defence minister, 3 US Forces, 4 company, 5 prefecture, 6 municipality, 7 Minister of Transport. `C28_011`: 1 jet scheduled, 2 propeller scheduled, 3 none.
* **Values seen** `[D]`: `C28_003` 4:56, 2:29, 6:7, 5:7, 3:5, 1:4; `C28_004` in service 107, suspended 1; `C28_011` 1:73, 2:25, 3:10.
* **Licence.** The dataset page says the usage field reads "商用可" (commercial use permitted) `[A]`. The MLIT terms page (https://nlftp.mlit.go.jp/ksj/other/agreement.html) says content without a rights notice is governed by "公共データ利用規約（第1.0版）" and requires a credit such as "出典：国土交通省国土数値情報ダウンロードサイト（当該ページのURL）"; edited content needs an extra note and must not be presented "あたかも国が作成したかのような態様で" `[A]`. The metadata XML says "利用に当たっての制限は、国土情報利用約款を参照してください。" (legacy agreement) `[D]`. I did not confirm that PDL 1.0 and CC BY 4.0 are equivalent; the page does not say so. The separate MLIT Data Platform terms (CC BY 4.0) do not name this dataset `[R]`.
* **Identifiers.** No ICAO or IATA. Join by spatial proximity between the polygon centroid (or the reference point layer) and OurAirports `JP` records, then by name.
* **Verdict: include**, with credit text kept in collection metadata. Only 108 airports, but the best official geometry for Japan.

```python
a = gpd.read_file('x/UTF-8/C28-21_Airport.shp', encoding='utf-8').to_crs(4326)
ref = gpd.read_file('x/UTF-8/C28-21_AirportReferencePoint.shp', encoding='utf-8').to_crs(4326)
```

## 7. Netherlands, Norway, Italy, South Korea

**Netherlands (PDOK INSPIRE transport networks, Kadaster), maybe.**
* Service: `https://api.pdok.nl/kadaster/brt-vervoersnetwerken/ogc/v1/`, described as "INSPIRE transportnetwerken, geharmoniseerd, gevuld met relevante objecten uit TOP10NL" `[A]`. The landing page carries a license link titled "Public Domain Mark 1.0" (https://creativecommons.org/publicdomain/mark/1.0/deed.nl) `[D]`.
* Collections: `aerodromearea`, `runwayarea`, `taxiwayarea`, `roadarea` etc. `[D]`. `aerodromearea/items?f=json&limit=1000` returned HTTP 200, 160,919 bytes, 26 Polygon features, EPSG:4326 `[D]`. Fields: `id`, `begin_lifespan_version`, `geographical_name`, `local_id`, `namespace` `[D]`. No ICAO code. Compare GISCO, which lists about 101 NL codes `[D]`, so this is a partial set (big airfields only).
* Verdict: maybe. Useful for polygons of Dutch aerodromes; needs name or spatial join.

**Norway (Avinor "Lufthavn-punkt Avinor"), maybe.**
* Geonorge metadata (API: `https://kartkatalog.geonorge.no/api/getdata/22485273-dc0c-4484-a8be-357105d65689`, HTTP 200) `[D]`: abstract "Punktdata fra Avinor som representerer Avinors lufthavner."; access constraint "Åpne data"; other constraint "Ingen begrensninger oppgitt."; `UseConstraints: 'Lisens'` with no licence name; formats FGDB, GML, PostGIS, SOSI via `https://nedlasting.geonorge.no/api/capabilities/`; `DateUpdated` 2025-09-03; frequency "Etter behov".
* I did not download it, and the licence text itself is not given in the record. Only Avinor-run airports are covered. Verdict: maybe; confirm licence (likely NLOD or CC BY, unverified) before building. Kartverket FKB-Lufthavn exists (https://dokument.geonorge.no/produktark/fkb-lufthavn/2025-01-07/fkb-lufthavn.pdf `[R]`, from search results only); not inspected.

**Italy ("Aeroporti certificati", MIT/ENAC), maybe.**
* Page (https://dati.mit.gov.it/catalog/dataset/aeroporti-certificati/resource/bbdebc60-a96b-4702-810b-62092f14de0c) `[A]`: licence "CC-BY-4.0"; CSV at `https://dati.mit.gov.it/hfs/aeroporti_certificati.csv`; 18 fields: Aeroporto, Nome Commerciale, Comune, Indirizzo, Codice IATA, Codice ICAO, Tipo Utilizzo, Interesse Nazionale, TEN T CORE Network/COMPREHENSIVE Network, Certificato, Gestore, N. Certificato, Scadenza, Direzione/Ufficio operazioni ENAC, Note certificato, Sito web, LAT, LON; metadata last updated 4 August 2023; no per-field descriptions.
* **My curl of the CSV returned HTTP 503** with a "Sito non disponibile / portale in manutenzione" HTML page `[D]`, so row count and values are unverified. Retry later. Verdict: maybe (certified airports only, a few dozen).

**South Korea (KAC "공항 위치정보"), exclude.**
* Page https://www.data.go.kr/data/15002851/fileData.do `[A]`: "한국공항공사_공항 위치정보_20260923"; fields 공항명, 행정구역, 위도, 경도, 데이터 기준일; CSV and open API; licence "이용허락범위 제한 없음"; annual updates; 14 rows. Too small to matter; OurAirports covers these.

## 8. Humanitarian sources (HDX, WFP / Logistics Cluster, UNHAS, MAF)

HDX CKAN API (`https://data.humdata.org/api/3/action/package_search`) was queried for datasets whose title matches airport/airfield/airstrip/aerodrome/airdrome, or tagged airports/aviation. Result: 518 packages `[D]`.

**Provenance split** `[D]` (counted from `organization` and `license_id` in the API output):

| Group | Datasets | Licence id (HDX) | Verdict |
|---|---|---|---|
| org `ourairports` | 235 | Public Domain | exclude: per-country slices of OurAirports. Example: `ourairports-tha`, "Unverified community data from http://ourairports.com/countries/TH/", download `https://ourairports.com/countries/TH/airports.csv` |
| org `hot` | 248 | `hdx-odc-odbl` ("Open Database License (ODC-ODbL)") | exclude: OSM extracts, "OpenStreetMap contributors"; duplicates the Overture/OSM source and brings ODbL share-alike |
| everything else | 35 | mixed | below |

HDX licence ids across all 518: `hdx-odc-odbl` 248, Public Domain 193, `cc-by-igo` 37, `hdx-other` 19, `cc-by` 13, `other-pd-nr` 7, `cc-by-sa` 1 `[D]`.

**Independent datasets I downloaded and inspected** (counts and fields `[D]`; licence strings are HDX `license_title` values from `package_show` `[A]`):

| HDX dataset | Source (HDX `dataset_source`) | Licence | Rows, geometry | Notes |
|---|---|---|---|---|
| `papua-new-guinea-airports` | UN in Papua New Guinea and Mission Aviation Fellow | Creative Commons Attribution International (CC BY) | 602 Point (GeoJSON `MAF_PNG_Rural_Airstrip_Status_20222.geojson`) | fields `Airstrip N`, `Identifier`, `Status for`, `Latitude`, `Longitude`; `Status for` = Closed long term for MAF Operations 417; Open for MAF Operations 163; Closed due to Notam for MAF Operations 22. 491 of 602 identifiers hit OurAirports keys. Also a 582-row 2018 geocoded xlsx with `ident, name, type, elevation, LLG/District/Province` and p-codes |
| `somalia-airports` | WFP | CC BY | 35 Point (`SOM_Airport 2022.zip`) plus 58-row `Somalia_Airstrip.zip` | WFP-style schema, see below. 11 ICAO filled, 8 hit OurAirports |
| `haiti_airports_updated` | Humanitarian partners | "Public Domain / No restrictions (CC0)" | 23 Point | same schema; ICAO 6 of 23, all 6 hit OurAirports |
| `nepal-airport-and-humanitarian-staging-area-has` | Civil Aviation Authority of Nepal and WFP | CC BY | 47 Point (`Airport.zip`) plus staging-area file | same schema; ICAO 44, 43 hit OurAirports |
| `ethiopian-airdromes` | Logistics Cluster, WFP Ethiopia | CC BY | 37 Point, EPSG:32637 | fields `Name, Type, Surface_Ty, POINT_X, POINT_Y, POINT_Z`; no codes |
| `south-sudan-airstrips` | WFP/UNHAS South Sudan | CC BY | 211 rows in xlsx | `Name`, `Latitude` and `Longitude` as text like `N9 23 29`, `Dimension` such as `550 X 50` or `HELI`; needs DMS parsing |
| `ukraine-certified-airfields` | State Aviation Administration | CC BY | 79 rows xlsx, no coordinates | has `adm4_pcode`, certificate status; "as of 6 July 2022" per its Metadata sheet |
| `unhas-airport-locations` | UNHAS | CC BY | 1,979 rows xlsx (`Name, Country, latitude, longitude`) | no codes, global set of UNHAS-served and nearby airports; provenance of the coordinates not stated |
| `philippines-airport-locations` | Civil Aviation Authority of the Philippines (CAAP) | CC BY | 86 rows xlsx with PSGC codes | fields `Region, Province, City_Municipality, Airport, Classification, Description, Address, Longitude, Latitude` |
| `senegal_airports` | OCHA | CC BY | 16 Point | **this is an OurAirports export** (fields `ident, type, name, gps_code, iata_code, ... score, last_updat`): exclude |
| `syrian-arab-republic-airports` | Logistics Cluster | CC BY | 5 Point | with admin pcodes |
| `myanmar-airport` | MIMU | "Other": "MIMU geospatial datasets cannot be used on online platform unless with prior written agreement from MIMU" | not downloaded (403) | exclude on licence |
| `maldives-airports` | Government of Maldives | "Other": "Humanitarian use only" | 1 file | exclude on licence |
| `kenya-ports`, `mongolia-aerodromes`, `bangladesh-aerodromes`, `sudan-aerodromes` | various | "Other", pointing to the HDX legacy hrinfo terms | small | maybe/exclude: licence is a generic legacy terms page, link not read |
| `kenya-airports` (American Red Cross) | American Red Cross | CC BY | Google Sheet | not downloaded |

**The WFP / Logistics Cluster airport schema.** Three of the sets above (Somalia, Haiti, Nepal) share one 30-field layout (the Nepal file adds `globalid`, `Flight_Ser` and edit-date fields, and Somalia adds `access`), which I take to be the UNHAS/WFP logistics airport template `[D]`: `nameshort, namelong, namealt, city, icao, iata, apttype, aptclass, authority, status, dmg, rwpaved, rwlengthm, rwlengthf, elevm, elevf, humuse, humoperate, locprecisi, latitude, longitude, iso3, iso3_op, country, lastcheckd, remarks, url_lca, source, createdate, updatedate, geonameid, rwwidthm`. No field dictionary was found; meanings below are inferred from names and observed values and are **not attested**: `apttype` kind, `aptclass` Domestic/International, `authority` Civil/Unknown, `status` Open/Closed, `dmg` damage, `rwpaved` Yes/No/Unknown, `humuse` humanitarian use (Hub / Connection / Upon Request / No), `humoperate` operator (UNHAS), `locprecisi` location precision, `url_lca` presumably a Logistics Capacity Assessment link.

Values seen `[D]`:
* Nepal (47): `apttype` Airstrip 19, Airport 17, Airfield 10, Unknown 1; `status` Open 34, Closed 13; `rwpaved` Yes 18, No 16, Unknown 13; `aptclass` Domestic 44, International 3; `lastcheckd` all 2021-06-16.
* Haiti (23): `humuse` Upon Request 8, Connection 6, Hub 1, No 1; `humoperate` UNHAS 6; `locprecisi` Accurate 15, Approximate 6, Unprecise 2; `source` includes `https://mafhaiti.org/airstrips/` and "UNHAS".
* Somalia (35): `status` Open 27, "Closed to fixed wing" 3, Restricted variants 2; `humuse` Connection 5, Hub 2, Upon Request 2.

**Logistics Cluster LCA.** The Logistics Capacity Assessment site (`https://lca.logcluster.org/kenya-22-aviation`, redirected from `dlca.logcluster.org/node/963`) returned HTTP 403 to curl, so I could not read its content or any terms of use `[D]`. Search-result snippet only: it mentions "worldaerodata.com" as another airport information source `[R]`, which is a reason to treat LCA text as not independently licensed. A dataset called `global-airports` exists on HDX but `package_show` returns "Access denied: User not authorised to read package" `[D]`; I could not inspect it. WFP's "SDI-T Logistics Database" global layers (bridges, railways, stations, UNHAS routes, border crossing points; licence `cc-by-sa`) are on HDX but no global airports layer is publicly listed under the `wfp` organization `[D]`.

**ICPAC (East Africa) "Kenya airports and airstrips"**: licence recorded as "Not Specified"; Restrictions "None"; 2017 `[A]` (geoportal.icpac.net record). Not usable without a licence.

**Verdict.** include selected CC BY / CC0 HDX sets as a single "humanitarian airstrips" collection, keeping per-row `source_dataset`, `license` and HDX URL. Priority: Papua New Guinea MAF (602), then the WFP-schema sets (Nepal, Somalia, Haiti), then Ethiopia and South Sudan. Exclude the OurAirports and HOT slices, MIMU, Maldives and any "Other" licence.

## 9. Other candidates examined

* **Natural Earth 10m airports** (include as a ranking layer).
  * Download `https://naciscdn.org/naturalearth/10m/cultural/ne_10m_airports.zip`: HTTP 200, 290,778 bytes. `VERSION.txt` says 5.0.0 `[D]`.
  * 893 Point features, EPSG:4326 `[D]`. Fields `scalerank, featurecla, type, name, abbrev, location, gps_code, iata_code, wikipedia, natlscale, comments, wikidataid, wdid_score, ne_id` plus 22 `name_xx` language columns `[D]`. Field definitions were not found on a page I could retrieve; meanings are inferred.
  * Licence `[A]` (https://www.naturalearthdata.com/about/terms-of-use/): "All versions of Natural Earth raster + vector map data found on this website are in the public domain." and "Crediting the authors is unnecessary."
  * Values `[D]`: `scalerank` 8:247, 4:194, 6:151, 7:132, 2:65, 5:46, 9:33, 3:25; `type` mid 475, major 369, "mid and military" 14, "major and military" 14, "military mid" 10, "military major" 4, spaceport 3, small 2, military 2; `location` seen as "terminal". `gps_code` filled on all 893 and 866 hit OurAirports keys; `iata_code` 880 filled, 857 hit.
* **openAIP: exclude.** Home page says data is "licensed under" CC BY-NC 4.0 and "OpenAIP data must remain free for everyone to use." `[A]` (https://openaip.net; the fetch tool's quotation is partial, so the full licence sentence is paraphrased). A maintainer post (30 Aug 2026) says "yes, you can use openaip data within your app. Please add attribution" `[R]` (https://groups.google.com/g/openaip/c/mUdnOppU5Eo), which does not change the written licence. Non-commercial terms are incompatible with this catalog.
* **ICAO API (paid) and NGA DAFIF (restricted): exclude.** I did not open either terms page in this session; the exclusion rests on the task brief only.
* **UK CAA airport data**: statistics only (fields like `Rpt_apt_cd`); no coordinates and no licence text on the page `[A]` (https://caa.co.uk/data-and-analysis/uk-aviation-market/airports/airports-database-fields). Exclude.
* **Not found or not examined** (time-boxed, state of evidence): Germany (BKG/DFS), Spain (ENAIRE/IGN), Austria, Finland, Sweden, Denmark, India, Indonesia, South Africa (SACAA lists an airports page at https://www.caa.co.za/industry-information/airports/ `[R]`, not opened), Kenya national data. I found no open airport geodata for these in search results. Indonesia: only a district-level count table on `data.purbalinggakab.go.id` `[R]`. Search results only; no claim of absence beyond that.
* **EU INSPIRE.** The Dutch service above is an INSPIRE transport network download; other member states publish similar "Transport Networks - Air" INSPIRE sets (a Luxembourg example is listed at https://data.public.lu/en/datasets/transport-networks-air/ `[R]`, not opened). A systematic harvest through the INSPIRE geoportal may be the cheapest way to add more national aerodrome polygons, but each member state's licence must be read separately.

---

## Recommendations for this catalog

### Ranked build list

1. **Natural Earth 10m airports** (893 pts, public domain). Easiest, clean licence, adds `scalerank` and `type` to join onto the main collection.
2. **France BD TOPO aerodromes and runway polygons** (1,367 + 2,031 polygons, Licence Ouverte 2.0). Highest-quality geometry in this study.
3. **Humanitarian airstrips** (HDX CC BY / CC0 subset: PNG MAF 602, Nepal 47, Somalia 35, Haiti 23, Ethiopia 37, and others). Fills the long tail of unpaved strips; keep per-row provenance.
4. **GISCO Airports 2024** (filtered) plus **Eurostat `avia_paoa`** as a table. Gives passenger categories and TEN-T flags; check the non-European-data clause first.
5. **Japan C28** (108 airport polygons, 96 terminal points, passenger survey years). Include the credit string.
6. **Switzerland FOCA** (87 pts). Small, adds paved/unpaved and public/private.
7. **Maybe later:** Netherlands PDOK aerodromes (26 polygons, PDM 1.0), Italy ENAC certified (retry download), Norway Avinor (confirm licence).

### Parse recipes and join keys

```python
# GISCO -> ICAO join
g = gpd.read_file('AIRP_PT_2024.gpkg').to_crs(4326)
g = g[g.FIR == 'N']
g = g.merge(oa[['ident','id','iso_country']], left_on='ICAO_CODE', right_on='ident', how='left')

# France polygons -> point + code join
aero = gpd.read_file(wfs_url.format(t='BDTOPO_V3:aerodrome'))
aero = aero.merge(oa[['ident','id']], left_on='code_icao', right_on='ident', how='left')
no_code = aero[aero.code_icao.isna()]       # 906 rows: spatial join to OA points within ~1 km, then name match

# Natural Earth -> join on gps_code, fallback iata_code
ne = gpd.read_file('ne_10m_airports.shp')
ne = ne.merge(oa[['ident','gps_code','id']], left_on='gps_code', right_on='gps_code', how='left')

# Japan: no codes. nearest OA point (type != heliport) within 2 km
jp = gpd.read_file('C28-21_AirportReferencePoint.shp', encoding='utf-8').to_crs(4326)
oa_g = gpd.GeoDataFrame(oa, geometry=gpd.points_from_xy(oa.longitude_deg, oa.latitude_deg), crs=4326)
jp_j = gpd.sjoin_nearest(jp.to_crs(3857), oa_g[oa_g.iso_country=='JP'].to_crs(3857), max_distance=2000)
```

General join policy: exact ICAO (`ident`, then `icao_code`, then `gps_code`), then IATA, then spatial (500 m for airports, 200 m for heliports), then name. Keep the source's native id (`cleabs`, `ICAO_CODE`, `ne_id`, HDX dataset name) as `source_id`. Flag matches farther than 10 km as suspect (GISCO has 74 such pairs).

### Style ideas, each tied to a column I saw

1. **France polygons by `nature`** (Aérodrome 586, Héliport 703, Altiport 74, Hydrobase 4): categorical fill, with `categorie` (Internationale 96, Nationale 337, Autre 934) driving outline weight. Dim `etat_de_l_objet = 'Non exploité'` (15) with a dashed outline.
2. **Natural Earth `scalerank`** (2 to 9): size ramp for points, with `type` containing "military" (30 rows) shown in a hollow marker. Use `scalerank` as the zoom threshold: show ranks 2 to 4 first.
3. **GISCO `PASS_2024`** (0 to 3): graduated colour for passenger size class (414 rows have a class), grey for 9 and ":"; `TENTEC = 'Y'` (420) gets a ring.
4. **HDX WFP-schema `status` and `humuse`** (Open 34, Closed 13 in Nepal; Hub, Connection, Upon Request in Haiti and Somalia): green/red status colour, with `humoperate = 'UNHAS'` as a badge. For PNG, colour by `Status for` (Open for MAF Operations 163; Closed long term 417; Closed due to Notam 22).
5. **Swiss `TYPE_E`** (8 classes): paved vs unpaved private fields as two shades, heliports as a distinct icon, military as dark red. **Japan `C28_011`** (1 jet 73, 2 propeller 25, 3 none 10): jet service polygons filled darker.

### Open items for the main session

* Confirm with GISCO whether the Eurostat clause on non-European data affects the point locations (section 1) before including non-European GISCO rows.
* Retrieve the IGN `fictif` definition before using it as a filter.
* Retry the Italian CSV; confirm the Norwegian licence name.
* The `hdx` `global-airports` dataset is private (Authorization Error); it may be the WFP global airport layer and is worth asking about.
