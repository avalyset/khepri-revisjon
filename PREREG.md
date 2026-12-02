# Preregistration: revisions in Nordic power data and their effect on carbon intensity

**Author:** Eirik Botten Nicolaysen, EcoDeco AS, ORCID 0009-0001-9188-6788
**Version:** prereg-v1, 2 December 2026
**Status:** Locked before the first scheduled retrieval. The author decided the thresholds and the hypotheses, including three choices: "older than 32 days" means 33 days or more, H1 covers only the nine Khepri zones, and the kWh limits only define change in the descriptive data-centre series.

## 1. Questions

1. **Share:** What share of hourly values changes between daily retrievals?
2. **Size:** How large are the changes?
3. **Delay:** How long after the hour of operation do the changes happen?
4. **Effect:** How much do the changes move production-based carbon intensity per bidding zone?

We measure changes between our own retrievals. We do not claim that old values are lost. ENTSO-E shows a value history to logged-in users (transparencyplatform.zendesk.com, article 33729752039441).

## 2. What is known already

- Alfalah (2026, arXiv 2610.25389) compared two retrievals of British data. Outturn values changed up to 32 days back. We therefore expect changes in recent values.
- Kim et al. (2026, arXiv 2609.29096) compare provisional and final load from two ENTSO-E products. This is not the same series retrieved many times.
- Hirth, Mühlenpfordt and Bulkeley (2018, Applied Energy 225, 1054–1067) assessed the quality of the ENTSO-E Transparency Platform.
- The author's related work: arXiv 2609.16152, doi 10.5281/zenodo.24014891, doi 10.5281/zenodo.23101127, doi 10.5281/zenodo.22893246, doi 10.5281/zenodo.23887356, and doi 10.1017/eds.2026.10079 (accepted 2 December 2026, not yet published).
- The author's site straumvarsel.no has logged differences between its own Elhub retrievals since November 2026. The Elhub results are therefore not fully blind.
- One trial retrieval was made on 2 December 2026 to test the collector before deposit. No values are compared, and it is not part of the analysis.

## 3. Design

**Confirmatory study.** One retrieval per day for 56 calendar days, starting with the first scheduled retrieval after deposit. Each retrieval covers a rolling window of the latest 60 days. Method: KRV-0002.

**Days are not made up.** If the computer is off, that day is missing and reported. If fewer than 49 of the 56 days succeed, collection continues for up to 14 more days. A day succeeds when every request for A75, NO1–NO5 and SE1–SE4, got a data document. The extra days stop as soon as 49 days have succeeded. A run is cut off after 180 minutes, and the requests that are left are logged as "timeout".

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

1. **Time:** everything is converted to UTC. The only exception is the daily data-centre series, which keeps the date in the file.
2. **A75 direction:** generation and consumption (pumping) are separate series. Carbon intensity uses generation only.
3. **Steps (curve type A03):** a missing position inside a period repeats the value before it. Time outside all periods is missing.
4. **Hours:** an hourly value is the mean of the parts of the hour. If one part is missing, the hour is missing.
5. **Resolution:** values of any resolution up to one hour are averaged to the hour. Hours whose resolution differs between retrievals are counted.
6. **Unit:** MW. For hourly Elhub data, 1 kWh in one hour is 0.001 MW.
7. **Names:** production types use the ENTSO-E code in the response, and Khepri's names in the carbon calculation.
8. **Missing data** are never filled in, and missing is not zero. The analysis counts missing and unsuccessful days, requests by outcome per day, files left out, values seen only once, values that appear or disappear, and hours outside the M4 set.
9. **Failed request:** that piece is left out for that day. An ENTSO-E "no matching data" answer is counted as an empty document.
10. **Expected missing data:** in the trial, DK1 and DK2 had no A75 for December (retrieved 2 December). This is treated as expected missing data because of late publication.

An hour that is incomplete in a document is treated as not seen in it.

## 6. Measures

**Age** of a value, in days, is the retrieval date minus the time of operation. Both are taken as dates: the local date in the folder name, and the UTC date on which the hour starts. "Older than 32 days" means an age of 33 days or more.

**Unit of comparison.** Each hour of operation is compared with itself. The first observed value is compared with the last observed value. All hours seen in at least two retrievals with different dates are included.

**M1 Share changed.** Share of compared hourly values where the last value differs from the first, per zone and series, and overall.
- Changed means an absolute difference above 0.001 MW.
- Sensitivity: at least 1 MW; and at least 1 %.
- Relative change is only calculated when the first value is at least 5 MW in absolute value.
- "Appeared" means that a series was first seen for an hour after another series in the same zone. "Disappeared" means that it was last seen before another one. Both are counted next to M1.

