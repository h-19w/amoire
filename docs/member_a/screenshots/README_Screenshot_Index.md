# Database verification screenshot index (user-provided MySQL Workbench evidence)

- `01_Table_Row_Counts.png` — Six table counts: 3 / 14 / 24 / 9 / 18 / 12.
- `02_Views_Registered.png` — Two views listed.
- `03_Triggers_Registered.png` — Seven triggers listed.
- `04_Procedure_Registered.png` — sp_stale_items stored procedure listed.
- `05_View_Item_Wear_Statistics.png` — 24 clothing item rows returned.
- `06_View_Outfit_Details.png` — 18 outfit / item association rows.
- `07_Cursor_Stale_Items.png` — Four not-worn / 90-day-old items reported for user 1.
- `08_Trigger_Insert_Rollback_2_3_2.png` — Before insert 2, after insert 3, rollback 2.
- `09_Constraints_List_Part_1.png` — Primary / foreign / unique / check constraints upper section.
- `10_Constraints_List_Part_2.png` — Additional user and wear history constraints.
- `11_Not_Null_Columns_Part_1.png` — Non-null columns upper section.
- `12_Not_Null_Columns_Part_2.png` — Non-null columns lower section.
- `13_EER_Reverse_Engineered.png` — Final ERD screenshot, widened by user.
- `14_Application_Account_Grants_Redacted.png` — SHOW GRANTS result only; original SQL containing password omitted.

**Excluded:** `image(20261204-123552).webp` (user explicitly requested exclusion), initial ERD screenshots, and duplicate interim view screenshots. The grants image was cropped to exclude credential-containing SQL text.
