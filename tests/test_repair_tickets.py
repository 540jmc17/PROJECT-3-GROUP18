# Name: test_repair_tickets.py
# Description: Tests for Requirement 19 (staff create and manage repair
#              tickets). Follows the Requirement 19 verification steps:
#              create a ticket for an item, see it in the staff list with the
#              right item, update its status and information, confirm the
#              change persists, and confirm students cannot use the controls.
# Programmer: Karim Lakhani and Ahmed Gharib, with code-drafting assistance
#             from Claude (Anthropic).
# Dates: December 5, 2026
# Revisions: None
# Preconditions: conftest.py seeds Student A (id 1), Student B (id 2), staff
#                (id 3), and equipment KU-001 (id 1) and KU-002 (id 2).
# Postconditions: Each test runs against its own temporary database.
# Errors: Assertion failures identify the broken acceptance criterion.

import pytest

from campusgear.business_logic.maintenance_damage_management import (
    RepairTicketError, create_repair_ticket,
)
from campusgear.db import get_record, insert_record, transaction
from conftest import STAFF, STUDENT_A, get_token, login


PAGE = "/staff/repair-tickets"


def create(client, **fields):
    data = dict(equipment_id=1, description="Screen flickers when powered on.",
                csrf_token=get_token(client))
    data.update(fields)
    return client.post(PAGE, data=data)


def update(client, ticket_id=1, **fields):
    data = dict(description="Screen flickers when powered on.", status="in_progress",
                staff_notes="Replacement cable ordered.", csrf_token=get_token(client))
    data.update(fields)
    return client.post(f"{PAGE}/{ticket_id}", data=data)


def ticket_rows(database):
    with transaction(database) as connection:
        return [dict(row) for row in connection.execute(
            "SELECT * FROM repair_tickets ORDER BY id")]


def add_damage_report(database, equipment_id=1):
    with transaction(database) as connection:
        return insert_record(connection, "damage_reports", user_id=1,
                             equipment_id=equipment_id, description="Cracked case.")


def test_staff_creates_ticket_and_sees_it_listed(client, seeded_app):
    login(client, STAFF)
    # AC 1: the staff home links to the repair-ticket option.
    assert PAGE in client.get("/staff").get_data(as_text=True)
    # AC 2: every item is offered in the equipment selector.
    page = client.get(PAGE).get_data(as_text=True)
    assert "Raspberry Pi Kit (KU-001)" in page and "Camera Kit (KU-002)" in page
    assert "No repair tickets" in page

    # AC 3-4: a submitted status and creator are ignored; new tickets start open.
    response = create(client, status="completed", created_by=1)
    assert response.status_code == 303
    page = client.get(PAGE).get_data(as_text=True)
    assert "Repair ticket #1 opened for Raspberry Pi Kit (KU-001)." in page
    assert "Screen flickers when powered on." in page
    assert "Opened by Staff Member" in page

    [ticket] = ticket_rows(seeded_app.config["DATABASE"])
    assert ticket["equipment_id"] == 1 and ticket["status"] == "open"
    assert ticket["created_by"] == 3 and ticket["damage_report_id"] is None


def test_ticket_does_not_change_equipment_status(client, seeded_app):
    # Tickets only track the repair; Requirement 17 owns the item's status.
    login(client, STAFF)
    create(client)
    update(client, status="completed")
    with transaction(seeded_app.config["DATABASE"]) as connection:
        assert get_record(connection, "equipment", 1)["status"] == "checked_out"


def test_staff_updates_ticket_and_change_persists(client, seeded_app):
    login(client, STAFF)
    create(client)
    # AC 6: description, status, and notes can all be changed.
    response = update(client, description="Display cable replaced; testing.",
                      status="completed")
    assert response.status_code == 303
    # AC 7: a fresh request (a refresh) still shows the saved values.
    page = client.get(PAGE).get_data(as_text=True)
    assert "Repair ticket #1 for Raspberry Pi Kit saved as Completed." in page
    page = client.get(PAGE).get_data(as_text=True)
    assert "Display cable replaced; testing." in page
    assert "Replacement cable ordered." in page
    assert 'value="completed" selected' in page
    assert "Last updated by Staff Member" in page

    [ticket] = ticket_rows(seeded_app.config["DATABASE"])
    assert (ticket["status"], ticket["updated_by"]) == ("completed", 3)
    assert ticket["updated_at"] is not None


