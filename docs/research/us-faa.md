# US aviation facility data (FAA NASR, ADDS, BTS NTAD, traffic, NPIAS)

Research date: 2026-12-02. Provenance tags used throughout:
**[A]** attested (publisher page/file, URL given), **[R]** researched (another cited page), **[D]** derived (computed by me; code shown or in the appendix scripts). Where a code meaning is not documented by the publisher this is stated as **UNDOCUMENTED**.

Scratch downloads: `/home/claude/global-airports-catalog/sources/us/` (gitignored). Scripts that produced every [D] number are reproduced inline or in section 7.

---

## 0. TL;DR

- **NASR CSV (APT_*.csv) is the authoritative base layer.** 19,451 landing facilities in the 2026-11-26 cycle: 13,012 airports, 5,720 heliports, 563 seaplane bases, 108 ultralight, 36 gliderports, 12 balloonports. [D, section 1.5]
- It carries **point (ARP) coordinates for 100% of facilities** and **runway-end coordinates for only 24,007 of 39,866 runway ends**. 8,888 of 23,215 runway records have both ends located, so they can become lines; 6,212 helipad-style records (`H1`, `H2`...) have one point. [D]
- ADDS (`US_Airport`, `Runways`) and BTS NTAD (`NTAD_Aviation_Facilities`, `Runways_View`, `Runway_Ends_Table`) both derive from NASR. NTAD republishes NASR columns verbatim and updates every 28 days. ADDS is published every 56 days and has non-US records. [A/D, sections 2 and 3]
- The only real-geometry upgrade available is **ADDS `AM_Runway` / `AM_Apron` polygons**, but only 502 runway polygons at 227 airports (Airport Diagram program) today. [D]
- Traffic and category attributes join to NASR on **FAA LID (`ARPT_ID`)**: CY2025 enplanements 1,676/1,676 rows match; NPIAS 3,283/3,287 match; BTS T-100 `origin` matches `ARPT_ID` for only 974/1,279 rows (it is not the FAA LID). [D]
- **OurAirports join**: `local_code` = NASR `ARPT_ID` matches 19,006 of 19,451 NASR rows (97.7%). With fallbacks on `ident`/`gps_code`/`ICAO_ID`, 19,206 (98.7%). [D]
- Data quality notes: PBI (Palm Beach Intl) and three other NPIAS airports have no APT_BASE record in this cycle. All `SURVEY_METHOD_CODE` values are `E`. 55% of runway rows have blank condition. [D]

---

## 1. FAA NASR 28-Day Subscription

### 1.1 Cycle dates and URLs

| Item | Value | Source |
|---|---|---|
| Landing page | https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/ (HTTP 200, 108,339 B) | [A] |
| Current cycle | effective **2026-11-26** (page label "Current") https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/2026-11-26 (200, 116,767 B) | [A] page text on 2026-12-02 |
| Next (preview) cycle | effective **2026-12-24** (page label "Preview") .../NASR_Subscription/2026-12-24 (200, 116,768 B) | [A] |
| Cycle after that | 2027-01-21 (28 days after 12-24) | [D] date arithmetic; README names "January 21, 2027" and "February 18, 2027" as cycle dates |
| Archives | page lists every cycle back to 2024-10-31 with "Download" links | [A] |
| Cadence | 28 days; files for a cycle are posted 28 days before effective date (README) | [A] https://nfdc.faa.gov/webContent/28DaySub/2026-11-26/README.txt (200, 26,283 B) |
| Fee / registration | "available free of charge ... not necessary to register" | [A] README |
| Legacy TXT sunset | TXT subscriber files "will no longer be available beginning January 21, 2027"; since the 2026-09-03 cycle "new data entrants will be available only in .csv" | [A] README. Therefore **use CSV only**. |

Download URLs (all verified; GET status / bytes):

| File | URL | Status / bytes |
|---|---|---|
| APT CSV bundle, 2026-11-26 | https://nfdc.faa.gov/webContent/28DaySub/extra/26_Nov_2026_APT_CSV.zip | 200 / 8,513,519 |
| Full CSV bundle, 2026-11-26 | https://nfdc.faa.gov/webContent/28DaySub/extra/26_Nov_2026_CSV.zip | 200 / 21,782,771 |
| APT CSV bundle, 2026-12-24 | https://nfdc.faa.gov/webContent/28DaySub/extra/24_Dec_2026_APT_CSV.zip | 200 / 8,505,908 |
| Full CSV bundle, 2026-12-24 | https://nfdc.faa.gov/webContent/28DaySub/extra/24_Dec_2026_CSV.zip | 206 range probe, total 22,619,514 |
| Full subscription (all formats), 2026-11-26 | https://nfdc.faa.gov/webContent/28DaySub/28DaySubscription_Effective_2026-11-26.zip | 206 range probe, total 259,273,723 |
| Legacy TXT-to-CSV mapping | https://nfdc.faa.gov/webContent/28DaySub/TXT_to_CSV_Mapping.pdf | 200 / 680,611 |
| Legacy layout (text) | https://nfdc.faa.gov/webContent/28DaySub/2026-11-26/Layout_Data/apt_rf.txt | 200 / 83,043 |
| Legacy layout bundle | https://nfdc.faa.gov/webContent/28DaySub/2026-11-26/layout_data.zip | 200 / 73,254 |

URL pattern is regular: `.../28DaySub/extra/{DD}_{Mon}_{YYYY}_APT_CSV.zip` [D, inferred from the two cycles listed on the page; HEAD requests return 503, use GET]. No licence statement appears on the subscription page or in the README other than "free of charge". US federal works are public domain under 17 U.S.C. 105 [R: statutory; NTAD metadata below states the same for derived datasets].

### 1.2 What is inside the APT_CSV zip

Contents (from the archive, [D] `unzip -l`): `APT_BASE.csv` (9.85 MB), `APT_RWY.csv` (3.10 MB), `APT_RWY_END.csv` (11.58 MB), `APT_ATT.csv` (attendance schedule), `APT_RMK.csv` (remarks, 13.9 MB), `APT_CON.csv` (contacts, includes personal names/phones: **do not publish**), `APT_ARS.csv` (arresting devices), `APT_CSV_DATA_STRUCTURE.csv` (column, max length, type, nullable for every column), `APT DATA LAYOUT.pdf` (the data dictionary; 244,710 B), `CSV_README.pdf` (289,674 B).

Data dictionary documents:
- `APT DATA LAYOUT.pdf` inside the zip (field descriptions and code lists) [A]. Layout header says "INFORMATION EFFECTIVE DATE: 09/03/2026".
- `APT_CSV_DATA_STRUCTURE.csv` inside the zip [A].
- There is no separate stable URL for the PDF other than inside the zip; the full bundle also has `CSV_README.pdf`, `CSV_CHG_RPT_README.pdf`.
- Other NASR CSV bundles relevant to airports: `LID.csv` (all location identifiers; `LID_GROUP` = LANDING FACILITY / NAVIGATION AID / ...), `ATC_BASE.csv` etc. (towers), `FRQ.csv` (frequencies; airport frequencies moved out of APT), `MIL_OPS.csv` (198 rows military operations remarks keyed by SITE_NO), `AWOS.csv`, `CLS_ARSP.csv` (class airspace per airport), `HPF_*` (holding patterns). [D from `ls`]
- Common keys in every APT file: `EFF_DATE, SITE_NO, SITE_TYPE_CODE, STATE_CODE, ARPT_ID, CITY, COUNTRY_CODE` [A, layout PDF].

### 1.3 Identifiers: SITE_NO vs ARPT_ID vs ICAO_ID

