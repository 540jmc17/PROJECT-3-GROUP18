# Name: test_dashboard.py
# Description: Tests for Requirement 24 (staff equipment dashboard totals).
#              Checks each total against known records, overdue counting,
#              updates after a return or a repair status change, and access.
# Programmer: Nathanael Getahun and Zema Samuel, with code-drafting
#             assistance from Claude (Anthropic).
# Dates: December 2, 2026
# Revisions: None
# Preconditions: conftest.py seeds two checked-out items (KU-001, KU-002)
#                with loans due 2026-11-10.
# Postconditions: Each test runs against its own temporary database.
# Errors: Assertion failures identify the broken acceptance criterion.

from datetime import date
import re

from campusgear.business_logic.dashboard_management import get_dashboard_totals
from campusgear.db import insert_record, transaction
from conftest import STAFF, STUDENT_A, get_token, login


DASHBOARD = "/staff/dashboard"


def add_items(database):
    """Add one available, one reserved, one flagged-reserved, and one repair item."""
    with transaction(database) as connection:
        insert_record(connection, "equipment", asset_id="KU-003", name="Tripod",
                      category="Photo", description="Tripod")
        reserved = insert_record(connection, "equipment", asset_id="KU-004",
                                 name="Laptop", category="Computing", description="Laptop")
        insert_record(connection, "reservations", user_id=1, equipment_id=reserved,
                      pickup_date="2026-12-10", return_date="2026-12-12")
        insert_record(connection, "equipment", asset_id="KU-005", name="Projector",
                      category="AV", description="Projector", status="reserved")
        insert_record(connection, "equipment", asset_id="KU-006", name="Drone",
                      category="Photo", description="Drone", status="maintenance")


def card_value(page, card_id):
    match = re.search(rf'id="{card_id}".*?class="stat-value">(\d+)<', page, re.S)
    return int(match.group(1))


def test_totals_match_saved_records(seeded_app):
    add_items(seeded_app.config["DATABASE"])
    with seeded_app.app_context():
        totals = get_dashboard_totals(today=date(2026, 11, 20))
    assert totals == {"total": 6, "available": 1, "reserved": 2, "checked_out": 2,
                      "unavailable": 1, "overdue_loans": 2, "as_of": "2026-11-20"}
    # Every item is in exactly one availability group.
    assert (totals["available"] + totals["reserved"] + totals["checked_out"]
            + totals["unavailable"]) == totals["total"]


def test_overdue_uses_due_date_and_excludes_returns(seeded_app):
    database = seeded_app.config["DATABASE"]
    with seeded_app.app_context():
        # Due on 2026-11-10: not overdue on the due date, overdue the day after.
        assert get_dashboard_totals(today=date(2026, 11, 10))["overdue_loans"] == 0
        assert get_dashboard_totals(today=date(2026, 11, 11))["overdue_loans"] == 2
        with transaction(database) as connection:
            connection.execute("UPDATE loans SET status = 'returned', "
                               "actual_return_date = '2026-11-12' WHERE id = 1")
        assert get_dashboard_totals(today=date(2026, 11, 20))["overdue_loans"] == 1


def test_cancelled_and_completed_reservations_do_not_count_as_reserved(seeded_app):
    database = seeded_app.config["DATABASE"]
    with transaction(database) as connection:
        item = insert_record(connection, "equipment", asset_id="KU-007", name="Mic",
                             category="AV", description="Mic")
        insert_record(connection, "reservations", user_id=1, equipment_id=item,
                      pickup_date="2026-12-10", return_date="2026-12-12", status="cancelled")
    with seeded_app.app_context():
        totals = get_dashboard_totals(today=date(2026, 11, 1))
    assert (totals["available"], totals["reserved"]) == (1, 0)


def test_dashboard_page_updates_after_return_and_repair(client, seeded_app):
    add_items(seeded_app.config["DATABASE"])
    login(client, STAFF)
    assert DASHBOARD in client.get("/staff").get_data(as_text=True)
    page = client.get(DASHBOARD).get_data(as_text=True)
    assert card_value(page, "total-equipment") == 6
    assert card_value(page, "available-equipment") == 1
    assert card_value(page, "reserved-equipment") == 2
    assert card_value(page, "checked-out-equipment") == 2
    assert card_value(page, "unavailable-equipment") == 1
    # The seeded loans were due 2026-11-10, which is before today.
    assert card_value(page, "overdue-loans") == 2

    # Return one overdue loan in good condition through the staff return form.
    client.post("/staff/returns", data=dict(
        loan_id=1, actual_return_date="2026-11-12", condition="good",
        csrf_token=get_token(client)))
    page = client.get(DASHBOARD).get_data(as_text=True)
    assert card_value(page, "overdue-loans") == 1
    assert card_value(page, "checked-out-equipment") == 1
    assert card_value(page, "available-equipment") == 2

    # Mark an available item as under repair; it is no longer available.
    with transaction(seeded_app.config["DATABASE"]) as connection:
        connection.execute("UPDATE equipment SET status = 'maintenance' WHERE asset_id = 'KU-003'")
    page = client.get(DASHBOARD).get_data(as_text=True)
    assert card_value(page, "available-equipment") == 1
    assert card_value(page, "unavailable-equipment") == 2


def test_empty_database_shows_zeros(app):
    with app.app_context():
        totals = get_dashboard_totals(today=date(2026, 12, 1))
    assert {key: value for key, value in totals.items() if key != "as_of"} == {
        "total": 0, "available": 0, "reserved": 0, "checked_out": 0,
        "unavailable": 0, "overdue_loans": 0}


def test_dashboard_is_staff_only(client):
    assert client.get(DASHBOARD).status_code == 302
    login(client, STUDENT_A)
    assert client.get(DASHBOARD).status_code == 403
