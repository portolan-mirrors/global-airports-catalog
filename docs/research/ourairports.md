# OurAirports — source dossier

Researched and profiled 2026-12-02. Scratch downloads and profiling output live in `sources/ourairports/` (gitignored).

**Provenance tags used on every fact**

- **[A]** attested: quoted or paraphrased from an OurAirports page, with its URL.
- **[R]** researched: from another cited page, with its URL.
- **[D]** derived: computed by me from the downloaded data. The exact SQL is shown or referenced.

**Caveat on how OurAirports pages were read.** `curl` to `ourairports.com` fails TLS verification in this sandbox ("unable to get local issuer certificate", even with the proxy CA bundle). I did not disable verification. All `ourairports.com` pages were read through the WebFetch tool, which returns a model-summarised rendering. Tables and short quotes below are as that tool returned them. Anything marked "verbatim" should be re-checked in a browser before it goes into published metadata. The GitHub mirror and the CSVs were fetched directly with curl and are exact.

---

## 1. What OurAirports is

- [A] Founded and run by David Megginson. About page: "This site was created by David Megginson, a private pilot and frequent airline passenger." https://ourairports.com/about.html
- [A] History: the site started in 2007 to fill the gap left when public access to the DAFIF service was shut down in 2006. Volunteers create and maintain records for "more than 40,000 airports" (the current figure is 86,416 rows, see section 3). https://ourairports.com/about.html
- [A] Anyone can sign in (free account) and edit airports. Edits "will appear in the next daily data dump to GitHub". https://github.com/davidmegginson/ourairports-data
- [A] Things a normal user cannot do directly: change an airport's internal ident, merge duplicates, delete airports. For these, file a problem report with the button above the satellite view on each airport page. https://github.com/davidmegginson/ourairports-data
- [R] Problem reports are public and listed at https://ourairports.com/problem-reports.html. The categories seen there are: "Wrong airport information (name, codes, frequencies, runways, etc)", "Wrong airport location", "Closed airport", "Duplicate airport", "Non-existent/spam airport", "Other". The page I fetched showed 50 open reports. I could not confirm that this was the complete listing.
- [A] The About page does not give a contact address. The only stated feedback channel is the in-site problem-report button and the comment/edit system.

## 2. License, attribution, cadence, upstream credits

### License and terms

