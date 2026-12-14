"""
Module Name: test_equipment_management.py
Description: Tests Req 17 repair availability, Req 20 equipment editing,
and Req 27 equipment details and borrowing history.

Inputs: Temporary SQLite databases, seeded equipment/reservation/loan records,
and authenticated or unauthenticated Flask test-client requests.
Outputs: Passing or failing pytest results.

Implementation author: Jake Crawford and John Pannell, with OpenAI Codex
assistance.
Creation Date: December 6, 2026.
Reviewed by: Jake Crawford and John Pannell.
Documentation author: Jake Crawford and John Pannell.
External Sources / Attribution: Created with assistance from OpenAI Codex.
Uses standard Python, pytest, Flask, and SQLite APIs.
Code Origin: Newly written for EECS 581 Project 3, Requirements 17, 20, and 27.
"""

from datetime import date

import pytest

from campusgear.business_logic.equipment_management import get_equipment_history
from campusgear.business_logic.loan_management import CheckoutError, check_out_equipment
from campusgear.business_logic.reservation_management import (
    ReservationError, create_reservation,
)
from campusgear.db import get_record, insert_record, transaction
from conftest import STAFF, STUDENT_A, STUDENT_B, get_token, login, logout


EDIT = {
    "name": "Updated Field Recorder",
    "category": "Audio Equipment",
    "description": "Portable recorder with replacement microphones.",
    "condition": "excellent",
}


@pytest.fixture
def managed_item(seeded_app):
    """An available item without the existing fixtures' active loans."""
    with transaction(seeded_app.config["DATABASE"]) as connection:
        return insert_record(
            connection, "equipment", asset_id="KU-AUDIO-003", name="Field Recorder",
            category="Audio", description="Recorder with microphones", condition="good",
        )


def saved_item(app, item_id):
    with transaction(app.config["DATABASE"]) as connection:
        return get_record(connection, "equipment", item_id)


def edit(client, item_id, **overrides):
    data = dict(EDIT, csrf_token=get_token(client))
    data.update(overrides)
    return client.post(f"/staff/equipment/{item_id}/edit", data=data)


def repair(client, item_id, status="maintenance", **overrides):
    data = {"status": status, "csrf_token": get_token(client)}
    data.update(overrides)
    return client.post(f"/staff/equipment/{item_id}/repair", data=data)


def test_staff_edit_persists_and_reaches_catalog_and_details(client, seeded_app, managed_item):
    login(client, STAFF)
    form = client.get(f"/staff/equipment/{managed_item}/edit")
    assert form.status_code == 200
    assert "Recorder with microphones" in form.get_data(as_text=True)
    assert edit(client, managed_item, name="  Updated Field Recorder  ").status_code == 302
    record = saved_item(seeded_app, managed_item)
    for field, value in EDIT.items():
        assert record[field] == value

    logout(client)
    login(client, STUDENT_A)
    for path in ("/catalog", f"/equipment/{managed_item}"):
        response = client.get(path)
        assert response.status_code == 200
        page = response.get_data(as_text=True)
        for value in EDIT.values():
            assert value in page
    logout(client)
    login(client, STAFF)
    assert EDIT["name"] in client.get(
        f"/staff/equipment/{managed_item}/edit").get_data(as_text=True)


def test_edit_cannot_change_identity_or_availability(client, seeded_app, managed_item):
    login(client, STAFF)
    assert repair(client, managed_item).status_code == 302
    assert edit(client, managed_item, asset_id="FORGED-ID", status="available",
                equipment_id=1, id=1).status_code == 302
    record = saved_item(seeded_app, managed_item)
    assert record["asset_id"] == "KU-AUDIO-003"
    assert record["status"] == "maintenance"
    assert record["name"] == EDIT["name"]
    assert saved_item(seeded_app, 1)["name"] == "Raspberry Pi Kit"


@pytest.mark.parametrize("field", ["name", "category", "description", "condition"])
def test_empty_edit_field_rejected_without_partial_save(client, seeded_app, managed_item, field):
    login(client, STAFF)
    before = saved_item(seeded_app, managed_item)
    response = edit(client, managed_item, **{field: "   "})
    assert response.status_code == 400
    assert saved_item(seeded_app, managed_item) == before
    # Valid fields stay in the rejected form so staff can correct the missing one.
    preserved_field = "category" if field == "name" else "name"
    assert EDIT[preserved_field] in response.get_data(as_text=True)


