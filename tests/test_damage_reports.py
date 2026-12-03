# Name: test_damage_reports.py
# Description: Tests for Requirement 22 (student damage reports and staff
#              management). Follows the Requirement 22 verification steps:
#              submit, confirm, staff view, staff update, persistence, and
#              privacy between students and roles.
# Programmer: Nathanael Getahun and Zema Samuel, with code-drafting
#             assistance from Claude (Anthropic).
# Dates: December 2, 2026
# Revisions: December 3, 2026: added the line-break length test, drafted by Claude
#              (Anthropic) for Zema Samuel.
# Preconditions: conftest.py seeds Student A (id 1), Student B (id 2), staff
#                (id 3), and equipment KU-001 (id 1) and KU-002 (id 2).
# Postconditions: Each test runs against its own temporary database.
# Errors: Assertion failures identify the broken acceptance criterion.

import pytest

from campusgear.business_logic.maintenance_damage_management import submit_damage_report
from campusgear.db import get_record, transaction
from conftest import STAFF, STUDENT_A, STUDENT_B, get_token, login, logout


STUDENT_PAGE = "/student/damage-reports"
STAFF_PAGE = "/staff/damage-reports"


def submit(client, **fields):
    data = dict(equipment_id=1, description="Cracked screen on the display.",
                csrf_token=get_token(client))
    data.update(fields)
    return client.post(STUDENT_PAGE, data=data)


def update(client, report_id=1, **fields):
    data = dict(status="in_review", staff_notes="Sent to the repair bench.",
                csrf_token=get_token(client))
    data.update(fields)
    return client.post(f"{STAFF_PAGE}/{report_id}", data=data)


def report_rows(database):
    with transaction(database) as connection:
        return [dict(row) for row in connection.execute(
            "SELECT * FROM damage_reports ORDER BY id")]


def test_student_submits_report_and_sees_confirmation(client, seeded_app):
    login(client, STUDENT_A)
    # AC 1: the student home links to the report option.
    assert STUDENT_PAGE in client.get("/student").get_data(as_text=True)
    page = client.get(STUDENT_PAGE).get_data(as_text=True)
    assert "Raspberry Pi Kit (KU-001)" in page and "Camera Kit (KU-002)" in page

    # A submitted user_id is ignored; the submitter comes from the session.
    response = submit(client, user_id=2)
    assert response.status_code == 303
    page = client.get(STUDENT_PAGE).get_data(as_text=True)
    assert "Damage report submitted for Raspberry Pi Kit (KU-001)." in page
    assert "Cracked screen on the display." in page and "Submitted" in page

    rows = report_rows(seeded_app.config["DATABASE"])
    assert len(rows) == 1
    assert (rows[0]["user_id"], rows[0]["equipment_id"], rows[0]["status"]) == (1, 1, "submitted")
    assert rows[0]["created_at"]


@pytest.mark.parametrize("fields,message", [
    ({"description": ""}, "Describe the damage"),
    ({"description": "   "}, "Describe the damage"),
    ({"description": "x" * 1001}, "under 1000 characters"),
    ({"equipment_id": ""}, "Select the equipment item"),
    ({"equipment_id": "abc"}, "Select the equipment item"),
    ({"equipment_id": 999}, "Select the equipment item"),
])
def test_invalid_report_is_rejected(client, seeded_app, fields, message):
    login(client, STUDENT_A)
    response = submit(client, **fields)
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert report_rows(seeded_app.config["DATABASE"]) == []


def test_invalid_report_keeps_entered_values(client):
    login(client, STUDENT_A)
    page = submit(client, equipment_id=2, description="   ").get_data(as_text=True)
    assert 'value="2" selected' in page


@pytest.mark.parametrize("token", ["", "wrong"])
def test_report_requires_csrf(client, seeded_app, token):
    login(client, STUDENT_A)
    assert submit(client, csrf_token=token).status_code == 400
    assert report_rows(seeded_app.config["DATABASE"]) == []


