# Cleaning Log

Each `clean` run appends one `## Run` section below; the newest run is at the end.
`Data_Flag` holds every mark as `;`-separated codes — filter with *contains*, not `==`.

## Run 2026-12-07 15:46:06 · techworld_ecommerce_dirty.csv

- **Input:** `data/raw/techworld_ecommerce_dirty.csv` (sha256 8d9794567608…)
- **Plan:** `plan_20261207_154350` · skill 3.1.0
- **Rows:** 5000 → 4920 cleaned + 80 quarantined
- **Rows with `Data_Flag`:** 297
- **Columns changed:** Customer_ID, Net_Profit, Order_Date, Order_Status, Quantity, Region, Traffic_Source
- **Validation gate:** **PASS**

### Actions executed

| Action ID | Dimension | Operation | Target | Rows changed | Rows flagged | Rows quarantined |
|---|---|---|---|---|---|---|
| `VAL-001` | Validity | `strip_whitespace` | Customer_ID | 75 | 0 | 0 |
| `VAL-002` | Validity | `strip_whitespace` | Region | 147 | 0 | 0 |
| `CNS-001` | Consistency | `map_values` | Region | 200 | 0 | 0 |
| `CNS-002` | Consistency | `map_values` | Traffic_Source | 49 | 0 | 0 |
| `CNS-003` | Consistency | `map_values` | Order_Status | 144 | 0 | 0 |
| `UNQ-001` | Uniqueness | `quarantine_exact_duplicates` | — | 0 | 0 | 80 |
| `VAL-003` | Validity | `nullify_value` | Quantity | 2 | 2 | 0 |
| `VAL-004` | Validity | `nullify_value` | Net_Profit | 60 | 60 | 0 |
| `VAL-005` | Validity | `flag_rows` | Quantity | 0 | 0 | 0 |
| `CNS-004` | Consistency | `standardize_dates` | Order_Date | 824 | 0 | 0 |
| `CNS-005` | Consistency | `flag_rows` | unit_price_within_line | 0 | 123 | 0 |
| `ACC-001` | Accuracy | `flag_outliers` | Net_Profit | 0 | 164 | 0 |

### Acknowledged findings (data unchanged)

_none_

### Actions NOT executed

| Action ID | Operation | Kind | Status | Issue |
|---|---|---|---|---|
| — | — | — | — | every proposed action was approved |

### Data_Flag codes

| Code | Rows |
|---|---|
| `OUTLIER:Net_Profit` | 164 |
| `RULE:unit_price_within_line` | 123 |
| `SENTINEL:Net_Profit` | 60 |
| `SENTINEL:Quantity` | 2 |

### Row reconciliation

| Metric | Rows |
|---|---|
| Original | 5000 |
| Cleaned | 4920 |
| Quarantined | 80 |
| ↳ `UNQ-001` | 80 |
| Unaccounted | 0 |

### Validation checks

| Check | Result | Detail |
|---|---|---|
| row_reconciliation | **PASS** | cleaned 4920 + quarantined 80 = 5000; original 5000 |
| untouched_columns_unchanged | **PASS** | 12 column(s) had no action changing them; drifted: none |
| no_undeclared_columns | **PASS** | new columns: ['Data_Flag']; undeclared: none |
| no_undeclared_column_loss | **PASS** | declared drops: none; undeclared: none |
| all_approved_executed | **PASS** | approved 12, executed 12; missing: none |
| no_unapproved_execution | **PASS** | executed without approval: none |

### Output files

- **Backup:** `data/backup/techworld_ecommerce_dirty_20261207_154605.csv`
- **Cleaned:** `data/cleaned/cleaned_techworld_ecommerce_dirty.csv`
- **Quarantine:** `data/quarantine/quarantine_techworld_ecommerce_dirty.csv`
- **Action manifest:** `log/action_manifest.json`
- **Validation:** `log/validation.json`

## Run 2026-12-09 09:37:47 · techworld_ecommerce_dirty.csv

- **Input:** `data/raw/techworld_ecommerce_dirty.csv` (sha256 e6fff489be42…)
- **Plan:** `plan_20261209_093742` · skill 3.1.0
- **Rows:** 5454 → 5370 cleaned + 84 quarantined
- **Rows with `Data_Flag`:** 324
- **Columns changed:** Customer_ID, Net_Profit, Order_Date, Order_Status, Quantity, Region, Traffic_Source
- **Validation gate:** **PASS**

### Actions executed

| Action ID | Dimension | Operation | Target | Rows changed | Rows flagged | Rows quarantined |
|---|---|---|---|---|---|---|
| `VAL-001` | Validity | `strip_whitespace` | Customer_ID | 77 | 0 | 0 |
| `VAL-002` | Validity | `strip_whitespace` | Region | 165 | 0 | 0 |
| `CNS-001` | Consistency | `map_values` | Region | 218 | 0 | 0 |
| `CNS-002` | Consistency | `map_values` | Traffic_Source | 54 | 0 | 0 |
| `CNS-003` | Consistency | `map_values` | Order_Status | 154 | 0 | 0 |
| `UNQ-001` | Uniqueness | `quarantine_exact_duplicates` | — | 0 | 0 | 84 |
| `VAL-003` | Validity | `nullify_value` | Quantity | 2 | 2 | 0 |
| `VAL-004` | Validity | `nullify_value` | Net_Profit | 61 | 61 | 0 |
| `VAL-005` | Validity | `flag_rows` | Quantity | 0 | 0 | 0 |
| `CNS-004` | Consistency | `standardize_dates` | Order_Date | 894 | 0 | 0 |
| `CNS-005` | Consistency | `flag_rows` | unit_price_within_line | 0 | 137 | 0 |
| `ACC-001` | Accuracy | `flag_outliers` | Net_Profit | 0 | 182 | 0 |

### Acknowledged findings (data unchanged)

_none_

### Actions NOT executed

| Action ID | Operation | Kind | Status | Issue |
|---|---|---|---|---|
| — | — | — | — | every proposed action was approved |

### Data_Flag codes

| Code | Rows |
|---|---|
| `OUTLIER:Net_Profit` | 182 |
| `RULE:unit_price_within_line` | 137 |
| `SENTINEL:Net_Profit` | 61 |
| `SENTINEL:Quantity` | 2 |

### Row reconciliation

| Metric | Rows |
|---|---|
| Original | 5454 |
| Cleaned | 5370 |
| Quarantined | 84 |
| ↳ `UNQ-001` | 84 |
| Unaccounted | 0 |

### Validation checks

| Check | Result | Detail |
|---|---|---|
| row_reconciliation | **PASS** | cleaned 5370 + quarantined 84 = 5454; original 5454 |
| untouched_columns_unchanged | **PASS** | 12 column(s) had no action changing them; drifted: none |
| no_undeclared_columns | **PASS** | new columns: ['Data_Flag']; undeclared: none |
| no_undeclared_column_loss | **PASS** | declared drops: none; undeclared: none |
| all_approved_executed | **PASS** | approved 12, executed 12; missing: none |
| no_unapproved_execution | **PASS** | executed without approval: none |

### Output files

- **Backup:** `data/backup/techworld_ecommerce_dirty_20261209_093747.csv`
- **Cleaned:** `data/cleaned/cleaned_techworld_ecommerce_dirty.csv`
- **Quarantine:** `data/quarantine/quarantine_techworld_ecommerce_dirty.csv`
- **Action manifest:** `log/action_manifest.json`
- **Validation:** `log/validation.json`
