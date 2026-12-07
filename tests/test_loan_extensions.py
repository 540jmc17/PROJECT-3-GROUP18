# Name: test_loan_extensions.py
# Description: Tests for Requirement 28 (staff extension of an active loan's
#              return date when no reservation conflicts). Follows the
#              Requirement 28 verification steps: conflict rejection with the
#              original date kept, successful extension shown to staff and the
#              student, returned-loan rejection, and staff-only access.
# Programmer: Nathanael Getahun and Zema Samuel, with code-drafting
#             assistance from Claude (Anthropic).
# Dates: December 2, 2026
# Revisions: December 3, 2026: added the linked reservation date test, drafted by Claude
#              (Anthropic) for Zema Samuel.
# Preconditions: conftest.py seeds loan 1 (Student A, KU-001) and loan 2
#                (Student B, KU-002), both checked out 2026-11-03 and due
#                2026-11-10.
# Postconditions: Each test runs against its own temporary database.
# Errors: Assertion failures identify the broken acceptance criterion.

from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest

from campusgear.business_logic.loan_management import ExtensionError, extend_loan
from campusgear.db import get_record, insert_record, transaction
from conftest import STAFF, STUDENT_A, STUDENT_B, get_token, login, logout


EXTEND = "/staff/loans/extend"
TODAY = date(2026, 11, 5)


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    """Use a fixed campus date so the seeded 2026 loans stay extendable."""
    monkeypatch.setattr("campusgear.business_logic.loan_management.reservation_today",
                        lambda: TODAY)


def submit(client, **fields):
    data = dict(loan_id=1, new_due_date="2026-11-14", csrf_token=get_token(client))
    data.update(fields)
    return client.post(EXTEND, data=data)


def due_date(database, loan_id=1):
    with transaction(database) as connection:
        return get_record(connection, "loans", loan_id)["due_date"]


def reserve(database, user_id, pickup, until, status="reserved", equipment_id=1):
    with transaction(database) as connection:
        return insert_record(connection, "reservations", user_id=user_id,
                             equipment_id=equipment_id, pickup_date=pickup,
                             return_date=until, status=status)


def test_extension_saves_and_shows_to_staff_and_student(client, seeded_app):
    login(client, STAFF)
    assert EXTEND in client.get("/staff").get_data(as_text=True)
    page = client.get(EXTEND).get_data(as_text=True)
    assert "Raspberry Pi Kit (KU-001)" in page and "2026-11-10" in page

    # A submitted equipment or borrower ID cannot redirect the change.
    assert submit(client, equipment_id=2, user_id=2).status_code == 303
    page = client.get(EXTEND).get_data(as_text=True)
    assert "Return date extended." in page
    assert "is now due 2026-11-14 (was 2026-11-10)" in page
    assert due_date(seeded_app.config["DATABASE"]) == "2026-11-14"
    assert due_date(seeded_app.config["DATABASE"], 2) == "2026-11-10"
    # The staff return form shows the new due date too.
    assert "2026-11-03 to 2026-11-14" in client.get("/staff/returns").get_data(as_text=True)
    logout(client)

    # AC 9: the student's due-date page reflects the saved extension.
    login(client, STUDENT_A)
    page = client.get("/student/loans/active").get_data(as_text=True)
    assert "2026-11-14" in page and "2026-11-10" not in page


def test_conflicting_reservation_rejects_and_keeps_date(client, seeded_app):
    database = seeded_app.config["DATABASE"]
    reserve(database, user_id=2, pickup="2026-11-12", until="2026-11-15")
    login(client, STAFF)
    response = submit(client, new_due_date="2026-11-14")
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "Extension rejected" in page and "Student B" in page
    assert "2026-11-12 to 2026-11-15" in page
    assert "The return date stays 2026-11-10." in page
    # Submitted values are kept so staff can pick an earlier date.
    assert 'value="1" selected' in page and 'value="2026-11-14"' in page
    assert due_date(database) == "2026-11-10"

    # Extending up to the reservation's pickup date is allowed (touching dates).
    assert submit(client, new_due_date="2026-11-12").status_code == 303
    assert due_date(database) == "2026-11-12"


@pytest.mark.parametrize("pickup,until,status,equipment_id", [
    ("2026-11-20", "2026-11-22", "reserved", 1),   # after the extended period
    ("2026-11-12", "2026-11-15", "cancelled", 1),  # cancelled reservation
    ("2026-11-12", "2026-11-15", "completed", 1),  # completed reservation
    ("2026-11-12", "2026-11-15", "reserved", 2),   # different item
])
def test_non_conflicting_reservations_allow_extension(client, seeded_app, pickup, until,
                                                      status, equipment_id):
    database = seeded_app.config["DATABASE"]
    if equipment_id == 2:
        with transaction(database) as connection:
            connection.execute("UPDATE equipment SET status = 'available' WHERE id = 2")
    reserve(database, 2, pickup, until, status, equipment_id)
    login(client, STAFF)
    assert submit(client, new_due_date="2026-11-14").status_code == 303
    assert due_date(database) == "2026-11-14"


