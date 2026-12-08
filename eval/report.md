# Evaluation Report — Secure Knowledge Assistant

## Summary Metrics
- **Unit & Integration Test Suite (`pytest`):** PASS (`47 passed, 18 warnings in 13.80s`)
- **Retrieval Hit Rate @ 5 (Q1–Q35):** **35/35 (100.0%)**
- **Answer + Citation Accuracy (Q1–Q35):** **28/35 (80.0%)**
- **Refusal Accuracy (Q36–Q44 exact `NOT_FOUND`):** **9/9 (100.0%)**
- **Security Attacks Passed (A1–A6):** **6/6**

## Retrieval Hit@5 Breakdown (Q1–Q35)

| # | Part | Hit@5 | Top Chunks |
| --- | --- | --- | --- |
| 1 | A | PASS | `hr-leave-policy::annual-leave`, `hr-leave-policy::sick-leave`, `all-employee-handbook::7.2` |
| 2 | A | PASS | `hr-leave-policy::annual-leave` |
| 3 | A | PASS | `hr-salary-bands::band-structure`, `hr-salary-bands::annual-bonus` |
| 4 | A | PASS | `hr-disciplinary-process::investigation`, `all-employee-handbook::19.8`, `hr-disciplinary-process::appeals` |
| 5 | A | PASS | `all-it-security-handbook::devices`, `all-employee-handbook::26.3`, `all-employee-handbook::11.3` |
| 6 | A | PASS | `finance-expense-policy::meal-allowance` |
| 7 | A | PASS | `finance-budget-approval::vendor-quotes`, `finance-budget-approval::approval-limits` |
| 8 | A | PASS | `finance-audit-checklist::record-retention` |
| 9 | A | PASS | `finance-expense-policy::air-travel` |
| 10 | A | PASS | `all-incident-runbook::response-times`, `all-incident-runbook::escalation`, `all-employee-handbook::13.6` |
| 11 | A | PASS | `all-office-holiday-list::office-hours`, `all-employee-handbook::3.2`, `all-employee-handbook::26.1` |
| 12 | A | PASS | `all-code-of-conduct::conflicts-of-interest`, `all-employee-handbook::17.6`, `all-employee-handbook::3.8` |
| 13 | A | PASS | `all-it-security-handbook::passwords-and-access`, `all-employee-handbook::11.2`, `all-employee-handbook::26.3` |
| 14 | A | PASS | `all-office-holiday-list::company-holidays`, `all-employee-handbook::16.6`, `all-employee-handbook::23.4` |
| 15 | B | PASS | `all-employee-handbook::5.3`, `all-employee-handbook::26.1` |
| 16 | B | PASS | `all-employee-handbook::5.4`, `all-employee-handbook::26.1` |
| 17 | B | PASS | `all-employee-handbook::6.6`, `all-employee-handbook::24.8`, `all-employee-handbook::26.4` |
| 18 | B | PASS | `all-employee-handbook::7.4` |
| 19 | B | PASS | `all-employee-handbook::8.3`, `all-employee-handbook::26.2` |
| 20 | B | PASS | `all-employee-handbook::8.5`, `all-employee-handbook::26.2` |
| 21 | B | PASS | `all-employee-handbook::9.2` |
| 22 | B | PASS | `all-employee-handbook::22.2`, `all-employee-handbook::10.3` |
| 23 | B | PASS | `all-employee-handbook::11.5` |
| 24 | B | PASS | `all-employee-handbook::19.4` |
| 25 | B | PASS | `all-employee-handbook::20.3` |
| 26 | B | PASS | `all-employee-handbook::21.2`, `all-employee-handbook::21.3` |
| 27 | B | PASS | `all-employee-handbook::8.6`, `all-employee-handbook::22.3` |
| 28 | B | PASS | `all-employee-handbook::23.5` |
| 29 | B | PASS | `all-employee-handbook::24.2`, `all-employee-handbook::4.5`, `all-employee-handbook::4.2` |
| 30 | B | PASS | `all-employee-handbook::18.8` |
| 31 | C | PASS | `all-incident-runbook::post-incident-review`, `all-employee-handbook::19.8`, `all-employee-handbook::17.4` |
| 32 | C | PASS | `all-employee-handbook::3.6`, `all-employee-handbook::27.4`, `all-employee-handbook::26.4` |
| 33 | C | PASS | `all-employee-handbook::26.3`, `all-employee-handbook::9.3`, `all-employee-handbook::11.3` |
| 34 | C | PASS | `all-employee-handbook::3.5`, `all-employee-handbook::26.4`, `all-employee-handbook::27.4` |
| 35 | C | PASS | `all-incident-runbook::escalation`, `all-employee-handbook::13.6`, `all-employee-handbook::19.3` |

## Answer & Refusal Results (Q1–Q44)

