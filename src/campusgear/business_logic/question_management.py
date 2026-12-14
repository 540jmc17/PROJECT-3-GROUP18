"""
Module Name: question_management.py
Description:
    Student questions to staff and staff responses (Requirements 38 and 39),
    with the alerts that go with them (Requirement 40).
Inputs:
    The signed-in user's ID (taken from the session, never from a form), a
    submitted form with subject/body or response fields, and a question ID.
Outputs:
    Saved question and response records, and question dictionaries with
    campus-date fields for display.
Implementation author:
    Zema Samuel, with code-drafting assistance from Claude (Anthropic).
Creation Date:
    December 9, 2026.
Revisions:
    None.
External Sources / AI Attribution:
    Drafted with Claude (Anthropic). Uses Python, Flask, SQLite, and the
    project's db.py helpers (get_record, insert_record, transaction).
Code Origin:
    Newly written for EECS 581 Project 3, Sprint 4, Requirements 38-40.
Preconditions:
    A Flask application context is active and DATABASE identifies an
    initialized database that includes student_questions and
    question_notifications. Presentation routes enforce student or staff
    access and CSRF checks.
Postconditions:
    A submitted question is saved with the asking student and a UTC time, and
    every staff member is alerted in the same transaction. A response is saved
    with its staff member and time, and the asking student is alerted in the
    same transaction. Student reads return only that student's questions.
Errors:
    Invalid details or an unknown or already-answered question raise
    QuestionError. Database errors propagate. SQL values are bound parameters.
"""

from flask import current_app

from ..db import get_record, insert_record, transaction
from .maintenance_damage_management import _campus_date, _form_text
from .message_notification import notify_staff_of_question, notify_student_of_response

MAX_SUBJECT_LENGTH = 100
MAX_BODY_LENGTH = 1000
MAX_RESPONSE_LENGTH = 1000


class QuestionError(ValueError):
    """A question or response could not be saved with the submitted details."""


_SELECT = """
    SELECT q.*, s.name AS student_name, r.name AS responder_name
    FROM student_questions AS q
    JOIN users AS s ON s.id = q.user_id
    LEFT JOIN users AS r ON r.id = q.responded_by
"""


def _with_dates(rows):
    """Return question dictionaries with asked_on and answered_on added."""
    questions = []
    for row in rows:
        question = dict(row)
        question["asked_on"] = _campus_date(question["created_at"])
        question["answered_on"] = _campus_date(question["responded_at"])
        questions.append(question)
    return questions


def _checked_text(form, field, label, limit):
    """Return a trimmed value, or raise QuestionError if blank or too long."""
    value = _form_text(form, field)
    if not value:
        raise QuestionError(f"Enter a {label} before submitting.")
    if len(value) > limit:
        raise QuestionError(f"The {label} must be {limit} characters or fewer.")
    return value


# ---------------------------------------------------------------------------
# Requirement 38: Students ask questions
# ---------------------------------------------------------------------------

def submit_question(student_id, form):
    """Save a student's question and alert all staff in one transaction.

    Args:
        student_id (int): The signed-in student's ID from the session.
        form (Mapping): Submitted values; only subject and body are read.

    Returns:
        dict: The saved question.

    Raises:
        QuestionError: If the subject or question is blank or too long.
    """
    subject = _checked_text(form, "subject", "subject", MAX_SUBJECT_LENGTH)
    body = _checked_text(form, "body", "question", MAX_BODY_LENGTH)
    with transaction(current_app.config["DATABASE"]) as connection:
        question_id = insert_record(connection, "student_questions",
                                    user_id=student_id, subject=subject, body=body)
        # Alerts are written only here, so a page refresh never duplicates them.
        notify_staff_of_question(connection, question_id)
        return get_record(connection, "student_questions", question_id)


def get_student_questions(student_id):
    """Return only this student's questions, newest first."""
    with transaction(current_app.config["DATABASE"]) as connection:
        rows = connection.execute(_SELECT + "WHERE q.user_id = ? ORDER BY q.id DESC",
                                  (student_id,)).fetchall()
    return _with_dates(rows)


# ---------------------------------------------------------------------------
# Requirement 39: Staff view and respond
# ---------------------------------------------------------------------------

def get_all_questions():
    """Return every question for staff, unanswered first, then newest first."""
    with transaction(current_app.config["DATABASE"]) as connection:
        rows = connection.execute(
            _SELECT + "ORDER BY (q.response IS NOT NULL), q.id DESC").fetchall()
    return _with_dates(rows)


def respond_to_question(staff_id, question_id, form):
    """Save a staff response and alert the asking student in one transaction.

    Args:
        staff_id (int): The signed-in staff member's ID from the session.
        question_id (int): The question being answered.
        form (Mapping): Submitted values; only response is read.

    Returns:
        dict: The updated question.

    Raises:
        QuestionError: If the response is invalid or the question is unknown
            or already answered.
    """
    response = _checked_text(form, "response", "response", MAX_RESPONSE_LENGTH)
    with transaction(current_app.config["DATABASE"]) as connection:
        # The write lock makes two staff answering at once save only one reply.
        connection.execute("BEGIN IMMEDIATE")
        question = get_record(connection, "student_questions", question_id)
        if question is None:
            raise QuestionError("That question was not found.")
        if question["response"] is not None:
            raise QuestionError("That question has already been answered.")
        connection.execute("""
            UPDATE student_questions
            SET response = ?, responded_by = ?,
                responded_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE id = ?
        """, (response, staff_id, question_id))
        notify_student_of_response(connection, question_id)
        return get_record(connection, "student_questions", question_id)
