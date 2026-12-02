# Cross-source identifiers and open traffic / importance data

Research date: 2026-12-02. Scratch data: `sources/reference/` (gitignored). Scripts used: DuckDB 1.5.6 via `/home/claude/.venv/bin/python`, `curl`.

Provenance tags used throughout:
- **attested**: stated on the publisher's own page (URL given).
- **researched**: read on a cited page that is not the publisher's authoritative statement.
- **derived**: computed here from downloaded files; code shown or referenced.

Items I could not verify are marked **UNVERIFIED** and are not relied on in the recommendations.

Fetch notes: `WebFetch` was refused for bitre.gov.au (robots.txt unreachable), for the Natural Earth downloads page, and returned a CAPTCHA for gov.br/anac. Those were handled with `curl` or left UNVERIFIED.

---

## 0. Headline numbers (all derived, snapshot 2026-12-02)

| Measure | Value |
|---|---|
| OurAirports `airports.csv` rows | 86,416 (no Wikidata QID column; `wikipedia_link` on 16,774 = 19.4%) |
| Wikidata items with ICAO or IATA or FAA code | 38,878 (20,592 ICAO, 9,346 IATA, 20,552 FAA); 38,562 have coordinates |
| Wikidata items with patronage (P3872) | 5,360 (13.8%); 5,354 of the 38,643 airport-class items |
| Wikidata items matched to OurAirports by any code | 34,849 of 38,878 (89.6%) |
| Wikidata ICAO items matched to an OurAirports ICAO/ident/gps code | 17,301 of 20,592 (84.0%) |
| Natural Earth `ne_10m_airports` | 893 points; 892 carry a Wikidata QID |
| Eurostat avia_paoa | 856 reporting airports with annual `PAS_CRD`, latest year 2025 (412 airports with non-zero 2025) |
| OpenFlights | `airports.dat` last committed 2019-05-13; `routes.dat` 2017-02-02 (data frozen at June 2014) |

---

## 1. Wikidata (CC0)

### 1.1 License
**attested**: "All structured data in the main, property and lexeme namespaces is made available under the Creative Commons CC0 License." https://www.wikidata.org/wiki/Wikidata:Licensing

