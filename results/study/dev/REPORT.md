# Validation study — dev cohort

Protocol protocol-v1 + amendments 1 and 2
Benchmark sample: 1543 patients (293 septic), 64487 patient-hours. Clean-burden cohort: 4034 patients, 156913 hours.

Matched burden (fitted on development clean hours): withhold 0.5%, flag 5.3%; fixed-timeout control K = 13 h.

## Primary endpoint

**Danger exposure hours flagged attributably** — denominator 2085 hours / 419 patients

| Method | Rate | Count | 95% CI |
|---|---|---|---|
| SepsisShield v1 (frozen) | 20.7% | 432 | 17.1% – 24.2% |
| v2a provenance warn | 25.9% | 539 | 21.8% – 29.9% |
| v2b provenance warn+withhold | 25.9% | 539 | 21.8% – 29.9% |
| v1 + fixed timeout (equal burden) | 24.3% | 506 | 20.6% – 28.0% |
| Range checks | 11.4% | 237 | 8.9% – 14.2% |
| Range + consistency | 12.6% | 263 | 10.1% – 15.4% |
| Robust z-score | 11.5% | 240 | 8.9% – 14.1% |
| Isolation Forest | 9.6% | 200 | 7.3% – 12.1% |
| Personal temporal | 15.4% | 322 | 12.7% – 18.4% |
| Ensemble disagreement | 10.3% | 215 | 7.9% – 13.3% |

| Comparison | Difference (pp) | 95% CI | p (bootstrap) | p (Holm) |
|---|---|---|---|---|
| SepsisShield v1 (frozen) − Range checks | +9.4 | +7.0 to +11.7 | 0.000 | 0.000 |
| SepsisShield v1 (frozen) − Range + consistency | +8.1 | +5.9 to +10.4 | 0.000 | 0.000 |
| SepsisShield v1 (frozen) − Robust z-score | +9.2 | +5.5 to +13.0 | 0.000 | 0.000 |
| SepsisShield v1 (frozen) − Isolation Forest | +11.1 | +6.6 to +15.5 | 0.000 | 0.000 |
| SepsisShield v1 (frozen) − Personal temporal | +5.3 | +1.5 to +8.9 | 0.008 | 0.008 |
| SepsisShield v1 (frozen) − Ensemble disagreement | +10.4 | +6.6 to +14.5 | 0.000 | 0.000 |

![primary](figures/primary_forest.png)

## Unmodified-cohort burden

| Method | Flagged /100 h | Withheld /100 h | Useful alerts withheld |
|---|---|---|---|
| SepsisShield v1 (frozen) | 5.34 | 0.48 | 28/2744 (1.0%) |
| v2a provenance warn | 7.43 | 0.48 | 28/2744 (1.0%) |
| v2b provenance warn+withhold | 7.43 | 1.50 | 89/2744 (3.2%) |
| v1 + fixed timeout (equal burden) | 7.46 | 0.48 | 28/2744 (1.0%) |
| Range checks | 0.74 | 0.17 | 8/2744 (0.3%) |
| Range + consistency | 1.58 | 0.22 | 12/2744 (0.4%) |
| Robust z-score | 5.28 | 0.48 | 25/2744 (0.9%) |
| Isolation Forest | 5.34 | 0.48 | 38/2744 (1.4%) |
| Personal temporal | 5.28 | 0.47 | 14/2744 (0.5%) |
| Ensemble disagreement | 5.33 | 0.48 | 93/2744 (3.4%) |

## Amendment 1 — warning persistence

**Feature-contaminated exposure hours flagged (A1-primary)** — denominator 162074 hours / 1543 patients

| Method | Rate | Count | 95% CI |
|---|---|---|---|
| SepsisShield v1 (frozen) | 16.5% | 26815 | 15.9% – 17.2% |
| v2a provenance warn | 24.4% | 39605 | 23.5% – 25.4% |
| v2b provenance warn+withhold | 24.4% | 39605 | 23.5% – 25.4% |
| v1 + fixed timeout (equal burden) | 23.6% | 38245 | 22.8% – 24.5% |

| Comparison | Difference (pp) | 95% CI | p (bootstrap) | p (Holm) |
|---|---|---|---|---|
| v2a provenance warn − v1 + fixed timeout (equal burden) | +0.8 | +0.5 to +1.2 | 0.000 |  |
| v2a provenance warn − SepsisShield v1 (frozen) | +7.9 | +7.4 to +8.4 | 0.000 |  |
| v2b provenance warn+withhold − SepsisShield v1 (frozen) | +7.9 | +7.4 to +8.4 | 0.000 |  |