- `SITE_NO`: "Landing Facility Site Number. A unique identifying number." [A]. Values look like `00103.` or `23747.31` (trailing dot; suffix after the dot for non-airport types). **Read as VARCHAR**: DuckDB would otherwise guess a number and lose the leading zeros/dot. Key is `SITE_NO + SITE_TYPE_CODE`: one `SITE_NO` (`23747.31`) appears twice (an `A` and an `H`), so `SITE_NO` alone is not unique. [D] (`19,451 rows, 19,450 distinct SITE_NO, 19,451 distinct ARPT_ID`).
- `ARPT_ID` (the FAA LID): "Unique 3-4-character alphanumeric identifier assigned to the Landing Facility" [A]. Lengths: 5,290 are 3 chars, 14,161 are 4 chars; 10,059 start with a digit; 16,711 contain a digit. [D]
- `ICAO_ID`: "ICAO Identifier" (VARCHAR 7) [A], present for **2,727 / 19,451 (14.02%)**: 2,673 airports (20.5%), 37 heliports, 17 seaplane bases; 0 for ultralight, gliderport, balloonport. All are 4 characters. 2,726 of the 2,727 are on operational facilities. [D]
  - `ICAO_ID = 'K' || ARPT_ID` for 2,310; `ICAO_ID = ARPT_ID` for 108 (non-US facilities such as `MYCB`); the rest differ (Alaska `P***`, Hawaii `PH**`, Pacific `PG**`, Puerto Rico `TJ**`, etc., e.g. `ADK` -> `PADK`, `Z13` -> `PFZK`). [D]
- **No IATA code field exists in APT_*.csv** [D: header inspection of all APT_* files]. IATA must come from elsewhere (OurAirports `iata_code`, BTS).
- Note NASR is the only source that treats private-use strips and heliports as first-class: that is where the 3-4 character FAA LIDs with digits come from.

### 1.4 Facility type, ownership, use, status, and other code lists

Source for all lists in this section: `APT DATA LAYOUT.pdf` in the APT CSV zip [A] (text extracted with `pdftotext -layout`).

**SITE_TYPE_CODE**: `A` AIRPORT, `B` BALLOONPORT, `C` SEAPLANE BASE, `G` GLIDERPORT, `H` HELIPORT, `U` ULTRALIGHT.

**OWNERSHIP_TYPE_CODE**: `PU` publicly owned, `PR` privately owned, `MA` Air Force owned, `MN` Navy owned, `MR` Army owned, `CG` Coast Guard owned.

**FACILITY_USE_CODE**: `PU` open to the public, `PR` private. (So "public use" is `FACILITY_USE_CODE='PU'`. Ownership and use are independent [D]: PU-owned/PU-use 4,237; PU-owned/PR-use 682; PR-owned/PU-use 897; PR-owned/PR-use 13,318; military-owned with PU use: MA 10, MR 11, MN 1.)

**ARPT_STATUS**: `O` operational, `CI` closed indefinitely, `CP` closed permanently.

**SURVEY_METHOD_CODE** (ARP determination): `E` estimated, `S` surveyed. **ELEV_METHOD_CODE**: `E`, `S`.

**TWR_TYPE_CODE**: ATCT, NON-ATCT, ATCT-A/C, ATCT-RAPCON, ATCT-RATCF, ATCT-TRACON, TRACON; "NON-ATCT is equivalent to N ATC TOWER"; all others equal Y.

**FAR_139_TYPE_CODE**: class I/II/III/IV followed by A/B/C/D/E (ARFF index, full certificate) or L (limited); blank = not certificated.

**NASP_CODE** (NPIAS/federal agreements): combination of letters; `N` = National Plan of Integrated Airport Systems (NPIAS), also B, G, H, P, R, S ... (full list in PDF).

**REGION_CODE**: AAL Alaska, ACE Central, AEA Eastern, AGL Great Lakes, ANE New England, ANM Northwest Mountain, ASO Southern, ASW Southwest, AWP Western-Pacific.

**Runway (APT_RWY)**
- `SURFACE_TYPE_CODE` documented list: CONC (portland cement concrete), ASPH (asphalt or bituminous concrete), SNOW, ICE, MATS (pierced steel planking, landing mats, membranes), TREATED (oiled, soil cement or lime stabilized), GRAVEL (gravel, cinders, crushed rock, coral or shells, slag), TURF (grass, sod), DIRT (natural soil), PEM (partially concrete, asphalt or bitumen-bound macadam), ROOF-TOP (material not specified), WATER. "Less common": ALUMINUM, BRICK, CALICHE, CORAL, DECK, GRASS, MATS, METAL, NSTD, OIL&CHIP, PSP, SAND, SOD, STEEL, TRTD, WOOD. "The value will usually be one of those ... or a combination of two types when the runway is composed of distinct sections." [A]
- Observed values that are **UNDOCUMENTED** in the layout (measured, section 1.6): `GRVL` (390 rows alone; used in combos like `TURF-GRVL`), `ROOFTOP` (9), `OR` (1), `PFC` (1, which is a treatment code), `TREATED`(2), `OIL&CHIP-T` (1), `ALUM` (3), `ASPH/GRVL` (5). Two-type combinations use `-` (also one `/`). Seven rows have a NULL surface.
- `COND`: EXCELLENT, GOOD, FAIR, POOR, FAILED. `TREATMENT_CODE`: GRVD, PFC, AFSC, RFSC, WC, NONE. `RWY_LGT_CODE` (edge lights): HIGH, MED, LOW, FLD (flood), NSTD, PERI (perimeter), STRB (strobe), NONE. `PAVEMENT_CLASSIFICATION`: PCR or PCN. `PAVEMENT_TYPE_CODE`: R rigid, F flexible.
- `RWY_LEN`, `RWY_WIDTH`: "Physical Runway Length/Width (Nearest Foot)" [A]; units are feet (DIM_UOM in ADDS = FT).
- `RWY_ID` forms: `18/36`, `05L/23R`, water `09W/27W`, compass `N/S`, `NE/SW`, and helipads `H1`..`H4` [D].

**Runway end (APT_RWY_END)**
- `TRUE_ALIGNMENT`, `ILS_TYPE` (ILS, MLS, SDF, LOCALIZER, LDA, ISMLS, ILS/DME, SDF/DME, LOC/DME, LOC/GS, LDA/DME), `RWY_MARKING_TYPE_CODE` (PIR precision instrument, NPI nonprecision instrument, BSC basic, NRS numbers only, NSTD, BUOY, STOL, NONE), `RWY_MARKING_COND` (G, F, P), `VGSI_CODE`, `APCH_LGT_SYSTEM_CODE`.

### 1.5 Coordinate fields

ARP (Airport Reference Point), in APT_BASE [A, layout]: `LAT_DEG, LAT_MIN, LAT_SEC, LAT_HEMIS, LAT_DECIMAL`, `LONG_DEG, LONG_MIN, LONG_SEC, LONG_HEMIS, LONG_DECIMAL`. `LAT_DECIMAL` is NUMBER(10,8) and `LONG_DECIMAL` NUMBER(11,8) per `APT_CSV_DATA_STRUCTURE.csv`.
- **Datum is not stated** in the layout or the structure CSV (**UNDOCUMENTED** in what I read). ADDS `US_Airport` declares NAD83 (WKID 4269) [A, layer JSON]; NTAD Aviation Facilities declares Web Mercator (102100/3857) storage with lat/lon attributes. For cartography NAD83 ~ WGS84 at metre-level; treat as WGS84 and note the assumption in STAC metadata.
- Decimal values agree with DMS: 0 of 19,451 differ by more than 1e-6 degrees. [D, `abs((deg+min/60+sec/3600)*sign - DECIMAL) > 1e-6`]
- **Longitude is positive east of the antimeridian** (34 rows, e.g. Guam `GUM` 144.797, Adak/Attu `ATU` 173.176, Diego Garcia `FJDG` 72.41). Hemisphere counts: `W/N` 19,413, `E/N` 33, `W/S` 4, `E/S` 1. [D] Lat range -14.33 to 76.53; lon range -177.38 to 174.11. [D] Because features straddle the antimeridian, a single-file world bbox is [-177.38,-14.33,174.11,76.53]; for PMTiles this is fine, for STAC bbox consider the antimeridian convention.
- Elevation: `ELEV` feet (MSL), min -223, max 12,442, none null; `ELEV_METHOD_CODE`. `ARPT_PSN_SOURCE` + `POSITION_SRC_DATE` say who supplied the ARP: OWNER 4,120; 3RD PARTY SURVEY 2,327; FAA-EST IMAGERY 2,162; ADO 1,312; FAA-EST 1,224; FAA 904; STATE 515; NGS 320; FAA OE/AAA 281; NACO 203; MILITARY 194; blank 5,533. [D] These are **UNDOCUMENTED** as code lists in the layout (field has no list).
- `SURVEY_METHOD_CODE` is `E` for all 19,451 rows [D], i.e. it carries no information in this cycle.
- Runway end: `RWY_END_LAT_DEG/MIN/SEC/HEMIS`, `LAT_DECIMAL`, `RWY_END_LONG_*`, `LONG_DECIMAL` ("Physical Runway End"); displaced threshold: `DISPLACED_THR_LAT_*`, `LAT_DISPLACED_THR_DECIMAL`, `LONG_DISPLACED_THR_DECIMAL`; plus `RWY_END_PSN_SOURCE`, `RWY_END_PSN_DATE`. Also `LAHSO_*` coordinates. Note `LAT_DECIMAL`/`LONG_DECIMAL` in APT_RWY_END are runway-end coordinates, not the ARP (same column name as APT_BASE). [A]

