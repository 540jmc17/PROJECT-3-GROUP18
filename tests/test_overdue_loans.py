"""Tests for Req 23 overdue equipment notices.

Fully written by OpenAI Codex.
Reviewed by Pranav Reddy.
"""

from datetime import date

import pytest

from campusgear.db import transaction
from conftest import STAFF, STUDENT_A, STUDENT_B, get_token, login


@pytest.fixture(autouse=True)
def campus_date(monkeypatch):
    # The shared fixture's two loans were due November 10.
    monkeypatch.setattr("campusgear.business_logic.loan_management.reservation_today",
                        lambda: date(2026, 11, 11))


def test_staff_can_see_every_overdue_loan(client):
    login(client, STAFF)
    page = client.get("/staff").get_data(as_text=True)
    assert 'id="overdue-notices"' in page
    assert "Raspberry Pi Kit (KU-001), borrowed by Student A" in page
    assert "Camera Kit (KU-002), borrowed by Student B" in page
    assert page.count('<time datetime="2026-11-10">') == 2


@pytest.mark.parametrize("account, own_item, other_item, other_id", [
    (STUDENT_A, "Raspberry Pi Kit", "Camera Kit", 2),
    (STUDENT_B, "Camera Kit", "Raspberry Pi Kit", 1),
])
def test_students_see_only_their_own_notices(client, account, own_item, other_item, other_id):
    login(client, account)
    # The signed-in account controls visibility on every refresh.
    for _ in range(2):
        page = client.get(f"/student?student_id={other_id}").get_data(as_text=True)
        assert 'id="overdue-notices"' in page
        assert page.count(own_item) == 1
        assert other_item not in page
        assert '<time datetime="2026-11-10">' in page


@pytest.mark.parametrize("due_date", ["2026-11-11", "2026-11-12"])
def test_loan_due_today_or_later_does_not_show_a_notice(client, seeded_app, due_date):
    with transaction(seeded_app.config["DATABASE"]) as connection:
        connection.execute("UPDATE loans SET due_date = ? WHERE id = 1", (due_date,))
    login(client, STUDENT_A)
    page = client.get("/student").get_data(as_text=True)
    assert 'id="overdue-notices"' not in page


def test_recorded_return_clears_staff_and_student_notices(client, seeded_app):
    student = seeded_app.test_client()
    login(student, STUDENT_A)
    login(client, STAFF)
    assert 'id="overdue-notices"' in student.get("/student").get_data(as_text=True)
    assert "Raspberry Pi Kit" in client.get("/staff").get_data(as_text=True)

    response = client.post("/staff/returns", data={
        "loan_id": 1, "actual_return_date": "2026-11-11", "condition": "good",
        "csrf_token": get_token(client),
    })
    assert response.status_code == 302

    assert 'id="overdue-notices"' not in student.get("/student").get_data(as_text=True)
    staff_page = client.get("/staff").get_data(as_text=True)
    assert "Raspberry Pi Kit" not in staff_page
    assert "Camera Kit" in staff_page
