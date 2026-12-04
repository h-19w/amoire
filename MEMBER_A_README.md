# Amoire / CPS3740 — Member A database delivery

Responsible: Member A (Database Architect). This folder contains the **Member A add-on files**, not a complete application. It should be copied into the existing team repository without deleting or replacing the existing `templates`, `static`, `demo_images`, or other members' files.

## Files
- `sql/schema.sql`: 6 relational tables and constraints.
- `sql/routines.sql`: 7 triggers and one cursor-based procedure.
- `sql/seed.sql`: 24 sourced catalog product entries plus explicitly labelled **synthetic demo fixtures** (accounts, outfits, wear logs).
- `sql/views.sql`: 2 reporting views.
- `sql/verification.sql`: MySQL verification / transaction rollback tests.
- `sql/provision_account_TEMPLATE.sql`: commented credentials-free template, NOT the actual account password.
- `docs/member_a/sourced_clothing_records.csv` and `data_provenance.json`: provenance and transformation/limitations.
- `docs/member_a/screenshots/`: genuine MySQL Workbench captures from Member A, including ERD and grants proof with SQL password section removed.
- `docs/member_a/ERD.dot`: machine-readable diagram source; screenshot `screenshots/13_EER_Reverse_Engineered.png` reflects the actual MySQL schema.

## Tested in Member A's local MySQL Workbench (2026-12-04)
Counts: user=3, category=14, clothing_item=24, outfit=9, outfit_item=18, wear_history=12. Two views and seven triggers registered; one stored procedure registered and successfully returned stale items; wear insert trigger changed count 2->3 and ROLLBACK restored 2. PK/FK/UNIQUE/CHECK and NOT NULL metadata were queried; reverse-engineered EER diagram generated; application account SHOW GRANTS returned restricted schema permissions.

**Limits of the evidence:** registration in MySQL does not prove all 7 triggers' error paths work; all security requirements and Flask authentication/IDOR safeguards remain for team integration and QA. A source catalog cannot substantiate real user ownership, outfit events or wear dates. Those are clearly synthetic fixtures. Source metadata were manually transcribed from a publicly visible dataset excerpt; not downloaded as a verified original CSV file.

## Installation on a fresh empty MySQL schema ONLY
Run: `schema.sql` -> `routines.sql` -> `seed.sql` -> `views.sql` -> `verification.sql`. Do **not** rerun create/seed on an already populated database. Coordinate all column changes with Member C, and avoid rewriting existing team templates.

The Flask account was created locally as `amoire_app`@`localhost` (for same-host development only), but account creation is **not** portable via these files. Member C must configure their own environment and connection; never publish database passwords, .env files, or private session secrets. Permissions are SELECT/INSERT/UPDATE/DELETE/EXECUTE on `amoire` only, with no global DDL access.
