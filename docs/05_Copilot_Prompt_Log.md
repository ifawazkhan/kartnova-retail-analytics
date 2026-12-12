# 05 · GitHub Copilot Prompt Log

Responsible-AI rule for this project: **Copilot suggests, you decide.** Log every prompt that produced code or text you kept.

| # | Day | Tool (inline / Chat / slash command) | Prompt (exact words) | What Copilot produced | What I changed and why | How I verified it |
|---|---|---|---|---|---|---|
| 1 | 1 | Chat (agent) | "can you load the files on mysql and VScode directly from this github repo" | Cloned the kit, `python/xlsx_to_staging_csv.py` (xlsx → CSV, header + data only, CRLF), replaced the `C:/bootcamp/...` path in `01_load_raw_data.sql`, loaded all 54 files | Login stored with `mysql_config_editor` (password never in repo or chat) | Load check = expected counts: East 4,215 · North 6,824 · South 8,405 · West 7,734 = 27,178; customers 6,368, products 252, returns 1,426, stores 17, targets 4 |
| 2 | 1 | Chat | "how to combine all four region folders in power query" | Power Query M script using `Folder.Files` + South column mapping | **Copilot was wrong for my setup:** Excel for Mac cannot read folders ("on-premises data gateway is required"). Replaced with `python/combine_orders_raw.py` that only stacks the 48 files (no value changes) | Output 27,178 rows, 12 files per region = MySQL staged count |
| 3 | 1 | Chat | "help to find and fix 20+ issue and what dq-iq log? explain" | Profiling queries (`sql/day1_profiling.sql`) and DQ-01…DQ-46 with examples and counts | **Copilot was wrong twice, caught by re-querying:** (a) "cost > MRP = 77" was false – MRP stored as `₹ 20,449.00` converts to 0; real count after stripping symbols = 2. (b) Hand-added totals for channel/payment/status (6,177 / 8,331 / 5,227) were wrong; SQL gave 8,177 / 5,703 / 4,875 – log corrected | Every count re-run from `sql/day1_profiling.sql`; de-duplicated grain = 24,175 lines / 15,036 orders = kit control totals |
| 4 | 1 | Chat | "can you complete still to for day 1" | `python/day1_profile_to_excel.py` (Profiling_Day1 sheet, 81 columns), data-dictionary observed issues, README brief | Added DQ-47…50 found by the new sheet (DOB `01-01-1900`, emails without `@`, product status spellings, pincode `000000`) | Counts checked in MySQL: 66 / 36 / 32 / 17 |
| 5 | 2 | Chat (agent) | "lets start cleaning and explain me the complete day-2" | Sections E–I of `02_cleaning_TODO.sql` (dim_product, dim_customer with duplicate linking, fact_order_line G1–G8, fact_return, fact_target) | (a) First run failed: MySQL cannot reopen a TEMPORARY table twice in one query → switched to `wrk_person` work table. (b) Checked the Pune rule by proof, not trust: every parsed date must fall in its file month or the month before | `03_validation_checks.sql`: all row counts exact; net ₹468.75 L (−0.16 %), refunds ₹30.35 L (+0.66 %) |
| 6 | 2 | Chat | "i still see customer names in all capital" | `fn_title_case_if_flat()` stored function | **Copilot bug caught by checking output:** first version used `CHAR(1)` variables, which turn a space into '' → `swatimukherjee`. Changed to `VARCHAR(1)` | Self-test row + 0 all-caps / 0 all-lower / 0 names without a space; control totals unchanged |

### Reflection (Day 4, 5–8 lines)
- Where did Copilot save you the most time?
- Where was it confidently wrong, and how did you catch it?
- What would you never let an AI tool do unchecked on a real project?