**Danger hours flagged attributably** — denominator 2085 hours / 419 patients

| Method | Rate | Count | 95% CI |
|---|---|---|---|
| SepsisShield v1 (frozen) | 20.7% | 432 | 17.1% – 24.2% |
| v2a provenance warn | 25.9% | 539 | 21.8% – 29.9% |
| v2b provenance warn+withhold | 25.9% | 539 | 21.8% – 29.9% |
| v1 + fixed timeout (equal burden) | 24.3% | 506 | 20.6% – 28.0% |

| Comparison | Difference (pp) | 95% CI | p (bootstrap) | p (Holm) |
|---|---|---|---|---|
| v2a provenance warn − v1 + fixed timeout (equal burden) | +1.6 | +0.5 to +2.7 | 0.004 |  |
| v2a provenance warn − SepsisShield v1 (frozen) | +5.1 | +2.9 to +7.6 | 0.000 |  |
| v2b provenance warn+withhold − SepsisShield v1 (frozen) | +5.1 | +2.9 to +7.6 | 0.000 |  |

**Danger hours withheld** — denominator 2085 hours / 419 patients

| Method | Rate | Count | 95% CI |
|---|---|---|---|
| SepsisShield v1 (frozen) | 5.5% | 115 | 4.4% – 6.8% |
| v2a provenance warn | 5.5% | 115 | 4.4% – 6.8% |
| v2b provenance warn+withhold | 15.3% | 318 | 12.0% – 18.8% |
| v1 + fixed timeout (equal burden) | 5.5% | 115 | 4.4% – 6.8% |

| Comparison | Difference (pp) | 95% CI | p (bootstrap) | p (Holm) |
|---|---|---|---|---|
| v2a provenance warn − v1 + fixed timeout (equal burden) | +0.0 | +0.0 to +0.0 | 1.000 |  |
| v2a provenance warn − SepsisShield v1 (frozen) | +0.0 | +0.0 to +0.0 | 1.000 |  |
| v2b provenance warn+withhold − SepsisShield v1 (frozen) | +9.7 | +7.0 to +12.6 | 0.000 |  |

![amend1](figures/amend1_contaminated.png)

## Per fault type (exposure scope; attributable flag of danger hours)

| Fault | Windows injected | Danger h | SepsisShield v1 (frozen) | v2a provenance warn | v2b provenance warn+withhold | v1 + fixed timeout (equal burden) | Range checks | Range + consistency | Robust z-score | Isolation Forest | Personal temporal | Ensemble disagreement |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| vital_decimal | 1159 | 158 | 79.1% | 87.3% | 87.3% | 83.5% | 88.0% | 86.7% | 60.8% | 6.3% | 62.7% | 4.4% |
| lab_decimal | 1208 | 325 | 14.8% | 20.9% | 20.9% | 17.2% | 6.8% | 6.8% | 16.0% | 13.5% | 0.0% | 20.6% |
| wrong_patient | 1533 | 543 | 25.8% | 29.8% | 29.8% | 29.5% | 3.7% | 6.4% | 2.9% | 15.3% | 33.7% | 4.8% |
| gradual_drift | 1522 | 257 | 2.7% | 2.7% | 2.7% | 3.1% | 0.8% | 1.6% | 0.0% | 5.8% | 2.3% | 6.6% |
| async_bp | 1473 | 33 | 9.1% | 6.1% | 6.1% | 6.1% | 3.0% | 3.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| stuck_channel | 1389 | 76 | 10.5% | 10.5% | 10.5% | 10.5% | 5.3% | 10.5% | 0.0% | 0.0% | 2.6% | 0.0% |
| stale_feed | 1409 | 211 | 10.0% | 10.9% | 10.9% | 10.9% | 3.8% | 5.7% | 0.5% | 5.7% | 4.7% | 1.9% |
| simultaneous | 1540 | 482 | 16.6% | 27.2% | 27.2% | 24.3% | 8.5% | 9.1% | 15.6% | 7.5% | 4.6% | 19.5% |

**Negative control** (windows chosen, nothing modified): flag rate of window hours — SepsisShield v1 (frozen) 6.1%, v2a provenance warn 8.5%, v2b provenance warn+withhold 8.5%, v1 + fixed timeout (equal burden) 8.3%, Range checks 1.4%, Range + consistency 2.1%, Robust z-score 4.8%, Isolation Forest 5.7%, Personal temporal 5.6%, Ensemble disagreement 6.0%

![curves](figures/operating_curves.png)
