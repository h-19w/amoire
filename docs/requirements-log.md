# Requirements log — clarifications and corrections

Everything here changes what we must deliver. Keep it short and dated.

---

## 2026-12-03 — Joins: corrected by the lecturer

**Original brief**

> "Three join queries must be included out of which five must be outer joins"

That sentence contradicted itself, so it was on our list to ask about.

**Lecturer's correction (WeChat, 13:57, same day)**

He first repeated "…out of which five must be outer joins", then sent
"must be", then corrected it to:

> "Three join queries must be included out of which two must be outer joins"

**What we implement**

Three join queries in total, of which exactly two are outer joins:

| query | type | what it shows |
|---|---|---|
| Q07 | INNER JOIN | every item with its category |
| Q08 | LEFT OUTER JOIN | every item, plus the outfits that use it — `NULL` on the right for unused items |
| Q09 | RIGHT OUTER JOIN | every outfit, plus its wear records — `NULL` on the left for never-worn outfits |

`sql/05_queries.sql` contains these three as `Q07`–`Q09`.

**Optional extra, clearly marked**

`Q09b` emulates `FULL OUTER JOIN` with `LEFT … UNION … RIGHT`. It is not
required. Include it only if the report has room; it demonstrates that MySQL
has no `FULL OUTER JOIN` and that we know the standard emulation.

**Screenshot plan**

Each join query must be screenshotted so that the `NULL` rows are visible —
those are the whole point of an outer join. Crop tightly around the query and
its output, as requirement 16 asks.

**Knock-on effects**

- Requirement 6 in the checklist changes from "3 joins + 5 outer joins" to
  "3 joins, 2 of which are outer".
- The self-contradiction note in section 2 of the project document no longer
  needs to be raised with the lecturer — it is resolved.
- Member B's workload drops: five outer joins were never needed.

---

## Still open — needs a question to the lecturer

**Main form vs login screen.** Requirement 12 says "opening the application
must directly show the main form", while the security section requires a login.
Our resolution: the first page *is* the main form — visitors see the value
proposition and the sign-in panel on it; once authenticated, the same page
becomes the dashboard. Worth confirming this is acceptable before the demo.

**Shared-decimal display.** `cost_per_wear` is computed as
`ROUND(price / wear_count, 2)`. For items with `wear_count = 0` it returns
`NULL` rather than dividing by zero, and the UI shows an em dash. No action
needed, recorded so the marker does not read it as missing data.
