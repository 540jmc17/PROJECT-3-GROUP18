"""
Module Name: maintenance_damage_management.py
Description:
    Maintenance and Damage Management component of CampusGear's Business
    Logic Layer. Handles student damage reports (Requirement 22): a student
    submits a report that names an equipment item and describes the damage,
    and staff view every report and manage its handling status and notes.

    Damage reports are separate records from repair tickets (Requirement 19).
    Submitting or updating a report does not change the equipment's status;
    staff use the report when deciding whether a repair ticket is needed.
Inputs:
    Authenticated student and staff IDs supplied by the Presentation Layer,
    damage-report form fields (equipment_id and description), staff update
    fields (status and staff_notes), and the Flask application's DATABASE
    configuration value.
Outputs:
    Saved damage-report records, equipment choices for the report form, a
    student's own reports, and the full report list for staff.
Implementation Authors:
    Nathanael Getahun and Zema Samuel, with substantial code-drafting
    assistance from Claude (Anthropic).
Creation Date:
    December 2, 2026.
Revisions:
    December 3, 2026: line breaks are normalized before the length checks,
    drafted by Claude (Anthropic) for Zema Samuel.
Documentation Attribution:
    Nathanael Getahun and Zema Samuel, with assistance from Claude (Anthropic).
External Sources / AI Attribution:
    Drafted with Claude (Anthropic). Uses Python, Flask, SQLite, and the
    project's db.py helpers (get_record, insert_record, and transaction).
Code Origin:
    Newly written for EECS 581 Project 3, Sprint 3, Requirement 22.
Preconditions:
    A Flask application context is active and DATABASE identifies an
    initialized database that includes the damage_reports table.
    Presentation routes enforce student or staff access and CSRF checks.
    Student functions receive the authenticated student's ID from the session.
Postconditions:
    A submitted report is saved with the 'submitted' status, the submitting
    student, the selected item, and a UTC creation time. A staff update saves
    the new status, notes, reviewing staff member, and update time together.
    Student reads return only that student's reports and never staff notes.
Errors:
    Missing or invalid report details and invalid staff updates raise
    DamageReportError. Database errors propagate to callers. SQL values are
    supplied as bound parameters.
"""

from datetime import datetime

from flask import current_app

from ..config import ROLE_STAFF, ROLE_STUDENT
from ..db import get_record, insert_record, transaction
from .reservation_management import CAMPUS_TIMEZONE


# ---------------------------------------------------------------------------
# Shared exception and constants
# ---------------------------------------------------------------------------

class DamageReportError(ValueError):
    """A damage report could not be saved or updated with the submitted details."""


# Handling statuses staff can choose, in the order shown in the dropdown.
# The labels are displayed on both staff and student pages.
REPORT_STATUSES = {
    "submitted": "Submitted",
    "in_review": "In review",
    "resolved": "Resolved",
    "dismissed": "Dismissed",
}

# Caps keep oversized form values out of the database and the page.
MAX_DESCRIPTION_LENGTH = 1000
MAX_NOTES_LENGTH = 1000


def _campus_date(timestamp):
    """Convert a stored UTC timestamp to its YYYY-MM-DD KU campus date.

    Args:
        timestamp (str or None): A value such as '2026-12-03T02:15:00.000Z'.

    Returns:
        str or None: The America/Chicago calendar date, or None if unset.
    """
    if not timestamp:
        return None
    moment = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    return moment.astimezone(CAMPUS_TIMEZONE).date().isoformat()


def _with_campus_dates(rows):
    """Return report rows as dictionaries with submitted_on and updated_on added."""
    reports = []
    for row in rows:
        report = dict(row)
        report["submitted_on"] = _campus_date(report["created_at"])
        report["updated_on"] = _campus_date(report["updated_at"])
        reports.append(report)
    return reports


def _form_text(form, field):
    """Return a trimmed text field with browser line endings normalized.

    Browsers submit each line break as two characters (CR LF) but count it as
    one against a textarea's maxlength, so normalize before checking length.
    """
    return form.get(field, "").replace("\r\n", "\n").strip()


# ---------------------------------------------------------------------------
# Requirement 22: Student damage reports
# ---------------------------------------------------------------------------

def report_equipment_options():
    """Retrieve every registered equipment item for the damage-report selector.

    Returns:
        list: SQLite rows containing id, name, and asset_id, ordered by name.
            Any registered item can be reported, including items under repair.
    """
    with transaction(current_app.config["DATABASE"]) as connection:
        return connection.execute(
            "SELECT id, name, asset_id FROM equipment ORDER BY name, id").fetchall()


