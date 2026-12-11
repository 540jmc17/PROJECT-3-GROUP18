"""
Module Name: test_equipment_help.py
Description: Tests Requirement 35, the student equipment help page and
student-only access rules.

Inputs: Authenticated and unauthenticated Flask test-client requests,
and seeded student and staff accounts.

Outputs: Passing or failing pytest results.

Implementation author: Jake Crawford and John Pannell, with OpenAI Codex
assistance.
Creation Date: December 10, 2026.
Reviewed by: Jake Crawford and John Pannell.
Documentation author: Jake Crawford and John Pannell.
External Sources / Attribution: Created with assistance from OpenAI Codex.
Uses standard Python, pytest, and Flask testing APIs.
Code Origin: Newly written for EECS 581 Project 3, Requirement 35.
"""

from conftest import STAFF, STUDENT_A, login


def test_student_can_open_help_and_return_from_catalog(client):
    login(client, STUDENT_A)
    assert 'href="/student/help"' in client.get("/student").get_data(as_text=True)

    response = client.get("/student/help")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'aria-current="page">Help</a>' in html
    assert "How do I reserve equipment?" in html
    assert "How long can I borrow equipment?" in html
    assert "What if equipment is damaged?" in html
    assert 'href="/student/reservations"' in html
    assert 'href="/student/loans/active"' in html
    assert 'href="/student/damage-reports"' in html
    assert 'href="/catalog">Back to catalog</a>' in html
    assert 'href="/student">Back to student home</a>' in html

    assert 'href="/student/help"' in client.get("/catalog").get_data(as_text=True)
    assert client.get("/student/help").status_code == 200


def test_equipment_help_requires_a_student_account(client):
    response = client.get("/student/help")
    assert response.status_code == 302
    assert response.location == "/login"
    assert 'href="/student/help"' not in client.get("/").get_data(as_text=True)

    login(client, STAFF)
    assert client.get("/student/help").status_code == 403
    assert 'href="/student/help"' not in client.get("/staff").get_data(as_text=True)