### 1.2 Verified QIDs and PIDs
Labels were fetched live with `wbgetentities` (https://www.wikidata.org/w/api.php?action=wbgetentities&...), so these are **attested** by Wikidata itself. Several guesses in the brief were wrong; corrected here.

| ID | Label (en) | Note |
|---|---|---|
| Q1248784 | airport | most-used class: 29,365 code-bearing items |
| Q62447 | aerodrome | 16,609 |
| Q94993988 | commercial traffic aerodrome | 9,535 (used heavily for German airfields) |
| Q502074 | **heliport** | NOT Q695850 |
| Q695850 | **airbase** | "aerodrome specifically used by a military force" |
| Q644371 | international airport | 2,746 |
| Q3143713 | seaplane base | 617 |
| Q3631092 | airstrip | 297 |
| Q2265915 | glider airfield | 169 |
| Q1311670 | **rail infrastructure** | NOT an airport class; ignore |
| P239 | ICAO airport code | |
| P238 | IATA airport code | "airports, railway stations or cities" (so it is polluted by stations) |
| P240 | FAA airport code | 3 or 4 characters; US airports |
| P5699 | **Transport Canada LID** | NOT the FAA LID. FAA LID is P240 |
| P625 | coordinate location | |
| P3872 | patronage | "number of passengers, patrons or visitors in specified time period" |
| P585 | point in time | qualifier on P3872 |
| P931 | place served by transport hub | |
| P17 | country | |
| P297 | ISO 3166-1 alpha-2 code | used on the country item to get ISO2 |
| P137 | operator | |
| P529 | runway | |
| P2786 | aerodrome reference point | |
| P1566 | GeoNames ID | |
| P11693 / P402 | OpenStreetMap node ID / relation ID | present as properties; coverage not measured here |
| P1003 | National Library of Romania ID | NOT an airport property; ignore |

Class distribution of the 38,878 code-bearing items (**derived**, `wd/q_probe.rq` for the raw P31 histogram): 38,643 have at least one airport-family class; 235 do not (railway stations Q55488 x39, central station Q18543139, area control centres Q854272, etc.). A filter on the class list is therefore needed before treating IATA-bearing items as airports. Concrete false positives seen in nearest-neighbour matching: "Ottawa station" (IATA XDS), "Wilmington station" (ZWI), "Cross Border Xpress", "Hartford Union Station".

### 1.3 SPARQL actually run
The one-shot grouped query (GROUP_CONCAT + SAMPLE over all optionals) **timed out** on WDQS (504 at 65 s, after a first attempt that failed on a variable-name clash). What worked: one flat query per fact, merged locally. Endpoint: `https://query.wikidata.org/sparql`, header `User-Agent: <generic client name>`, `Accept: text/csv`. Each query returned in under 10 s.

```sparql
# codes (run three times: P239, P238, P240)            -> wd/codes_P23x.csv, 20,619 / 9,349 / 20,553 rows
SELECT ?item ?v WHERE { ?item wdt:P239 ?v }

# coordinates / country / class, restricted to code-bearing items (x3 per code property)
SELECT ?item ?coord WHERE { ?item wdt:P239 [] ; wdt:P625 ?coord }
SELECT ?item ?ctry  WHERE { ?item wdt:P239 [] ; wdt:P17  ?ctry  }
SELECT ?item ?type  WHERE { ?item wdt:P239 [] ; wdt:P31  ?type  }

# English labels (x3)
SELECT ?item ?l WHERE { ?item wdt:P239 [] ; rdfs:label ?l FILTER(LANG(?l)='en') }

# country ISO2 lookup
SELECT ?c ?iso WHERE { ?c wdt:P297 ?iso }

# every patronage statement, with its date qualifier (173,481 rows; includes non-airports, filtered locally)
SELECT ?item ?n ?t WHERE { ?item p:P3872 ?s . ?s ps:P3872 ?n . OPTIONAL { ?s pq:P585 ?t } }

# enwiki sitelinks for code-bearing items (x3) -> used to test OurAirports wikipedia_link
SELECT ?item ?a WHERE { ?item wdt:P239 [] . ?a schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> }
```

Merge (condensed from `/home/claude/scratch_scripts/build_wd.py`; "latest patronage" = row with greatest P585, ties broken by larger value; **it ignores statement rank**, so a preferred-rank statement on an older date would lose):

```sql
CREATE TABLE pat AS SELECT qid,n,t FROM (
  SELECT replace(item,'http://www.wikidata.org/entity/','') qid, try_cast(n AS DOUBLE) n, try_cast(t AS TIMESTAMP) t,
         row_number() OVER (PARTITION BY item ORDER BY t DESC NULLS LAST, n DESC) rn
  FROM read_csv('patronage.csv',header=true,all_varchar=true)) WHERE rn=1;
-- universe = DISTINCT qid from the three code tables; codes aggregated with string_agg(DISTINCT v,'|');
-- lon/lat parsed from 'Point(lon lat)' WKT; country ISO2 via P17 -> P297; types = string_agg of P31 QIDs.
```

Outputs (scratch, **derived**):
- `sources/reference/wd/wikidata_airports.csv` and `.parquet` (38,878 rows; parquet also has `is_air`). Columns: `qid,label,icao,iata,faa,lon,lat,n_coords,country_qid,country_iso2,types,latest_patronage,patronage_year`.

Quality counts (**derived**):

| Measure | Rows |
|---|---|
| Items | 38,878 |
| With ICAO / IATA / FAA | 20,592 / 9,346 / 20,552 |
| With coordinates | 38,562 (6,119 have more than one P625 value; first taken) |
| With country ISO2 | 38,801 (77 lack it: e.g. Schiphol, whose P17 points at an entity with no P297) |
| With English label | 37,805 |
| Multiple ICAO / multiple IATA on one item | 27 / 2 |
| With patronage | 5,360 (13.79%); 5,203 of those have an ICAO or IATA code |
| Patronage dated 2023 or later | 600 (airport-class only) |

Year of the "latest" statement: 2025: 265, 2024: 201, 2023: 133, 2022: 1,489, 2021: 363, 2020: 150, 2019: 1,708, 2018: 188 (the 2022 and 2019 spikes suggest bulk imports, cause not investigated). Statements are unevenly dated; never publish a Wikidata patronage figure without its year.

Top 20 by latest patronage, airport-class items only (**derived**; passenger totals as stored in Wikidata, definitions vary by source):

| # | Airport | Code | Pax | Year |
|---|---|---|---|---|
| 1 | Hartsfield-Jackson Atlanta | ATL | 106,302,208 | 2025 |
| 2 | Dubai International | DXB | 95,200,000 | 2025 |
| 3 | Tokyo Haneda | HND | 85,900,617 | 2024 |
| 4 | Dallas/Fort Worth | DFW | 85,660,127 | 2025 |
| 5 | Shanghai Pudong | PVG | 84,994,548 | 2025 |
| 6 | Chicago O'Hare | ORD | 84,851,825 | 2025 |
| 7 | Istanbul | IST | 84,457,421 | 2025 |
| 8 | London Heathrow | LHR | 83,884,572 | 2024 |
| 9 | Denver | DEN | 82,427,962 | 2025 |
| 10 | Indira Gandhi (Delhi) | DEL | 77,820,834 | 2024 |
| 11 | Guangzhou Baiyun | CAN | 76,370,000 | 2024 |
| 12 | Incheon | ICN | 74,071,475 | 2025 |
| 13 | Los Angeles | LAX | 73,709,594 | 2025 |
| 14 | Paris-Charles de Gaulle | CDG | 72,029,407 | 2025 |
| 15 | Amsterdam Schiphol | AMS | 66,828,453 | 2024 |
| 16 | Shenzhen Bao'an | SZX | 66,485,213 | 2025 |
| 17 | Madrid-Barajas | MAD | 66,197,066 | 2024 |
| 18 | Bangkok Suvarnabhumi | BKK | 62,902,183 | 2025 |
| 19 | New York JFK | JFK | 62,440,306 | 2023 |
| 20 | Frankfurt | FRA | 61,564,957 | 2024 |

Caveats visible in this list: JFK's latest statement is 2023 while peers are 2024-25; Eurostat gives Schiphol 68.77M carried for 2025, newer than Wikidata's 2024. Wikidata is a convenience layer, not a primary traffic source.

### 1.4 OurAirports links to Wikidata/Wikipedia
**attested**: the data dictionary (https://ourairports.com/help/data-dictionary.html) lists `wikipedia_link` ("URL of the airport's page on Wikipedia, if one exists") and no Wikidata column. **derived** from the 2026-12-02 CSV:

- `wikipedia_link` non-null: 16,774 of 86,416 (19.4%). By type: large_airport 99.8%, medium_airport 94.0%, seaplane_base 35.4%, small_airport 22.1%, closed 9.8%, heliport 2.1%.
- Language: en 14,963; de 499; fr 291; es 255; pt 185; 78 other.
- English links resolving to a code-bearing Wikidata item via enwiki sitelink: 10,878 of 14,949 (72.8%). The remainder point to items without a code, redirects, or titles that differ.
- Agreement check: where an OurAirports row has an `icao_code` and its enwiki link resolves to a QID, and that ICAO is also on a Wikidata item: 6,803 pairs, **6,668 agree (98.0%), 135 disagree**. Disagreements are a useful QA list, not noise to ignore.

### 1.5 Match rates, Wikidata to OurAirports (**derived**, `/home/claude/scratch_scripts/match_oa.py`)

| Key | WD items with key | OA rows with key | WD matched | OA matched |
|---|---|---|---|---|
| ICAO vs `icao_code` | 20,592 | 10,756 | 9,587 (46.6%) | 9,399 |
| ICAO vs `ident` (any OA row) | 20,592 | 86,416 | 15,779 (76.6%) | |
| ICAO vs `icao_code` or `ident` or `gps_code` | 20,592 | | **17,301 (84.0%)** | |
| IATA vs `iata_code` | 9,346 | 9,054 | 8,663 (92.7%) | 8,414 |
| FAA LID vs `local_code` (US) | 20,552 | 21,475 | 19,220 (93.5%) | 19,205 |
| Any WD code vs any OA code field | 38,878 | | **34,849 (89.6%)** | |

Why ICAO-to-`icao_code` is only 47%: OurAirports reserves `icao_code` for officially assigned ICAO codes (10,756 rows) and puts the rest in `gps_code` (44,471 rows; 11,266 are 4-letter alphabetic without an `icao_code`), mostly US `K`+LID forms. Wikidata editors often put those `K`-prefixed values in P239. See section 5.

Residual unmatched Wikidata items: 4,842 with coordinates after all code matching. Nearest-OurAirports analysis on those (derived, `thresholds.py`):

| Nearest OA distance | n | Name similarity >= 0.85 (Jaro-Winkler on normalised names) |
|---|---|---|
| <= 0.5 km | 2,702 | 1,939 |
| 0.5-1 km | 316 | 185 |
| 1-2 km | 252 | 107 |
| 2-5 km | 294 | 92 |
| 5-10 km+ | 490 | 43 |
| none within ~10 km | 788 | |

Most of the close hits are US heliports/strips whose OurAirports `ident` is a generated `US-nnnnn` with no `local_code`, so code matching cannot reach them. That is the case for the distance + name fallback.

Distance sanity for 9,578 ICAO-matched pairs (haversine, OA vs Wikidata coordinate): median 73 m, p90 913 m, p99 48.9 km, 879 pairs over 1 km, 288 over 5 km, 131 over 20 km. Mean name similarity by distance bucket: 0.94 (<=0.5 km), 0.93 (0.5-5 km), 0.75 (>10 km). Pairs over 10 km are mostly wrong coordinates on one side or a reused code, and should go to a review queue rather than being silently accepted or dropped.

---

## 2. Natural Earth `ne_10m_airports`

- **License, attested**: "All versions of *Natural Earth* raster + vector map data found on this website are in the public domain." and "Crediting the authors is unnecessary." https://www.naturalearthdata.com/about/terms-of-use/
- **Download, verified with curl**: `https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_airports.zip` (HTTP 200, 290,778 bytes, `Last-Modified: Wed, 08 Dec 2021`; `VERSION.txt` = 5.0.0). Dataset page: https://www.naturalearthdata.com/downloads/10m-cultural-vectors/airports/
- **Provenance, attested** (same page): "Derives from Mile High Club, a detailed GIS compilation of world wide airports that is in the public domain." The changelog (https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/CHANGELOG) says 2.0.0 "Added airports as a selection of Mile High Club (updated)" and, under 5.0.0, "Add wikidataid and name translations to airports" and "Rename gps_code column name to icao_code". The rename is not present in the shipped 5.0.0 zip nor in the GitHub GeoJSON (both still say `gps_code`), so treat `gps_code` as the field name.
- **Counts, derived** (DuckDB `st_read`): 893 features, all `featurecla='Airport'`; 886 have `gps_code` (884 are 4 letters), 880 `iata_code`, 892 `wikidataid`, 887 `wikipedia`, 36 `comments`. 883 of the 892 QIDs are in my code-bearing Wikidata set. 866 match an OurAirports `ident`/`icao_code`/`gps_code`, 857 match an OurAirports IATA.

Fields (schema is **derived** from the shapefile; meanings marked where only inferred):

| Field | Content | Meaning / status |
|---|---|---|
| `scalerank` | 2-9, counts 65/25/194/46/151/132/247/33 for ranks 2..9 | Zoom-level importance rank, 2 = most important. Not defined on the dataset page. UNVERIFIED as a documented definition; it behaves as a cartographic rank |
| `natlscale` | 150 (rank 2), 15-75 (rank 3), 50, 30, 20, 15, 10, 8 | Single value per rank except rank 3. Cartographic scale hint, not documented |
| `featurecla` | always `Airport` | |
| `type` | mid 475, major 369, major and military 14, mid and military 14, military mid 10, spaceport 3, military major 4, small 2, military 2 | Size class plus military flag. Not defined on the page |
| `name`, `abbrev`, `name_xx` | short name; `abbrev` = IATA-like | |
| `location` | terminal 784, ramp 56, runway 37, approximate 8, parking 7 | **attested** on dataset page: describes where the point sits ("Terminal... Parking... Ramp... Runway... Approximate - Could be up to 20 miles away") |
| `gps_code` | ICAO code | |
| `iata_code`, `wikipedia`, `wikidataid`, `wdid_score`, `ne_id`, `comments` | | `wdid_score` (0-5) is a Natural Earth concordance-confidence score; its definition was not found, so do not use as a join filter |

Cross-check of rank against OurAirports type (IATA join, **derived**): ranks 2-4 are overwhelmingly `large_airport` in OA (62 of 63, 23 of 24, 173 of 190), rank 8 is split about half large and half medium (111/117). The rank is a usable "major airport" prior for symbology but is a fixed 893-point selection, not a global classification.

Use in this catalog: not as a source of rows (893 only), but as (a) a Wikidata QID donor for ~880 major airports, (b) a cartographic importance tier, (c) a free QA set for the crosswalk.

---

## 3. Open traffic statistics

All download URLs below were requested with `curl` on 2026-12-02 and returned data.

### 3.1 Eurostat `avia_paoa` (passengers by reporting airport)

- **License, attested**: the copyright notice says content "is licensed under the Creative Commons Attribution 4.0 International licence"; reuse "for commercial or non-commercial purposes is authorised provided the source is acknowledged" and "you can re-use the content provided you acknowledge the source and indicate any changes you have made." https://ec.europa.eu/eurostat/help/copyright-notice
- **Bulk TSV (verified)**: `https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/avia_paoa/?format=TSV&compressed=true` (61 MB gzip, about 970 MB uncompressed, all frequencies).
- **Filtered JSON-stat (verified)**: `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/avia_paoa?format=JSON&lang=EN&freq=A&unit=PAS&rep_airp=NL_EHAM&sinceTimePeriod=2023`; response `updated` = 2026-11-26.
- **Key format, derived and visible in the API response**: `rep_airp` = `<CC>_<ICAO4>`, e.g. `EL_LGAV`, `NL_EHAM`. 869 of 871 distinct codes have a 4-char suffix; the two others are residual buckets like `ES_OTH`.
- **Country prefix is NOT ISO**: observed prefixes (37) include `EL` (Greece), `UK` (United Kingdom), `XK`. Do not use the prefix to join on country; strip it and join on the ICAO suffix. The metadata page (https://ec.europa.eu/eurostat/cache/metadata/en/avia_pa_esms.htm) says airports are classified "using ICAO airport codes from ICAO document 7910".
- **Measures (attested in API dimension labels)**: `PAS_CRD` "Passengers carried" (each passenger counted once per flight number; excludes direct transit), `PAS_BRD` "Passengers on board" (counted on each take-off and landing). Other: `CAF_PAS` commercial passenger flights; each with `_ARR` / `_DEP`. Dimensions: `schedule` (TOTAL, SCHED, NSCHED, UNK), `tra_cov` (TOTAL, NAT, INTL, INTL_IEU27_2020, INTL_XEU27_2020, ...). Source for the definitions: the ESMS metadata page above.
- **Coverage, attested**: mandatory for EU states, Norway, Switzerland; voluntary for candidates (Turkey, North Macedonia). Airports under 15,000 passenger units are out of scope; 15,000-150,000 get aggregates only.
- **Latest year, derived**: 2025 (413 airports have a 2025 value, 412 non-zero). 2024: 416. Final annual data typically arrive 8-9 months after year end (attested on the metadata page).
- **Gotchas, derived**: UK airports stop at 2019 in `PAS_CRD` (86 airports, max year 2019) so Heathrow and the rest need a UK source. Value flag `u` (low reliability) appears on 5,899 of 24,999 cells. Turkey is present (57 airports).
- **Join quality, derived**: of 479 distinct airports with data in 2019 or later, 476 match an OurAirports `icao_code`/`ident`/`gps_code` (unmatched sample: `UK_EGCN`, `DE_EDDT`, `UK_EGPM`, all closed or renamed).

Fetch recipe (derived; produced `traffic/eurostat_pas_crd_annual.parquet`, 12,655 rows, 856 airports, 1993-2025):

```bash
curl -sS -L -o avia_paoa.tsv.gz "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/avia_paoa/?format=TSV&compressed=true"
(zcat avia_paoa.tsv.gz | head -1; zcat avia_paoa.tsv.gz | grep -E '^A,PAS,PAS_(CRD|BRD),[A-Z]{2}_[A-Z0-9]+,TOTAL,TOTAL') > subset.tsv
# first column is "freq,unit,tra_meas,rep_airp,schedule,tra_cov\TIME_PERIOD"; year columns are named "2025 " (trailing space);
# cells look like "68770805", "123 u", or ": " (missing). Parse with regexp_extract(cell,'^\s*([0-9]+)',1) and keep the flag.
```

### 3.2 United States: FAA CY enplanements
- **Page (verified, WebFetch)**: https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger. Latest = CY 2025; preliminary CY 2026 is stated to arrive June 2027.
- **File (verified with curl, HTTP 200, `Last-Modified: 2026-09-28`)**: `https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger/arp-cy2025-all-enplanements.xlsx` (also `...-commercial-service-enplanements.xlsx`).
- **Columns (derived)**: `Rank, RO, ST, Locid, City, Airport Name, S/L, Hub, CY 25 Enplanements, CY 24 Enplanements, % Change`. Service level S/L: GA 1,160, P 402, CS 114; Hub L/M/S/N (hub codes defined on the page).
- **Join key**: `Locid` = FAA LID. 1,658 of 1,682 rows match an OurAirports US row on `local_code` or `ident`; only 1,107 match on IATA, so use LID, not IATA.
- **Measure**: **enplanements = boardings**, roughly half of total passengers. Never store alongside two-way totals without a `metric` column.
- **License**: the FAA page carries no license statement (checked). Under 17 U.S.C. 105(a), "Copyright protection under this title is not available for any work of the United States Government" (https://www.law.cornell.edu/uscode/text/17/105), so treat as public domain (**researched**, not an FAA statement).
- Route-level US data exists too: BTS T-100 (section 4.3).

### 3.3 Australia: BITRE airport traffic data
- **Catalogue record (verified via CKAN API)**: https://data.gov.au/data/dataset/airport-traffic-data (`package_show?id=airport-traffic-data`); `license_title` = "Creative Commons Attribution 3.0 Australia", `license_url` http://creativecommons.org/licenses/by/3.0/au/ (**attested** by the catalogue), publisher Bureau of Infrastructure and Transport Research Economics; metadata modified 2026-10-20. Description: "passenger and aircraft movement data carried on scheduled Regular Public Air Transport services".
- **Files (verified with curl)**:
  - Monthly, 22 airports plus "All Australian Airports", data to 2026-06: `https://data.gov.au/data/dataset/cc5d888f-5850-47f3-815d-08289b22f5a8/resource/38bdc971-cb22-4894-b19a-814afc4e8164/download/mon_pax_web.csv`
  - Year ended June, 102 airport names, latest 2024: `.../resource/b90f4957-1fc7-405e-92ba-8183e7395089/download/yej_pax_web.csv`
  - Year ended December, 90 airports, **latest only 2020** (stale resource): `.../resource/f0fbdc3d-1a82-4671-956f-7fee3bf9d7f2/download/yed_pax_web.csv`
  - Notes: `.../resource/0b22c80c-b05b-41f1-b6e5-4cd81eb5f1bf/download/annualnotes.txt`
- **Join key**: airport **name only** (`AIRPORT`, upper case, e.g. `SYDNEY`, `GOLD COAST`). No ICAO column, so a name table to ICAO is required.
- **Measure (annualnotes.txt)**: passenger **movements** = arrivals plus departures, regular public transport only; each domestic passenger generates two movements. Coverage: "all Australian airports with more than 7,000 revenue passenger movements during the latest year", Avalon excluded for commercial-in-confidence. Rank only shown at 50,000+ movements.
- Calendar 2025 total can be summed from the monthly file (derived: Sydney 42,570,668 movements in 2025; this is movements, not unique passengers).

### 3.4 Canada: Statistics Canada table 23-10-0253-01
- **Table**: "Air passenger traffic at Canadian airports, annual" (cansim 401-0044). Metadata API (verified): `POST https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata` with `[{"productId":23100253}]`: start 2008, **end 2025**, release 2026-07-21.
- **Bulk CSV (verified)**: `https://www150.statcan.gc.ca/n1/tbl/csv/23100253-eng.zip` (864 KB). Columns `REF_DATE, GEO, DGUID, Air passenger traffic, UOM, ..., VALUE, STATUS`. Measures: "Total, passengers enplaned and deplaned", enplaned, deplaned, by sector (Domestic, Transborder, Other International).
- **Join key**: `GEO` = airport name plus province, e.g. `Vancouver International, British Columbia`; 499 GEOs have a 2025 value (includes province and Canada rollups). No codes, so a name-to-ICAO table is needed. Source survey: Airport Activity Survey.
- **Licence, attested**: Statistics Canada Open Licence grants "a worldwide, royalty-free, non-exclusive licence to: use, reproduce, publish, freely distribute, or sell the Information", with required wording "Source: Statistics Canada, name of product, reference date." https://www.statcan.gc.ca/en/terms-conditions/open-licence
- Example (derived): Toronto Pearson 45,998,881 (2025, enplaned plus deplaned); Vancouver 26,013,167.

### 3.5 Brazil: ANAC "Dados Estatisticos do Transporte Aereo"
- **File (verified; directory listing and full download, 362,154,443 bytes, matches listing)**: `https://sistemas.anac.gov.br/dadosabertos/Voos%20e%20opera%C3%A7%C3%B5es%20a%C3%A9reas/Dados%20Estat%C3%ADsticos%20do%20Transporte%20A%C3%A9reo/Dados_Estatisticos.csv`, header line "Atualizado em: 2026-12-02", then `;`-delimited with header. Also `.json` slices by decade.
- **Grain**: airline x month x origin airport x destination airport (1,106,138 rows, 2000 to 2026-10). Columns include `AEROPORTO_DE_ORIGEM_SIGLA`, `AEROPORTO_DE_DESTINO_SIGLA` (**ICAO codes**, e.g. `SBGR`), `PASSAGEIROS_PAGOS`, `PASSAGEIROS_GRATIS`, `DECOLAGENS`, `ASK`, `RPK`.
- **Join key**: ICAO. 279 of 279 airports with traffic in 2024 match an OurAirports row (212 of 212 Brazilian).
- **Derivation (derived)**: airport passengers per year = sum over rows where the airport is origin (departures) plus sum where it is destination (arrivals), paid + free. 2025 result: GRU 39,880,393; CGH 20,730,092; GIG 15,814,333; BSB 14,428,772; CNF 10,840,161. 2025 has 177 airport codes with a Brazilian-style prefix; 2026 covers 10 months only. Foreign airports appear only through their Brazil links, so their totals are partial: filter to Brazilian ICAO prefixes (`SB, SD, SI, SJ, SN, SS, SW` etc.) before use.
- **Passenger-count method**: counts passengers per flight stage (each stage counted), not unique journeys.
- **License: UNVERIFIED.** gov.br ANAC pages returned a CAPTCHA and the Open Data Plan PDFs returned HTML to automated clients; dados.gov.br API returned 401. Brazilian federal open data is generally published under an open licence, but I did not obtain a citable statement. **Action: confirm the dataset licence before redistributing derived numbers.**

### 3.6 Others looked at
| Source | What | Status |
|---|---|---|
| UK CAA airport data | https://www.caa.co.uk/data-and-analysis/uk-aviation-market/airports/uk-airport-data/uk-airport-data-2024/annual-2024/ ; CSV tables, e.g. Table 09 "Terminal and Transit Passengers" (`.../Documents/Download/11911/0af1d44e-1648-4fd7-94e3-0b9697934148/17016`, verified 200 `text/csv`, 52 rows, 2024 vs 2023, keyed by airport name e.g. `HEATHROW` 83,882,140). | Latest annual seen = 2024. No ICAO code column. **License UNVERIFIED** on the page (UK government data is often OGL but I did not find the statement) |
| BTS T-100 (US DOT) | Segment and market tables, domestic and international, monthly, 1990 to 2026; `Airport ID` and 3-char airport code; route-level passengers, departures, seats. Data profile: https://www.transtats.bts.gov/DatabaseInfo.asp?QO_VQ=EEE&Yv0x=D (verified 200; says "Last Year 2026"). | Best open **route-level** source but US endpoints only. Licence not stated on the page; same 17 U.S.C. 105 reasoning as FAA (**researched**). Not downloaded |
| Japan MLIT, India AAI, China CAAC, Mexico AFAC, others | Not investigated | Leads only |

---

## 4. OpenFlights and route/connectivity data

### 4.1 OpenFlights
- **Files (verified)**: `https://raw.githubusercontent.com/jpatokal/openflights/master/data/airports.dat` (7,698 rows), `routes.dat` (67,663 rows), `airlines.dat`.
- **License, attested**: "The OpenFlights Airport, Airline, Plane and Route Databases are made available under the Open Database License. Any rights in individual contents of the database are licensed under the Database Contents License." It also says "Airport data derived OurAirports and DAFIF, as well as route data from Airline Route Mapper, is in the public domain." https://openflights.org/data.php (so ODbL share-alike and attribution applies to the compiled DB as distributed).
- **Staleness, attested**: "Warning: The third-party that OpenFlights uses for route data ceased providing updates in June 2014. The current data is of historical value only." and "The GitHub copy is only a sporadically updated static snapshot". Same page.
- **Last commits, derived** (`git log` on a blobless bare clone): `data/airports.dat` 2019-05-13 ("Fix broken coordinates for some airports (#959)"); `data/routes.dat` 2017-02-02 ("Update data exports"). The repo itself last changed 2026-12-02 (unrelated app commits).
- **Content, derived**: every one of 7,698 airports.dat rows has `source=OurAirports`; so it adds no airport that OurAirports lacks, and 3,156 current OurAirports IATA codes are absent from it. `routes.dat` references 3,409 distinct source codes in the file (the page says 3,321 airports in the route DB).
- **Verdict**: do not use as an airport source. Use `routes.dat` only as a labelled 2014 historic connectivity layer, if at all (ODbL share-alike would then cover the derived output). A better modern route layer is BTS T-100 (US-only) or ANAC (Brazil), both government-published.

### 4.2 Gap
OurAirports has no route or service data beyond the boolean `scheduled_service` (confirmed in data dictionary: "yes if the airport currently has scheduled airline service"). 4,337 rows have `yes` (derived, by type: 1,153 large, 2,115 medium, 866 small, 105 heliport, 89 seaplane, 9 closed). Verified open global route data does not exist in this research; any route layer will be regional (US BTS, Brazil ANAC, Eurostat avia_par_* route tables not examined here).

---

## 5. ICAO / IATA code semantics

### 5.1 ICAO location indicators
- **researched** (https://en.wikipedia.org/wiki/ICAO_airport_code): four-letter location indicators published quarterly in ICAO Doc 7910; "The first letter (or first two) indicates a country or large region". First-letter blocks: A western South Pacific; B Greenland, Iceland, Kosovo; C Canada; D/G West Africa and Maghreb; E northern Europe; F central and southern Africa; H east/northeast Africa; K contiguous US; L southern Europe, Israel; M Central America, Mexico, N/W Caribbean; N South Pacific and NZ; O Gulf, Iran, Iraq, Pakistan, Jordan; P North Pacific incl. Alaska and Hawaii; R Japan, Korea, Philippines; S South America; T eastern/southern Caribbean; U former USSR; V South and mainland SE Asia, Hong Kong, Macau; W maritime SE Asia; Y Australia; Z China, North Korea, Mongolia. I, J, Q, X are not for ordinary airports. Exceptions listed: RAF Mount Pleasant EGYP, Saint-Pierre and Miquelon LF, Kosovo BK.
- The same page notes US and Canadian airports often copy IATA with a prefix (`IAD` to `KIAD`, `YEG` to `CYEG`), which "doesn't extend to Alaska, Hawaii, or U.S. territories".
- **Pseudo-ICAO (researched, same page)**: France `LFddnn` (department + counter, e.g. `LF6651`); Antarctica `AT` + two digits; `ZZZZ` in flight plans for airports without a code; Russia uses `X`-based internal military codes.
- Doc 7910 itself is paywalled; a prefix to country table can be taken from Wikipedia as an aid but **should not be treated as authoritative**.

### 5.2 How OurAirports encodes them
- **attested** (data dictionary): `ident` = ICAO if available, else "a local airport code, if there is no conflict", else "internally-generated code starting with the ISO2 country code, followed by a dash and a four-digit number"; `icao_code` = "The four-letter ICAO code for the airport (if it has one)"; `gps_code` = "The code that an aviation GPS database (such as Jeppesen's or Garmin's) would normally use"; `local_code` = "The local country code ... if different from the gps_code, icao_code, and iata_code fields".
- **derived** distribution of `ident` over 86,416 rows: `CC-NNNN` generated 41,316 (575 of those do carry an `icao_code`, i.e. `ident` is not always the ICAO code); 4-letter alphabetic 19,307 (10,065 with `icao_code`); US-style 3-4 character alphanumerics 9,526; 3-letter 400; other (e.g. 4-char alphanumeric like `1MD6`, `CT18`) 15,867. 850 rows have `icao_code <> ident`.
- Consequence: `gps_code` is a **pseudo-ICAO** superset. 11,266 rows have a 4-letter alphabetic `gps_code` and no `icao_code`. The US case is `K` + FAA LID (`K00A` for LID `00A`). Treat `gps_code` as lower-confidence for ICAO equality.

### 5.3 IATA codes
- **researched** (https://en.wikipedia.org/wiki/IATA_airport_code): codes are for "many airports, cities (with one or more airports) and metropolitan areas": `LON` covers LHR/LGW, `NYC` covers JFK/LGA/EWR, `BJS` covers PEK/PKX, also `YMQ`, `YTO`, `WAS`. IATA also issues codes to "certain railway stations, bus stations and ferry ports". Codes are reassigned over time (`BKK` Don Mueang to Suvarnabhumi; `HOU` and `IAH`).
- **Practical effects, derived**: Wikidata P238 includes stations (see section 1.2), and OurAirports' 9,054 IATA codes are unique (zero duplicates) because they are airport codes only. Metropolitan codes (`LON`, `NYC`) should be filtered out of any IATA key by checking the item class or the OurAirports presence.
- IATA data itself is proprietary (the Wikipedia page is silent on that; **UNVERIFIED**), so the catalog should take IATA codes from OurAirports (public domain) and Wikidata (CC0) only.

### 5.4 Other keys that exist
- OSM aeroway=aerodrome carries `icao=*`, `iata=*`, `faa=*`; `ref=*` is deprecated for these. Source: https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Daerodrome. The page says `icao` is "mandatory in some smaller countries, often unassigned in larger ones", and `aerodrome:type` "has never been clearly delimited". The wiki page does not describe a `wikidata` tag for aerodromes (but the tag exists generally; **UNVERIFIED** here for airport coverage).
- Wikidata P11693 / P402 (OSM node / relation) can bridge to OSM but were not measured.
- Transport Canada LID is P5699 (Canada has ICAO `CYxx`/`CZxx` plus TC LIDs); FAA LID is P240.

---

## 6. Recommendations for this catalog

### 6.1 (a) Crosswalk design
One row per **real-world airport entity** (not per source record), one Parquet file `crosswalk.parquet`, no geometry required but include a representative point for mapping and checking.

| Column | Type | Notes |
|---|---|---|
| `entity_id` | string | stable, minted by the catalog (e.g. hash of the earliest source id); never reused |
| `ourairports_id` | int | `id` (numeric, stable) |
| `ourairports_ident` | string | secondary because `ident` can change when an ICAO is later assigned |
| `icao` | string | **assigned** ICAO only (OA `icao_code`, or Wikidata P239 if it passes the pseudo-ICAO test) |
| `gps_code` | string | OA `gps_code`; kept separate so the pseudo-ICAO distinction is not lost |
| `iata` | string | airport IATA only (reject city codes and station items) |
| `faa_lid`, `tc_lid` | string | US FAA LID (OA `local_code`/Wikidata P240); Canada TC LID (P5699) |
| `wikidata_qid` | string | from OA `wikipedia_link` via enwiki sitelink, Natural Earth `wikidataid`, or code match |
| `osm_id`, `overture_id` | string | with `osm_type` (`node/way/relation`) |
| `other_ids` | map or JSON | e.g. `{"anac":"SBGR","eurostat":"BR..."}`; or a separate long table `entity_external_id(entity_id, scheme, value, source)` (preferred, since national IDs vary) |
| `match_method` | enum | `code_exact_icao`, `code_exact_iata`, `code_exact_faa`, `wikidata_link`, `ne_qid`, `spatial_name`, `manual` |
| `match_distance_m` | double | distance between the pair of points that justified the link (NULL when only a link/code was used and no coordinates exist) |
| `name_similarity` | double | Jaro-Winkler on normalised names |
| `confidence` | enum/double | `high`, `medium`, `low`, `review` (rules in 6.2) |
| `n_sources`, `sources` | int, list | |
| `notes` / `conflicts` | string | e.g. "ICAO disagrees: OA X vs WD Y" |

Keep a long edge table `crosswalk_edges(entity_id, source, source_id, match_method, distance_m, name_sim, confidence)` as the audit trail; the wide table is a view of it. Never overwrite an edge: add a new one with a rule version.

### 6.2 (b) Matching rules
Order (all within a country bucket; compare ISO2 country only as a tie-breaker, because Eurostat prefixes and Wikidata P17 gaps make it unreliable):

1. **Identity links** (high): OA `wikipedia_link` -> QID via enwiki sitelink; Natural Earth `wikidataid`; OSM `wikidata=*`. Use where available; 98.0% agreed with ICAO in the test above.
2. **Assigned-code equality** (high if sane): ICAO = ICAO (OA `icao_code` vs P239/OSM `icao`/Eurostat/ANAC suffix); FAA LID = LID (US); IATA = IATA **only** when the other side is not a station/city item.
3. **Code match with sanity gate**: accept a code match as `high` if distance <= 5 km, and `medium` if 5-20 km with name similarity >= 0.70. Over 20 km, or name similarity < 0.5, goes to `review` (`low`). Evidence: of 9,578 ICAO-matched Wikidata/OA pairs, median 73 m, p90 913 m; ~10% are over 1 km mostly because one coordinate is the city or a legacy point; only 131 (1.4%) exceed 20 km, and mean name similarity falls from 0.93 to 0.75 beyond 10 km.
4. **Pseudo-ICAO**: do not equate OA `gps_code` with a source's P239/ICAO unless country matches and distance <= 5 km; treat `K`+LID as the US FAA LID, not as an assigned ICAO.
5. **Spatial + name fallback** (thresholds below are *proposed* from the distributions in section 1.5, not yet validated against labelled pairs) for records with no usable code (mostly heliports, small strips, generated `US-nnnnn`/`CC-nnnn` idents): nearest candidate within **500 m** and Jaro-Winkler >= 0.85 -> `medium`; within **1 km** with >= 0.90, or within **500 m** and the type compatible (heliport to heliport) with >= 0.70 -> `medium`; 1-2 km with >= 0.90 -> `low`. Evidence: of 2,702 Wikidata-only items within 500 m of an OA point, 1,939 (72%) have similarity >= 0.85, while beyond 2 km the share falls to ~30% and 5-10 km+ to ~9%; mismatches inside 1 km with low similarity were station/infrastructure items or stacked heliports (e.g. a rail station next to a hospital helistop), which is why the **type compatibility gate** (class family: airport/heliport/seaplane/military) is required for any non-code link.
6. **Reject classes**: Wikidata items that are not airport-family (stations, ATC centres); `closed` OurAirports rows are matched but flagged `status=closed` (they are needed to explain legacy codes such as EGCN, EDDT, EDDI).
7. **Never merge two OurAirports rows** into one entity through a third source without a human check; instead flag `duplicate_candidate`. (OA has zero duplicate IATA or ICAO values, so any collision is a source error elsewhere.)
8. Name normalisation used for the thresholds above: lower-case, strip accents, delete the words international/intl/airport/airfield/aerodrome/airstrip/regional/municipal/field/heliport (and a few translations), collapse non-alphanumerics; Jaro-Winkler (DuckDB `jaro_winkler_similarity`). These cut-offs are **empirical on this snapshot only**; re-run `thresholds.py` per release and keep a labelled sample of about 300 pairs to check precision before freezing.

### 6.3 (c) Enrichment table: annual passengers

`airport_traffic(entity_id, year, metric, value, source, source_url, license, attribution, join_key_type, retrieved_on, quality_flag)`. **A `metric` column is mandatory**; the sources are not comparable:

| source | metric | year (latest) | key | license | notes |
|---|---|---|---|---|---|
| Eurostat avia_paoa | `passengers_carried` (also `passengers_on_board`) | 2025 | ICAO suffix of `CC_ICAO` | CC BY 4.0 (attribution + indicate changes) | 413 airports in 2025; UK stops 2019 |
| FAA CY enplanements | `enplanements` (boardings only) | 2025 | FAA LID | US federal work, no copyright (17 U.S.C. 105; **researched**) | ~1,680 US airports; multiply nothing, label as boardings |
| BITRE (Australia) | `passenger_movements` (arr + dep, RPT only) | monthly to 2026-06; annual YE-June 2024 | name | CC BY 3.0 AU | name to ICAO lookup needed; YE-Dec file stale (2020) |
| StatCan 23-10-0253-01 | `passengers_enplaned_deplaned` | 2025 | name + province | Statistics Canada Open Licence (attribution wording required) | 499 GEOs including rollups |
| ANAC (Brazil) | `passengers_paid_plus_free`, derived arr + dep | 2025 (10 months of 2026) | ICAO | **UNVERIFIED**; confirm before use | derived from route rows; foreign airports partial |
| UK CAA | `terminal_passengers` | 2024 | name | **UNVERIFIED** (likely OGL, not seen on page) | no code column |
| Wikidata P3872 | `patronage` (undefined; may be pax, may be visitors) | 2015-2026, mostly 2019/2022/2024-25 | QID | CC0 | gap-filler only; keep `year`; 600 airport items dated 2023+ |
| Natural Earth `scalerank` | `rank_tier` (not traffic) | 2021 release | QID / ICAO | Public domain | importance prior |

Rules: store one row per (entity, year, source, metric), never collapse; expose a derived `pax_best` view with a documented precedence (national primary stat > Eurostat > Wikidata), choosing the same metric family only. Convert enplanements to a two-way estimate only inside a clearly named estimate column (not done here; the factor is a modelling assumption, not a sourced fact).

### 6.4 (d) Derived products and the licenses they would inherit
Inherited license comes from the sources used to *create* the output. OurAirports is public domain; the combined catalog also contains OSM/Overture (ODbL) and FAA NASR (US, effectively public domain), so any output touching OSM-derived geometry or attributes should be treated as ODbL (attribution + share-alike on the database).

| Product | Method | Sources | Inherits |
|---|---|---|---|
| **Crosswalk** | per 6.1 | OA, Wikidata, NE, FAA NASR, plus OSM/Overture ids | Pure ID links with no OSM content copied: arguably clean; but publish with the same terms as the most restrictive source row used. Keep OSM-derived columns (names, coordinates) out of a public-domain crosswalk, or license the whole file ODbL |
| **OSM-not-in-OurAirports and the reverse** | anti-join on entity table: Overture/OSM aerodromes with no OA edge, and OA rows with no OSM edge; split by type and country | OSM/Overture, OA | ODbL (it is a derivative database of OSM; share-alike) |
| **Busiest airports map** | join `airport_traffic` to OA points; one tier per `metric`; PMTiles layer | OA geometry + traffic table | Public-domain geometry plus CC BY 4.0 (Eurostat), CC BY 3.0 AU, StatCan Open Licence, etc.: **attribution aggregation**, not share-alike. Use OA coordinates, not OSM, to stay out of ODbL. Do not show unverified-license rows (ANAC, UK CAA) until confirmed |
| **Accessibility grid** (distance/time to nearest airport with paved runway or scheduled service) | H3 or 0.1-degree grid; paved flag from OA `runways.csv` (`surface`, `closed`) and `scheduled_service='yes'` | OA only (plus a population or road layer if drive-time) | Public domain if only OA is used. The scheduled-service flag is itself a volunteer assertion and has no date; cross-check with Eurostat/FAA (flag airports with traffic but `scheduled_service='no'` and vice versa, a useful QA by-product) |
| **Code-conflict QA list** | pairs where OA ICAO != Wikidata ICAO on the same QID (135 wikipedia-link disagreements measured) | OA, Wikidata | CC0/PD; can be pushed back to OurAirports and Wikidata as corrections |
| **Closed / renamed code ledger** | OA `closed` rows + Wikidata `Q136310637` (former aerodrome) + Eurostat codes with no OA hit | OA, Wikidata, Eurostat | Mixed CC0/PD plus CC BY 4.0 (attribute Eurostat) |

Order of work I would suggest: (1) build `wikidata_airports` snapshot with the class filter; (2) ingest the Wikidata/NE QIDs onto OA rows; (3) run code rules; (4) run the spatial fallback and hand-label 300 pairs; (5) load Eurostat + FAA + StatCan + BITRE (all verified), then ANAC after licence confirmation.

---

## 7. Provenance of files and queries (scratch, gitignored)

| Path | What |
|---|---|
| `sources/reference/wd/*.csv`, `wikidata_airports.{csv,parquet}` | raw SPARQL results (2026-12-02) and merged table |
| `sources/reference/oa/airports.csv`, `runways.csv` | OurAirports downloaded from https://davidmegginson.github.io/ourairports-data/ |
| `sources/reference/ne/` | Natural Earth zip, extracted shapefile, CHANGELOG |
| `sources/reference/traffic/` | Eurostat TSV and annual parquet, FAA xlsx and csv, BITRE csv, StatCan zip, ANAC csv and parquet, UK CAA table 09 |
| `sources/reference/of/` | OpenFlights `.dat` files and bare git clone |
| `/home/claude/scratch_scripts/*.py` | DuckDB scripts: `build_wd.py`, `match_oa.py`, `ne.py`, `eurostat.py`, `anac.py`, `thresholds.py` (outside the repo) |

Open items that need a human or a later pass: ANAC and UK CAA licence text; whether Overture's airport records carry `wikidata`, `icao`, `iata` (not covered here); Eurostat route tables (`avia_par_*`) as a connectivity layer; statement-rank-aware patronage selection in Wikidata; Doc 7910 official prefix table.