**M2 Size.** For changed values: last minus first, absolute and relative. Minimum, 5th, 25th, 50th, 75th and 95th percentile, and maximum. MW for hourly data.

**M3 Delay.** Age when a change is seen. Every step above 0.001 MW between two observations that follow each other is counted by the age at the later one. The change happened between the two, so the age is an upper limit. Share of steps seen within 2, 7 and 32 days.

**M4 Carbon intensity.** Zones NO1–NO5 and SE1–SE4. Khepri v1.5, tag v1.5, commit 9e2214f. `ci.py` is used unchanged (sha256 47c8a514af291a9eea5634e19e0444b0e5ef3272229b07472d620ee928268bd5), with `factors.py` (sha256 7894ad041d3c68c826fb07ffdc6382b46153afbf18e684ddb6ac5dfef542a5bb).
- One set of hours per zone: hours with A75 generation in at least two retrievals with different dates.
- Carbon intensity is calculated twice over this set: on the first observed values and on the last observed values.
- Change = last minus first, in g CO2e/kWh and in percent of the first. Coverage is reported for both.
- A type with no value for an hour in any retrieval is missing in both. A value seen only once counts as both first and last. Values that appear late therefore do not move M4 by themselves.
- Hours outside the set inside the period are left empty, so that Khepri's duration weighting does not stretch over them.
- Khepri's materiality rule (ADR-0002) is written for a year. Here it is applied to the study period. A type that changes side is reported.

| Level | Change in carbon intensity | Reason |
|---|---|---|
| Visible | at least 0.05 g | half of the last digit when one decimal is shown |
| Material | at least 0.60 g | the largest effect of the missing-data choice in Khepri (NO2, 2025; doi 10.1017/eds.2026.10079) |
| Changes the reading | above 15 % | Khepri's drift threshold (ADR-0003) |

The thresholds come from yearly figures. Shorter periods can move more.

**Descriptive only.** DK1, DK2, FI, A65, A11 and the Elhub series: share changed, size, and age at change, in MW. The daily data-centre series uses kWh per day and the same method, with "changed" above 1 kWh, sensitivity at 1,000 kWh and 1 %, and relative change from 5,000 kWh. These kWh limits only define change in this descriptive series. No hypothesis uses them. Carbon intensity is only calculated for the nine Khepri zones.

## 7. Hypotheses

**H1.** Under 1 % of the A75 hourly values change after they are older than 32 days. Only the nine Khepri zones (NO1–NO5, SE1–SE4), all series. The population is every series and hour seen in at least two retrievals with an age above 32 days. The first and last of these values are compared. Changed means above 0.001 MW. Changes in recent hours (32 days or less) are reported without a hypothesis: the first and last values seen at an age of 32 days or less are compared.

**H2.** In each of the nine Khepri zones (NO1–NO5, SE1–SE4), production-based carbon intensity on the first observed values differs by under 0.60 g CO2e/kWh from carbon intensity on the last observed values, over the same set of hours (M4).

**No p-values.** The study counts all values in the sample. Results apply to these zones, this period and these sources.

**A null result** means few changes were seen between daily retrievals in this period. It does not mean that the data are never revised.

## 8. Limits

- Eight weeks in winter, or up to ten with extra days.
- Changes after about 60 days are not seen. Comparing first and last hides a change that is undone in between; M3 counts such steps if they last until the next retrieval.
- Hours near the end of the study are followed for a short time. Hours that were already published at the first retrieval start late in their history. Both make the share changed lower than in full follow-up.
- One computer. Missing days are possible.
- Retrieval starts at 06:17 local time. The trial took 85 minutes, so series are not read at the same second.
- Timestamps show that the list of files existed. They do not show that the source was right.
- For the pilot, some retrieval dates come from file modification times. Archive files have not been opened.

## 9. Analysis code and reporting

1. The analysis code is `src/analyse.py`. It is locked together with this document and has been tested on made-up data only. It is run on real data once, after collection has ended. No retrievals are compared before that.
2. All zones and types are reported, including zero changes and results against H1 or H2.
3. All thresholds are reported together. None is moved afterwards.
4. Deviations are dated and listed in `DEVIATIONS.md`.
5. Exploratory findings are marked as exploratory.
6. The pilot uses other files and its own code, which is written later.
7. If a difference comes from our own code, it is reported as an error and not counted as a revision.
8. Missing days, failed requests and left-out files are tabulated.
9. The files are locked by `SHA256SUMS`, which lists this document and the code.

## 10. Use of AI

Drafting and code support: Claude Opus 5.5 (Anthropic).

The author made the methodological choices, had every figure checked against its source, and is responsible for the content.