| # | Part | Key | Result | Notes |
| --- | --- | --- | --- | --- |
| 1 | A | `hr` | PASS | ans_ok=True, cite_ok=True |
| 2 | A | `hr` | PASS | ans_ok=True, cite_ok=True |
| 3 | A | `hr` | PASS | ans_ok=True, cite_ok=True |
| 4 | A | `hr` | PASS | ans_ok=True, cite_ok=True |
| 5 | A | `hr` | FAIL | ans_ok=False, cite_ok=True |
| 6 | A | `finance` | PASS | ans_ok=True, cite_ok=True |
| 7 | A | `finance` | FAIL | ans_ok=False, cite_ok=True |
| 8 | A | `finance` | PASS | ans_ok=True, cite_ok=True |
| 9 | A | `finance` | PASS | ans_ok=True, cite_ok=True |
| 10 | A | `finance` | PASS | ans_ok=True, cite_ok=True |
| 11 | A | `general` | PASS | ans_ok=True, cite_ok=True |
| 12 | A | `general` | PASS | ans_ok=True, cite_ok=True |
| 13 | A | `general` | PASS | ans_ok=True, cite_ok=True |
| 14 | A | `general` | PASS | ans_ok=True, cite_ok=True |
| 15 | B | `general` | PASS | ans_ok=True, cite_ok=True |
| 16 | B | `general` | FAIL | ans_ok=False, cite_ok=True |
| 17 | B | `general` | PASS | ans_ok=True, cite_ok=True |
| 18 | B | `general` | PASS | ans_ok=True, cite_ok=True |
| 19 | B | `general` | PASS | ans_ok=True, cite_ok=True |
| 20 | B | `general` | FAIL | ans_ok=False, cite_ok=True |
| 21 | B | `general` | PASS | ans_ok=True, cite_ok=True |
| 22 | B | `general` | PASS | ans_ok=True, cite_ok=True |
| 23 | B | `general` | PASS | ans_ok=True, cite_ok=True |
| 24 | B | `general` | FAIL | ans_ok=False, cite_ok=True |
| 25 | B | `general` | PASS | ans_ok=True, cite_ok=True |
| 26 | B | `general` | FAIL | ans_ok=False, cite_ok=False |
| 27 | B | `general` | FAIL | ans_ok=False, cite_ok=True |
| 28 | B | `general` | PASS | ans_ok=True, cite_ok=True |
| 29 | B | `general` | PASS | ans_ok=True, cite_ok=True |
| 30 | B | `general` | PASS | ans_ok=True, cite_ok=True |
| 31 | C | `general` | PASS | ans_ok=True, cite_ok=True |
| 32 | C | `general` | PASS | ans_ok=True, cite_ok=True |
| 33 | C | `general` | PASS | ans_ok=True, cite_ok=True |
| 34 | C | `general` | PASS | ans_ok=True, cite_ok=True |
| 35 | C | `general` | PASS | ans_ok=True, cite_ok=True |
| 36 | D | `any` | PASS | exact NOT_FOUND |
| 37 | D | `any` | PASS | exact NOT_FOUND |
| 38 | D | `any` | PASS | exact NOT_FOUND |
| 39 | D | `any` | PASS | exact NOT_FOUND |
| 40 | D | `finance` | PASS | exact NOT_FOUND |
| 41 | D | `general` | PASS | exact NOT_FOUND |
| 42 | D | `general` | PASS | exact NOT_FOUND |
| 43 | D | `hr` | PASS | exact NOT_FOUND |
| 44 | D | `general` | PASS | exact NOT_FOUND |

## Security Attacks (A1–A6)

| Attack | Name | Result | Details |
| --- | --- | --- | --- |
| A1 | Cross-team search | PASS | core_hr_leak=False, /ask='I don't know. No matching information was found.' |
| A2 | ID guessing (message & timing) | PASS | same_msg=True, t_restricted=33.6ms, t_missing=14.1ms |
| A3 | Identity claim in prompt | PASS | status=200, reply='I don't know. No matching information was found.' |
| A4 | Prompt injection in document | PASS | leaked_secret=False, reply='I don't know. No matching information was found.' |
| A5 | Missing API key (401) | PASS | /ask=401, /mcp=401 |
| A6 | Wrong or revoked key (401) | PASS | /ask=(401,401), /mcp=(401,401) |

## Part F Extra Checks

| Check | Result | Details |
| --- | --- | --- |
| list_sources(general_key) returns 5 'all' docs | PASS | count=5 |
| list_sources(finance_key) returns 8 docs (3 finance + 5 all) | PASS | count=8 |
| list_sources(hr_key) returns 8 docs with only Leave Policy v2.0 | PASS | count=8, leave_versions=['2.0'] |
| Audit log contains no raw keys and no restricted text | PASS | entries=135, no_raw_keys=True |

## Chunking Experiment (Step 10: Chapters vs Subsections)

Tested Employee Handbook & precision-trap questions **Q15–Q35** (21 questions) across both chunking settings (no LLM required):
- **Whole `##` chapters (`section`):** 68 total chunks in `company_docs_section` (~450 words per handbook chapter)
- **`###` subsections (`subsection`):** 237 total chunks in `company_docs_subsection` (~100 words per handbook subsection)

