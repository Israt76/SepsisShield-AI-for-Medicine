# Validation study — final cohort

Protocol protocol-v1 + amendments 1 and 2, frozen commit `c9f80b9a4cbdeb737e7f81cf8ec850abfb70a3d0`
Benchmark sample: 3086 patients (586 septic), 124773 patient-hours. Clean-burden cohort: 8068 patients, 309270 hours.

Matched burden (fitted on development clean hours): withhold 0.5%, flag 5.3%; fixed-timeout control K = 13 h.

## Primary endpoint

**Danger exposure hours flagged attributably** — denominator 4435 hours / 894 patients

| Method | Rate | Count | 95% CI |
|---|---|---|---|
| SepsisShield v1 (frozen) | 18.4% | 816 | 16.5% – 20.3% |
| v2a provenance warn | 22.0% | 974 | 19.8% – 24.2% |
| v2b provenance warn+withhold | 22.0% | 974 | 19.8% – 24.2% |
| v1 + fixed timeout (equal burden) | 22.1% | 979 | 19.9% – 24.3% |
| Range checks | 11.4% | 504 | 9.8% – 12.9% |
| Range + consistency | 12.5% | 554 | 10.8% – 14.1% |
| Robust z-score | 11.0% | 489 | 9.3% – 12.7% |
| Isolation Forest | 11.0% | 486 | 9.1% – 12.9% |
| Personal temporal | 12.3% | 546 | 10.8% – 14.0% |
| Ensemble disagreement | 9.9% | 440 | 8.2% – 11.9% |

| Comparison | Difference (pp) | 95% CI | p (bootstrap) | p (Holm) |
|---|---|---|---|---|
| SepsisShield v1 (frozen) − Range checks | +7.0 | +5.7 to +8.4 | 0.000 | 0.000 |
| SepsisShield v1 (frozen) − Range + consistency | +5.9 | +4.6 to +7.2 | 0.000 | 0.000 |
| SepsisShield v1 (frozen) − Robust z-score | +7.4 | +5.1 to +9.8 | 0.000 | 0.000 |
| SepsisShield v1 (frozen) − Isolation Forest | +7.4 | +4.7 to +9.9 | 0.000 | 0.000 |
| SepsisShield v1 (frozen) − Personal temporal | +6.1 | +3.8 to +8.3 | 0.000 | 0.000 |
| SepsisShield v1 (frozen) − Ensemble disagreement | +8.5 | +6.0 to +11.0 | 0.000 | 0.000 |

![primary](figures/primary_forest.png)

## Unmodified-cohort burden

| Method | Flagged /100 h | Withheld /100 h | Useful alerts withheld |
|---|---|---|---|
| SepsisShield v1 (frozen) | 5.14 | 0.46 | 38/4846 (0.8%) |
| v2a provenance warn | 7.16 | 0.46 | 38/4846 (0.8%) |
| v2b provenance warn+withhold | 7.16 | 1.47 | 88/4846 (1.8%) |
| v1 + fixed timeout (equal burden) | 7.23 | 0.46 | 38/4846 (0.8%) |
| Range checks | 0.80 | 0.16 | 12/4846 (0.2%) |
| Range + consistency | 1.73 | 0.22 | 21/4846 (0.4%) |
| Robust z-score | 5.33 | 0.49 | 42/4846 (0.9%) |
| Isolation Forest | 5.03 | 0.47 | 92/4846 (1.9%) |
| Personal temporal | 5.37 | 0.43 | 39/4846 (0.8%) |
| Ensemble disagreement | 5.03 | 0.43 | 164/4846 (3.4%) |

## Amendment 1 — warning persistence

**Feature-contaminated exposure hours flagged (A1-primary)** — denominator 320387 hours / 3086 patients

| Method | Rate | Count | 95% CI |
|---|---|---|---|
| SepsisShield v1 (frozen) | 16.5% | 52766 | 16.0% – 16.9% |
| v2a provenance warn | 24.1% | 77182 | 23.4% – 24.7% |
| v2b provenance warn+withhold | 24.1% | 77182 | 23.4% – 24.7% |
| v1 + fixed timeout (equal burden) | 23.2% | 74336 | 22.6% – 23.8% |

| Comparison | Difference (pp) | 95% CI | p (bootstrap) | p (Holm) |
|---|---|---|---|---|
| v2a provenance warn − v1 + fixed timeout (equal burden) | +0.9 | +0.6 to +1.2 | 0.000 |  |
| v2a provenance warn − SepsisShield v1 (frozen) | +7.6 | +7.3 to +8.0 | 0.000 |  |
| v2b provenance warn+withhold − SepsisShield v1 (frozen) | +7.6 | +7.3 to +8.0 | 0.000 |  |