@pytest.mark.parametrize("field", ["name", "category", "condition"])
def test_overlong_edit_field_rejected(client, seeded_app, managed_item, field):
    login(client, STAFF)
    before = saved_item(seeded_app, managed_item)
    assert edit(client, managed_item, **{field: "x" * 201}).status_code == 400
    assert saved_item(seeded_app, managed_item) == before


def test_saved_equipment_text_is_escaped(client, managed_item):
    login(client, STAFF)
    dangerous = "<script>alert('equipment')</script>"
    assert edit(client, managed_item, description=dangerous).status_code == 302
    for path in ("/catalog", f"/equipment/{managed_item}",
                 f"/staff/equipment/{managed_item}/edit"):
        page = client.get(path).get_data(as_text=True)
        assert dangerous not in page
        assert "&lt;script&gt;" in page


@pytest.mark.parametrize("token", ["", "incorrect-token"])
def test_equipment_writes_require_valid_csrf(client, seeded_app, managed_item, token):
    login(client, STAFF)
    before = saved_item(seeded_app, managed_item)
    assert edit(client, managed_item, csrf_token=token).status_code == 400
    assert repair(client, managed_item, csrf_token=token).status_code == 400
    assert saved_item(seeded_app, managed_item) == before


def test_guest_cannot_open_edit_or_submit_equipment_changes(client, seeded_app, managed_item):
    before = saved_item(seeded_app, managed_item)
    assert client.get(f"/staff/equipment/{managed_item}/edit").status_code == 302
    assert edit(client, managed_item).status_code == 302
    assert repair(client, managed_item).status_code == 302
    assert saved_item(seeded_app, managed_item) == before


def test_student_cannot_edit_or_change_repairs_even_with_forged_role(client, seeded_app, managed_item):
    login(client, STUDENT_A)
    before = saved_item(seeded_app, managed_item)
    assert client.get(f"/staff/equipment/{managed_item}/edit?role=staff").status_code == 403
    assert edit(client, managed_item, role="staff", user_id=3).status_code == 403
    assert repair(client, managed_item, role="staff", user_id=3).status_code == 403
    assert saved_item(seeded_app, managed_item) == before
    page = client.get(f"/equipment/{managed_item}").get_data(as_text=True)
    assert f"/staff/equipment/{managed_item}/edit" not in page
    assert f"/staff/equipment/{managed_item}/repair" not in page


def test_missing_equipment_returns_404(client):
    assert client.get("/equipment/99999").status_code == 404
    login(client, STAFF)
    assert client.get("/staff/equipment/99999/edit").status_code == 404
    assert edit(client, 99999).status_code == 404
    assert repair(client, 99999).status_code == 404


def test_catalog_links_to_details_and_staff_edit_controls(client, managed_item):
    page = client.get("/catalog").get_data(as_text=True)
    assert f"/equipment/{managed_item}" in page
    assert f"/staff/equipment/{managed_item}/edit" not in page
    login(client, STAFF)
    page = client.get("/catalog").get_data(as_text=True)
    assert f"/staff/equipment/{managed_item}/edit" in page
    assert "/catalog" in client.get("/staff").get_data(as_text=True)


def test_repair_status_persists_and_no_longer_counts_as_available(client, seeded_app, managed_item):
    login(client, STAFF)
    assert "1 of 3 items available" in client.get("/catalog").get_data(as_text=True)
    assert repair(client, managed_item).status_code == 302
    assert saved_item(seeded_app, managed_item)["status"] == "maintenance"
    assert "0 of 3 items available" in client.get("/catalog").get_data(as_text=True)
    assert "repair" in client.get(f"/equipment/{managed_item}").get_data(as_text=True).lower()
    logout(client)
    login(client, STAFF)
    assert saved_item(seeded_app, managed_item)["status"] == "maintenance"
    assert repair(client, managed_item).status_code == 302  # Safe repeated submission.
    assert repair(client, managed_item, status="available").status_code == 302
    assert saved_item(seeded_app, managed_item)["status"] == "available"
    assert "1 of 3 items available" in client.get("/catalog").get_data(as_text=True)


