# Preregistration: revisions in Nordic power data and their effect on carbon intensity

**Author:** Eirik Botten Nicolaysen, EcoDeco AS, ORCID 0009-0001-9188-6788
**Version:** prereg-v1, 2 December 2026
**Status:** Drafted before the first scheduled retrieval. Not yet deposited. Values marked "proposed, to be confirmed by the author before deposit" are not final.

## 1. Questions

1. **Share:** What share of hourly values changes between daily retrievals?
2. **Size:** How large are the changes?
3. **Delay:** How long after the hour of operation do the changes happen?
4. **Effect:** How much do the changes move production-based carbon intensity per bidding zone?

We measure changes between our own retrievals. We do not claim that old values are lost: ENTSO-E shows a value history to logged-in users (transparencyplatform.zendesk.com, article 33729752039441).

## 2. What is known already

- Alfalah (2026, arXiv 2610.25389) compared two retrievals of British data. Outturn values changed up to 32 days back. We therefore expect changes in recent values.
- Kim et al. (2026, arXiv 2609.29096) compare provisional and final load from two ENTSO-E products. This is not the same series retrieved many times.
- Hirth, Mühlenpfordt and Bulkeley (2018, Applied Energy 225, 1054–1067) assessed the quality of the ENTSO-E Transparency Platform.
- The author's related work: arXiv 2609.16152, doi 10.5281/zenodo.24014891, doi 10.5281/zenodo.23101127, doi 10.5281/zenodo.22893246, doi 10.5281/zenodo.23887356, and doi 10.1017/eds.2026.10079 (accepted 2 December 2026, not yet published).
- The author's site straumvarsel.no has logged differences between its own Elhub retrievals since November 2026. The Elhub results are therefore not fully blind.
- One trial retrieval is made to test the collector before deposit. No values are compared, and it is not part of the analysis.

## 3. Design

**Confirmatory study.** One retrieval per day for 56 calendar days, starting with the first scheduled retrieval after deposit. Each retrieval covers a rolling window of the latest 60 days. Method: KRV-0002.

**Days are not made up.** If the computer is off, that day is missing and reported. If fewer than 49 of the 56 days succeed, collection continues for up to 14 more days. A day succeeds when every request for A75, NO1–NO5 and SE1–SE4, got a data document. (proposed, to be confirmed by the author before deposit)

**Exploratory pilot.** ENTSO-E A75 for delivery year 2025, retrieved 29 June 2026 and 9 September 2026. Nine zones, 18 files. It has no hypotheses and is not part of the confirmatory analysis. It is run only after this document is deposited. Reports from 10 September 2026 may already contain carbon intensity from the second retrieval, so the pilot is not blind.

## 4. Data

| Source | Data | Areas |
|---|---|---|
| ENTSO-E | A75, actual generation per production type | NO1–NO5, SE1–SE4, DK1, DK2, FI |
| ENTSO-E | A65, actual total load | the same 12 zones |
| ENTSO-E | A11, physical flows | 62 directions on 31 borders |
| Elhub | hourly production, consumption, grid loss and exchange | NO1–NO5 |
| Elhub | daily data-centre consumption | Norway, per price area |

Primary data set: A75. The others are secondary and reported separately.

## 5. Preparing the data

1. **Time:** everything is converted to UTC.
2. **A75 direction:** generation and consumption (pumping) are separate series. Carbon intensity uses generation only.
3. **Steps (curve type A03):** a missing position inside a period repeats the value before it. Time outside all periods is missing.
4. **Hours:** an hourly value is the mean of the parts of the hour. If one part is missing, the hour is missing.
5. **Resolution:** if the resolution of an hour differs between two retrievals, both are averaged to the hour and flagged.
6. **Unit:** MW. For hourly Elhub data, 1 kWh in one hour is 0.001 MW.
7. **Names:** production types use the ENTSO-E code in the response.
8. **Missing is not zero.** A value that appears or disappears is counted in its own group ("appeared", "disappeared"), not as a changed number.
9. **Failed request:** that piece is left out for that day. It is never read as "disappeared". An ENTSO-E "no matching data" answer is counted as an empty document, not a failure.
10. **Data-centre series:** daily values in kWh are compared as daily values.

Everything left out is counted by zone, type and reason.

## 6. Measures

**Value history.** For each series and hour we keep the value in every retrieval where the hour is complete.

