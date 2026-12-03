# SepsisShield · How long should an ICU data warning last?

A five-model sepsis research system can still use an erroneous measurement after a warning expires. We measured how often following that measurement through the model's features helps, and what it costs.

## Problem and method

A chart reviewer can see a plausible risk estimate even when its inputs are wrong. The reference detector checks ranges, blood-pressure consistency, abrupt changes and other input signals. It warns or withholds without correcting the chart. Two experimental variants track flagged values through last-observed inputs, rolling statistics and lab history. One extends warnings. The other also withholds while a strongly suspect reading remains current.

The [interactive replay](https://israt76.github.io/SepsisShield-AI-for-Medicine-2026/) uses invented measurements scored ahead of time by the frozen LightGBM ensemble. Inject the unit error and jump to hour 20. The original warning has expired, but the suspect temperature still affects the estimate. [Watch the demonstration](https://israt76.github.io/SepsisShield-AI-for-Medicine-2026/demo.mp4)

## Evaluation

Eight simulated faults altered existing observations on 3,086 PhysioNet test patients. We counted alert hours flipped in the wrong direction relative to the Challenge timing window, through 24 hours after the last modification. We credited only flags absent on the unmodified chart. Six alternatives included four score detectors calibrated on validation hours to approximate the reference workload.

The reference newly flagged 816/4,435 danger hours (18.4%) versus 546/4,435 (12.3%) for the validation-selected temporal baseline. The paired difference was +6.09 percentage points (95% patient-bootstrap CI +3.82 to +8.27). The six-comparison Holm criterion passed. The remaining 3,619 hours received no new flag. The temporal baseline performed better on wrong-patient substitutions.

A development audit, on validation patients and before the final freeze, re-examined the earlier 95.4% result. Of 3,231 caught danger hours, 1,252 had a range check firing that hour and 1,629 were caught only by a still-active six-hour warning. After lab unit errors, 147/268 later danger hours carried no warning.

Provenance warnings covered 77,182/320,387 feature-contaminated hours versus 74,336 for the matched 13-hour timeout. The difference was +0.89 points (95% CI +0.64 to +1.16). On unmodified records they flagged 7.16 and 7.23 hours per 100. The stricter policy withheld 88/4,846 useful alert hours versus 38/4,846, exceeding the twofold cost cap.

In 2,010 eligible charted eICU demo stays, the reference withheld 1,579/123,101 hours (1.28%). The 0.92% burden limit failed. Attributable flag coverage of simulated alert flips transferred within the pre-specified tolerance. This is label-free validation of workload and fault response. The processed cohort contains 177 distinct hospital IDs, but the official demo description specifies 20 source hospitals; the identifier count is not a verified physical-site count.

## Who benefits, and who could be harmed

Researchers and clinical informatics teams can use the benchmark to assess alert systems before considering prospective testing. Patients could be harmed by a silent error, a delayed useful alert, or warning fatigue. An unflagged estimate offers no guarantee of correctness.

## Limitations

The internal test cohort informed earlier research. The 52 historical demo patients influenced the exposure definition. The team corrected an onset-sign error before the new full development and final runs. Real fault prevalence, clinician responses, outcomes and deployment safety remain unknown. External hospital overlap is possible. The external database supplies no sepsis endpoint for this analysis.

## With another month

I would seek independent chart adjudication, freeze a new site-level evaluation, and measure the time needed to review each warning. I would test whether stricter withholding delays useful action before considering any clinical deployment.

## Attribution and reproduction

Israt Jahan Aunika developed SepsisShield. The [public source and reproduction guide](https://github.com/Israt76/SepsisShield-AI-for-Medicine-2026) document prior exposure, sanitized tag reconstruction, LightGBM, scikit-learn, the Challenge scoring convention and pinned dependencies. The public history was exported after evaluation.

Data sources are [PhysioNet/CinC Challenge 2019](https://physionet.org/content/challenge-2019/1.0.0/) under CC BY 4.0 and the [eICU Collaborative Research Database Demo](https://physionet.org/content/eicu-crd-demo/2.0.1/) under [ODbL](https://physionet.org/files/eicu-crd-demo/2.0.1/LICENSE.txt).