### 1.6 Profile of the 2026-11-26 cycle (DuckDB; all [D])

Reading (types forced to VARCHAR for IDs):

```sql
CREATE VIEW base    AS SELECT * FROM read_csv('APT_BASE.csv',    header=true, sample_size=-1, types={'SITE_NO':'VARCHAR','ARPT_ID':'VARCHAR','ICAO_ID':'VARCHAR'});
CREATE VIEW rwy     AS SELECT * FROM read_csv('APT_RWY.csv',     header=true, sample_size=-1, types={'SITE_NO':'VARCHAR','ARPT_ID':'VARCHAR','RWY_ID':'VARCHAR'});
CREATE VIEW rwy_end AS SELECT * FROM read_csv('APT_RWY_END.csv', header=true, sample_size=-1, types={'SITE_NO':'VARCHAR','ARPT_ID':'VARCHAR','RWY_ID':'VARCHAR','RWY_END_ID':'VARCHAR'});
```

**Rows**: `SELECT count(*), count(distinct SITE_NO), count(distinct ARPT_ID) FROM base` -> 19,451 / 19,450 / 19,451. `APT_RWY` 23,215 rows over 19,450 sites; `APT_RWY_END` 39,866 rows.

**By SITE_TYPE_CODE** (`SELECT SITE_TYPE_CODE, count(*) FROM base GROUP BY 1 ORDER BY 2 DESC`): A 13,012; H 5,720; C 563; U 108; G 36; B 12.

**By OWNERSHIP_TYPE_CODE**: PR 14,215; PU 4,919; MR 140; MA 98; MN 71; CG 8.

**By FACILITY_USE_CODE**: PR 14,295; PU 5,156.

**Type x use** (`GROUP BY SITE_TYPE_CODE, FACILITY_USE_CODE`):

| Type | PR | PU |
|---|---|---|
| A airport | 8,145 | 4,867 |
| H heliport | 5,663 | 57 |
| C seaplane base | 339 | 224 |
| U ultralight | 105 | 3 |
| G gliderport | 32 | 4 |
| B balloonport | 11 | 1 |

**By ARPT_STATUS**: O 19,163; CI 285; CP 3. Operational + public use + airport (`ARPT_STATUS='O' AND FACILITY_USE_CODE='PU' AND SITE_TYPE_CODE='A'`) = **4,854**; operational public-use all types = 5,142 (A 4,854, C 224, H 56, G 4, U 3, B 1).

**ICAO coverage**:
```sql
SELECT count(*) n, count(ICAO_ID) with_icao, round(100.0*count(ICAO_ID)/count(*),2) pct FROM base;
```
-> 19,451 / 2,727 / 14.02%. Among 4,854 operational public-use airports, 2,482 (51.1%) have ICAO_ID. [D]

**Military / joint-use**: 317 facilities have military/CG ownership (MA 98, MN 71, MR 140, CG 8): by type A 217 (MA 93, MR 63, MN 57, CG 4), H 99, C 1. `JOINT_USE_FLAG='Y'` (21 rows; N 4,329; blank 15,101) marks civil use of a military airport. `MIL_LNDG_FLAG='Y'` (2,688; N 1,746; blank 15,017) = facility has an agreement granting landing rights to the military. **NASR includes military airfields** that are in the FAA database (not all military airfields worldwide, and not classified ones). [D/A]

**Territories and non-US facilities**: `COUNTRY_CODE` US 19,304; CA 82; BS 26; MH 14; FM 5; TC 5; PW 3; PR 3; AN 2; AI, BM, VG, IO, SH, MF, GL 1 each. `STATE_CODE` is NULL for 147 rows (all non-US). Territory `STATE_CODE`s: PR 44, MP 5, VI 5, AS 3, GU 3, QW (Wake) 1, QM (Midway) 1, XL (Palmyra) 1. [D] Layout notes the non-US "state" codes in `COUNTY_ASSOC_STATE` are internal to the FAA system. [A] So US territories **are covered** (Puerto Rico, USVI, Guam, American Samoa, N. Mariana, Wake, Midway, Palmyra); a limited border/ocean set of Canadian/Bahamian/Pacific-nation fields is included incidentally.

**Position quality**: `NASP_CODE LIKE '%N%'` (in NPIAS) 3,290; towered (`TWR_TYPE_CODE <> 'NON-ATCT'`) 558 ATCT + 117 ATCT-TRACON + 30 ATCT-RAPCON + 18 ATCT-A/C + 14 ATCT-RATCF = 737; Part 139 certificated (`FAR_139_TYPE_CODE` not null) 520. [D]

**Runway surfaces** (`SELECT SURFACE_TYPE_CODE, count(*) FROM rwy GROUP BY 1`; 23,215 rows):

| Code | n | % |
|---|---|---|
| TURF | 8,307 | 35.8 |
| ASPH | 6,334 | 27.3 |
| CONC | 4,706 | 20.3 |
| WATER | 770 | 3.3 |
| DIRT | 493 | 2.1 |
| ASPH-CONC | 404 | 1.7 |
| GRVL | 390 | 1.7 (undocumented spelling) |
| GRAVEL | 295 | 1.3 |
| TURF-DIRT | 218 | 0.9 |
| MATS | 195 | 0.8 |
| ROOF-TOP | 158 | 0.7 |
| TURF-GRVL | 155 | 0.7 |
| (45 further values, each <0.6%) | | |

Condition (`COND`): NULL 12,784 (55.1%); GOOD 5,626; FAIR 3,110; EXCELLENT 1,182; POOR 480; FAILED 33. Edge lights (`RWY_LGT_CODE`): NULL 14,571; MED 3,604; PERI 2,368; HIGH 1,305; LOW 670; NSTD 473; FLD 221; STRB 3.
Runway length quantiles (ft): p10 40, p25 100, p50 2,245, p75 3,585.5, p90 5,300, p99 10,516; max 26,000 (`ME86`, a frozen-lake/temporary strip). The tiny values are helipad pads (`H1`) whose "length" is pad size. Lengths for **real runways** (`RWY_ID LIKE '%/%'`, built as lines in 1.7): <1,500 ft 438; 1,500-2,999 2,540; 3,000-4,999 3,126; 5,000-7,999 2,120; >=8,000 664 (total 8,888 lines with both ends). By record, all 23,215: <1,500 7,840; 1,500-2,999 7,337; 3,000-4,999 4,721; 5,000-6,999 2,170; 7,000-8,999 593; >=9,000 554.

**Runway-end coordinates**:
```sql
SELECT count(*) n, count(LAT_DECIMAL) with_lat, count(LONG_DECIMAL) with_lon FROM rwy_end;
```
-> 39,866 ends; **24,007 with coordinates (60.2%)**; 15,859 without. 2,274 have a displaced threshold (`DISPLACED_THR_LAT_DEG` not null). `RWY_END_PSN_SOURCE`: 3RD PARTY SURVEY 8,237; OWNER 3,737; FAA-EST IMAGERY 3,349; ADO 2,548; FAA OE/AAA 1,310; FAA 909; NGS 892; STATE 824; MILITARY 633; ARPTS CONTRACTOR 207; FAA-EST 177; blank 16,715. No coordinate is outside valid lat/lon ranges.

Runway-level join (each runway has exactly two `rwy_end` rows for `x/y` ids, one row for `H#` ids):