@pytest.mark.parametrize("status", ["", "reserved", "checked_out", "repaired", "MAINTENANCE"])
def test_repair_endpoint_rejects_arbitrary_status(client, seeded_app, managed_item, status):
    login(client, STAFF)
    before = saved_item(seeded_app, managed_item)
    assert repair(client, managed_item, status=status).status_code == 400
    assert saved_item(seeded_app, managed_item) == before


def test_repair_completion_does_not_make_unrepaired_item_available(client, seeded_app, managed_item):
    login(client, STAFF)
    assert repair(client, managed_item, status="available").status_code == 400
    assert edit(client, managed_item, condition="needs_repair").status_code == 302
    assert repair(client, managed_item).status_code == 302
    assert repair(client, managed_item, status="available").status_code == 400
    assert saved_item(seeded_app, managed_item)["status"] == "maintenance"
    assert edit(client, managed_item, condition="good").status_code == 302
    # Editing condition alone must not silently clear the maintenance status.
    assert saved_item(seeded_app, managed_item)["status"] == "maintenance"
    assert repair(client, managed_item, status="available").status_code == 302


@pytest.mark.parametrize("stored_status", ["checked_out", "available", "maintenance"])
def test_active_loan_cannot_be_overwritten_by_repair_controls(client, seeded_app, stored_status):
    login(client, STAFF)
    with transaction(seeded_app.config["DATABASE"]) as connection:
        connection.execute("UPDATE equipment SET status = ? WHERE id = 1", (stored_status,))
    before = saved_item(seeded_app, 1)
    for desired in ("maintenance", "available"):
        assert repair(client, 1, status=desired).status_code == 400
        assert saved_item(seeded_app, 1) == before
    with transaction(seeded_app.config["DATABASE"]) as connection:
        assert get_record(connection, "loans", 1)["status"] == "checked_out"


def test_maintenance_blocks_booking_and_checkout_then_restores_booking(client, seeded_app, managed_item):
    login(client, STAFF)
    assert repair(client, managed_item).status_code == 302
    with seeded_app.app_context():
        with pytest.raises(ReservationError):
            create_reservation(1, managed_item, "2030-01-10", "2030-01-12",
                               today=date(2030, 1, 1))
        with pytest.raises(CheckoutError):
            check_out_equipment({"checkout_type": "direct", "student_id": 1,
                                 "equipment_id": managed_item,
                                 "checkout_date": "2030-01-10", "due_date": "2030-01-12"})
    with transaction(seeded_app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM reservations WHERE equipment_id = ?",
                                  (managed_item,)).fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM loans WHERE equipment_id = ?",
                                  (managed_item,)).fetchone()[0] == 0
    assert repair(client, managed_item, status="available").status_code == 302
    with seeded_app.app_context():
        reservation_id = create_reservation(1, managed_item, "2030-01-10", "2030-01-12",
                                            today=date(2030, 1, 1))
        check_out_equipment({"checkout_type": "reservation", "reservation_id": reservation_id,
                             "checkout_date": "2030-01-10", "due_date": "2030-01-12"})
    assert saved_item(seeded_app, managed_item)["status"] == "checked_out"


def test_repair_preserves_existing_reservation_and_its_checkout_rules(client, seeded_app, managed_item):
    with transaction(seeded_app.config["DATABASE"]) as connection:
        reservation_id = insert_record(connection, "reservations", user_id=1,
                                       equipment_id=managed_item, pickup_date="2030-01-10",
                                       return_date="2030-01-12")
    login(client, STAFF)
    assert repair(client, managed_item).status_code == 302
    checkout_form = {"checkout_type": "reservation", "reservation_id": reservation_id,
                     "checkout_date": "2030-01-10", "due_date": "2030-01-12"}
    with seeded_app.app_context(), pytest.raises(CheckoutError):
        check_out_equipment(checkout_form)
    assert repair(client, managed_item, status="available").status_code == 302
    with seeded_app.app_context():
        with pytest.raises(CheckoutError):
            check_out_equipment({"checkout_type": "direct", "student_id": 2,
                                 "equipment_id": managed_item,
                                 "checkout_date": "2030-01-10", "due_date": "2030-01-12"})
        check_out_equipment(checkout_form)
    with transaction(seeded_app.config["DATABASE"]) as connection:
        reservation = get_record(connection, "reservations", reservation_id)
        assert reservation["user_id"] == 1
        assert reservation["status"] == "checked_out"


