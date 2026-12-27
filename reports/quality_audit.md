# Data quality audit (mandatory M1)

| Step / issue | Rows affected or count | Cleaning rule |
|---|---:|---|
| Raw orders | 340,249 | Reconciliation step |
| UTC-stamped raw rows | 102,224 | UTC +05:30 to IST; app times already IST; preserve original source for audit |
| Raw rows with noncanonical city label | 102,359 | Casefold and map BLR, Bangalore, Bombay, Gurgaon, Hyd; output four canonical cities |
| Exact duplicates | 1,133 | One row per order_id, prefer app if present; economic values checked identical per duplicate ID |
| Additional duplicate IDs with timestamp/source/city variation | 2,569 | Casefold and map BLR, Bangalore, Bombay, Gurgaon, Hyd; output four canonical cities |
| Deduplication removed | 3,702 | Reconciliation step |
| Unique IDs after deduplication | 336,547 | One row per order_id, prefer app if present; economic values checked identical per duplicate ID |
| Test orders removed after deduplication | 900 | One row per order_id, prefer app if present; economic values checked identical per duplicate ID |
| Remaining production rows (all statuses) | 335,647 | Reconciliation step |
| Canceled rows excluded | 8,661 | Drop canceled orders; retain only DELIVERED base orders |
| Refund rows attached, not counted as separate deliveries | 10,005 | Strip -R suffix, link to DELIVERED parent, treat refund as negative GMV |
| Final delivered orders | 316,981 | Reconciliation step |

**Reconciliation:** 340,249 raw − 3,702 duplicates = 336,547 unique IDs; minus 900 tests = 335,647 production rows; minus 8,661 cancellations and 10,005 refund transaction rows = **316,981 delivered orders**. All 10,005 refund IDs matched a delivered parent; unmatched = 0. Missing timestamp rows = 0. Canonical city names after cleaning = four; noncanonical names after cleaning = 0.

Timestamps: `legacy_pos` rows end in `Z` and denote UTC; `app` rows are local IST. Convert UTC to Asia/Kolkata **before** 00:00–04:00 bucketing. Prefer app across duplicate IDs only after verifying same economic columns. City label edits are normalization, not additional row deletion. Clean delivered data is persisted with IST timestamps only.

**Fixed operating cost:** 16 enabled stores × 56 calendar nights × ₹2,300 = **₹2,060,800**. Enumerate all store-nights, including no-order nights; this dataset has 0 zero-order enabled store-nights. Per occupied store-night allocate ₹2,300/orders; if an empty store-night exists, its full cost is redistributed to all night orders in the same city and week to avoid deleting that expense. Allocated sum matches ₹2,060,800 exactly.