| Kind | SITE_TYPE | runways | both ends located | one end located | none |
|---|---|---|---|---|---|
| runway x/y | A | 15,776 | 8,638 | 15 | 7,123 |
| runway x/y | C | 682 | 190 | 4 | 488 |
| runway x/y | G | 51 | 14 | 0 | 37 |
| runway x/y | H | 13 | 11 | 0 | 2 |
| runway x/y | U | 128 | 35 | 0 | 93 |
| runway x/y | B | 1 | 0 | 0 | 1 |
| helipad H# | H | 6,199 | n/a (single end row) | 5,925 | 274 |
| helipad H# | A | 340 | n/a | 282 | 58 |
| helipad H# | C/U | 7 | n/a | 2 | 5 |
| other | A/B | 18 | 0 | 3 | 15 |

=> **8,888 runway lines possible; 6,212 helipad points** (`H#` rows with coordinates). Sites with at least one located runway end: A 6,587/13,012; H 5,542/5,720; C 168/563; U 31/108; G 10/36; B 3/12. [D]

Line-length sanity check: haversine distance of the two end points vs `RWY_LEN`: median ratio 1.000; 8,877 of 8,888 within 5%; 8,885 within 20%; none off by 50%+. [D] (so the runway-end coordinates are trustworthy where present.)

**Cycle-to-cycle**: 2026-12-24 `APT_BASE` has 19,454 rows vs 19,451 (18 SITE_NO added, 15 removed). [D]

### 1.7 Data gaps found
- Four NPIAS airports have **no APT_BASE record in 2026-11-26**: `PBI` (Palm Beach Intl), `8A0`, `2V5`, `U42`. `PBI` still appears in `LID.csv` only as a VORTAC and weather station; also absent from ADDS `US_Airport` and from the 2026-12-24 APT files. [D] Cause **UNDOCUMENTED**. Use another source for these.
- `FCA` (Glacier Park Intl) is `GPI` in NASR; `AZA` (Phoenix-Mesa Gateway) has no NASR record in this cycle either (BTS T-100 origins `FCA`, `AZA`, `PBI` fail to match, see 4.2).

---

## 2. FAA ADDS / Aeronautical Data Delivery Service (open data hub)

Hub: https://adds-faa.opendata.arcgis.com/ (200, 58,601 B). Dataset pages: `.../datasets/faa::airports` (200, 58,623 B), `.../datasets/faa::runways` (200, 58,769 B). Search API used to enumerate items: `https://adds-faa.opendata.arcgis.com/api/search/v1/collections/dataset/items?q=airport&limit=40` (200, 76,702 B).

| Layer | FeatureServer | Geometry / CRS | Features | Item modified |
|---|---|---|---|---|
| Airports (`US_Airport`) | https://services6.arcgis.com/ssFJjBXIUyZDrSYZ/arcgis/rest/services/US_Airport/FeatureServer/0 | Point, NAD83 (4269), maxRecordCount 1000 | **19,558** | 2026-10-29 |
| Runways (`Runways`) | https://services6.arcgis.com/ssFJjBXIUyZDrSYZ/arcgis/rest/services/Runways/FeatureServer/0 | Polygon, NAD83 (4269), maxRecordCount 2000 | **23,389** | 2026-10-29 |
| `AM_Runway` | .../AM_Runway/FeatureServer/0 | Polygon, WGS84 (4326) | **502** | 2026-10-29 |
| `AM_Apron` | .../AM_Apron/FeatureServer/0 | Polygon, WGS84 | **4,734** | 2026-10-29 |
| Also present (not examined): `AM_Taxiway`, `AM_Building`, `AM_Beacon`, `AM_Wind_Indicator`, `AM_Stopway`, `AM_Hotspot`, `AM_Special_Movement`, `Pending_*` versions | `https://services6.arcgis.com/ssFJjBXIUyZDrSYZ/arcgis/rest/services/<name>/FeatureServer` | | | |

All `?f=json` layer URLs returned 200: US_Airport 12,097 B, Runways 10,779 B, AM_Runway 10,573 B, AM_Apron 10,390 B. Count queries: `.../query?where=1=1&returnCountOnly=true&f=json`. I downloaded GeoJSON of all three vector layers (13.0 MB, 16.6 MB, 0.58 MB) into `sources/us/adds/`. Item modification dates converted from epoch ms [D].

**Fields**
- `US_Airport`: OBJECTID, GLOBAL_ID, IDENT, NAME, LATITUDE (string DMS e.g. `41-58-36.9850N`), LONGITUDE (string DMS), ELEVATION, ICAO_ID, TYPE_CODE, SERVCITY, STATE, COUNTRY, OPERSTATUS, PRIVATEUSE, IAPEXISTS, DODHIFLIP, FAR91, FAR93, MIL_CODE, AIRANAL, US_HIGH, US_LOW, AK_HIGH, AK_LOW, US_AREA, PACIFIC. [A, layer JSON]
- `Runways`: OBJECTID, GLOBAL_ID, **AIRPORT_ID (= `US_Airport.GLOBAL_ID`, not the LID)**, DESIGNATOR, LENGTH, WIDTH, DIM_UOM, COMP_CODE, LIGHTACTV, LIGHTINTNS, AK_LOW/AK_HIGH/US_LOW/US_HIGH/US_AREA/PACIFIC, Shape__Area, Shape__Length. [A; join key derived: 23,389/23,389 match `GLOBAL_ID`, 0 match `IDENT`]
- `AM_Runway`: FAA_ID, ICAO_ID, DESIGNATOR, SURFACE (coded domain RST: 1 Hard/Paved, 2 Metal, 5 Other Than Hard Surface), RWY_OPER (domain RACS: 2 Open, 7 Closed, 1 Rwy Closed Indefinitely, 3 Under Construction, 4 Repurposed as Twy, 5 Unknown), RWY_ID. `AM_Apron`: FAA_ID, ICAO_ID, DESIGNATOR, SURFACE, APRON_OPER (domain ACS: 2 Open, 7 Closed, 5 Unknown). [A, layer JSON domains]

**Distributions** (via `groupByFieldsForStatistics`, [D]):
- `TYPE_CODE`: AD 13,129; HP 5,712; SP 562; UL 107; GL 36; BP 12. Mapping to NASR `SITE_TYPE_CODE` verified by join: AD->A, HP->H, SP->C, UL->U, GL->G, BP->B (all pairs 1:1; 12,915/5,712/562/107/36/12). Code expansions are **not stated in ADDS metadata** (inferred from the join).
- `OPERSTATUS`: OPERATIONAL 19,261; INDEFINITE 286; blank 7; CLOSED 4.
- `MIL_CODE`: CIVIL 19,233; MIL 299; ALL 24; OTHER 2 (meaning UNDOCUMENTED beyond the words).
- `COUNTRY`: UNITED STATES 19,273; Canada 170; Mexico 33; BAHAMAS 26; MARSHALL ISLANDS 14; etc. 285 rows non-"UNITED STATES" (inconsistent casing: `Northern Mariana Islands` vs `NORTHERN MARIANA IS`; `--PUERTO RICO`).
- `AIRANAL` (airspace analysis determination): CONDITIONAL 8,408; NO OBJECTION 8,221; NOT ANALYZED 2,734; OBJECTIONABLE 195.
- Runway `COMP_CODE`: GRASS 8,337; ASPH 6,559; CONC 4,704; GRAVE 816; WATER 768; DIRT 501; CONC+ASPH 408; ... (`GRAVE` appears to be a 5-char truncation; **UNDOCUMENTED**). `LIGHTINTNS`: null 10,855; '' 3,669; LIM 3,662; OTHER 3,090; LIH 1,346; LIL 767 (LIM/LIH/LIL expansions UNDOCUMENTED; plausibly medium/high/low intensity). `DIM_UOM` = FT for all.

**Relationship to NASR**: ADDS airports are built from NASR for charting: description says "Airport information is published every eight weeks" and "Current Effective Date: 0901Z 29 Oct 2026 to 0901Z 24 Dec 2026" [A, item description]; i.e. **56-day cadence, lagging NASR 28-day** (the 2026-11-26 NASR cycle is not reflected). Joined on `IDENT = ARPT_ID`: 19,344 of 19,558 ADDS rows match NASR 2026-11-26; 8 ADDS rows don't match; ADDS has only 19,352 distinct IDENT (some duplicate idents, mostly non-US); 0 of 19,451 NASR rows lack an ADDS counterpart by ARPT_ID. Coordinates: 19,317 of 19,344 within 1e-4 deg of NASR ARP; ICAO identical in 2,658; elevation identical (within 0.2 ft) in 19,314. `PRIVATEUSE` 1 <-> `FACILITY_USE_CODE` PR (14,267) and 0 <-> PU (5,077) with no exceptions. [D, script in 7.3]

