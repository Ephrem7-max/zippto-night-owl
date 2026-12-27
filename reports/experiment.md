# Experiment readout (mandatory M4)

**Design**: individual random assignment at customer ID, 28 Sep 2026, 8-week post-launch evaluation; intent-to-treat (ITT) denominators are all assigned users, including zero buyers; of 42,000 assigned users, 33,032 had no night purchase.

| Measure | Free-delivery | Control | Treatment minus control | 95% user-cluster bootstrap CI | Two-sided p (cluster normal) |
|---|---:|---:|---:|---|---:|
| Night buyer conversion | 21.53% | 21.18% | +0.35 pp | -0.47 to +1.11 pp | 0.377 |
| Night orders / assigned user | 0.7467 | 0.6501 | +0.0966 (+14.85% lift) | +9.97% to +19.39% lift | 1.64e-10 |
| Night AOV (conditional order-level) | ₹475.54 | ₹474.54 | ₹+0.99 | ₹-4.14 to ₹+6.30 | 0.708 |
| Night variable CM / assigned user | ₹25.71 | ₹38.44 | ₹-12.73 | ₹-14.27 to ₹-11.11 | 5.05e-54 |
| Night fully allocated CM / assigned user | ₹-26.69 | ₹-7.26 | ₹-19.43 | ₹-20.66 to ₹-18.09 | 1.01e-167 |

**Randomization audit**: free group 21,098, control 20,902. City distribution chi-squared p=0.492; pre-launch orders per user 3.408 vs 3.414 (p=0.826, SMD=-0.002). Signup/account age SMD -0.026, p=0.0088; a statistically detectable but very small age imbalance worth checking in regression.

**Sensitivity (city + pre-order activity + account age controls)**: HC1-robust Poisson frequency rate ratio 1.149, CI [1.101, 1.199], p=1.37e-10. Pearson overdispersion 3.42; therefore never use naive Poisson standard errors.

**Novelty**: in weeks 1–2 combined, treatment vs control frequency gap = +0.0505 orders/user; in weeks 7–8, only +0.0061. Difference-in-differences of late minus early gaps = -0.0444 orders/user (95% CI -0.0558 to -0.0330, p=2.3e-14). Consistent with launch novelty diminishing; does not rule out longer-term retention.

**Interpretation & caveats**: positive frequency lift, but no statistically clear conversion or AOV increase. The waiver loses ₹12.73 variable margin per assigned user versus control (CI excludes zero); fully allocated CM is also more negative. AOV is conditional on ordering and not a clean ITT causal measure. Fixed store cost is unchanged by random assignment; use variable CM/user to assess incremental waiver efficiency. Potential biases include interference across assigned users within stores, real-world compliance, eight-week horizon, behavioral substitution from day orders, and multiple exploratory endpoints. Week endpoints were specified as a diagnostic, not pre-registered.