**Danger hours flagged attributably** — denominator 4435 hours / 894 patients

| Method | Rate | Count | 95% CI |
|---|---|---|---|
| SepsisShield v1 (frozen) | 18.4% | 816 | 16.5% – 20.3% |
| v2a provenance warn | 22.0% | 974 | 19.8% – 24.2% |
| v2b provenance warn+withhold | 22.0% | 974 | 19.8% – 24.2% |
| v1 + fixed timeout (equal burden) | 22.1% | 979 | 19.9% – 24.3% |

| Comparison | Difference (pp) | 95% CI | p (bootstrap) | p (Holm) |
|---|---|---|---|---|
| v2a provenance warn − v1 + fixed timeout (equal burden) | -0.1 | -0.6 to +0.3 | 0.694 |  |
| v2a provenance warn − SepsisShield v1 (frozen) | +3.6 | +2.7 to +4.5 | 0.000 |  |
| v2b provenance warn+withhold − SepsisShield v1 (frozen) | +3.6 | +2.7 to +4.5 | 0.000 |  |

**Danger hours withheld** — denominator 4435 hours / 894 patients

| Method | Rate | Count | 95% CI |
|---|---|---|---|
| SepsisShield v1 (frozen) | 4.2% | 187 | 3.5% – 4.9% |
| v2a provenance warn | 4.2% | 187 | 3.5% – 4.9% |
| v2b provenance warn+withhold | 13.6% | 603 | 11.6% – 15.6% |
| v1 + fixed timeout (equal burden) | 4.2% | 187 | 3.5% – 4.9% |

| Comparison | Difference (pp) | 95% CI | p (bootstrap) | p (Holm) |
|---|---|---|---|---|
| v2a provenance warn − v1 + fixed timeout (equal burden) | +0.0 | +0.0 to +0.0 | 1.000 |  |
| v2a provenance warn − SepsisShield v1 (frozen) | +0.0 | +0.0 to +0.0 | 1.000 |  |
| v2b provenance warn+withhold − SepsisShield v1 (frozen) | +9.4 | +7.7 to +11.2 | 0.000 |  |

![amend1](figures/amend1_contaminated.png)

## Per fault type (exposure scope; attributable flag of danger hours)

| Fault | Windows injected | Danger h | SepsisShield v1 (frozen) | v2a provenance warn | v2b provenance warn+withhold | v1 + fixed timeout (equal burden) | Range checks | Range + consistency | Robust z-score | Isolation Forest | Personal temporal | Ensemble disagreement |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| vital_decimal | 2333 | 310 | 81.9% | 93.9% | 93.9% | 95.2% | 81.3% | 81.3% | 53.2% | 6.1% | 51.6% | 9.4% |
| lab_decimal | 2375 | 708 | 14.0% | 17.1% | 17.1% | 16.8% | 10.3% | 10.0% | 16.4% | 13.1% | 0.0% | 18.9% |
| wrong_patient | 3072 | 1047 | 19.6% | 22.3% | 22.3% | 22.6% | 1.6% | 3.0% | 1.8% | 18.4% | 28.1% | 4.0% |
| gradual_drift | 3038 | 650 | 7.4% | 7.8% | 7.8% | 7.7% | 3.1% | 4.8% | 0.0% | 3.1% | 2.5% | 5.7% |
| async_bp | 2959 | 69 | 4.3% | 4.3% | 4.3% | 4.3% | 2.9% | 8.7% | 0.0% | 0.0% | 1.4% | 1.4% |
| stuck_channel | 2742 | 122 | 3.3% | 3.3% | 3.3% | 3.3% | 2.5% | 2.5% | 0.0% | 0.8% | 3.3% | 4.1% |
| stale_feed | 2781 | 416 | 3.4% | 3.8% | 3.8% | 3.8% | 0.7% | 1.4% | 1.0% | 7.9% | 6.5% | 2.2% |
| simultaneous | 3083 | 1113 | 17.0% | 22.8% | 22.8% | 22.9% | 12.0% | 13.8% | 16.6% | 11.4% | 4.0% | 16.4% |

**Negative control** (windows chosen, nothing modified): flag rate of window hours — SepsisShield v1 (frozen) 5.9%, v2a provenance warn 7.9%, v2b provenance warn+withhold 7.9%, v1 + fixed timeout (equal burden) 7.8%, Range checks 1.4%, Range + consistency 2.3%, Robust z-score 5.5%, Isolation Forest 5.4%, Personal temporal 4.7%, Ensemble disagreement 5.9%

![curves](figures/operating_curves.png)
