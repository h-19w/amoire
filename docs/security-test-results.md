# Security test results — section 5.7

Executed 2026-12-05 11:35 by `tools/security_tests.py` against the
application over its real routes. **15 of 15 passed.**

| # | Test | Expected result | Outcome |
|---|---|---|---|
| 1 | Open another user's item URL | 404 | PASS |
| 2 | Edit another user's item | 404 and unchanged | PASS |
| 3 | Delete another user's item | 404 and record still exists | PASS |
| 4 | Add another user's item to my outfit | rejected, nothing written | PASS |
| 5 | Log a wear for another user's outfit | rejected, wear_count unchanged | PASS |
| 6 | Request another user's image | 404, no image | PASS |
| 7 | Submit user_id / role / wear_count in the form | extra fields ignored | PASS |
| 8 | Open an inner page without signing in | redirect to login | PASS |
| 9 | State change without a CSRF token | 400/403, nothing changed | PASS |
| 10 | Submit ' OR 1=1 -- in login and search | treated as plain text | PASS |
| 11 | Six wrong passwords in a row | account locked | PASS |
| 12 | Upload .php renamed .jpg, and a 20 MB image | both rejected, nothing stored | PASS |
| 13 | Reuse the session cookie after signing out | no longer valid | PASS |
| 14 | Open the reports as user A | only A's data appears | PASS |
| 15 | Inspect password_hash in the database | hashes only | PASS |

Details:

- **1.** Open another user's item URL — got 404
- **2.** Edit another user's item — 404, Reid & Taylor Men Check Purple Shirts -> Reid & Taylor Men Check Purple Shirts
- **3.** Delete another user's item — 404, exists=1
- **4.** Add another user's item to my outfit — 404, rows 37 -> 37
- **5.** Log a wear for another user's outfit — 404, wears 8 -> 8
- **6.** Request another user's image — got 404
- **7.** Submit user_id / role / wear_count in the form — stored user_id=4, role=user
- **8.** Open an inner page without signing in — 302 -> /login?next=/t/clothing_item
- **9.** State change without a CSRF token — 400
- **10.** Submit ' OR 1=1 -- in login and search — login 401, search 200
- **11.** Six wrong passwords in a row — attempts [401, 401, 401, 401, 401, 429], locked_until=2026-12-05 11:50:28
- **12.** Upload .php renamed .jpg, and a 20 MB image — php.jpg -> 200 (stored=no), 20MB -> 413
- **13.** Reuse the session cookie after signing out — 302
- **14.** Open the reports as user A — own present=True, other present=False
- **15.** Inspect password_hash in the database — 5 accounts checked