**Licence**: layer `licenseInfo` (custom): "The data provided is for public use." (Airports/Runways also say the non-US facilities, "in particular the Canadian facilities, are included to facilitate cartographic requirements in border regions ... not guaranteed to be complete ... should not be considered official source for non-US facilities"); AM_* layers: "public use. See FAA DATA DISCLAIMER" -> https://adds-faa.opendata.arcgis.com/pages/adds-data-disclaimer (200, 64,438 B). The disclaimer (WebFetch, page truncated) says the FAA is not liable for use of ADDS data and, once a third party modifies the data, makes no warranties. [A/R]. Attribution string in item: "Federal Aviation Administration, Air Traffic Organization, Mission Support Services, Aeronautical Information Services."

**Better geometry?** Two tiers:
1. `Runways` (23,389 polygons): **every polygon has exactly 5 vertices** (a rectangle, `ST_NPoints=5` for 23,389/23,389) [D]. It is a schematic rectangle from length/width, not surveyed pavement. It adds nothing over NASR end coordinates except covering runways that lack end coordinates: unclear how placed (**method UNDOCUMENTED**). The layer includes helipads and non-US.
2. `AM_Runway` / `AM_Apron`: real imagery-captured polygons ("captured utilizing source imagery and verified with data from official sources" [A]); e.g. runway polygons with 20-68 vertices. Only **502 runway polygons at 227 distinct FAA_IDs** and 4,734 aprons: worthwhile as an optional "airport diagram" collection but not a replacement. Item description text shows an out-of-date effective-date in the layer-level description (07 Aug 2025) while the item says 29 Oct 2026, so rely on item/page date.

---

## 3. BTS NTAD (National Transportation Atlas Database)

Portal: https://geodata.bts.gov/ (200, 51,253 B); also `data-usdot.opendata.arcgis.com`. Items found by search API `https://geodata.bts.gov/api/search/v1/collections/dataset/items?q=airport&limit=30` (200, 36,753 B).

| Dataset | FeatureServer | Count | Notes |
|---|---|---|---|
| Aviation Facilities | https://services.arcgis.com/xOi1kZaI0eWDREZv/arcgis/rest/services/NTAD_Aviation_Facilities/FeatureServer/0 (200, 26,372 B) | **19,451** | Point; stored in 3857 |
| Runways | .../Runways_View/FeatureServer/0 (200, 15,179 B) | **8,877** | Polygon (buffered runway), 3857 |
| Runway Ends Table | .../Runway_Ends_Table/FeatureServer/1 (200, 23,679 B; layer 0 is empty) | **39,866** | Table, no geometry |
| T-100 Domestic Market and Segment Data | .../T100_Domestic_Market_and_Segment_Data/FeatureServer/1 (200, 8,737 B) | **1,279** | Table |

Item modification: 2026-11-30 for the three aviation items; every row's `EFF_DATE` = `2026/11/26` (verified by group-by). [D]

**Do they simply republish NASR?** Yes:
- Aviation Facilities has exactly the APT_BASE columns (same 90 names in the same order, plus OBJECTID) and **19,451 rows = APT_BASE rows**. Description: "updated every 28 days from the FAA ... derived from the FAA's NASR" [A]. The description also claims "enplanements and aircraft operations, congestion levels and usage categories" but **no such fields exist** in the layer (field list inspected) [D]: ignore that sentence.
- Runway Ends Table has exactly the APT_RWY_END columns (80 names, same order); 39,866 rows = APT_RWY_END rows. [D]
- Runways_View = APT_RWY columns (minus `PAVEMENT_CLASSIFICATION` and `PCN_PCR_NUMBER`) plus `ARPT_NAME, OWNERSHIP_TYPE_CODE, FACILITY_USE_CODE` and `LAT1_DECIMAL, LONG1_DECIMAL, LAT2_DECIMAL, LONG2_DECIMAL` (the two runway-end coordinates), as **polygons buffered around the end-to-end line using RWY_WIDTH** (sample ORD `04L/22R`, width 150, 9-vertex polygon). 8,877 rows vs my 8,888 two-end runways: 11 fewer (reason UNDOCUMENTED; the same number, 8,877, happens to be the count of runways whose end-to-end distance is within 5% of RWY_LEN, which I note as a coincidence, not an explanation). Description: "contains runways that have corresponding and reported runway ends, and the linear feature of the runway could be created based off these points" [A].
- Licence: "This NTAD dataset is a work of the United States government as defined in 17 U.S.C. section 101 and as such are not protected by any U.S. copyrights. This work is available for unrestricted public use." Attribution: "Acknowledgment of the FAA and BTS [distributor]." [A, item metadata]. The T-100 item is listed on data.gov with licence https://creativecommons.org/publicdomain/zero/1.0/ [A] https://catalog.data.gov/dataset/t-100-domestic-market-and-segment-data (200, 147,091 B).
- Data dictionaries (DOI): https://doi.org/10.21949/1529011 (Aviation Facilities, 200, 42,331 B; resolves to an xlsx), https://doi.org/10.21949/1529077 (Runways, 28,753 B), https://doi.org/10.21949/1529081 (T-100, 28,439 B). Runway Ends DOI not retrieved.

**Value vs NASR direct**: NTAD gives a ready ArcGIS REST/GeoJSON interface and a 28-day cadence; NASR zip is simpler for bulk and is the primary. The NTAD polygons are a convenient reference for what "runway polygon from ends + width" looks like but can be reproduced locally.

---

## 4. Traffic and categories

### 4.1 FAA enplanements (CY2025)

Page: https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger (200, 110,556 B). "Passenger boarding (enplanement) and all-cargo data is extracted from the FAA's Air Carrier Activity database" [A]. Files (all GET 200):
- All airports (primary, non-primary commercial service, and GA): https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger/arp-cy2025-all-enplanements.xlsx (152,014 B) and `.pdf` (5,261,714 B). Sheet columns: `Rank, RO, ST, Locid, City, Airport Name, S/L, Hub, CY 25 Enplanements, CY 24 Enplanements, % Change`. 1,682 data rows: 1,676 airports + 6 trailing summary rows (Locid = counts such as `30`, `35`, `258`, `1160`); filter them out. [D]
- Commercial service only: `.../arp-cy2025-commercial-service-enplanements.xlsx` (58,419 B; 522 rows).
- All-cargo airports (landed weight): `.../ARP-CY2025-all-cargo-airports.xlsx` (28,698 B; 155 rows; has `ADO`, `Svc Lvl`, `Hub`, landed weight in lbs).
- Previous years CY2000-: https://www.faa.gov/airports/planning_capacity/passenger_allcargo_stats/passenger/previous_years (200, 167,918 B). Preliminary CY2026 due June 2027; final late Aug 2027. [A]
- **Join key: `Locid` = FAA LID.** 1,676 of 1,676 real rows match `APT_BASE.ARPT_ID` (100%). [D] Abbreviations (page): `S/L` P = Primary, CS = Commercial Service, GA = General Aviation; `Hub` L/M/S/N, "None = all airports but Primary" [A].
- Sums [D]: P/L 30 airports 682,546,828 enplanements; P/M 35 airports 168,856,005; P/S 79 airports 92,494,986; P/N 258 airports 28,552,485; CS 114 airports 572,401; GA 1,160 airports 837,548 (note counts differ from NPIAS appendix because that file uses CY2023 data).
- Licence: no explicit statement; FAA public statistics (US federal work). Treat as public domain [R: 17 U.S.C. 105] and cite the page.

### 4.2 BTS T-100