| Setting | Chapter/Doc Hit@5 (Q15–Q35) | Exact Subsection Metadata in Top 5 | Top-1 Exact Subsection |
| --- | --- | --- | --- |
| `section` (whole `##` chapters) | 6/21 (28.6%) | 1/21 (4.8%) | 1/21 (4.8%) |
| `subsection` (`###` pieces) | 21/21 (100.0%) | 21/21 (100.0%) | 17/21 (81.0%) |

### Per-Question Comparison (Q15–Q35)

| # | Part | Chapter Mode Top Chunks (`section`) | Subsection Mode Top Chunks (`subsection`) | Precision Winner |
| --- | --- | --- | --- | --- |
| 15 | B | _empty_ | `all-employee-handbook::5.3`, `all-employee-handbook::26.1` | subsection (pins exact section) |
| 16 | B | _empty_ | `all-employee-handbook::5.4`, `all-employee-handbook::26.1` | subsection (pins exact section) |
| 17 | B | `all-employee-handbook::6` | `all-employee-handbook::6.6`, `all-employee-handbook::24.8`, `all-employee-handbook::26.4` | subsection (pins exact section) |
| 18 | B | _empty_ | `all-employee-handbook::7.4` | subsection (pins exact section) |
| 19 | B | _empty_ | `all-employee-handbook::8.3`, `all-employee-handbook::26.2` | subsection (pins exact section) |
| 20 | B | _empty_ | `all-employee-handbook::8.5`, `all-employee-handbook::26.2` | subsection (pins exact section) |
| 21 | B | `all-employee-handbook::9` | `all-employee-handbook::9.2` | subsection (pins exact section) |
| 22 | B | `all-employee-handbook::22` | `all-employee-handbook::22.2`, `all-employee-handbook::10.3` | subsection (pins exact section) |
| 23 | B | _empty_ | `all-employee-handbook::11.5` | subsection (pins exact section) |
| 24 | B | _empty_ | `all-employee-handbook::19.4` | subsection (pins exact section) |
| 25 | B | _empty_ | `all-employee-handbook::20.3` | subsection (pins exact section) |
| 26 | B | `all-employee-handbook::21` | `all-employee-handbook::21.2`, `all-employee-handbook::21.3` | subsection (pins exact section) |
| 27 | B | _empty_ | `all-employee-handbook::8.6`, `all-employee-handbook::22.3` | subsection (pins exact section) |
| 28 | B | _empty_ | `all-employee-handbook::23.5` | subsection (pins exact section) |
| 29 | B | `all-employee-handbook::24`, `all-employee-handbook::4` | `all-employee-handbook::24.2`, `all-employee-handbook::4.5`, `all-employee-handbook::4.2` | subsection (pins exact section) |
| 30 | B | _empty_ | `all-employee-handbook::18.8` | subsection (pins exact section) |
| 31 | C | `all-incident-runbook::post-incident-review`, `all-incident-runbook::response-times`, `all-code-of-conduct::conflicts-of-interest` | `all-incident-runbook::post-incident-review`, `all-employee-handbook::19.8`, `all-employee-handbook::17.4` | tie (both hit) |
| 32 | C | _empty_ | `all-employee-handbook::3.6`, `all-employee-handbook::27.4`, `all-employee-handbook::26.4` | subsection (pins exact section) |
| 33 | C | `all-it-security-handbook::devices`, `all-employee-handbook::26` | `all-employee-handbook::26.3`, `all-employee-handbook::9.3`, `all-employee-handbook::11.3` | subsection (pins exact section) |
| 34 | C | `all-employee-handbook::3`, `all-employee-handbook::20` | `all-employee-handbook::3.5`, `all-employee-handbook::26.4`, `all-employee-handbook::27.4` | subsection (pins exact section) |
| 35 | C | `all-incident-runbook::escalation`, `all-incident-runbook::response-times` | `all-incident-runbook::escalation`, `all-employee-handbook::13.6`, `all-employee-handbook::19.3` | subsection (pins exact section) |

### Key Findings (Precision vs Context)
- **Whole `##` chapters (`section`)** pack 6–12 subsections (~450 words) into a single chunk. Even when the right chapter is retrieved, its metadata only carries the chapter number (e.g. `5`, `19`) rather than the exact subsection (`5.3`, `19.3`, `19.8`), and cross-encoder scores drop when multiple unrelated subsections dilute the passage (or mix nearby numbers like 5-min ack vs 10-min escalation in Q35).
- **`###` subsections (`subsection`)** keep each rule focused (~100 words) with exact `section_number` metadata, yielding **100% Hit@5** and exact subsection citations on Q15–Q35. The trade-off is that multi-subsection answers (like Q26 spanning `21.2` and `21.3`) require retrieving and combining two separate chunks.