- [A] Verbatim, https://ourairports.com/data/: "All data is released to the Public Domain, and comes with no guarantee of accuracy or fitness for use."
- [A] Attribution, same page: "We'd love you to give us credit, like we give credit to our sources, but you're not required to."
- [A] About page: the airport data is "all in the Public Domain (no permission required)". https://ourairports.com/about.html
- [R] The GitHub repository carries a `LICENSE` file that is the Unlicense ("This is free and unencumbered software released into the public domain..."). I fetched it from https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/LICENSE. The README itself states no licence; its only licence signal is the `LICENSE` file.
- [R] Third-party redistributors vary. HDX lists the Honduras set as "Public Domain" (https://data.humdata.org/dataset/ourairports-hnd) but the Dominican Republic set as "Creative Commons Attribution for Intergovernmental Organisations" (https://data.humdata.org/dataset/ourairports-dom). The upstream statement is public domain; treat HDX licence labels as HDX's own. See section 6.
- Suggested credit line for this catalog (my wording, not attested text): "Airport data from OurAirports (ourairports.com), David Megginson and contributors, public domain."

### Update cadence and distribution

- [A] "we update every night" and "the download files are stored on GitHub, in the repository davidmegginson/ourairports-data. The old download links redirect to there." https://ourairports.com/data/
- [A] README: "OurAirports generates the files every day, but GitHub updates the date only when the contents have changed." Rarely changing files such as `countries.csv` can therefore show old dates. https://github.com/davidmegginson/ourairports-data
- [A] README: "Please do not create pull requests." They would be overwritten by the next dump. https://github.com/davidmegginson/ourairports-data
- [A] Stable download URLs I used (GitHub Pages): `https://davidmegginson.github.io/ourairports-data/<file>.csv`
- [A] Files listed on the data page: `airports.csv`, `airport-frequencies.csv`, `airport-comments.csv`, `runways.csv`, `navaids.csv`, `countries.csv`, `regions.csv`. The data page also mentions RSS feeds, HXL downloads and KML files. https://ourairports.com/data/
- [A] The CSVs use UTF-8; Excel needs a text-import workaround. https://ourairports.com/data/
- [D] I did not download `airport-comments.csv` (not in scope; free-text member comments).
- [D] The CSVs carry no version, timestamp or per-row last-modified column (see "Timestamps" in section 3). Snapshot identity must come from the download date and file hash. SHA-256 of the files fetched 2026-12-02 (`sha256sum sources/ourairports/*.csv`):
  - airports.csv `8668bf30...e684e67`
  - runways.csv `7ee78080...a2a2`
  - airport-frequencies.csv `8dfac384...f7d`
  - navaids.csv `d7292380...318f`
  - countries.csv `2a9dbee6...c521c639`
  - regions.csv `9220d658...b1318b`
  - Full hashes are in the shell output used to build this doc; recompute with `sha256sum`.
- [D] Sizes on 2026-12-02 differ slightly from the sizes on the data page (for example airports.csv 12,767,386 bytes here vs 12,667,250 shown on the page), which is consistent with nightly changes.
- [R] GitHub API and commit feed were not reachable from this session (HTTP 403 for `api.github.com` and the `.atom` feed), so I have no commit-history cadence evidence beyond the README statement.

### Stated upstream sources (credits)

[A] https://ourairports.com/about.html credits, paraphrased:

- The US government, for "free airport and aviation weather data through the FAA".
- Wikipedia authors, for geographical and aeronautical lists.
- Geonames, for permission to run batch geolocation queries.
- George Plews, for a list of Canadian airports and seaplane bases.
- Raul Robledo, for information on Brazilian airports.
- The Kwik Navigation Flight Planner, for Australian airport information.
- OpenStreetMap and Esri, for map tiles.
- Avionio and Meteomatics, for embeddable arrival/departure and weather content.
- The United Nations Office for the Coordination of Humanitarian Affairs, which uses OurAirports data in its crisis data service.

Implication: there is no single authoritative upstream. Records are a community blend of government data (notably FAA/US), Wikipedia, country lists, and volunteer edits. Per-field provenance is not published in the CSVs.

---

## 3. Data dictionary (official), column by column

Source for all column meanings below: https://ourairports.com/help/data-dictionary.html [A], read via WebFetch summary. Columns appear in the order of the CSV headers. "Observed type" is DuckDB 1.5.6 inference on the downloaded file [D] with `sample_size=-1`, except where I overrode it (noted).

General statements [A]: all files are UTF-8 CSV. Elevations are in feet, not metres. The page itself notes the inconsistency that airports use "yes"/"no" while runways use 1/0.

### 3.1 airports.csv (19 columns, 86,416 rows) [D]

| # | Column | Official meaning [A] | Observed type [D] |
|---|---|---|---|
| 1 | `id` | Internal OurAirports integer id. "This will stay persistent, even if the airport code changes." | BIGINT, unique |
| 2 | `ident` | "The text identifier used in the OurAirports URL." It is the ICAO code if one exists. Otherwise it is a local airport code if that does not conflict with another airport. If neither is available, it is an internally generated code: ISO2 country code, a dash, and a four-digit number. | VARCHAR, unique |
| 3 | `type` | Airport category. The dictionary lists the allowed values as `balloonport`, `closed_airport`, `heliport`, `large_airport`, `medium_airport`, `seaplane_base`, `small_airport`, and refers to the map legend for definitions. | VARCHAR. **The data uses `closed`, not `closed_airport`** (see below). |
| 4 | `name` | Official airport name, typically including words like "Airport" or "Airstrip". | VARCHAR, never empty |
| 5 | `latitude_deg` | Decimal degrees, positive north. | DOUBLE |
| 6 | `longitude_deg` | Decimal degrees, positive east. | DOUBLE |
| 7 | `elevation_ft` | "The airport elevation MSL in feet (not metres)." | BIGINT, nullable |
| 8 | `continent` | Two-letter continent where the airport is mainly located: AF, AN, AS, EU, NA, OC, SA. | VARCHAR. The string `NA` (North America) must not be parsed as null. |
| 9 | `iso_country` | ISO 3166-1 alpha-2 country code. Some unofficial codes such as XK (Kosovo) are used. Refers to `countries.csv.code`. | VARCHAR |
| 10 | `iso_region` | Country code, hyphen, subdivision code. OurAirports prefers ISO 3166-2 and sometimes uses custom codes. See `regions.csv`. | VARCHAR |
| 11 | `municipality` | Main municipality the airport serves, when known. May differ from the municipality where it sits. | VARCHAR, nullable |
| 12 | `scheduled_service` | `yes` if the airport "currently has scheduled airline service", `no` otherwise. | Raw strings `yes`/`no`. DuckDB auto-detects BOOLEAN; I forced VARCHAR. |
| 13 | `icao_code` | The four-letter ICAO code, if it has one. | VARCHAR, nullable |
| 14 | `iata_code` | The three-letter IATA code, if it has one. | VARCHAR, nullable |
| 15 | `gps_code` | The code aviation GPS databases typically use. Matches `icao_code` when one exists; "not guaranteed to be globally unique". | VARCHAR, nullable |
| 16 | `local_code` | Local country code, used only when it differs from `gps_code`, `icao_code` and `iata_code`. Mainly applies to US airports. | VARCHAR, nullable |
| 17 | `home_link` | URL of the airport's official website. | VARCHAR, nullable |
| 18 | `wikipedia_link` | URL of the airport's Wikipedia page. | VARCHAR, nullable |
| 19 | `keywords` | Comma-separated extra search terms: former names, alternate codes, other-language names, nearby tourist destinations. | VARCHAR, nullable |

Notes on the code columns:

- [D] The header order in the CSV is `... scheduled_service, icao_code, iata_code, gps_code, local_code ...`. The dictionary page lists `gps_code` before `icao_code`. Use header names, never positions.
- [D] The `type` value for closed airports is the string `closed` in all 13,706 rows. The dictionary says `closed_airport`. `select type, count(*) from airports group by 1` returns no row with `closed_airport`. Do not filter on `closed_airport`.
- [D] `ident` equals `icao_code` for 9,906 of 10,756 rows that have an ICAO code. For 850 rows it differs. 41,316 idents match the generated pattern `^[A-Z]{2}-[0-9]{4}$`. SQL:
  ```sql
  select count(*) filter(where icao_code is not null and ident=icao_code) ident_eq_icao,
         count(*) filter(where icao_code is not null and ident<>icao_code) ident_ne_icao,
         count(*) filter(where regexp_matches(ident,'^[A-Z]{2}-[0-9]{4}$')) generated_ident
  from airports
  ```
  Since `ident` is not always the ICAO code, treat `ident` as the OurAirports key and `icao_code` as the real ICAO code. Why the 850 differ is not documented. The dictionary rule would suggest a conflict or later assignment, but that is my inference; I did not verify it.
- [D] `icao_code` and `iata_code` always match `^[A-Z]{4}$` and `^[A-Z]{3}$` when present (0 violations). No duplicate `icao_code`, `iata_code` or `gps_code` values exist in this snapshot.
- [D] 17 rows have `icao_code <> gps_code` and 109 have an ICAO code but no GPS code, so "gps_code matches icao_code" is not fully true in the data.
- [D] `type = 'closed'` rows have zero `icao_code`, `iata_code` and `gps_code` values (see table in 3.2.3).

Type definitions. [A] from the OurAirports help page https://www.ourairports.com/help/ (the map legend text, via WebFetch; the tool returned these quotes):

| `type` | Definition |
|---|---|
| `large_airport` | "Land airport with scheduled major airline service with millions of passengers/year, or major military base)." (The stray `)` is in the source text as returned.) |
| `medium_airport` | "Land airport with scheduled regional airline service, or regular general aviation or military traffic." |
| `small_airport` | "Land airport with little or no scheduled service, light general aviation traffic." |
| `heliport` | "Helicopter pad(s) with no runways available for fixed-wing aircraft." |
| `seaplane_base` | "Docking/fueling area for seaplanes, with no facilities for land aircraft." |
| `closed` | "Any type of airport that's no longer operational." |
| `balloonport` | **No definition found** on any page I could read. Not in the legend text returned. Meaning is only implied by the name. |

These are descriptive, not numeric thresholds. OurAirports does not publish a passenger or traffic cutoff. [D] The data is consistent with a mix of human judgement and scheduled-service flags: 21 `large_airport` rows have `scheduled_service='no'` (for example LFPB Paris-Le Bourget, LTBA Istanbul Atatürk, UKBB Boryspil), and 1,991 `medium_airport` rows have `no`.

### 3.2 runways.csv (20 columns, 49,928 rows) [D]

Official meanings [A], https://ourairports.com/help/data-dictionary.html. One row per landing surface: runway, helipad or waterway.

| Column | Official meaning | Observed type [D] |
|---|---|---|
| `id` | Internal integer id, persistent even if runway numbering changes. | BIGINT |
| `airport_ref` | Integer foreign key to `airports.id`. | BIGINT |
| `airport_ident` | String foreign key to `airports.ident`; the page describes it as the better alternative. | VARCHAR |
| `length_ft` | Full surface length in feet, including displaced thresholds and overrun areas. | BIGINT |
| `width_ft` | Surface width in feet. | BIGINT |
| `surface` | Surface type code. "Not yet a controlled vocabulary." Examples given: ASP, TURF, CON, GRS, GRE, WATER, UNK. No meanings given. | VARCHAR, free text |
| `lighted` | 1 if lit at night, 0 otherwise. | BIGINT 0/1 |
| `closed` | 1 if currently closed, 0 otherwise. | BIGINT 0/1 |
| `le_ident` | Identifier of the low-numbered end. | VARCHAR |
| `le_latitude_deg` | Latitude of the low-numbered end's centre, if available. | DOUBLE |
| `le_longitude_deg` | Longitude of the low-numbered end's centre, if available. | DOUBLE |
| `le_elevation_ft` | Elevation above MSL of that end, in feet. | BIGINT |
| `le_heading_degT` | Heading of that end in degrees true (not magnetic). | DOUBLE |
| `le_displaced_threshold_ft` | Length of any displaced threshold at that end, in feet. | BIGINT |
| `he_ident` | Identifier of the high-numbered end. | VARCHAR |
| `he_latitude_deg` | Latitude of the high-numbered end's centre. | DOUBLE |
| `he_longitude_deg` | Longitude of the high-numbered end's centre. | DOUBLE |
| `he_elevation_ft` | Elevation above MSL of that end. | BIGINT |
| `he_heading_degT` | Heading of that end in degrees true. | DOUBLE |
| `he_displaced_threshold_ft` | Displaced threshold length at that end. | BIGINT |

`le_*` fields describe the low-numbered end only; `he_*` fields the high-numbered end only [A].

Observed behaviour [D]:

- Surface is free text with 669 distinct raw strings (570 after `upper(trim())`). Top 30 raw values are in section 3.3.
- Helipad rows exist in `runways.csv`: `le_ident` is `H1` on 6,812 rows, and similar `H*` idents are common. The dictionary says the table covers "runway, helipad or waterway" [A].
- 1,214 rows have a null `surface`.
- `closed=1` occurs on 224 runways of airports whose `type='closed'` and on 861 runways of airports that are not typed `closed`. A closed runway can therefore sit on an open airport.

### 3.3 airport-frequencies.csv (6 columns, 30,403 rows) [D]

Official meanings [A], https://ourairports.com/help/data-dictionary.html:

| Column | Official meaning | Observed type [D] |
|---|---|---|
| `id` | Internal integer id, persistent even if frequency or description changes. | BIGINT |
| `airport_ref` | Integer foreign key to `airports.id`. | BIGINT |
| `airport_ident` | String foreign key to `airports.ident`. | VARCHAR |
| `type` | Frequency type code. "Not yet a controlled vocabulary." Examples given: TWR, ATF/CTAF, GND, RMP, ATIS, RCO, ARR, DEP, UNICOM, RDO. | VARCHAR, free text |
| `description` | Usually how a pilot would open a call on that frequency. | VARCHAR, nullable |
| `frequency_mhz` | Voice frequency in megahertz. The same frequency may appear more than once for an airport, serving different functions. | DOUBLE |

### 3.4 navaids.csv (20 columns, 11,008 rows) [D]

**The official data dictionary does not document `navaids.csv`'s columns.** The dictionary page only mentions the file in passing, and https://ourairports.com/data/ points to a "data dictionary and map legend (for airport and navaid types)" but the text I could read contains no navaid column table or type legend. Everything below is therefore **observed (derived), not attested**. I give column names exactly as in the header and what the data shows; I do not assert meanings that no page states.

[A] https://ourairports.com/data/ describes the file only as "listing worldwide radio navigation aids".
[R] A 2016 Wolfram Data Repository copy ("Global Air Navigation Aids", doi 10.24097/wolfram.25139.data, originator David Megginson, source OurAirports) shows 23 columns and 11,119 rows at that time, versus 20 columns and 11,008 rows now. The schema has changed over time; pin the header in ingestion. https://datarepository.wolframcloud.com/resources/OurAirports-Navigation-Aids

| Column | Observed type [D] | Non-null of 11,008 [D] | Observation [D] |
|---|---|---|---|
| `id` | BIGINT | 11,008 | Unique integer id. |
| `filename` | VARCHAR | 11,008 | Looks like `Williams_Harbour_NDB_CA`. 657 duplicate values. Meaning undocumented. |
| `ident` | VARCHAR | 11,008 | Navaid identifier (Morse-style code such as `1A`). **Not unique**: 4,986 more rows than distinct values. |
| `name` | VARCHAR | 11,008 | Name. |
| `type` | VARCHAR | 11,008 | 7 values, see below. |
| `frequency_khz` | BIGINT | 11,008 | NDB max 1,290; VOR/DME/TACAN in 108,000 to 135,500 (so kilohertz by name and range). 4 rows have `-1` (3 NDB, 1 VOR). 1 VOR-DME has 11,495 (outside the VOR band, probably a typo; inference). |
| `latitude_deg`, `longitude_deg` | DOUBLE | 11,008 | None null, none out of range, none at 0,0. Many have long float precision (for example `52.55889892578125`). |
| `elevation_ft` | BIGINT | 7,165 | Nullable. Unit by column name: feet. |
| `iso_country` | VARCHAR | 11,008 | All values join to `countries.code`. |
| `dme_frequency_khz` | BIGINT | 4,081 | |
| `dme_channel` | VARCHAR | 4,084 | |
| `dme_latitude_deg`, `dme_longitude_deg` | DOUBLE | 225 | Present only when the DME is separately located (inference from sparse fill). |
| `dme_elevation_ft` | BIGINT | (see profile) | |
| `slaved_variation_deg` | DOUBLE | 3,205 | Meaning undocumented. |
| `magnetic_variation_deg` | DOUBLE | 11,000 | Meaning undocumented beyond the name. |
| `usageType` | VARCHAR | 10,981 | Values BOTH, TERMINAL, LO, RNAV, HI plus null. Meaning undocumented by OurAirports. Note the camel-case column name. |
| `power` | VARCHAR | 10,981 | Values HIGH, LOW, MEDIUM, UNKNOWN plus null. Meaning undocumented. |
| `associated_airport` | VARCHAR | 7,375 | All 7,375 non-null values equal an `airports.ident` (join key). |

Navaid `type` counts [D]: NDB 6,609; VOR-DME 2,601; VORTAC 744; TACAN 442; VOR 308; DME 167; NDB-DME 137. Their expansions (NDB = non-directional beacon etc.) are standard aviation terms, not OurAirports statements.

### 3.5 countries.csv (6 columns, 249 rows) [D]

[A] https://ourairports.com/help/data-dictionary.html: one row per country or country-like entity.

| Column | Meaning [A] |
|---|---|
| `id` | Internal integer id, persistent even if the name or code changes. |
| `code` | Two-character ISO 3166-1 alpha-2 code, with some unofficial codes such as XK. Referenced by `iso_country` in other files. |
| `name` | Common English-language name. |
| `continent` | Continent code (same allowed values as airports). |
| `wikipedia_link` | Link to the country's Wikipedia article. |
| `keywords` | Comma-separated search terms, including name variations. |

[D] 2 countries have no airport rows. Country counts by continent: AF 60, AS 55, EU 50, NA 41, OC 27, SA 14, AN 2.

### 3.6 regions.csv (8 columns, 3,987 rows) [D]

[A] one row per high-level administrative subdivision.

| Column | Meaning [A] |
|---|---|
| `id` | Internal integer id, persistent even if the region code changes. |
| `code` | `local_code` prefixed with the country code, a globally unique identifier. `airports.iso_region` joins here. |
| `local_code` | Local subdivision code, usually ISO 3166-2. Includes pseudo code `U-A` for airports not assigned to a region. |
| `name` | Common English-language name of the subdivision. |
| `continent` | Continent code. |
| `iso_country` | ISO 3166-1 alpha-2 code of the containing country. |
| `wikipedia_link` | Link to the region's Wikipedia article. |
| `keywords` | Comma-separated search terms, may include former and local-language names. |

[D] Parsing trap: `local_code` is unquoted in the CSV (for example `AD-02,02`). Default type inference turns `02` into the integer 2. Force VARCHAR (I used `types={'local_code':'VARCHAR'}`). `U-A` appears 249 times, one per country. 460 airports have an `iso_region` ending in `-U-A`. 269 regions have no `wikipedia_link`. 3,019 of 3,987 regions have at least one airport.

### 3.7 Relationships [A] and verified [D]

| Join | Result [D] |
|---|---|
| `airports.iso_country` to `countries.code` | 0 orphans |
| `airports.iso_region` to `regions.code` | 0 orphans |
| `navaids.iso_country` to `countries.code` | 0 orphans |
| `regions.iso_country` to `countries.code` | 0 orphans |
| `runways.airport_ref` to `airports.id` | 0 orphans; `airport_ident` matches `airports.ident` on every row |
| `airport-frequencies.airport_ref` to `airports.id` | 0 orphans |
| `navaids.associated_airport` to `airports.ident` | 7,375 of 7,375 non-null match |

Timestamps: [D] none of the six files has a column whose name contains `updat` or `modif` (`select count(*) from (describe airports) where lower(column_name) like '%updat%' or lower(column_name) like '%modif%'` returns 0). **There is no per-row last-updated column in this release.** If a `last_updated` distribution is wanted, it cannot be computed from these files.

---

## 4. Profile of the 2026-12-02 snapshot [D]

All SQL runs in DuckDB 1.5.6 via `scripts/profile.py` and `scripts/profile2.py` in `sources/ourairports/scripts/` (run with `/home/claude/.venv/bin/python -I scripts/profile.py $PWD`). Full output with every query: `sources/ourairports/profile_out.md` and `profile2_out.md`. Tables were loaded as:

```sql
create table airports  as select * from read_csv('airports.csv', header=true, sample_size=-1, types={'scheduled_service':'VARCHAR'});
create table runways   as select * from read_csv('runways.csv', header=true, sample_size=-1);
create table freq      as select * from read_csv('airport-frequencies.csv', header=true, sample_size=-1);
create table navaids   as select * from read_csv('navaids.csv', header=true, sample_size=-1);
create table countries as select * from read_csv('countries.csv', header=true, sample_size=-1);
create table regions   as select * from read_csv('regions.csv', header=true, sample_size=-1, types={'local_code':'VARCHAR'});
```

### 4.1 Row counts

| Table | Rows |
|---|---|
| airports | 86,416 |
| runways | 49,928 |
| airport-frequencies | 30,403 |
| navaids | 11,008 |
| countries | 249 |
| regions | 3,987 |

(`wc -l` gives one more line than rows because of the header.)

### 4.2 Airports by type

```sql
select type, count(*) n, round(100.0*count(*)/sum(count(*)) over(),2) pct from airports group by 1 order by 2 desc
```

| type | n | % |
|---|---|---|
| small_airport | 42,792 | 49.52 |
| heliport | 23,302 | 26.96 |
| closed | 13,706 | 15.86 |
| medium_airport | 4,106 | 4.75 |
| seaplane_base | 1,274 | 1.47 |
| large_airport | 1,174 | 1.36 |
| balloonport | 62 | 0.07 |

Closed rows: 13,706 (`select count(*) from airports where type='closed'`). Open (non-closed) rows: 72,710.

### 4.3 By continent, and type by continent

```sql
select continent, count(*) n from airports group by 1 order by 2 desc
select continent, type, count(*) n from airports group by all order by 1,3 desc
```

| continent | n |
|---|---|
| NA | 39,862 |
| AS | 12,852 |
| EU | 12,650 |
| SA | 12,498 |
| AF | 4,257 |
| OC | 4,251 |
| AN | 46 |

No null continents. The full continent by type table is in `profile_out.md`. Examples: Asia has 6,969 heliports against 2,887 small airports; North America has 1,152 of the world's 1,274 seaplane bases and 9,280 of the 13,706 closed rows.

Top countries by airport count: US 32,729; BR 8,144; JP 3,748; CA 3,369; AU 2,795; MX 2,696; RU 1,852; FR 1,789; GB 1,615; DE 1,435.

Continent versus country continent: 896 airports have an `airports.continent` different from `countries.continent` for their country (RU: 646 airports typed AS where the country is EU; US: 125 typed OC; TR 36; ES 28 typed AF; EG 26; others). SQL:
```sql
select a.iso_country, a.continent airport_continent, c.continent country_continent, count(*) n
from airports a join countries c on c.code=a.iso_country where a.continent<>c.continent group by all order by 4 desc
```
This looks like a deliberate "mainly located" rule (Siberia, Hawaii, Canary Islands), consistent with the dictionary's "where the airport is mainly located" [A], but I did not confirm intent. Use `airports.continent` for the airport's own location.

### 4.4 Code coverage, scheduled service, elevation

```sql
select count(*) n,
 round(100.0*count(icao_code)/count(*),2) pct_icao, round(100.0*count(iata_code)/count(*),2) pct_iata,
 round(100.0*count(gps_code)/count(*),2) pct_gps, round(100.0*count(local_code)/count(*),2) pct_local,
 round(100.0*count(*) filter(where scheduled_service='yes')/count(*),2) pct_sched_yes,
 round(100.0*count(elevation_ft)/count(*),2) pct_elev_present,
 round(100.0*count(*) filter(where elevation_ft is null)/count(*),2) pct_elev_null
from airports
```

| Measure | Count | % of 86,416 |
|---|---|---|
| `icao_code` present | 10,756 | 12.45 |
| `iata_code` present | 9,054 | 10.48 |
| `gps_code` present | 44,471 | 51.46 |
| `local_code` present | 36,187 | 41.88 |
| `scheduled_service = 'yes'` | 4,337 | 5.02 |
| `elevation_ft` null | 14,973 | 17.33 |
| `municipality` present | | 94.47 |
| `home_link` present | | 5.53 |
| `wikipedia_link` present | | 19.41 |
| `keywords` present | | 25.43 |

Codes and service by type:

| type | n | iata | icao | gps | sched yes | elev null (%) |
|---|---|---|---|---|---|---|
| small_airport | 42,792 | 4,229 | 5,561 | 27,871 | 866 | 4,853 (11.3) |
| heliport | 23,302 | 101 | 422 | 10,555 | 105 | 6,672 (28.6) |
| closed | 13,706 | 0 | 0 | 0 | 9 | 2,959 (21.6) |
| medium_airport | 4,106 | 3,400 | 3,583 | 3,864 | 2,115 | 154 (3.8) |
| seaplane_base | 1,274 | 153 | 18 | 993 | 89 | 314 (24.6) |
| large_airport | 1,174 | 1,171 | 1,172 | 1,171 | 1,153 | 6 (0.5) |
| balloonport | 62 | 0 | 0 | 17 | 0 | 15 (24.2) |

(`select type, count(*) n, count(iata_code), count(icao_code), count(gps_code) ... group by 1`, plus the `scheduled_service` and elevation-null queries in `profile_out.md`.)

Further facts:

- `scheduled_service` raw values are exactly `yes` (4,337) and `no` (82,079); no nulls.
- 4,921 airports have an `iata_code` but `scheduled_service='no'`; 204 have `scheduled_service='yes'` and no `iata_code`. An IATA code does not imply current service.
- 9 closed rows still have `scheduled_service='yes'` (for example `KR-1115` Andong Airfield, `UT1H` Balkanabat Airport). Treat `closed` as dominant.
- Elevation range -1,266 ft (`LLMZ` Bar Yehuda Airfield, IL) to 17,372 ft (`NP-0007` Mount Everest Base Camp Heliport); median 728 ft; 125 rows are exactly 0. Bins: null 14,973; below 0: 105; 0-499: 28,328; 500-1,999: 28,452; 2,000-4,999: 11,149; 5,000-9,999: 3,241; 10,000 and above: 168.

### 4.5 Invalid coordinates and duplicates

```sql
select count(*) filter(where latitude_deg is null or longitude_deg is null) null_coord,
 count(*) filter(where latitude_deg not between -90 and 90 or longitude_deg not between -180 and 180) out_of_range,
 count(*) filter(where latitude_deg=0 and longitude_deg=0) zero_zero,
 count(*) filter(where latitude_deg=0 or longitude_deg=0) either_zero from airports
```
Result: 0, 0, 0, 0 for airports. Navaids: 0 null, 0 out of range, 0 at (0,0). Runway end coordinates: 0 out of range, 0 at (0,0).

- Duplicate `id`: 0. Duplicate `ident`: 0. Duplicate `icao_code`, `iata_code`, `gps_code`: 0.
- Duplicate coordinates at 5 decimals: 77 groups covering 219 rows (`group by round(latitude_deg,5), round(longitude_deg,5) having count(*)>1`). The largest are placeholder clusters: 48 Korean rows (`KR-0234` to `KR-0283`) at 37.54035, 129.11525; 16 at 38.24744, 127.87121. Several others are likely true duplicates (for example `CA-1291` and `CYEG` at the same point in Edmonton). Plan a dedupe flag, not a delete.
- Positional precision: 84,554 of 86,416 latitudes have 4 or more decimal places, so most points are precise to roughly 10 m or better. (`length(split_part(cast(latitude_deg as varchar),'.',2))>=4`). This says nothing about accuracy.
- Whether coordinates are airport reference points, field centres or something else is not stated in the dictionary beyond "latitude/longitude in decimal degrees".

### 4.6 Runways

```sql
-- counts and coverage
select count(*) n,
 count(*) filter(where le_latitude_deg is not null and le_longitude_deg is not null
                 and he_latitude_deg is not null and he_longitude_deg is not null) both_ends,
 count(*) filter(where (le_latitude_deg is null) <> (he_latitude_deg is null)) exactly_one_end,
 round(100.0*count(*) filter(where le_latitude_deg is not null and he_latitude_deg is not null)/count(*),2) pct_both
from runways
```

| Measure | Value |
|---|---|
| Runway rows | 49,928 |
| Airports with at least one runway row | 42,476 of 86,416 |
| Rows with both end coordinates (drawable as lines) | **18,690 (37.46%)** |
| Rows with exactly one end | 134 |
| Airports with at least one drawable runway | 14,214 |
| Degenerate lines (both ends identical) | 17 |
| Runways per airport (airports with any) | 1: 36,734; 2: 4,496; 3: 946; 4: 205; max 11 |

`select count(distinct airport_ref) from runways where le_latitude_deg is not null and he_latitude_deg is not null` gives 14,214.

Runway lines versus stated length (derived, haversine on a sphere with R=6,371,008.8 m converted to feet; full SQL in `profile_out.md`): of 18,621 drawable rows with `length_ft>0`, median ratio computed length / `length_ft` is 1.0, 18,263 are within 20%, and 62 differ by more than a factor of 2 (ratio > 2 or < 0.5). Those 62 are likely bad end coordinates or bad lengths; flag rather than drop.

Runway rows by airport type, with the number of airports of that type that have any runway row (`runways per type` in `profile_out.md`): large_airport 1,946 rows over 1,172 airports; medium_airport 5,650 over 3,868; small_airport 29,315 over 25,457; heliport 7,902 over 7,495; seaplane_base 759 over 605; closed 4,340 over 3,864; balloonport 16 over 15.

Other runway columns: `length_ft` null on 366 rows (and 6 rows are 0), min 0, median 2,625, max 30,000 (5 rows above 20,000). Length bins: under 1,000: 9,471; 1,000-2,999: 18,510; 3,000-4,999: 12,406; 5,000-7,999: 5,444; 8,000-10,999: 2,774; 11,000 and above: 957. `width_ft` non-null 46,800. Heading columns: `le_heading_degT` 15,160 non-null, `he_heading_degT` 16,922. `lighted`/`closed` combinations (0,0): 36,634; (1,0): 12,209; (0,1): 891; (1,1): 194.

#### Surface: top 30 raw values (free text)

```sql
select surface, count(*) n from runways group by 1 order by 2 desc limit 30
```

The top 30 raw values, ordered by count, are: ASP 11,405; TURF 7,591; CON 3,703; CONC 3,105; GRS 2,727; ASPH 1,697; GRE 1,538; Turf 1,351; null 1,214; GVL 1,105; TURF-G 1,019; Earth 690; WATER 675; ASPH-G 620; Grass 562; TURF-F 524; UNK 483; DIRT 476; G 472; X 416; grass 376; N 351; PEM 343; GRASS 342; "ASPH/ CONC" 333; GRVL 325; GRAVEL 285; Asphalt 274; CONC-G 239; ASPH-F 238.

Findings: 669 distinct raw strings; 570 after `upper(trim())`; mixed case ("Turf", "TURF", "turf"), mixed languages ("Piçarra" 119 rows), multi-surface combinations ("ASPH-TURF", "CON/GRS"), and condition suffixes such as `-G`, `-F`, `-P`, `-E` whose meaning OurAirports does not document (do not interpret them).

**Surface codes are not defined by OurAirports.** The dictionary lists ASP, TURF, CON, GRS, GRE, WATER, UNK as examples but gives no meanings and says the field is "not yet a controlled vocabulary" [A]. I searched for an OurAirports code list and found none. Everything about `ASP`, `CON`, `GRE`, `PEM`, `G`, `X`, `N` etc. below is therefore inference, flagged as such.

### 4.7 Frequencies

```sql
select type, count(*) n from freq group by 1 order by 2 desc
```
Rows 30,403 at 11,227 airports; median 2 per airport, max 31. 574 distinct `type` strings, with case variants ("Info" 190 vs "INFO" 562; "Radio" 73 vs "RADIO" 121; "Tower" 32 vs "TWR" 3,435). 1,114 rows have a null `description`. Top values: TWR 3,435; CTAF 3,260; UNIC 2,938; MISC 2,192; APP 1,864; A/D 1,724; GND 1,653; ATIS 1,588; RDO 1,559; CNTR 1,211; AFIS 1,063; AWOS 1,010; CLD 744; INFO 562; ASOS 515; FSS 513; A/G 490; DEP 348; OPS 317; ATF 306; PMSV 229; Info 190; RCO 181; ACC 157; RDR 144; POST 122; RADIO 121; PTD 112; ARR 90; Radio 73.

Only the dictionary's example codes (TWR, ATF/CTAF, GND, RMP, ATIS, RCO, ARR, DEP, UNICOM, RDO) are attested as examples [A]; their expansions are standard aviation usage but OurAirports does not define the list. Note `UNIC` (2,938) and `UNICOM` (42) both occur, and `ATF/CTAF` as written in the dictionary does not appear as a value in the top list (`CTAF` 3,260 and `ATF` 306 do). Treat `type` as raw text.

`frequency_mhz`: min 0.0, max 1,795.5, median 122.8; 8 rows are 0 or negative; 1,115 rows are below 108 MHz and 789 above 137 MHz, so not all entries are VHF voice-band (the dictionary says "voice frequency in megahertz" [A]; values outside the 108-137 MHz band are either non-voice, other bands, or errors, which I did not investigate).

### 4.8 Navaids

```sql
select type, count(*) from navaids group by 1 order by 2 desc
select usageType, count(*) from navaids group by 1 order by 2 desc
select power, count(*) from navaids group by 1 order by 2 desc
```

| type | n | | usageType | n | | power | n |
|---|---|---|---|---|---|---|---|
| NDB | 6,609 | | BOTH | 6,318 | | HIGH | 3,889 |
| VOR-DME | 2,601 | | TERMINAL | 2,578 | | LOW | 3,627 |
| VORTAC | 744 | | LO | 1,866 | | MEDIUM | 3,461 |
| TACAN | 442 | | RNAV | 176 | | (null) | 27 |
| VOR | 308 | | HI | 43 | | UNKNOWN | 4 |
| DME | 167 | | (null) | 27 | | | |
| NDB-DME | 137 | | | | | | |

Top countries: US 2,804; CA 622; RU 460; AU 374; BR 323; CN 277; DE 225; JP 219; ID 216; FR 182. 7,375 navaids (67%) have an `associated_airport`. `ident` alone is not unique; uniqueness holds for `(ident, iso_country, type, round(latitude_deg,3), round(longitude_deg,3))` (0 duplicates), so use `id` as the key.

### 4.9 Airports versus closed runways, generated idents

- Generated-pattern idents (`^[A-Z]{2}-[0-9]{4}$`): 41,316 overall, including small_airport 16,267; heliport 14,209; closed 10,258; and 12 `large_airport` rows. These idents are not stable public codes; the stable key is `id`.
- 13,706 closed rows carry no ICAO/IATA/GPS code at all. 15 airport names mention "closed" in text, so `type` is the reliable flag.

---

## 5. Known quality issues, discussion, papers

All quality items below are [D] unless a URL is given.

1. `type` value for closed airports is `closed`, not `closed_airport` as the dictionary says (section 3.1).
2. `balloonport` has no published definition.
3. `surface` and frequency `type` are free text with hundreds of variants (sections 4.6, 4.7).
4. Navaid columns are undocumented; `ident` is not unique; 4 rows with `frequency_khz=-1`; the schema has changed since 2016 [R] (Wolfram copy had 23 columns).
5. Only 37.46% of runway rows have both end coordinates; many airports have no runway rows (42,476 of 86,416 airports have any).
6. 17 runways have identical end points; 62 drawable runways differ from stated length by more than 2x.
7. 896 airports have a continent different from their country's continent (probably intentional, undocumented).
8. 77 coordinate clusters shared by 219 rows, including 48 Korean placeholder points at one location. 41,316 idents are generated placeholders.
9. `regions.local_code` loses leading zeros under default CSV typing.
10. `scheduled_service` can contradict `type` (9 closed with `yes`; 21 `large_airport` with `no`), and IATA codes exist for 4,921 airports without scheduled service.
11. Elevation is null for 17.33% of airports, and is highest for heliports (28.6%) and seaplane bases (24.6%).
12. [A] The site gives "no guarantee of accuracy or fitness for use" (https://ourairports.com/data/). Community-edited, no per-row provenance, no row timestamps in the CSVs.

Open reports and discussion:

- [R] Public problem-report queue: https://ourairports.com/problem-reports.html (also per continent, for example https://ourairports.com/continents/NA/problem-reports.html). The snapshot I read showed examples such as a closed Brazilian airport still listed, a helipad reported at an offset location, and several Russian airfields flagged for the wrong continent. I did not tally the queue.
- [R] Member comments are published at https://ourairports.com/comments.html and as `airport-comments.csv` (not downloaded).

Uses in papers and by other organisations:

- [R] Chen, Wei and Zhou, "Assessing completeness of global airport data in OSM", Advances in Cartography and GIScience of the ICA 4, 3 (2023): compares OSM against OurAirports as the reference for "over 40,000 airports worldwide"; finds large airports nearly all complete in OSM, small airports mostly not. https://ica-adv.copernicus.org/articles/4/3/2023/
- [R] Wolfram Data Repository, "Global Air Navigation Aids" (2016), derived from OurAirports navaids: https://datarepository.wolframcloud.com/resources/OurAirports-Navigation-Aids
- [A] UN OCHA uses OurAirports data in its crisis data service (credits on https://ourairports.com/about.html).

### HDX per-country datasets

- [R] HDX publishes one dataset per country, titled "Airports in <Country>", contributor "OurAirports", source "OurAirports.com community web site", update frequency "Live", with two CSVs per dataset: one with HXL tags and one without. Examples: https://data.humdata.org/dataset/ourairports-dom (Dominican Republic; series "Our Airports - Airports"; "Added to HDX: 28 April 2014"; licence "Creative Commons Attribution for Intergovernmental Organisations") and https://data.humdata.org/dataset/ourairports-hnd (Honduras; licence "Public Domain"; last modified 25 May 2020). Methodology and caveats fields are blank on both.
- [R] Dataset slugs follow `ourairports-<ISO3>` (dom, hnd seen). I confirmed only these two pages. I could not open an HDX page that documents the whole series (the Atlassian page returned an error). Whether every country exists, and how often each file really refreshes ("Live" versus the "last modified" dates) are not verified.
- Use: HDX copies are convenient per-country slices with HXL hashtags but add nothing over the global CSVs, and their licence labels disagree with upstream. This catalog should source the global CSVs and cite OurAirports, not HDX.

---

## 6. Recommendations for this catalog

### 6.1 Collections to build

| Collection | Geometry | Source | Rows | Notes |
|---|---|---|---|---|
| `airports` | Point | airports.csv | 86,416 | One feature per row, closed rows kept with `type='closed'` (or put closed in a separate partition/PMTiles layer). Keep `id` as the primary key. |
| `runways` | LineString from `le_*`/`he_*` | runways.csv | 18,690 lines drawable (37.46%) | Keep all 49,928 rows in the table; geometry null where an end is missing. Optionally also a point layer of runway ends. Drop or flag the 17 degenerate and 62 length-mismatched lines. |
| `navaids` | Point | navaids.csv | 11,008 | Key on `id`, not `ident`. Carry `associated_airport` as a join column to `airports.ident`. |
| `airport_frequencies` | none (table), optionally joined to airports | airport-frequencies.csv | 30,403 | Plain Parquet table; join via `airport_ref` = `airports.id`. |
| `countries`, `regions` | none (lookup tables) | countries.csv, regions.csv | 249 / 3,987 | Join for names. Read `regions.local_code` as text. |

Optional: a pre-joined `airports` PMTiles layer carrying `type`, `scheduled_service`, `iata_code`, `elevation_ft`, `iso_country`, `name`, and a count of runways and frequencies.

### 6.2 Join keys

- `airports.id` (stable per the dictionary [A]) to `runways.airport_ref` and `airport-frequencies.airport_ref`. 0 orphans [D].
- `airports.ident` to `runways.airport_ident`, `airport-frequencies.airport_ident`, `navaids.associated_airport`. `ident` is unique now but is not stable if the airport code changes [A]; prefer `id` for the three airport children.
- `airports.iso_country` to `countries.code`; `airports.iso_region` to `regions.code`; `navaids.iso_country` to `countries.code`. 0 orphans.
- No `navaids` foreign key by numeric id exists; use `associated_airport` (matches `ident` in 7,375 of 7,375 non-null cases [D]).

### 6.3 Ingestion rules

- Read `continent` with null-string handling disabled (value `NA`). Read `regions.local_code` as VARCHAR.
- Keep `scheduled_service` as boolean in the output; the raw values are `yes`/`no` [D]. Document the conversion.
- Keep raw `surface` and frequency `type` unchanged next to any derived columns.
- Record the download date and SHA-256 per file; there is no row timestamp.
- Cite OurAirports; the upstream licence is public domain and attribution is requested, not required [A].

### 6.4 Derived columns (all derived by me; mark as derived in metadata)

| Column | Collection | Definition |
|---|---|---|
| `is_closed` | airports | `type = 'closed'` |
| `is_open_airport` | airports | `type in ('large_airport','medium_airport','small_airport')` |
| `has_iata`, `has_icao` | airports | `iata_code is not null`, `icao_code is not null` |
| `elevation_m` | airports, runways | `elevation_ft * 0.3048`; keep the feet column |
| `runway_count` | airports | `count(*)` of runways by `airport_ref` |
| `longest_runway_ft` | airports | `max(length_ft)` by `airport_ref` |
| `freq_count` | airports | `count(*)` of frequencies by `airport_ref` |
| `surface_class`, `surface_class_basis` | runways | See below. |
| `length_calc_ft` | runways | Haversine of end coordinates, for QA against `length_ft`. |
| `dup_coord_flag` | airports | Same coordinate at 5 decimals as another row. |

**Normalised surface class.** Derived by me, not by OurAirports. Values: `paved`, `unpaved`, `water`, `mixed`, `unknown` (null), `unmapped` (non-null text I could not classify without guessing). Tokenise `upper(trim(surface))` on non-letters; classify by token.

- `surface_class_basis = 'tier1_word'`: the token is a plain English word or standard spelled-out surface name. Paved: ASPHALT, ASPH, CONCRETE, CONC, PAVED, BITUMEN, TARMAC. Unpaved: TURF, GRASS, GRVL, GRAVEL, DIRT, SAND, CLAY, EARTH, SOD, GRASSED. Water: WATER.
- `surface_class_basis = 'tier2_abbrev_inferred'`: the token is a short code whose meaning OurAirports does not define, and the class is my inference from common usage. Paved: ASP, CON. Unpaved: GRS, GRE, GVL, GRV. Water: WAT. **Treat as lower confidence.** In particular `GRE` (1,538 rows) is unattested and I read it as unpaved only by analogy to `GRS`.
- Deliberately left `unmapped`: single letters (G, X, N, C, S, B, L), PEM, MET, MATS/PSP, BIT, UNK, COP, TER, SAN, CLA, COM, MAC, TRTD, LAT, Piçarra, ROOF-TOP and similar. I did not assign these because no attested definition exists. `UNK` (483) is listed as an example by the dictionary [A] but its meaning is not given; its spelling suggests "unknown", but I left it `unmapped` rather than assume.
- Mixed rule: if a value has both a paved and an unpaved token (for example `ASPH-TURF`, `CON/GRS`), the class is `mixed`. Condition suffixes (-G, -F, -P, -E) are ignored.

SQL (also in `sources/ourairports/scripts/profile2.py`):
```sql
create or replace view rwy_surface as
with t as (
  select r.*, upper(trim(surface)) as norm,
         list_filter(regexp_split_to_array(upper(trim(coalesce(surface,''))),'[^A-Z]+'), x -> x <> '') as toks
  from runways r)
select *,
  list_has_any(toks,['ASPHALT','ASPH','CONCRETE','CONC','PAVED','BITUMEN','TARMAC']) as t1_paved,
  list_has_any(toks,['TURF','GRASS','GRVL','GRAVEL','DIRT','SAND','CLAY','EARTH','SOD','GRASSED']) as t1_unpaved,
  list_has_any(toks,['WATER']) as t1_water,
  list_has_any(toks,['ASP','CON']) as t2_paved,
  list_has_any(toks,['GRS','GRE','GVL','GRV']) as t2_unpaved,
  list_has_any(toks,['WAT']) as t2_water
from t;

create or replace view rwy_class as
select *,
 case
  when norm is null or norm='' then 'unknown'
  when (t1_paved or t1_unpaved or t1_water) then
     case when t1_water and not (t1_paved or t1_unpaved) then 'water'
          when t1_paved and t1_unpaved then 'mixed'
          when t1_paved and not t1_unpaved and not t1_water then 'paved'
          when t1_unpaved and not t1_paved and not t1_water then 'unpaved'
          else 'mixed' end
  when (t2_paved or t2_unpaved or t2_water) then
     case when t2_water and not (t2_paved or t2_unpaved) then 'water'
          when t2_paved and t2_unpaved then 'mixed'
          when t2_paved then 'paved' when t2_unpaved then 'unpaved' else 'mixed' end
  else 'unmapped' end as surface_class,
 case when norm is null or norm='' then 'null'
      when (t1_paved or t1_unpaved or t1_water) then 'tier1_word'
      when (t2_paved or t2_unpaved or t2_water) then 'tier2_abbrev_inferred'
      else 'none' end as surface_class_basis
from rwy_surface;
```

Result on 49,928 runway rows [D]:

| surface_class | rows | % | rows with both ends (drawable) |
|---|---|---|---|
| paved | 22,641 | 45.35 | 12,487 |
| unpaved | 21,212 | 42.48 | 4,561 |
| unmapped | 3,648 | 7.31 | 660 |
| unknown (null) | 1,214 | 2.43 | 757 |
| water | 882 | 1.77 | 151 |
| mixed | 331 | 0.66 | 86 |

By basis: tier-1 words account for paved 7,501, unpaved 15,799, water 799, mixed 310; tier-2 inferred accounts for paved 15,140, unpaved 5,413, water 83, mixed 21. So **about 60% of the paved class (15,140 of 22,641) rests on the inferred codes ASP and CON**. `ASP` alone is 11,405 rows. Audit table: `select surface, surface_class, count(*) from rwy_class where surface_class_basis='tier2_abbrev_inferred' group by all order by 3 desc` (in `profile2_out.md`). The 3,648 unmapped rows span 167 distinct normalised strings; the top ones are UNK 483, G 472, X 416, N 351, PEM 343, C 147, S 131, Piçarra 119, MATS 80, BIT 72, MET 70, WOOD 61.

The catalog agent should ship both the raw `surface` and `surface_class`/`surface_class_basis`, and say in the collection description that the class is derived and partly inferred.

### 6.5 Map style ideas

Every idea is tied to a column and a distribution I measured above.

**Collection `airports` (points, 86,416)**

1. **Categorical by `type`** (7 values; 49.5% small, 27.0% heliport, 15.9% closed, 4.8% medium, 1.5% seaplane, 1.4% large, 0.07% balloonport). Distinct icon or colour per type; draw `large_airport` and `medium_airport` last and larger so they stay visible among tens of thousands of small points. Filter `closed` out by default (13,706) with a toggle.
2. **Zoom-staged visibility by `type`**: large only at low zoom (1,174 points), add medium (4,106) at mid zoom, then small, heliport, seaplane and balloon at high zoom. The skew in the type counts makes this the main performance lever.
3. **`scheduled_service` highlight** (4,337 `yes`, 5.02%): ring or halo for `yes`, grey for `no`. Combine with `type` to separate the 2,115 scheduled medium airports from the 1,991 unscheduled ones, or to find the 866 scheduled small airports.
4. **Elevation ramp from `elevation_ft`** (median 728; 17.33% null; bins listed in 4.4): sequential ramp on the bins <0, 0-499, 500-1,999, 2,000-4,999, 5,000-9,999, 10,000+; give null its own hatched or grey class. Highlights the 168 airports above 10,000 ft and the 105 below sea level.
5. **Continent or country choropleth-style colouring** from `continent` (NA 39,862; AS 12,852; EU 12,650; SA 12,498; AF 4,257; OC 4,251; AN 46) or a heatmap of point density to show how US- and Brazil-heavy the data is (US 32,729; BR 8,144).
6. **Code-availability layer**: colour by `iata_code is not null` (9,054, 10.48%) versus `icao_code is not null` (10,756) versus neither. Useful to show commercial versus local airfields, and as a data-completeness style.
7. **Labels**: `iata_code` where present, else `ident` for large/medium, `name` at high zoom; the `iata_code` is present on 1,171 of 1,174 large airports.
8. **Size by derived `runway_count` or `longest_runway_ft`** (runway counts 1 to 11; length bins from 4.6) once those derived columns exist; this gives a graduated-symbol view independent of the subjective `type`.
9. **Data-quality overlay**: highlight `dup_coord_flag` (219 rows) and generated idents (41,316) to let reviewers find placeholder points.

**Collection `runways` (lines, 18,690 drawable)**

1. **Categorical by `surface_class`** (paved 12,487; unpaved 4,561; unmapped 660; unknown 757; water 151; mixed 86 among drawable rows): solid dark for paved, lighter or dashed for unpaved, blue for water, grey for unknown.
2. **Line width by `length_ft`** (bins <1,000 to >=11,000; median 2,625 ft): graduated width so long jet runways stand out at world scale.
3. **`lighted` flag** (12,403 of 49,928 are lit, 24.8%; compute on the drawable subset when styling): glow or double outline for lit runways.
4. **`closed` flag** (1,085 rows with `closed=1`): red dashed line or lower opacity.
5. **Colour by `le_ident`/`he_ident` heading** is not recommended (heading columns are only 30 to 34% populated); use the line's own azimuth computed from geometry instead if a direction ramp is wanted.
6. **Label with `le_ident`/`he_ident`** at high zoom, using the runway end names as endpoint labels.
7. **QA style**: highlight lines whose `length_calc_ft / length_ft` is below 0.5 or above 2 (62 rows) to expose bad coordinates.

**Collection `navaids` (points, 11,008)**

1. **Categorical by `type`** (NDB 6,609; VOR-DME 2,601; VORTAC 744; TACAN 442; VOR 308; DME 167; NDB-DME 137): distinct glyph per type; at low zoom show only the VOR family and TACAN.
2. **Graduated by `power`** (HIGH 3,889; LOW 3,627; MEDIUM 3,461; null 27; UNKNOWN 4): symbol size or ring. Meaning is undocumented, so label the legend with the raw values.
3. **Categorical by `usageType`** (BOTH 6,318; TERMINAL 2,578; LO 1,866; RNAV 176; HI 43; null 27): colour. Again legend with raw values only.
4. **Association layer**: draw a thin line from each navaid to its `associated_airport` (7,375 of 11,008, 67%) for a "serves" view; navaids without one are standalone en-route aids.
5. **Frequency labels** from `frequency_khz` formatted per type (NDB in kHz, VOR in MHz from kHz/1000), skipping the 4 rows with `-1`.
6. **Country density** from `iso_country` (US 2,804; CA 622; RU 460; AU 374; BR 323).

**Table `airport_frequencies`** (not spatial): style through the joined airport point instead. For example show a "has tower/ATIS" ring using `type in ('TWR','ATIS')` (3,435 and 1,588 rows). Only the raw `type` text is available, so group by `upper(type)` and treat meanings beyond the dictionary's examples as undocumented.

### 6.6 Caveats to put in collection descriptions

- Data is a community-edited snapshot, "no guarantee of accuracy or fitness for use" [A].
- Types and surface classes are descriptive, not regulatory; `balloonport` is undefined.
- Closed airports are included (`type='closed'`, 15.86%).
- Runway lines exist only for 37.46% of runways.
- Navaid column meanings are undocumented by the publisher.
- `surface_class` is derived and about 60% of the paved class rests on inferred abbreviations.
- No row-level timestamps; snapshot date is the download date, 2026-12-02.

---

## 7. Reproduction

```bash
cd /home/claude/global-airports-catalog/sources/ourairports
for f in airports runways airport-frequencies navaids countries regions; do
  curl -sS -L -O https://davidmegginson.github.io/ourairports-data/$f.csv
done
/home/claude/.venv/bin/python -I scripts/profile.py  $PWD > profile_out.md
/home/claude/.venv/bin/python -I scripts/profile2.py $PWD > profile2_out.md
```

URLs cited: https://ourairports.com/data/ , https://ourairports.com/help/data-dictionary.html , https://www.ourairports.com/help/ , https://ourairports.com/about.html , https://ourairports.com/problem-reports.html , https://github.com/davidmegginson/ourairports-data , https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/LICENSE , https://davidmegginson.github.io/ourairports-data/ , https://data.humdata.org/dataset/ourairports-dom , https://data.humdata.org/dataset/ourairports-hnd , https://ica-adv.copernicus.org/articles/4/3/2023/ , https://datarepository.wolframcloud.com/resources/OurAirports-Navigation-Aids .