- NTAD copy (no login, ArcGIS REST): `T100_Domestic_Market_and_Segment_Data` layer 1: fields `year, origin, enplanements, passengers, departures, arrivals, freight, mail`; 1,279 rows, **year = 2024 only**; "downloaded on April 08, 2025 ... totals for the year by origin airport ... US carriers" [A]. Rows: origin ATL 45,406,031 enplanements; ORD 31,613,389; PDX 8,223,580. Item modified 2026-07-10.
- TranStats (monthly, current to August 2026 per page): T-100 Domestic Segment (U.S. Carriers) https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FIM&QO_fu146_anzr=Nv4%20Pn44vr45 (200, 148,291 B; "Latest Available Data: August 2026"; 45 selectable fields including `ORIGIN`, `ORIGIN_AIRPORT_ID`, `ORIGIN_AIRPORT_SEQ_ID`, `ORIGIN_CITY_MARKET_ID`, `ORIGIN_WAC`, `PASSENGERS`, `FREIGHT`, `MAIL`, `DEPARTURES_PERFORMED`, `YEAR`, `MONTH`, `CLASS`). Form has a "Download" button and `chkDownloadZip` option; I saw **no login field** on the page. I did **not** automate the POST download. Table lists: https://www.transtats.bts.gov/Tables.asp?QO_VQ=EED (U.S. carriers; 200, 121,386 B) and https://transtats.bts.gov/Tables.asp?QO_VQ=EEE (all carriers; 200, 121,815 B) [A/D].
- **Join key**: BTS `origin`/`ORIGIN` is a 3-letter BTS airport code, not documented here as IATA. Measured against NASR: `origin IN (SELECT ARPT_ID FROM base)` 974/1,279 (76%); against OurAirports `iata_code` 1,090/1,279 (85%); against OurAirports `local_code` 1,021/1,279. Top unmatched by `ARPT_ID`: PBI 4,084,956; AZA 977,643; FCA 503,753; SCE; USA; HHH; YUM; SPN; MQT; SCF. [D] So **do not join BTS T-100 to NASR on `ARPT_ID`**; use ICAO-less crosswalk via OurAirports `iata_code` (or BTS `ORIGIN_AIRPORT_ID` with the BTS airport master list, not pursued).
- Licence: US government work; data.gov record shows CC0 1.0 for the T-100 NTAD item [A]. T-100 monthly TranStats data has no stated licence on the page I fetched (BTS is a federal agency; treat as public domain [R]).
- For this catalog the FAA enplanement file is preferable: one value per airport per year, joins on LID, includes hub class.

### 4.3 NPIAS (airport categories)

- Concept pages: https://www.faa.gov/airports/planning_capacity/npias (200, 106,165 B), https://www.faa.gov/airports/planning_capacity/npias/current (200, 104,422 B), categories: https://www.faa.gov/airports/planning_capacity/categories (200, 139,451 B). Current plan: NPIAS 2025-2029.
- **Download**: https://www.faa.gov/sites/faa.gov/files/airports/planning_capacity/npias/current/ARP-NPIAS-2025-2029-AppendixA.xlsx (200, 2,304,643 B). Sheets: `All NPIAS Airports` (3,287 rows), `New Airports` (6 planned sites, IDs like `+099`, not real LIDs), then one sheet per state/territory. Columns: `State, City, Airport, LocID, Ownership, Svc Lvl (FY25), Hub (FY25), Role (FY25), Enplaned (CY23/FY25), Based Aircraft (FY25), Development Estimate 2025-2029`. PDF versions: `.../ARP-NPIAS-2025-2029-Appendix-A.pdf` (11,815,584 B), narrative `.../ARP-NPIAS-2025-2029-Narrative.pdf` (4,883,081 B). NPIAS is "nearly 3,300 public-use airports". [A]
- **Code lists** (attested in Appendix A legend, inside the PDF): `Svc Lvl`: P Commercial Service - Primary; CS Commercial Service - Nonprimary; R Reliever; GA General Aviation. `Hub`: L Large, M Medium, S Small, N Nonhub (primary only). `Role` (nonprimary only): National, Regional, Local, Basic, Unclassified (placed by based aircraft and flight activity; criteria in Appendix C, not read). `Ownership`: PU, PR, M (military), NA (Native American); the sheet also contains PR/MA/MR/MN/MC/R values. Category and hub use CY2023 enplanements. [A]
  - Hub thresholds: Large >=1% of annual US commercial enplanements; Medium 0.25-1.0%; Small 0.05-0.25%; Nonhub <0.05% but >10,000 enplanements [A, categories page].
- Measured distribution [D]: `GA` 2,540; `P/N` 252; `R` 245; `CS` 112; `P/S` 74; `P/M` 33; `P/L` 31. Role: Local 1,221; Basic 778; Regional 586; (blank for primaries) 390; Unclassified 190; National 122.
- **Join key = FAA LID** `LocID` = `ARPT_ID`: 3,283 of 3,287 match APT_BASE; the 4 misses are `PBI`, `8A0`, `2V5`, `U42` (absent from NASR in this cycle, see 1.7). NASR `NASP_CODE` containing `N` flags 3,290 facilities (11 flagged `N` in NASR are not in the Appendix A list); matched NPIAS rows are 3,242 `A`/PU, 32 `C`/PU, 8 `H`/PU, 1 `A`/PR. [D]

### 4.4 Other
- **ADIP** (Airport Data and Information Portal): https://adip.faa.gov/agis/public/ (200, 14,312 B). FAA's "centralized platform that streamlines the collection, validation, and management of airport data" with public login [A]. It is the web UI/maintenance system for the 5010 Airport Master Record data that flows into NASR; I found **no bulk public download** (search UI; registration/login for submissions). Data dictionary: https://adip.faa.gov/agis/public/data/onlineHelp/pdf/amr/AirportMasterRecordsDataDictionary.pdf (200, 723,416 B) and https://www.faa.gov/documentLibrary/media/Advisory_Circular/arp-aas-amr-data-dictionary-2024-08.pdf (200, 872,768 B). Order 5010.4A *Airport Data and Other Information*: https://www.faa.gov/documentlibrary/media/order/order-5010-4a-airport-data.pdf (200, 208,263 B). The older faa.gov 5010 pages return 404 now; https://www.gcr1.com/5010web/ (200, 1,479 B) is a legacy third-party viewer. Conclusion: [R/D] NASR APT_* are the bulk expression of 5010 data.
- **Military in NASR**: yes, 317 military/CG-owned facilities in APT_BASE (above); military operations remarks in `MIL_OPS.csv` (198 rows). [D]
- **US territories**: covered (1.6). Not covered: most foreign-country airfields; only incidental border/ocean ones (CA 82, BS 26, MH 14, ...).

---

## 5. OurAirports join tests

OurAirports file: https://davidmegginson.github.io/ourairports-data/airports.csv (200, 12,767,386 B). Columns include `ident, type, iso_country, local_code, gps_code, icao_code, iata_code`. US rows 32,729 (small_airport 15,213; heliport 8,225; closed 7,661; medium 822; seaplane_base 680; large 95; balloonport 33); `local_code` non-null 21,475; `gps_code` 20,611; `icao_code` 1,777; `iata_code` 2,036. [D] (Territories have their own `iso_country` values: PR 73, VI 11, GU 7, AS 4, MP 14, UM 9.)

SQL (`oa`=OurAirports, `base`=APT_BASE):
```sql
-- NASR rows with an OurAirports counterpart, by rule
SELECT count(*) nasr_total,
 count(*) FILTER (WHERE ARPT_ID IN (SELECT local_code FROM oa WHERE local_code IS NOT NULL)) by_local_code,
 count(*) FILTER (WHERE ARPT_ID IN (SELECT local_code FROM oa WHERE local_code IS NOT NULL)
                     OR ARPT_ID IN (SELECT ident FROM oa) OR ICAO_ID IN (SELECT ident FROM oa)
                     OR ICAO_ID IN (SELECT gps_code FROM oa WHERE gps_code IS NOT NULL)
                     OR ARPT_ID IN (SELECT gps_code FROM oa WHERE gps_code IS NOT NULL)) by_any
FROM base;
```
Results [D]:
- NASR -> OA: by `local_code = ARPT_ID`: **19,006 / 19,451 = 97.7%**; by any of five rules: **19,206 = 98.7%**. By type/status the miss is concentrated in closed-indefinitely and private facilities: operational private airports 7,794/7,888 matched; operational public-use airports 4,846/4,854; operational heliports PR 5,555/5,648; CI airports 224/257.
- OA -> NASR (non-closed US rows, 25,068): matched by `local_code`/`ident`/`gps_code`/`ICAO_ID` rules: 22,669 (90.4%); 2,399 unmatched (e.g. `00AZ`, `00HI`, `00KY`: OA-only private strips/heliports, no NASR record under that ID; 3,565 non-closed US OA rows have neither `local_code` nor `gps_code`). By OA type: large_airport 95/95, medium 820/822, small 11,956/15,213, heliport 5,638/8,225, seaplane_base 556/680, balloonport 14/33 (rule: `local_code`, `ident`, or `ident = ICAO_ID`).
- OurAirports `closed` rows whose `local_code` is in NASR: 0.
- Duplicates: 76 `local_code` values occur more than once among US OA rows (so `local_code` is not a unique key in OA).
- ICAO side: `icao_code IN NASR.ICAO_ID` 1,766 of OA US rows; `ident IN NASR.ICAO_ID` 2,444; `gps_code IN NASR.ICAO_ID` 2,567.
- Coordinate agreement on the `local_code` join: 18,458 of 19,006 (97.1%) within 0.01 deg of the NASR ARP; 243 differ by more than 0.05 deg (candidates for review).
- Non-US NASR facilities matched by `ident = ICAO_ID` also hit OA rows in CA (69), BS (26), MH (4), FM (4), TC (5), etc. [D]

