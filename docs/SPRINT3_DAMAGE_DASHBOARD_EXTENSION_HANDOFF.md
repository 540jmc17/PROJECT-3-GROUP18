# Sprint 3 Handoff: Requirements 22, 24, and 28

Nathanael Getahun and Zema Samuel, December 2, 2026. Drafted with Claude (Anthropic) assistance.

## What was added

| Req | Who uses it | URL | Business logic |
|---|---|---|---|
| 22 Damage reports | Students submit and track their own | `/student/damage-reports` | `maintenance_damage_management.py` |
| 22 Damage reports | Staff view all and update status and notes | `/staff/damage-reports` | `maintenance_damage_management.py` |
| 24 Dashboard totals | Staff | `/staff/dashboard` | `dashboard_management.py` (new) |
| 28 Loan extensions | Staff | `/staff/loans/extend` | `extend_loan()` in `loan_management.py` |

Both home pages have new cards (student card 06, staff cards 06 to 08).

## Database change

One new table, `damage_reports`, added at the end of `schema.sql` and to `FIELDS` in `db.py`. It uses `CREATE TABLE IF NOT EXISTS`, so an existing local database picks it up the next time the app starts. No existing table changed.

Statuses: `submitted` (default), `in_review`, `resolved`, `dismissed`. `staff_notes` is never shown to students.

## Rules worth knowing

**Damage reports (22).** Any registered item can be reported. A report does not change the equipment's status; that is the job of repair tickets (Req 19) and the repair status (Req 17). Students only ever read rows where `user_id` is their own session ID.

**Dashboard (24).** Every item lands in exactly one group, so the four groups add up to the total:
- Checked out: `status = 'checked_out'`
- Under repair or maintenance: any status other than available, reserved, or checked_out
- Reserved: `status = 'reserved'`, or `available` with an outstanding (`'reserved'`) reservation
- Available: `available` with no outstanding reservation

Overdue loans are `checked_out`, not returned, and `due_date` before today's campus date.

**Extensions (28).** Staff pick an active loan and a later date. The extension is rejected, and the due date is left unchanged, when any outstanding reservation for the same item overlaps `checkout_date` to the new date (same overlap rule as `check_availability()`, so ending on the reservation's pickup day is allowed). Returned loans and past dates are rejected. The check and update run in one `BEGIN IMMEDIATE` transaction, so a new reservation cannot slip in between.

## December 3 fixes

Drafted by Claude (Anthropic) for Zema Samuel:

- An extension now also moves the linked reservation's return date later, so reservation lists match the loan.
- Damage descriptions and staff notes count each line break once against the 1000-character limit.
- Wide tables on the Req 22 and 28 pages scroll inside the page on narrow screens.

## Notes for other Sprint 3 pairs

- **Req 17 / 19 (repair status, repair tickets):** if you add a new equipment status such as `repair`, the dashboard already counts it under "Under repair or maintenance" and never as available. If repair tickets should link to a damage report, add a nullable `damage_report_id` column on your table rather than changing `damage_reports`.
- **Req 19:** we filled the previously empty `maintenance_damage_management.py`. Pull our branch first and add the repair ticket code below the damage report sections to avoid a merge conflict.
- **Req 23 (overdue notifications):** the overdue rule above matches `OVERDUE_LOANS` in `dashboard_management.py`, so you can reuse it to keep the counts consistent.
- **Req 14 (double bookings):** extensions already respect reservations, and `check_availability()` reads the updated `due_date`, so new reservations respect extensions.

## Tests

`tests/test_damage_reports.py`, `tests/test_dashboard.py`, `tests/test_loan_extensions.py` (42 tests). Full suite: 236 passed.