def test_staff_views_and_updates_report(client, seeded_app):
    login(client, STUDENT_A)
    submit(client)
    logout(client)

    login(client, STAFF)
    assert STAFF_PAGE in client.get("/staff").get_data(as_text=True)
    page = client.get(STAFF_PAGE).get_data(as_text=True)
    assert "Student A" in page and "Raspberry Pi Kit" in page
    assert "Cracked screen on the display." in page

    assert update(client).status_code == 303
    page = client.get(STAFF_PAGE).get_data(as_text=True)
    assert "Damage report #1 for Raspberry Pi Kit saved as In review." in page
    # The update is saved: a fresh load still shows it.
    page = client.get(STAFF_PAGE).get_data(as_text=True)
    assert 'value="in_review" selected' in page
    assert "Sent to the repair bench." in page
    assert "Last updated by Staff Member" in page

    row = report_rows(seeded_app.config["DATABASE"])[0]
    assert (row["status"], row["staff_notes"], row["reviewed_by"]) == (
        "in_review", "Sent to the repair bench.", 3)
    assert row["updated_at"]
    # Damage reports do not change the equipment record (repair tickets do).
    with transaction(seeded_app.config["DATABASE"]) as connection:
        assert get_record(connection, "equipment", 1)["status"] == "checked_out"


@pytest.mark.parametrize("fields,report_id,message", [
    ({"status": "fixed"}, 1, "Select a valid report status."),
    ({"staff_notes": "x" * 1001}, 1, "under 1000 characters"),
    ({}, 999, "no longer exists"),
])
def test_invalid_staff_update_is_rejected(client, seeded_app, fields, report_id, message):
    login(client, STUDENT_A)
    submit(client)
    logout(client)
    login(client, STAFF)
    before = report_rows(seeded_app.config["DATABASE"])
    assert update(client, report_id, **fields).status_code == 303
    assert message in client.get(STAFF_PAGE).get_data(as_text=True)
    assert report_rows(seeded_app.config["DATABASE"]) == before


def test_student_sees_only_own_reports_and_no_staff_notes(client):
    login(client, STUDENT_A)
    submit(client, description="Student A private description")
    logout(client)
    login(client, STAFF)
    update(client, staff_notes="Internal staff note")
    logout(client)

    # AC 8: Student B cannot see Student A's report.
    login(client, STUDENT_B)
    page = client.get(STUDENT_PAGE).get_data(as_text=True)
    assert "Student A private description" not in page
    assert "You have not submitted any damage reports." in page
    logout(client)

    # The owner sees the status but never the staff-only notes.
    login(client, STUDENT_A)
    page = client.get(STUDENT_PAGE).get_data(as_text=True)
    assert "Student A private description" in page and "In review" in page
    assert "Internal staff note" not in page


def test_management_is_staff_only(client, seeded_app):
    login(client, STUDENT_A)
    submit(client)
    before = report_rows(seeded_app.config["DATABASE"])
    # AC 9: students cannot open or use the staff controls.
    assert client.get(STAFF_PAGE).status_code == 403
    assert update(client).status_code == 403
    logout(client)
    assert client.get(STAFF_PAGE).status_code == 302
    assert client.get(STUDENT_PAGE).status_code == 302
    login(client, STAFF)
    # Staff do not submit reports through the student page.
    assert client.get(STUDENT_PAGE).status_code == 403
    assert report_rows(seeded_app.config["DATABASE"]) == before


def test_line_breaks_count_once_against_the_length_limit(seeded_app):
    """A browser sends CR LF for each line break but counts it as one character."""
    database = seeded_app.config["DATABASE"]
    with transaction(database) as connection:
        student = connection.execute(
            "SELECT id FROM users WHERE role = 'student' ORDER BY id LIMIT 1").fetchone()
        item = connection.execute("SELECT id FROM equipment ORDER BY id LIMIT 1").fetchone()
    text = "\r\n".join(["x" * 99] * 10)  # 999 characters as the browser counts them
    with seeded_app.app_context():
        submit_damage_report(student["id"], {"equipment_id": str(item["id"]),
                                             "description": text})
    with transaction(database) as connection:
        saved = connection.execute("SELECT description FROM damage_reports").fetchone()
    assert len(saved["description"]) == 999