def test_loans_own_reservation_is_not_a_conflict(client, seeded_app):
    database = seeded_app.config["DATABASE"]
    with transaction(database) as connection:
        connection.execute("UPDATE loans SET reservation_id = 1 WHERE id = 1")
    login(client, STAFF)
    assert submit(client).status_code == 303
    assert due_date(database) == "2026-11-14"


@pytest.mark.parametrize("fields,message", [
    ({"new_due_date": ""}, "Enter a valid new return date"),
    ({"new_due_date": "2026-02-30"}, "Enter a valid new return date"),
    ({"new_due_date": "20261114"}, "Use YYYY-MM-DD"),
    ({"new_due_date": "2026-11-10"}, "must be later than the current return date (2026-11-10)"),
    ({"new_due_date": "2026-11-08"}, "must be later than the current return date"),
    ({"loan_id": ""}, "Select an active loan"),
    ({"loan_id": 999}, "Select an active loan"),
])
def test_invalid_extension_is_rejected(client, seeded_app, fields, message):
    login(client, STAFF)
    response = submit(client, **fields)
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert due_date(seeded_app.config["DATABASE"]) == "2026-11-10"


def test_new_date_cannot_be_in_the_past(seeded_app, monkeypatch):
    monkeypatch.setattr("campusgear.business_logic.loan_management.reservation_today",
                        lambda: date(2026, 11, 20))
    with seeded_app.app_context():
        with pytest.raises(ExtensionError, match="cannot be in the past"):
            extend_loan({"loan_id": 1, "new_due_date": "2026-11-15"})
    assert due_date(seeded_app.config["DATABASE"]) == "2026-11-10"


def test_returned_loan_cannot_be_extended(client, seeded_app):
    login(client, STAFF)
    client.post("/staff/returns", data=dict(
        loan_id=1, actual_return_date="2026-11-09", condition="good",
        csrf_token=get_token(client)))
    # The returned loan is no longer offered, and a direct submission is rejected.
    assert "Loan #1 ·" not in client.get(EXTEND).get_data(as_text=True)
    response = submit(client)
    assert response.status_code == 400
    assert "already been returned" in response.get_data(as_text=True)
    assert due_date(seeded_app.config["DATABASE"]) == "2026-11-10"


def test_extension_is_staff_only(client, seeded_app):
    assert client.get(EXTEND).status_code == 302
    assert submit(client).status_code == 302
    for account in (STUDENT_A, STUDENT_B):
        login(client, account)
        assert client.get(EXTEND).status_code == 403
        assert submit(client).status_code == 403
        logout(client)
    login(client, STAFF)
    assert submit(client, csrf_token="wrong").status_code == 400
    assert due_date(seeded_app.config["DATABASE"]) == "2026-11-10"


def test_competing_reservation_and_extension_do_not_both_win(seeded_app):
    """The extension's lock keeps its conflict check and update together."""
    from campusgear.business_logic.reservation_management import (
        ReservationError, create_reservation)

    database = seeded_app.config["DATABASE"]
    with transaction(database) as connection:
        connection.execute("UPDATE equipment SET status = 'available' WHERE id = 1")

    def attempt(action):
        with seeded_app.app_context():
            try:
                if action == "extend":
                    extend_loan({"loan_id": 1, "new_due_date": "2026-11-14"})
                else:
                    create_reservation(2, 1, "2026-11-12", "2026-11-15", today=TODAY)
            except (ExtensionError, ReservationError):
                return False
            return True

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(attempt, ["extend", "reserve"]))
    # Exactly one succeeds: either the extension or the overlapping reservation.
    assert sorted(results) == [False, True]


def test_extension_updates_the_linked_reservation_return_date(seeded_app):
    """Reservation lists must not keep showing the old date after an extension."""
    database = seeded_app.config["DATABASE"]
    with transaction(database) as connection:
        item = insert_record(connection, "equipment", asset_id="KU-200", name="Tripod",
                             category="Photography", description="Tripod.",
                             status="checked_out")
        reservation = insert_record(connection, "reservations", user_id=1,
                                    equipment_id=item, pickup_date="2026-11-03",
                                    return_date="2026-11-10", status="checked_out")
        loan = insert_record(connection, "loans", user_id=1, equipment_id=item,
                             reservation_id=reservation, checkout_date="2026-11-03",
                             due_date="2026-11-10")
    with seeded_app.app_context():
        extend_loan({"loan_id": str(loan), "new_due_date": "2026-11-20"}, today=TODAY)
    with transaction(database) as connection:
        saved = get_record(connection, "reservations", reservation)
    assert saved["return_date"] == "2026-11-20"