@pytest.fixture
def history_item(seeded_app, managed_item):
    """Two students share item history; seeded item 2 remains unrelated."""
    with transaction(seeded_app.config["DATABASE"]) as connection:
        for user_id, month, state in ((1, "01", "reserved"), (2, "02", "cancelled")):
            reservation_id = insert_record(
                connection, "reservations", user_id=user_id, equipment_id=managed_item,
                pickup_date=f"2030-{month}-11", return_date=f"2030-{month}-12", status=state)
            connection.execute("UPDATE reservations SET created_at = ? WHERE id = ?",
                               (f"2030-{month}-01T12:00:00.000Z", reservation_id))
        for user_id, month in ((1, "04"), (2, "05")):
            insert_record(connection, "loans", user_id=user_id, equipment_id=managed_item,
                          checkout_date=f"2026-{month}-01", due_date=f"2026-{month}-04",
                          actual_return_date=f"2026-{month}-03", status="returned")
    return managed_item


def test_staff_history_contains_both_users_and_only_selected_equipment(client, history_item):
    login(client, STAFF)
    page = client.get(f"/equipment/{history_item}").get_data(as_text=True)
    for expected in ("KU-AUDIO-003", "Field Recorder", "2030-01-11", "2030-02-11",
                     "2026-04-03", "2026-05-03", "Student A", "Student B",
                     "Reservation", "Loan"):
        assert expected in page
    assert "Camera Kit" not in page
    assert "KU-002" not in page
    assert "2026-11-03" not in page
    assert "password_hash" not in page


@pytest.mark.parametrize("account,own_date,hidden_date,own_return,hidden_return", [
    (STUDENT_A, "2030-01-11", "2030-02-11", "2026-04-03", "2026-05-03"),
    (STUDENT_B, "2030-02-11", "2030-01-11", "2026-05-03", "2026-04-03"),
])
def test_student_history_ignores_forged_role_and_user_ids(
        client, history_item, account, own_date, hidden_date, own_return, hidden_return):
    login(client, account)
    page = client.get(f"/equipment/{history_item}?role=staff&user_id=3").get_data(as_text=True)
    assert own_date in page and own_return in page
    assert hidden_date not in page and hidden_return not in page
    other = STUDENT_B if account == STUDENT_A else STUDENT_A
    assert other[0] not in page
    assert other[1] not in page


def test_guest_can_read_details_but_not_history(client, history_item):
    response = client.get(f"/equipment/{history_item}?role=staff&user_id=3")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "KU-AUDIO-003" in page and "Recorder with microphones" in page
    for private in ("Student A", "Student B", "2030-01-11", "2030-02-11",
                    "2026-04-03", "2026-05-03"):
        assert private not in page


def test_history_newest_first_and_safe_projection(seeded_app, history_item):
    with seeded_app.app_context():
        staff_history = get_equipment_history(history_item, {"id": 3, "role": "staff"})
        student_history = get_equipment_history(history_item, {"id": 1, "role": "student"})
        assert get_equipment_history(history_item, None) == []
    assert len(staff_history) == 4
    dates = [event["activity_date"] for event in staff_history]
    assert dates == sorted(dates, reverse=True)
    assert {event["type"] for event in staff_history} == {"Reservation", "Loan"}
    assert {event["student_name"] for event in staff_history} == {"Student A", "Student B"}
    assert len(student_history) == 2
    for event in student_history:
        assert "student_name" not in event
        assert "email" not in event
        assert "password_hash" not in event


def test_history_empty_state_and_item_isolation(client, managed_item, seeded_app):
    login(client, STAFF)
    page = client.get(f"/equipment/{managed_item}").get_data(as_text=True).lower()
    assert "no " in page and "history" in page
    with seeded_app.app_context():
        assert get_equipment_history(managed_item, {"id": 3, "role": "staff"}) == []
    logout(client)
    login(client, STUDENT_A)
    # The other student's item is still viewable, with no private borrowing dates.
    page = client.get("/equipment/2").get_data(as_text=True)
    assert "Camera Kit" in page
    assert "Student B" not in page
    assert "2026-11-10" not in page