def test_ticket_can_link_to_matching_damage_report(client, seeded_app):
    database = seeded_app.config["DATABASE"]
    report_id = add_damage_report(database, equipment_id=1)
    login(client, STAFF)
    assert f"Report #{report_id}" in client.get(PAGE).get_data(as_text=True)
    assert create(client, damage_report_id=report_id).status_code == 303
    assert ticket_rows(database)[0]["damage_report_id"] == report_id
    page = client.get(PAGE).get_data(as_text=True)
    assert "Cracked case." in page


def test_ticket_rejects_report_for_other_equipment(client, seeded_app):
    database = seeded_app.config["DATABASE"]
    report_id = add_damage_report(database, equipment_id=2)
    login(client, STAFF)
    response = create(client, equipment_id=1, damage_report_id=report_id)
    assert response.status_code == 400
    assert "different equipment item" in response.get_data(as_text=True)
    assert ticket_rows(database) == []


@pytest.mark.parametrize("fields,message", [
    ({"equipment_id": ""}, "Select the equipment item"),
    ({"equipment_id": 999}, "Select the equipment item"),
    ({"description": "   "}, "Describe the repair"),
    ({"description": "x" * 1001}, "under 1000 characters"),
    ({"damage_report_id": 999}, "does not exist"),
])
def test_invalid_ticket_is_rejected_and_form_kept(client, seeded_app, fields, message):
    login(client, STAFF)
    response = create(client, **fields)
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert message in page and "opened for" not in page
    assert ticket_rows(seeded_app.config["DATABASE"]) == []


def test_rejected_create_keeps_entered_values(client):
    login(client, STAFF)
    page = create(client, equipment_id=2, description="   ").get_data(as_text=True)
    assert 'value="2" selected' in page


@pytest.mark.parametrize("fields,message", [
    ({"status": "fixed"}, "valid ticket status"),
    ({"description": ""}, "Describe the repair"),
    ({"staff_notes": "x" * 1001}, "under 1000 characters"),
])
def test_invalid_update_does_not_save(client, seeded_app, fields, message):
    login(client, STAFF)
    create(client)
    before = ticket_rows(seeded_app.config["DATABASE"])
    update(client, **fields)
    assert message in client.get(PAGE).get_data(as_text=True)
    assert ticket_rows(seeded_app.config["DATABASE"]) == before


def test_update_missing_ticket(client):
    login(client, STAFF)
    update(client, ticket_id=42)
    assert "no longer exists" in client.get(PAGE).get_data(as_text=True)


def test_students_and_guests_cannot_manage_tickets(client, seeded_app):
    # AC 8: guests are sent to login and students are forbidden.
    assert client.get(PAGE).status_code == 302
    login(client, STUDENT_A)
    assert PAGE not in client.get("/student").get_data(as_text=True)
    assert client.get(PAGE).status_code == 403
    assert create(client).status_code == 403
    assert update(client).status_code == 403
    assert ticket_rows(seeded_app.config["DATABASE"]) == []


def test_csrf_is_required(client, seeded_app):
    login(client, STAFF)
    assert create(client, csrf_token="wrong").status_code == 400
    assert ticket_rows(seeded_app.config["DATABASE"]) == []


def test_business_layer_rechecks_staff_role(seeded_app):
    # Even if a route were misconfigured, a student ID cannot open a ticket.
    with seeded_app.test_request_context():
        with pytest.raises(RepairTicketError, match="Only staff"):
            create_repair_ticket(1, {"equipment_id": "1", "description": "Broken."})
