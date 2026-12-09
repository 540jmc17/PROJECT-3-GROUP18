"""Tests for Reqs 36 and 37 equipment waitlists and availability alerts.

Fully written by OpenAI Codex.
Reviewed by: Cameren Green.
Review Status: Pending review by Pranav Reddy.
"""

import sqlite3

import pytest

from campusgear.business_logic.user_access import create_account
from campusgear.db import insert_record, transaction
from conftest import STAFF, STUDENT_A, STUDENT_B, get_token, login, logout


def join(client, equipment_id=1, **fields):
    return client.post(f"/equipment/{equipment_id}/waitlist", data={
        "csrf_token": get_token(client), **fields,
    }, follow_redirects=True)


def test_join_saves_only_the_signed_in_students_entry(client, seeded_app):
    login(client, STUDENT_A)
    assert b"Join waitlist" in client.get("/equipment/1").data
    assert b"You joined the waitlist." in join(client, user_id=2).data
    assert b"You are already on this waitlist." in join(client).data
    assert b"You are on this waitlist." in client.get("/equipment/1").data

    logout(client)
    login(client, STUDENT_B)
    page = client.get("/equipment/1?user_id=1").data
    assert b"Join waitlist" in page
    assert b"You are on this waitlist." not in page

    logout(client)
    login(client, STUDENT_A)
    assert b"You are on this waitlist." in client.get("/equipment/1").data

    with transaction(seeded_app.config["DATABASE"]) as connection:
        entries = connection.execute("""
            SELECT equipment_id, user_id FROM equipment_waitlist
        """).fetchall()
        assert [tuple(entry) for entry in entries] == [(1, 1)]
        assert connection.execute("SELECT COUNT(*) FROM reservations").fetchone()[0] == 2
        assert connection.execute("SELECT COUNT(*) FROM loans").fetchone()[0] == 2


@pytest.mark.parametrize("account, expected_status", [(None, 302), (STAFF, 403)])
def test_waitlist_join_requires_student_access(client, seeded_app, account, expected_status):
    if account:
        login(client, account)
    assert b"Join waitlist" not in client.get("/equipment/1").data
    response = client.post("/equipment/1/waitlist", data={"csrf_token": get_token(client)})
    assert response.status_code == expected_status
    with transaction(seeded_app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM equipment_waitlist").fetchone()[0] == 0


def test_join_checks_item_availability_and_csrf(client, seeded_app):
    with transaction(seeded_app.config["DATABASE"]) as connection:
        available_id = insert_record(connection, "equipment", asset_id="KU-003",
                                     name="Tripod", category="Demo", description="")

    login(client, STUDENT_A)
    assert b"Join waitlist" not in client.get(f"/equipment/{available_id}").data
    assert b"This equipment is available to reserve." in join(client, available_id).data
    assert join(client, 999).status_code == 404
    assert client.post("/equipment/1/waitlist").status_code == 400
    with transaction(seeded_app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT COUNT(*) FROM equipment_waitlist").fetchone()[0] == 0


def test_repair_release_notifies_every_waiter_once(client, seeded_app):
    student_a = seeded_app.test_client()
    student_b = seeded_app.test_client()
    other_student = ("Student C", "student.c@ku.edu", "StudentC-pass-123", "student")
    with seeded_app.app_context():
        create_account(*other_student)
    with transaction(seeded_app.config["DATABASE"]) as connection:
        item_id = insert_record(connection, "equipment", asset_id="KU-003",
                                name="Tripod", category="Demo", description="",
                                status="maintenance")

    for student, account in ((student_a, STUDENT_A), (student_b, STUDENT_B)):
        login(student, account)
        assert b"You joined the waitlist." in join(student, item_id).data
        assert b'id="student-notifications"' not in student.get("/student").data
        logout(student)

    login(client, STAFF)
    url = f"/staff/equipment/{item_id}/repair"
    release = {"status": "available", "csrf_token": get_token(client)}
    assert client.post(url, data=release).status_code == 302
    assert client.post(url, data=release).status_code == 400

    for student, account in ((student_a, STUDENT_A), (student_b, STUDENT_B)):
        login(student, account)
        for _ in range(2):
            page = student.get("/student").data
            assert page.count(b"Tripod (KU-003) became available.") == 1

    outsider = seeded_app.test_client()
    login(outsider, other_student)
    assert b'id="student-notifications"' not in outsider.get("/student?user_id=1").data
    with transaction(seeded_app.config["DATABASE"]) as connection:
        alerts = connection.execute("""
            SELECT user_id, equipment_id FROM notifications ORDER BY user_id
        """).fetchall()
        assert [tuple(alert) for alert in alerts] == [(1, item_id), (2, item_id)]
        assert connection.execute("SELECT COUNT(*) FROM reservations").fetchone()[0] == 2
        assert connection.execute("SELECT COUNT(*) FROM loans").fetchone()[0] == 2


@pytest.mark.parametrize("condition, expect_alert", [
    ("good", True), ("damaged", False), ("needs_repair", False),
])
def test_returns_only_notify_when_the_item_becomes_available(
        client, seeded_app, condition, expect_alert):
    student = seeded_app.test_client()
    login(student, STUDENT_B)
    join(student)
    join(student, 2)
    login(client, STAFF)
    form = {"loan_id": 1, "actual_return_date": "2026-11-11",
            "condition": condition, "csrf_token": get_token(client)}
    assert client.post("/staff/returns", data=form).status_code == 302
    assert client.post("/staff/returns", data=form).status_code == 400

    page = student.get("/student").data
    assert (b"Raspberry Pi Kit (KU-001) became available." in page) == expect_alert
    assert b"Camera Kit (KU-002) became available." not in page
    with transaction(seeded_app.config["DATABASE"]) as connection:
        alerts = connection.execute("SELECT user_id, equipment_id FROM notifications").fetchall()
        assert [tuple(alert) for alert in alerts] == ([(2, 1)] if expect_alert else [])


def test_return_rolls_back_and_can_be_retried_if_an_alert_fails(client, seeded_app):
    login(client, STUDENT_B)
    join(client)
    logout(client)
    login(client, STAFF)
    database = seeded_app.config["DATABASE"]
    with transaction(database) as connection:
        connection.execute("""
            CREATE TRIGGER fail_notification BEFORE INSERT ON notifications
            BEGIN SELECT RAISE(ABORT, 'test notification failure'); END
        """)

    form = {"loan_id": 1, "actual_return_date": "2026-11-11",
            "condition": "good", "csrf_token": get_token(client)}
    with pytest.raises(sqlite3.IntegrityError, match="test notification failure"):
        client.post("/staff/returns", data=form)

    with transaction(database) as connection:
        assert connection.execute("SELECT status FROM loans WHERE id = 1").fetchone()[0] == "checked_out"
        assert connection.execute("SELECT status FROM equipment WHERE id = 1").fetchone()[0] == "checked_out"
        assert connection.execute("SELECT COUNT(*) FROM notifications").fetchone()[0] == 0
        connection.execute("DROP TRIGGER fail_notification")

    assert client.post("/staff/returns", data=form).status_code == 302
    with transaction(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM notifications").fetchone()[0] == 1
