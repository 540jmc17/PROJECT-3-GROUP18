# Name: test_return_reminders.py
# Description: Tests for Requirement 30 (display equipment return reminders
#              within the website). Follows the Requirement 30 verification
#              steps: a due-soon reminder naming the item and date, overdue
#              labels, privacy between students, reminders clearing after a
#              return, and reminders following an extended due date.
# Programmer: Karim Lakhani and Ahmed Gharib, with code-drafting assistance
#             from Claude (Anthropic).
# Dates: December 11, 2026
# Revisions: None
# Preconditions: conftest.py seeds Student A's Raspberry Pi Kit (KU-001, loan 1)
#                and Student B's Camera Kit (KU-002, loan 2), both due
#                2026-11-10. The fixture below fixes the campus date.
# Postconditions: Each test runs against its own temporary database.
# Errors: Assertion failures identify the broken acceptance criterion.

from datetime import date

import pytest

from campusgear.business_logic.loan_management import (
    REMINDER_DAYS, describe_due_date, get_return_reminders,
)
from campusgear.db import transaction
from conftest import STAFF, STUDENT_A, STUDENT_B, get_token, login, logout


HOME = "/student"
DUE_DATES = "/student/loans/active"


@pytest.fixture()
def today(monkeypatch):
    """Set the campus date used by the reminder logic and the student pages."""
    def set_today(value):
        for module in ("campusgear.business_logic.loan_management",
                       "campusgear.presentation.student"):
            monkeypatch.setattr(f"{module}.reservation_today", lambda: value)
    set_today(date(2026, 11, 8))   # two days before the seeded due date
    return set_today


def set_due_date(app, loan_id, due_date):
    with transaction(app.config["DATABASE"]) as connection:
        connection.execute("UPDATE loans SET due_date = ? WHERE id = ?", (due_date, loan_id))


@pytest.mark.parametrize("due,kind,label", [
    ("2026-11-07", "overdue", "Overdue by 1 day"),
    ("2026-11-05", "overdue", "Overdue by 3 days"),
    ("2026-11-08", "due_soon", "Due today"),
    ("2026-11-09", "due_soon", "Due tomorrow"),
    ("2026-11-11", "due_soon", "Due in 3 days"),
    ("2026-11-12", None, ""),
])
def test_describe_due_date(due, kind, label):
    # AC 2 and 3: the reminder period and the overdue rule.
    assert REMINDER_DAYS == 3
    reminder = describe_due_date(due, date(2026, 11, 8))
    assert (reminder["kind"], reminder["label"]) == (kind, label)


def test_due_soon_reminder_on_home_page(client, today):
    # Verification 1-3: the reminder names the item and expected return date.
    login(client, STUDENT_A)
    page = client.get(HOME).get_data(as_text=True)
    assert 'id="return-reminders"' in page
    assert ("Due in 2 days: Raspberry Pi Kit (KU-001), expected back\n"
            '              <time datetime="2026-11-10">2026-11-10</time>.') in page
    assert 'href="/student/loans/active">See all due dates' in page


def test_due_dates_page_labels_due_soon_and_overdue(client, seeded_app, today):
    # Verification 4-5: an overdue loan is identified as overdue.
    login(client, STUDENT_A)
    page = client.get(DUE_DATES).get_data(as_text=True)
    assert '<span class="status-badge reminder-due_soon">Due in 2 days</span>' in page
    today(date(2026, 11, 12))
    page = client.get(DUE_DATES).get_data(as_text=True)
    assert '<span class="status-badge reminder-overdue">Overdue by 2 days</span>' in page


def test_overdue_loans_stay_in_overdue_notice_not_duplicated(client, today):
    # Overdue items keep the Requirement 23 notice; the due-soon box omits them.
    today(date(2026, 11, 12))
    login(client, STUDENT_A)
    page = client.get(HOME).get_data(as_text=True)
    assert 'id="overdue-notices"' in page
    assert 'id="return-reminders"' not in page


def test_loans_outside_reminder_period_get_no_reminder(client, today):
    today(date(2026, 11, 1))   # nine days before the due date
    login(client, STUDENT_A)
    assert 'id="return-reminders"' not in client.get(HOME).get_data(as_text=True)
    page = client.get(DUE_DATES).get_data(as_text=True)
    assert "Raspberry Pi Kit" in page and "status-badge reminder-" not in page


def test_reminders_are_private(client, seeded_app, today):
    # AC 5 / Verification 6: each student sees only their own reminders.
    login(client, STUDENT_A)
    page = client.get(HOME).get_data(as_text=True) + client.get(DUE_DATES).get_data(as_text=True)
    assert "Raspberry Pi Kit" in page and "Camera Kit" not in page
    logout(client)
    login(client, STUDENT_B)
    page = client.get(HOME).get_data(as_text=True) + client.get(DUE_DATES).get_data(as_text=True)
    assert "Camera Kit" in page and "Raspberry Pi Kit" not in page
    with seeded_app.app_context():
        assert [r["asset_id"] for r in get_return_reminders(2, today=date(2026, 11, 8))] == ["KU-002"]


def test_returned_loan_clears_reminder(client, today):
    # AC 6 / Verification 7-8: after a staff return, no reminder remains.
    today(date(2026, 11, 12))
    login(client, STAFF)
    client.post("/staff/returns", data=dict(loan_id=1, actual_return_date="2026-11-12",
                                            condition="good", csrf_token=get_token(client)))
    logout(client)
    login(client, STUDENT_A)
    home = client.get(HOME).get_data(as_text=True)
    due_dates = client.get(DUE_DATES).get_data(as_text=True)
    assert 'id="overdue-notices"' not in home and 'id="return-reminders"' not in home
    assert "status-badge reminder-" not in due_dates


def test_extended_due_date_updates_reminder(client, seeded_app, today):
    # AC 7 / Verification 9: the reminder follows the saved due date.
    login(client, STUDENT_A)
    assert "Due in 2 days" in client.get(HOME).get_data(as_text=True)
    set_due_date(seeded_app, 1, "2026-11-09")
    page = client.get(HOME).get_data(as_text=True)
    assert "Due tomorrow" in page and '<time datetime="2026-11-09">' in page
    set_due_date(seeded_app, 1, "2026-11-20")
    assert 'id="return-reminders"' not in client.get(HOME).get_data(as_text=True)


def test_extension_through_staff_page_updates_reminder(client, seeded_app, today, monkeypatch):
    # The same check through the real Requirement 28 extension page.
    monkeypatch.setattr("campusgear.presentation.staff.reservation_today",
                        lambda: date(2026, 11, 8), raising=False)
    login(client, STAFF)
    # Extensions only move a due date later: November 10 becomes November 11.
    response = client.post("/staff/loans/extend", data=dict(
        loan_id=1, new_due_date="2026-11-11", csrf_token=get_token(client)))
    assert response.status_code == 303
    logout(client)
    login(client, STUDENT_A)
    page = client.get(HOME).get_data(as_text=True)
    assert "Due in 3 days" in page and '<time datetime="2026-11-11">' in page
