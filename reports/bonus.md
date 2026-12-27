# Bonus: daytime cross-over and 4-week demand projection

Daytime orders per customer over the 8 weeks before versus after launch, grouping customers according to **whether they bought at night after launch** (a post-treatment, self-selected grouping):

| Night buyer cohort | Customers | Pre-launch day orders / person | Post-launch day orders / person | Change |
|---|---:|---:|---:|---:|
| No | 33,032 | 3.399 | 3.437 | +0.038 |
| Yes | 8,968 | 3.454 | 3.439 | -0.015 |

Night buyers did **not** visibly increase their daytime orders relative to non-night buyers in this descriptive view. This is **not causal**: being a night buyer is chosen after launch, so selection and regression to the mean can distort comparisons. An ITT test of day orders by randomized assignment is more informative.

The 4-week forecast uses each city's last four observed weekly night order counts as a flat mean with uncalibrated heuristic uncertainty bands; with only eight weeks of night operating history, do not mistake the bands for statistically validated predictive 95% intervals.


**Randomized day-order check:** free delivery assignment resulted in 3.4539 postlaunch day orders/assigned user versus 3.4213 in control: difference +0.0326, 95% user-cluster bootstrap CI [-0.0271, +0.0874], p=0.275. No statistically distinguishable treatment effect on daytime ordering in these eight weeks. This answers the spillover question more cleanly, though it does not identify the causal effect of *becoming a night buyer*.

| City | Per-week projection (weeks 9–12 after launch) | Total four-week projection |
|---|---:|---:|
| Bengaluru | 1,211 | 4,844 |
| Gurugram | 642 | 2,567 |
| Hyderabad | 613 | 2,451 |
| Mumbai | 1,104 | 4,418 |