def submit_damage_report(student_id, form):
    """Validate and save a student's damage report.

    Args:
        student_id (int): The authenticated student's user ID from the session.
        form (Mapping): equipment_id and description from the report form.

    Returns:
        dict: equipment_name and asset_id of the reported item, read from the
            database after the transaction commits (used in the confirmation).

    Raises:
        DamageReportError: If the item is missing or unknown, the description
            is empty or too long, or the account is not a student.
    """
    description = _form_text(form, "description")
    if not description:
        raise DamageReportError("Describe the damage or issue with the equipment.")
    if len(description) > MAX_DESCRIPTION_LENGTH:
        raise DamageReportError(
            f"Keep the description under {MAX_DESCRIPTION_LENGTH} characters.")

    with transaction(current_app.config["DATABASE"]) as connection:
        # The equipment ID comes from the form, so confirm the item exists.
        equipment = get_record(connection, "equipment", form.get("equipment_id"))
        if equipment is None:
            raise DamageReportError("Select the equipment item you are reporting.")
        # The submitter comes from the session; recheck the stored role.
        student = get_record(connection, "users", student_id)
        if student is None or student["role"] != ROLE_STUDENT:
            raise DamageReportError("Only student accounts can submit damage reports.")
        # The schema supplies the 'submitted' status and the creation time.
        insert_record(connection, "damage_reports", user_id=student["id"],
                      equipment_id=equipment["id"], description=description)

    # Reaching this line means the report was committed.
    return {"equipment_name": equipment["name"], "asset_id": equipment["asset_id"]}


def get_student_damage_reports(student_id):
    """Retrieve the signed-in student's own damage reports, newest first.

    Args:
        student_id (int): The authenticated student's user ID.

    Returns:
        list[dict]: Rows containing id, equipment_name, asset_id, description,
            status, created_at, updated_at, and the campus dates submitted_on
            and updated_on. Staff notes and other students' reports are never
            selected.
    """
    with transaction(current_app.config["DATABASE"]) as connection:
        # Filter by the submitter so one student cannot read another's reports.
        rows = connection.execute(
            """
            SELECT d.id, e.name AS equipment_name, e.asset_id, d.description,
                   d.status, d.created_at, d.updated_at
            FROM damage_reports AS d
            JOIN equipment AS e ON e.id = d.equipment_id
            WHERE d.user_id = ?
            ORDER BY d.created_at DESC, d.id DESC
            """,
            (student_id,),
        ).fetchall()
    return _with_campus_dates(rows)


# ---------------------------------------------------------------------------
# Requirement 22: Staff damage-report management
# ---------------------------------------------------------------------------

def get_all_damage_reports():
    """Retrieve every damage report for the staff management view.

    Returns:
        list[dict]: Rows containing the report fields, the campus dates
            submitted_on and updated_on, the student's name and email, the
            item's name and asset ID, and the reviewing staff member's name.
            Open reports are listed before closed ones, then newest first.
    """
    with transaction(current_app.config["DATABASE"]) as connection:
        rows = connection.execute(
            """
            SELECT d.id, d.description, d.status, d.staff_notes, d.created_at,
                   d.updated_at, u.name AS student_name, u.email AS student_email,
                   e.name AS equipment_name, e.asset_id,
                   r.name AS reviewer_name
            FROM damage_reports AS d
            JOIN users AS u ON u.id = d.user_id
            JOIN equipment AS e ON e.id = d.equipment_id
            LEFT JOIN users AS r ON r.id = d.reviewed_by
            ORDER BY d.status IN ('resolved', 'dismissed'), d.created_at DESC, d.id DESC
            """
        ).fetchall()
    return _with_campus_dates(rows)


def update_damage_report(staff_id, report_id, form):
    """Save a staff member's handling status and notes for one report.

    Args:
        staff_id (int): The authenticated staff member's user ID.
        report_id (int): The damage report being managed, from the URL.
        form (Mapping): status (a REPORT_STATUSES key) and staff_notes.

    Returns:
        dict: equipment_name and the saved status label for the confirmation.

    Raises:
        DamageReportError: If the status is unknown, the notes are too long,
            the report does not exist, or the account is not staff.
    """
    status = form.get("status", "")
    if status not in REPORT_STATUSES:
        raise DamageReportError("Select a valid report status.")
    notes = _form_text(form, "staff_notes")
    if len(notes) > MAX_NOTES_LENGTH:
        raise DamageReportError(f"Keep staff notes under {MAX_NOTES_LENGTH} characters.")

    with transaction(current_app.config["DATABASE"]) as connection:
        staff = get_record(connection, "users", staff_id)
        if staff is None or staff["role"] != ROLE_STAFF:
            raise DamageReportError("Only staff accounts can manage damage reports.")
        report = connection.execute(
            """
            SELECT d.id, e.name AS equipment_name
            FROM damage_reports AS d
            JOIN equipment AS e ON e.id = d.equipment_id
            WHERE d.id = ?
            """,
            (report_id,),
        ).fetchone()
        if report is None:
            raise DamageReportError("That damage report no longer exists.")
        # Record who made the change and when, in UTC like created_at.
        connection.execute(
            """
            UPDATE damage_reports
            SET status = ?, staff_notes = ?, reviewed_by = ?,
                updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE id = ?
            """,
            (status, notes, staff["id"], report["id"]),
        )

    return {"equipment_name": report["equipment_name"],
            "status_label": REPORT_STATUSES[status]}