**Recommended join order** (OA -> NASR): (1) `oa.local_code = nasr.ARPT_ID`; (2) `oa.ident = nasr.ICAO_ID`; (3) `oa.gps_code = nasr.ICAO_ID`; (4) `oa.ident = nasr.ARPT_ID`; verify with a 0.05 deg distance gate and type compatibility (`SITE_TYPE_CODE` A/H/C/G/U/B against OA `type`).

---

## 6. Recommendations for this catalog

### 6.1 Collections

1. **`us-faa-nasr-airports`** (Point, from `APT_BASE.csv`): all 19,451 facilities (keep status CI/CP; style them differently). Columns to keep:
   `SITE_NO, SITE_TYPE_CODE, ARPT_ID, ICAO_ID, ARPT_NAME, CITY, STATE_CODE, COUNTRY_CODE, COUNTY_NAME, OWNERSHIP_TYPE_CODE, FACILITY_USE_CODE, ARPT_STATUS, ELEV, TPA, ACREAGE, TWR_TYPE_CODE, FAR_139_TYPE_CODE, NASP_CODE, CUST_FLAG, JOINT_USE_FLAG, MIL_LNDG_FLAG, FUEL_TYPES, LNDG_FEE_FLAG, MEDICAL_USE_FLAG, ARPT_PSN_SOURCE, POSITION_SRC_DATE, ACTIVATION_DATE, EFF_DATE`, geometry from `LONG_DECIMAL, LAT_DECIMAL`, plus joined `npias_svc_lvl`, `npias_hub`, `npias_role` and `cy2025_enplanements`. Drop phone/contact fields (`PHONE_NO`, `TOLL_FREE_NO`) and never ship `APT_CON.csv`.
2. **`us-faa-nasr-runways`** (LineString): 8,888 runways built from the two `APT_RWY_END` coordinates joined to `APT_RWY` attributes (`RWY_ID, RWY_LEN, RWY_WIDTH, SURFACE_TYPE_CODE, COND, RWY_LGT_CODE`, end ids, `TRUE_ALIGNMENT`, `RWY_END_PSN_SOURCE`). Optionally add a derived buffered polygon (width) layer for zoom >= 13.
3. **`us-faa-nasr-helipads`** (Point; optional): 6,212 pad points from `H#` rows.
4. Optional later: `us-faa-adds-airport-diagram` (AM_Runway/AM_Apron polygons, 502 + 4,734) for higher-zoom detail. Open question: update cadence, since AM_* layers are on the 56-day schedule.
5. Do not take ADDS `US_Airport`/`Runways` or NTAD copies as primary: both lag or restate NASR. Use NTAD only as a cross-check.

Pipeline: monthly job pulling `.../extra/{DD}_{Mon}_{YYYY}_APT_CSV.zip` for each 28-day cycle; keep `EFF_DATE` as the version key. Add a manual enrichment table for CY enplanements (annual) and NPIAS (every two years).

### 6.2 Style ideas tied to measured distributions

**Airports (points)**
1. Symbol by `SITE_TYPE_CODE`: A 13,012 / H 5,720 / C 563 / U 108 / G 36 / B 12; heliports are 29% of features, so a small H icon or distinct colour prevents them from drowning airports.
2. Public vs private: `FACILITY_USE_CODE` PU 5,156 vs PR 14,295 (73.5% private). Public-use filled, private hollow or fade to 40% opacity at low zoom; at zoom < 6 show only `FACILITY_USE_CODE='PU'` airports (4,867).
3. Hub/role size ramp using the joined NPIAS attributes: Large hub 31, Medium 33, Small 74, Nonhub 252 (390 primaries); reliever 245; National 122 / Regional 586 / Local 1,221 / Basic 778 / Unclassified 190. Radius: L > M > S > N > R/National > Regional > Local > Basic > rest. This yields about 3,290 prominent points rather than 19k.
4. Enplanement-proportional circles using `CY25` (ATL 51.5M, DFW 41.3M, ORD 40.7M); use a `sqrt` scale since the 30 large hubs hold 682.5M of the 973.9M total.
5. Tower/ARFF halo: 737 towered, 520 Part 139 certificated; add ring for `TWR_TYPE_CODE <> 'NON-ATCT'`.
6. Status: `ARPT_STATUS` CI 285 and CP 3: grey with an x; default filter `O` only (19,163).
7. Military: `OWNERSHIP_TYPE_CODE IN ('MA','MN','MR','CG')` 317 facilities: dark-olive colour; `JOINT_USE_FLAG='Y'` as dual colour.
8. Elevation ramp for airports (p5 27 ft, p50 822, p95 4,848, p99 6,940, max 12,442 ft): use quantile classes.
9. Label policy: ICAO/ID label at zoom >= 8 for hub/NPIAS, `ARPT_ID` for others at >= 11; names at >= 12. ICAO exists for only 14.0% so fall back to `ARPT_ID`.

**Runways (lines)**
1. Surface: paved (CONC, ASPH, ASPH-CONC, PEM, MATS: 5,573 of 8,888 lines) solid dark; unpaved (TURF/DIRT/GRVL/WATER..., 3,315) dashed lighter; WATER (seaplane) blue. Collapse combos by first token.
2. Line width by `RWY_LEN` bins: <1,500 (438), 1,500-2,999 (2,540), 3,000-4,999 (3,126), 5,000-7,999 (2,120), >=8,000 (664), grow with zoom; or true-width buffer from `RWY_WIDTH` at zoom >= 14.
3. Condition (`COND`: GOOD 3,861; FAIR 1,955; EXCELLENT 921; POOR 321; FAILED 23; blank 1,807): colour ramp, with blank hatched grey (20% unknown).
4. Edge lighting (`RWY_LGT_CODE`): halo or white casing for HIGH (1,305 runways) and MED; none for NONE/blank. 
5. Visibility: show only runways >= 3,000 ft at zoom 8-10 (about 5,900 lines), all at >= 11.
6. Position quality: dash lines whose `RWY_END_PSN_SOURCE` is `FAA-EST IMAGERY`/`FAA-EST` (estimated) vs `3RD PARTY SURVEY` (solid).

**Pads (optional)**: small circle by `SURFACE_TYPE_CODE` (helipad pads with `H1` dominate: 5,942 `H1`, 353 `H2`).

### 6.3 Working Python/DuckDB snippet

Tested on the 2026-11-26 cycle: outputs 19,451 airport points, 8,888 runway lines, 6,212 pad points (geometry columns written as native GeoParquet-compatible `GEOMETRY` via DuckDB spatial; run `gpq convert` or portolan to normalize if strict GeoParquet metadata is needed; I did not validate `geo` metadata). Usage: `python -I build_nasr.py <APT csv dir> <npias csv or ''> <outdir>`.