**Main cohort.** Hours delivered in the first 22 delivery days of the study, UTC, counted from the day after the first retrieval. On the 56-day schedule the last of these hours is 32 days old just before the final retrieval. If the final retrieval is missing, the hours that were not followed to 32 days are counted and reported.

**M1 Share changed.** Share of cohort hours whose value differs between any two consecutive successful retrievals, per zone and type, and overall.
- Changed means an absolute difference above 0.001 MW. (proposed, to be confirmed by the author before deposit)
- Sensitivity: at least 1 MW; and at least 1 % of the first value. (proposed, to be confirmed by the author before deposit)
- "Appeared" means that a series had no complete value for the hour while another series in the same zone and document had one, and got one later. "Disappeared" is the opposite. Both are reported next to M1.

**M2 Size.** For changed hours: last value minus first value, and the largest step. Median, 5th, 25th, 75th and 95th percentile and maximum, in MW (kWh for the data-centre series). Relative size only when the first value is at least 5 MW. (proposed, to be confirmed by the author before deposit)

**M3 Delay.** Age of the hour when a change is first seen: retrieval time minus the end of the hour. Retrieval time is the end time of that request in `requests.tsv`. The change happened between two retrievals, so both ends are reported. Share of all changes seen within 2, 7 and 32 days.

**M4 Carbon intensity.** Zones NO1–NO5 and SE1–SE4. Khepri v1.5, tag v1.5, commit 9e2214f, `src/khepri/ci.py` unchanged (sha256 47c8a514af291a9eea5634e19e0444b0e5ef3272229b07472d620ee928268bd5).
- Period: the main cohort's 22 delivery days, as one period.
- First: the value at the first retrieval where the hour is complete. Last: the value at the last retrieval where the hour is at most 32 days old.
- Change = last minus first, in g CO2e/kWh and in percent of first. Coverage is reported for both.
- Khepri's materiality rule (ADR-0002) is written for a year. Here it is applied to 22 days. This is a limit of the study, and a type that changes side is reported.
- The thresholds below were chosen from yearly figures. Shorter periods can move more.

| Level | Change in carbon intensity | Reason |
|---|---|---|
| Visible | at least 0.05 g | half of the last digit when one decimal is shown |
| Material | at least 0.60 g | the largest effect of the missing-data choice in Khepri (NO2, 2025; doi 10.1017/eds.2026.10079) |
| Changes the reading | above 15 % | Khepri's drift threshold (ADR-0003) |

All three levels: proposed, to be confirmed by the author before deposit.

**Secondary.** M1–M3 for A65, A11 and hourly Elhub data. M1 and M2 for the data-centre series. All retrievals outside the main cohort are described, not tested.

## 7. Hypotheses

**H1.** Among A75 hours that are more than 32 days old at both retrievals, under 1 % change at any time in the study (threshold above 0.001 MW). Age is measured from the end of the hour. The population is every hour seen complete in at least two retrievals at that age. (proposed, to be confirmed by the author before deposit)

**H2.** The absolute change in carbon intensity is under 0.60 g CO2e/kWh in all nine zones. (proposed, to be confirmed by the author before deposit)

H1 applies to old values only, because earlier work shows that recent values do change.

**No p-values.** The study counts all values in the sample. Results apply to these zones, this period and these sources.

**A null result** means few changes were seen between daily retrievals in this period. It does not mean that the data are never revised.

## 8. Limits

- Eight weeks in winter.
- Changes after 60 days, and changes undone between two retrievals, are not seen.
- Values already published at the first retrieval have an unknown earlier history.
- One computer. Missing days are possible.
- Retrieval starts at 06:17 local time. The trial took 85 minutes, so series are not read at the same second.
- Timestamps show that the list of files existed. They do not show that the source was right.
- For the pilot, some retrieval dates come from file modification times. Archive files have not been opened.

## 9. Analysis code and reporting

1. The analysis code is written and committed after this document is locked and before any values are compared. It is tested on made-up data.
2. All zones and types are reported, including zero changes and results against H1 or H2.
3. All thresholds are reported together. None is moved afterwards.
4. Deviations are dated and listed in `DEVIATIONS.md`.
5. Exploratory findings are marked as exploratory.
6. If a difference comes from our own code, it is reported as an error and not counted as a revision.
7. Missing days, failed requests and left-out values are tabulated.

## 10. Use of AI

Drafting and code support: Claude Opus 5.5 (Anthropic).

The author made the methodological choices, had every figure checked against its source, and is responsible for the content.
