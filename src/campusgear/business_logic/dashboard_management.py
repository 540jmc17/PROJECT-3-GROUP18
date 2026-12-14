"""
Module Name: dashboard_management.py
Description:
    Dashboard component of CampusGear's Business Logic Layer. Calculates the
    staff equipment dashboard totals (Requirement 24) from the saved
    equipment, reservation, and loan records: total items, available items,
    reserved items, checked-out items, items unavailable for repair or
    maintenance, and overdue loans.

    Each equipment item is counted in exactly one availability group, so the
    available, reserved, checked-out, and repair/maintenance totals add up to
    the total number of items:
      - Checked out: the item's status is 'checked_out'.
      - Repair/maintenance: any status other than available, reserved, or
        checked_out (currently 'maintenance'). These items are never counted
        as available (Requirement 24, acceptance criterion 8).
      - Reserved: the item's status is 'reserved', or it is 'available' but
        has an outstanding reservation (status 'reserved'). This matches
        staff checkout, where an outstanding reservation blocks direct checkout.
      - Available: the item's status is 'available' and it has no
        outstanding reservation.
    A loan is overdue when it is still checked out (not returned) and its
    expected return date is before today's KU campus date.
Inputs:
    The Flask application's DATABASE configuration value and, optionally, a
    reference date used by tests in place of today's campus date.
Outputs:
    A dictionary of dashboard totals and the date used for the overdue count.
Implementation Authors:
    Nathanael Getahun and Zema Samuel, with substantial code-drafting
    assistance from Claude (Anthropic).
Creation Date:
    December 2, 2026.
Revisions:
    December 4, 2026: Req 23 implemented by Pranav Reddy and OpenAI Codex.
    December 10, 2026: Added monthly reservation and usage totals for
    Requirements 31 and 34 implemented by Jake Crawford and John Pannell with 
    OpenAI Codex assistance.
Documentation Attribution:
    Nathanael Getahun and Zema Samuel, with assistance from Claude (Anthropic).
External Sources / AI Attribution:
    Drafted with Claude (Anthropic). Uses Python, Flask, SQLite, the project's
    db.transaction helper, and reservation_today() from reservation_management.
Code Origin:
    Newly written for EECS 581 Project 3, Sprint 3, Requirement 24.
Preconditions:
    A Flask application context is active and DATABASE identifies an
    initialized database with equipment, reservations, and loans. The staff
    dashboard route enforces staff access before calling this module.
Postconditions:
    Totals are read from saved records on every call, so a page reload shows
    the latest values. No records are modified.
Errors:
    Database errors propagate to the caller.
"""

from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone

from flask import current_app

from ..db import transaction
from .loan_management import OVERDUE_LOAN_FILTER
from .reservation_management import CAMPUS_TIMEZONE, reservation_today


# ---------------------------------------------------------------------------
# Requirement 24: Equipment dashboard totals
# ---------------------------------------------------------------------------

# One pass over the equipment table places each item in a single group.
# An outstanding reservation is one whose status is still 'reserved'.
EQUIPMENT_TOTALS = """
    SELECT
        COUNT(*) AS total,
        COALESCE(SUM(status = 'checked_out'), 0) AS checked_out,
        COALESCE(SUM(status = 'reserved'
            OR (status = 'available' AND has_reservation)), 0) AS reserved,
        COALESCE(SUM(status = 'available' AND NOT has_reservation), 0) AS available,
        COALESCE(SUM(status NOT IN ('available', 'reserved', 'checked_out')), 0)
            AS unavailable
    FROM (
        SELECT e.status, EXISTS (
            SELECT 1 FROM reservations AS r
            WHERE r.equipment_id = e.id AND r.status = 'reserved'
        ) AS has_reservation
        FROM equipment AS e
    )
"""

OVERDUE_LOANS = f"SELECT COUNT(*) FROM loans AS l WHERE {OVERDUE_LOAN_FILTER}"


def get_dashboard_totals(*, today=None):
    """Calculate the staff dashboard totals from the current saved records.

    Args:
        today (date, optional): The date used to decide which loans are
            overdue. Defaults to the current KU campus date.

    Returns:
        dict: Integer totals for total, available, reserved, checked_out,
            unavailable (repair or maintenance), and overdue_loans, plus
            as_of, the YYYY-MM-DD date used for the overdue count.
    """
    if today is None:
        today = reservation_today()
    as_of = today.isoformat()

    with transaction(current_app.config["DATABASE"]) as connection:
        totals = dict(connection.execute(EQUIPMENT_TOTALS).fetchone())
        # Due dates use YYYY-MM-DD text, so text comparison compares dates.
        totals["overdue_loans"] = connection.execute(OVERDUE_LOANS, (as_of,)).fetchone()[0]

    totals["as_of"] = as_of
    return totals


# Requirements 31 and 34: Count saved activity in the selected campus month.
MONTHLY_ACTIVITY = """
    SELECT
        (SELECT COUNT(*) FROM reservations
         WHERE julianday(created_at) >= julianday(:starts_at)
           AND (:ends_at IS NULL OR julianday(created_at) < julianday(:ends_at))
        ) AS reservations_created,
        (SELECT COUNT(*) FROM loans
         WHERE checkout_date BETWEEN :first_day AND :last_day
        ) AS checkouts,
        (SELECT COUNT(*) FROM loans
         WHERE actual_return_date BETWEEN :first_day AND :last_day
        ) AS returns
"""


def get_monthly_activity(month):
    """Count reservation creations, checkouts, and returns in a campus month."""
    first_day = month.replace(day=1)
    last_day = month.replace(day=monthrange(month.year, month.month)[1])
    next_month = last_day + timedelta(days=1) if last_day < date.max else None

    # Reservations use UTC timestamps. Loan activity is already in campus dates.
    starts_at = datetime.combine(first_day, time.min, CAMPUS_TIMEZONE)
    ends_at = datetime.combine(next_month, time.min, CAMPUS_TIMEZONE) if next_month else None
    bounds = {
        "first_day": first_day.isoformat(),
        "last_day": last_day.isoformat(),
        "starts_at": starts_at.astimezone(timezone.utc).isoformat(),
        "ends_at": ends_at.astimezone(timezone.utc).isoformat() if ends_at else None,
    }
    with transaction(current_app.config["DATABASE"]) as connection:
        return dict(connection.execute(MONTHLY_ACTIVITY, bounds).fetchone())