# References and verification status

First checked **2026-10-28**, re-checked **2026-10-29** (section 5). This file records exactly what was verified, how, and what was **not**.
No quotation, page number or numeric threshold from any of these documents is used in HeatWise, and nothing in HeatWise
implements their recommendations.

## 1. Google OR-Tools CP-SAT documentation
- URL: https://developers.google.com/optimization/cp/cp_solver
- Verified: page fetched and read; it documents the OR-Tools CP-SAT solver.
- Status: **Verified.**

## 2. DOSH Malaysia — *Guidelines on Heat Stress Management at Workplace 2016*
- Official site entry: https://dosh.gov.my/en/perundangan/garis-panduan/higien-industri-garis-panduan/ lists the guideline under
  the English title **"Guidelines for Managing Heat Stress in the Workplace 2016"** (a title variant; the page's own "Updated Date"
  reads 16/03/2026) and links the PDF below.
- Official PDF: https://dosh.gov.my/wp-content/uploads/2026/03/ve_gl_heat-stress-management-at-wplace-2016.pdf
  (HTTP 200, `application/pdf`, 11,586,774 bytes, 52 pages; embedded creation date 2016-08-16). Downloaded once into a scratch
  folder outside the project (not part of the repository or the ZIP) and read by text extraction (49 of 52 pages had extractable text).
- **Verified (from the PDF itself):** the document's own title is "Guidelines on Heat Stress Management at Workplace 2016"; issuer is
  the Department of Occupational Safety and Health (JKKP), Ministry of Human Resources, Malaysia; year 2016; the preface says the
  guideline gives guidance on recognising, estimating, preventing and treating heat stress at work, and its estimation approach is
  based on WBGT (wet bulb globe temperature).
- **NOT verified (UNVERIFIED — CHECK BEFORE SUBMISSION):** the body of the guideline (chapters, recommendations, tables, any
  limit values); its legal or advisory status; whether a newer edition supersedes it; the 3 pages with no extractable text.
- Status: **Identity verified; any use of its content is UNVERIFIED — CHECK BEFORE SUBMISSION.**

## 3. NIOSH — *Criteria for a Recommended Standard: Occupational Exposure to Heat and Hot Environments* (DHHS (NIOSH) Publication No. 2016-106)
- Official page: https://www.cdc.gov/niosh/publications/numbered/2016-106.html (fetched; lists the title, "DHHS (NIOSH) Publication
  Number 2016-106", February 2016, and a PDF link; the page text was summarised by the fetch tool).
- Official PDF: https://www.cdc.gov/niosh/docs/2016-106/pdfs/2016-106.pdf (3.5 MB, 192 pages; 180 pages with extractable text), read by
  text extraction.
- **Verified (from the PDF itself):** title page "Criteria for a Recommended Standard — Occupational Exposure to Heat and Hot
  Environments", Department of Health and Human Services / CDC / NIOSH, "Revised Criteria 2016", authors Brenda Jacklitsch, W. Jon
  Williams, Kristin Musolin, Aitor Coca, Jung-Hyun Kim and Nina Turner; "DHHS (NIOSH) Publication No. 2016-106, February 2016"; a
  statement that the document is in the public domain; the table of contents includes a section on the Wet Bulb Globe Temperature
  (WBGT).
- **NOT verified (UNVERIFIED — CHECK BEFORE SUBMISSION):** the body of the document (recommended limits, work/rest guidance,
  methods); anything beyond its front matter and table of contents.
- Status: **Identity verified; any use of its content is UNVERIFIED — CHECK BEFORE SUBMISSION.**

## 4. MMC Upstart 2026 Catalyst guidelines and itinerary (organiser PDFs in the project folder)
Read in full: judging weights, 10-minute pitch, deliverables, data and ethics rules. Status: **Verified (read).**

## Not cited / not verified
OSHA heat guidance, ACGIH/ISO WBGT standards, and any injury, illness or cost statistics are neither cited nor verified here.

## Assumptions (not citations)
- Workload weights Light 1 / Moderate 2 / Heavy 4: team-selected planning weights, **not** from any source.
- WBGT values, task lists, crews and allow/deny rules: illustrative synthetic data.
- Allow/deny rules are hypothetical planning restrictions, not certified approvals.
- Library licences were read from installed package metadata (see `LICENSE_NOTICES.md`).

## 5. Integrity record (re-check on 2026-10-29)
Both official PDFs were downloaded again on 2026-10-29 and compared with the copies read on 2026-10-28. They are byte-identical, so the
verification above still applies to the current official files. The PDFs themselves are **not** included in this project.

| Document | Official URL | HTTP | Bytes | Pages | SHA-256 (identical on 2026-10-28 and 2026-10-29) |
|---|---|---|---|---|---|
| DOSH 2016 heat-stress guideline | https://dosh.gov.my/wp-content/uploads/2026/03/ve_gl_heat-stress-management-at-wplace-2016.pdf | 200 | 11,586,774 | 52 | `cedbed5dab3a9d857329cdb05875e5fa762fabea8f5077038a8c6b74b1cfd929` |
| NIOSH 2016-106 criteria document | https://www.cdc.gov/niosh/docs/2016-106/pdfs/2016-106.pdf | 200 | 3,716,182 | 192 | `db50cd0d8c9ac921e6eacad550ba9ed34629891ace4035ccbeffc44fd8ba5ea3` |

On 2026-10-29 the title page, issuer and year (DOSH) and the title page, publication line, authors and public-domain statement (NIOSH) were
found again in the extracted text. The scope of verification did not change: the bodies and recommendations of both documents remain
**UNVERIFIED \u2014 CHECK BEFORE SUBMISSION**.
