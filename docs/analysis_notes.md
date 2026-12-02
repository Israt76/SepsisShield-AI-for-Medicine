# Reading the comparison

## How to count a miss

The same patient can contribute hours from several fault scenarios. The primary denominator contains 4,435 scenario-hours from 894 patients. V1 flagged 1,074 of those hours. Of those flags, 816 were new and 258 were already present on the original record. The other 3,361 hours had no flag at all. Among 853 suppressed useful alert hours, 195 had a v1 flag of either kind. This benchmark measures alert changes and warnings, with no observation of actual patient harm.

The temporal comparator uses the previous 12 observed values for each vital and their median absolute deviation, with a minimum scale. Four score methods were calibrated on validation records. Their final burdens can differ. V1 flagged 5.14 hours per 100, compared with 5.37 for the temporal baseline. The fixed-timeout comparison concerns a different endpoint and a different workload target.

## Interpreting uncertainty

Use the stored threshold in `models/config.json` exactly. It is 0.030000000000000002. Isotonic calibration creates ties at 0.03. Rounding the threshold to 0.03 would add 523 alerts on the 309,270 unmodified test hours. Both the private archive and the sanitized reconstruction produced 40,010 alert hours with the stored threshold.

Intervals resample patients contributing to each endpoint, keeping their hours and fault scenarios together. The six pooled contrasts all had zero bootstrap draws crossing zero in the opposite direction. The frozen code records an empirical two-sided p of zero in this case. The probability is unresolved below the simulation resolution. As a numerical check, adding one to each tail count and denominator yields a two-sided estimate of 2/1,001 and a conservative six-comparison upper bound of 12/1,001, below 0.05. This post-run check does not change the frozen decision rule.

The observed H1 difference exceeded the five-point practical threshold. Its interval includes differences smaller than five points. H3 and H4 use point-estimate criteria. The eICU withholding interval of 0.90%–1.75% overlaps the 0.92% limit. Passing the H4 tolerance does not establish statistical equivalence.

## Why withholding transferred poorly

On charted eICU data, 1,213 withheld hours had an implausible reading, 83 had an inconsistent blood pressure and 336 had a coordinated shift. These reasons overlap. A local review of the first 200 exported hours counted 137 implausibility flags, 17 blood-pressure flags and 57 coordinated shifts across 68 stays. This was an automated count on a convenience sample. No clinician adjudicated these readings. Flags on unmodified charts cannot be called false positives.

The cohort varies between charted and monitor sources. Charted vitals are supplemented with monitor end-tidal carbon dioxide. The harmonizer prefers invasive blood pressure by component, so mixed-device combinations are possible. The datasets differ in measurement frequency and recording practices. Hospital identifiers are de-identified. External thresholds were fixed and the resulting burdens diverged.

## What remains uncertain

The implementation measures differences in model features within numerical tolerance. A changed feature does not necessarily change an alert. Contamination coverage for v2a is a mechanistic result. On the primary danger-hour endpoint, the 13-hour timeout and v2a were close. The more aggressive v2b failed its useful-alert burden criterion. These findings give no basis for clinical deployment.

[Aggregate charted results](../results/study/eicu/external_charted_median.json) · [Internal counts and intervals](../results/study/final/benchmark.json)
