# Name: test_questions.py
# Description: Tests for Requirements 38, 39 and 40 (student questions, staff
#              responses, and the alerts for both). Follows the Sprint 4
#              verification steps: submit, validation, privacy, staff view and
#              response, persistence, alerts, and no duplicate alerts.
# Programmer: Zema Samuel, with code-drafting assistance from Claude (Anthropic).
# Dates: December 9, 2026
# Revisions: None
# Preconditions: conftest.py seeds Student A (id 1), Student B (id 2) and staff
#                (id 3).
# Postconditions: Each test runs against its own temporary database.
# Errors: Assertion failures identify the broken acceptance criterion.

from campusgear.db import transaction
from conftest import STAFF, STUDENT_A, STUDENT_B, get_token, login, logout

STUDENT_PAGE = "/student/questions"
STAFF_PAGE = "/staff/questions"


def ask(client, **fields):
    data = dict(subject="Pickup hours", body="When can I pick up my camera kit?",
                csrf_token=get_token(client))
    data.update(fields)
    return client.post(STUDENT_PAGE, data=data)


def answer(client, question_id=1, **fields):
    data = dict(response="Pickup is 9 to 5 on weekdays.", csrf_token=get_token(client))
    data.update(fields)
    return client.post(f"{STAFF_PAGE}/{question_id}", data=data)


def rows(app, sql, args=()):
    with app.app_context(), transaction(app.config["DATABASE"]) as connection:
        return [dict(r) for r in connection.execute(sql, args).fetchall()]


# ---- Requirement 38: students submit questions -------------------------------

def test_student_can_submit_question_with_confirmation(client, seeded_app):
    login(client, STUDENT_A)
    response = ask(client)
    assert response.status_code == 303
    page = client.get(STUDENT_PAGE).get_data(as_text=True)
    assert "Your question was sent to staff." in page
    assert "Pickup hours" in page and "Waiting for staff" in page
    saved = rows(seeded_app, "SELECT * FROM student_questions")
    assert len(saved) == 1 and saved[0]["user_id"] == 1 and saved[0]["created_at"]


def test_empty_subject_or_question_is_rejected(client, seeded_app):
    login(client, STUDENT_A)
    assert ask(client, subject="   ").status_code == 400
    assert ask(client, body="").status_code == 400
    assert ask(client, body="x" * 1001).status_code == 400
    assert rows(seeded_app, "SELECT * FROM student_questions") == []


def test_form_cannot_impersonate_another_student(client, seeded_app):
    login(client, STUDENT_A)
    ask(client, user_id=2, student_id=2)
    assert rows(seeded_app, "SELECT user_id FROM student_questions")[0]["user_id"] == 1


def test_question_requires_csrf_token(client):
    login(client, STUDENT_A)
    response = client.post(STUDENT_PAGE, data={"subject": "a", "body": "b"})
    assert response.status_code == 400


def test_student_sees_only_their_own_questions(client):
    login(client, STUDENT_A)
    ask(client, subject="Secret A question")
    logout(client)
    login(client, STUDENT_B)
    page = client.get(STUDENT_PAGE).get_data(as_text=True)
    assert "Secret A question" not in page
    assert "You have not asked any questions." in page


# ---- Requirement 39: staff view and respond ----------------------------------

def test_staff_sees_questions_with_student_name(client):
    login(client, STUDENT_A)
    ask(client)
    logout(client)
    login(client, STAFF)
    page = client.get(STAFF_PAGE).get_data(as_text=True)
    assert "Pickup hours" in page and "Student A" in page and "Unanswered" in page


def test_staff_response_is_saved_and_visible_to_student(client, seeded_app):
    login(client, STUDENT_A)
    ask(client)
    logout(client)
    login(client, STAFF)
    assert answer(client).status_code == 303
    saved = rows(seeded_app, "SELECT * FROM student_questions")[0]
    assert saved["response"] == "Pickup is 9 to 5 on weekdays."
    assert saved["responded_by"] == 3 and saved["responded_at"]
    logout(client)
    login(client, STUDENT_A)
    page = client.get(STUDENT_PAGE).get_data(as_text=True)
    assert "Pickup is 9 to 5 on weekdays." in page and "Answered" in page