```python
"""Build NASR points + runway lines (+ helipad points) from the NASR APT_*.csv files.
usage: python -I build_nasr.py <dir with APT_*.csv> <npias_csv or ''> <outdir>"""
import sys, duckdb
apt_dir, npias_csv, out = sys.argv[1].rstrip('/') + '/', sys.argv[2], sys.argv[3].rstrip('/') + '/'
con = duckdb.connect()
con.execute("INSTALL spatial; LOAD spatial;")
# SITE_NO / ARPT_ID must stay VARCHAR (SITE_NO looks like '00103.'; ARPT_ID like '0J0')
TYPES = {'BASE': "{'SITE_NO':'VARCHAR','ARPT_ID':'VARCHAR','ICAO_ID':'VARCHAR'}",
         'RWY': "{'SITE_NO':'VARCHAR','ARPT_ID':'VARCHAR','RWY_ID':'VARCHAR'}",
         'RWY_END': "{'SITE_NO':'VARCHAR','ARPT_ID':'VARCHAR','RWY_ID':'VARCHAR','RWY_END_ID':'VARCHAR'}"}
for t, T in TYPES.items():
    con.execute(f"CREATE VIEW {t.lower()} AS SELECT * FROM read_csv('{apt_dir}APT_{t}.csv', header=true, sample_size=-1, types={T})")
if npias_csv:
    con.execute(f"CREATE VIEW npias AS SELECT LocID, SvcLvl, Hub, Role, Ownership FROM read_csv('{npias_csv}', header=true, types={{'LocID':'VARCHAR'}})")
else:
    con.execute("CREATE VIEW npias AS SELECT NULL::VARCHAR LocID, NULL::VARCHAR SvcLvl, NULL::VARCHAR Hub, NULL::VARCHAR Role, NULL::VARCHAR Ownership WHERE false")

con.execute(f"""
COPY (
  SELECT b.SITE_NO, b.SITE_TYPE_CODE, b.ARPT_ID, b.ICAO_ID, b.ARPT_NAME, b.CITY, b.STATE_CODE, b.COUNTRY_CODE,
         b.OWNERSHIP_TYPE_CODE, b.FACILITY_USE_CODE, b.ARPT_STATUS, b.ELEV AS elev_ft, b.TWR_TYPE_CODE,
         b.FAR_139_TYPE_CODE, b.NASP_CODE LIKE '%N%' AS in_npias_flag, b.ARPT_PSN_SOURCE, b.EFF_DATE,
         n.SvcLvl AS npias_svc_lvl, n.Hub AS npias_hub, n.Role AS npias_role,
         ST_Point(b.LONG_DECIMAL, b.LAT_DECIMAL) AS geometry          -- ARP, WGS84-ish (NAD83), lon/lat order
  FROM base b LEFT JOIN npias n ON n.LocID = b.ARPT_ID
) TO '{out}us_faa_nasr_airports.parquet' (FORMAT parquet, COMPRESSION zstd)""")

# runway lines: only runways whose BOTH physical ends have decimal coordinates (x/y ids)
con.execute(f"""
COPY (
  SELECT r.SITE_NO, r.SITE_TYPE_CODE, r.ARPT_ID, r.RWY_ID, r.RWY_LEN AS len_ft, r.RWY_WIDTH AS width_ft,
         r.SURFACE_TYPE_CODE, r.COND, r.RWY_LGT_CODE, e1.RWY_END_ID AS end1, e2.RWY_END_ID AS end2,
         e1.TRUE_ALIGNMENT AS true_hdg1, e1.RWY_END_PSN_SOURCE AS psn_source1,
         ST_MakeLine(ST_Point(e1.LONG_DECIMAL, e1.LAT_DECIMAL), ST_Point(e2.LONG_DECIMAL, e2.LAT_DECIMAL)) AS geometry
  FROM rwy r
  JOIN rwy_end e1 ON e1.SITE_NO=r.SITE_NO AND e1.SITE_TYPE_CODE=r.SITE_TYPE_CODE AND e1.RWY_ID=r.RWY_ID AND e1.RWY_END_ID = split_part(r.RWY_ID,'/',1)
  JOIN rwy_end e2 ON e2.SITE_NO=r.SITE_NO AND e2.SITE_TYPE_CODE=r.SITE_TYPE_CODE AND e2.RWY_ID=r.RWY_ID AND e2.RWY_END_ID = split_part(r.RWY_ID,'/',2)
  WHERE r.RWY_ID LIKE '%/%' AND e1.LAT_DECIMAL IS NOT NULL AND e1.LONG_DECIMAL IS NOT NULL
    AND e2.LAT_DECIMAL IS NOT NULL AND e2.LONG_DECIMAL IS NOT NULL
) TO '{out}us_faa_nasr_runways.parquet' (FORMAT parquet, COMPRESSION zstd)""")

# helipads / single-point landing areas (RWY_ID like 'H1'): one coordinate-bearing "end"
con.execute(f"""
COPY (
  SELECT r.SITE_NO, r.SITE_TYPE_CODE, r.ARPT_ID, r.RWY_ID AS pad_id, r.RWY_LEN AS len_ft, r.RWY_WIDTH AS width_ft,
         r.SURFACE_TYPE_CODE, e.RWY_END_PSN_SOURCE AS psn_source,
         ST_Point(e.LONG_DECIMAL, e.LAT_DECIMAL) AS geometry
  FROM rwy r JOIN rwy_end e USING (SITE_NO, SITE_TYPE_CODE, RWY_ID)
  WHERE r.RWY_ID NOT LIKE '%/%' AND e.LAT_DECIMAL IS NOT NULL AND e.LONG_DECIMAL IS NOT NULL
) TO '{out}us_faa_nasr_pads.parquet' (FORMAT parquet, COMPRESSION zstd)""")
for f in ('airports', 'runways', 'pads'):
    print(f, con.sql(f"SELECT count(*), count(*) FILTER (WHERE geometry IS NOT NULL) FROM '{out}us_faa_nasr_{f}.parquet'").fetchall())
```

NPIAS CSV used above was exported from the `All NPIAS Airports` sheet with openpyxl (`pip install openpyxl`), header names `State, City, Airport, LocID, Ownership, SvcLvl, Hub, Role, Enplaned, BasedAircraft, DevEstimate`:

```python
import openpyxl, csv
ws = openpyxl.load_workbook('ARP-NPIAS-2025-2029-AppendixA.xlsx', read_only=True, data_only=True)['All NPIAS Airports']
rows = list(ws.iter_rows(values_only=True))
with open('npias_2025_2029_all.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['State','City','Airport','LocID','Ownership','SvcLvl','Hub','Role','Enplaned','BasedAircraft','DevEstimate'])
    for r in rows[1:]:
        if r[3]: w.writerow(r[:11])
```

---

## 7. Provenance appendix

### 7.1 Files on disk (`/home/claude/global-airports-catalog/sources/us/`)
`nasr_1126/` (APT and full CSV zips, extracted `apt/` and `full/`), `nasr_1224/` (next cycle APT CSV), `adds/` (GeoJSON + layer JSON), `bts/`, `traffic/` (enplanement xlsx and csv, NPIAS xlsx/pdf, OurAirports csv), `misc/` probes, `out/` (the three tested parquet outputs).

### 7.2 Facts that could not be established
- NASR coordinate datum (not stated in layout); ADDS `MIL_CODE` meanings; ADDS `LIGHTINTNS` and `COMP_CODE` expansions; ADDS Runways polygon construction; why `PBI`, `8A0`, `2V5`, `U42` are missing; why NTAD Runways has 11 fewer rows than two-end runways; NPIAS role criteria (Appendix C not read); whether the NTAD Runway Ends DOI exists; full ADDS disclaimer text (the WebFetch result was truncated); TranStats automated download (not attempted).

### 7.3 Scripts used for [D] figures
Profile queries are given in 1.6 and 5; remaining scripts are in `/tmp/us_scripts/` (not in repo): `profile.py`, `profile2.py`, `profile3.py`, `adds.py` (ADDS vs NASR join: `ap.IDENT = base.ARPT_ID`, coordinate and elevation tolerance checks, `st_npoints(geom)` on runways), `joins.py`/`joins2.py` (NPIAS, enplanement, T-100, OurAirports joins), `stats.py` (runway length ratio via haversine `2*6371008.8*asin(sqrt(sin((la2-la1)/2)^2+cos(la1)*cos(la2)*sin((lo2-lo1)/2)^2))/0.3048`), `cyc.py` (cycle diff), `chk.py` (DMS vs decimal check).