def test_blank_response_unknown_and_repeat_answers_are_rejected(client, seeded_app):
    login(client, STUDENT_A)
    ask(client)
    logout(client)
    login(client, STAFF)
    answer(client, response="  ")
    assert rows(seeded_app, "SELECT response FROM student_questions")[0]["response"] is None
    answer(client, question_id=99)
    answer(client)
    answer(client, response="A second reply")
    assert rows(seeded_app, "SELECT response FROM student_questions")[0]["response"] \
        == "Pickup is 9 to 5 on weekdays."
    assert len(rows(seeded_app, "SELECT * FROM question_notifications "
                                "WHERE kind = 'response'")) == 1


def test_students_and_anonymous_users_are_blocked_from_staff_controls(client, seeded_app):
    assert client.get(STAFF_PAGE).status_code in (302, 303, 401, 403)
    login(client, STUDENT_A)
    ask(client)
    assert client.get(STAFF_PAGE).status_code in (302, 303, 401, 403)
    response = client.post(f"{STAFF_PAGE}/1", data={
        "response": "I am not staff", "csrf_token": get_token(client)})
    assert response.status_code in (302, 303, 401, 403)
    assert rows(seeded_app, "SELECT response FROM student_questions")[0]["response"] is None
    logout(client)
    assert client.get(STUDENT_PAGE).status_code in (302, 303, 401, 403)


def test_staff_cannot_use_the_student_question_page(client):
    login(client, STAFF)
    assert client.get(STUDENT_PAGE).status_code in (302, 303, 401, 403)


# ---- Requirement 40: notifications -------------------------------------------

def test_staff_are_notified_of_new_question_and_alert_links_to_it(client, seeded_app):
    login(client, STUDENT_A)
    ask(client)
    logout(client)
    alerts = rows(seeded_app, "SELECT * FROM question_notifications")
    assert [(a["user_id"], a["kind"], a["question_id"]) for a in alerts] == [(3, "question", 1)]
    login(client, STAFF)
    page = client.get("/staff").get_data(as_text=True)
    assert "Student A asked a question: Pickup hours" in page
    assert "/staff/questions#question-1" in page


def test_every_staff_member_is_notified(client, seeded_app):
    from campusgear.business_logic.user_access import create_account
    with seeded_app.app_context():
        create_account("Second Staff", "staff2@ku.edu", "Staff2-pass-12345", "staff")
    login(client, STUDENT_A)
    ask(client)
    users = {a["user_id"] for a in rows(seeded_app, "SELECT user_id FROM question_notifications")}
    assert users == {3, 4}


def test_only_asking_student_is_notified_of_response(client, seeded_app):
    login(client, STUDENT_A)
    ask(client)
    logout(client)
    login(client, STAFF)
    answer(client)
    logout(client)
    login(client, STUDENT_A)
    page = client.get("/student").get_data(as_text=True)
    assert "Staff responded to your question: Pickup hours" in page
    assert "/student/questions#question-1" in page
    logout(client)
    login(client, STUDENT_B)
    assert "Staff responded" not in client.get("/student").get_data(as_text=True)
    assert [a["user_id"] for a in rows(
        seeded_app, "SELECT user_id FROM question_notifications WHERE kind = 'response'")] == [1]


def test_refreshing_pages_does_not_duplicate_notifications(client, seeded_app):
    login(client, STUDENT_A)
    ask(client)
    for _ in range(3):
        client.get(STUDENT_PAGE)
        client.get("/student")
    logout(client)
    login(client, STAFF)
    for _ in range(3):
        client.get(STAFF_PAGE)
        client.get("/staff")
    assert len(rows(seeded_app, "SELECT * FROM question_notifications")) == 1


def test_failed_submission_creates_no_notification(client, seeded_app):
    login(client, STUDENT_A)
    ask(client, body="")
    assert rows(seeded_app, "SELECT * FROM question_notifications") == []


def test_notifications_persist_after_sign_out_and_in(client):
    login(client, STUDENT_A)
    ask(client)
    logout(client)
    login(client, STAFF)
    answer(client)
    logout(client)
    login(client, STAFF)
    assert "Student A asked a question" in client.get("/staff").get_data(as_text=True)
    logout(client)
    login(client, STUDENT_A)
    assert "Staff responded to your question" in client.get("/student").get_data(as_text=True)


def test_home_pages_link_to_question_pages(client):
    login(client, STUDENT_A)
    assert STUDENT_PAGE in client.get("/student").get_data(as_text=True)
    logout(client)
    login(client, STAFF)
    assert STAFF_PAGE in client.get("/staff").get_data(as_text=True)
