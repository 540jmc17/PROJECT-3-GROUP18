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

    Also handles staff repair tickets (Requirement 19): staff open a ticket
    for an equipment item, optionally linked to the damage report that
    prompted it, and update the ticket's description, status, and notes.
    Tickets track the repair only; they do not change the equipment's
    status (marking an item unavailable while repaired is Requirement 17).

    Staff can search and filter the ticket list by equipment and repair
    status (Requirement 32) and view one item's maintenance history, with
    each repair's description, status, and completion date (Requirement 33).
Inputs:
    Authenticated student and staff IDs supplied by the Presentation Layer,
    damage-report form fields (equipment_id and description), staff update
    fields (status and staff_notes), repair-ticket fields (equipment_id,
    damage_report_id, description, status, and staff_notes), and the Flask
    application's DATABASE configuration value.
Outputs:
    Saved damage-report records, equipment choices for the report form, a
    student's own reports, the full report list for staff, saved repair
    tickets, the repair-ticket list, and choices for the ticket form.
Implementation Authors:
    Nathanael Getahun and Zema Samuel, with substantial code-drafting
    assistance from Claude (Anthropic).
    Karim Lakhani and Ahmed Gharib: repair tickets (Requirement 19), with
    code-drafting assistance from Claude (Anthropic).
Creation Date:
    December 2, 2026.
Revisions:
    December 3, 2026: line breaks are normalized before the length checks,
    drafted by Claude (Anthropic) for Zema Samuel.
    December 5, 2026: Karim Lakhani and Ahmed Gharib added the Requirement 19
    repair-ticket section below the damage-report sections.
Documentation Attribution:
    Nathanael Getahun and Zema Samuel, with assistance from Claude (Anthropic).
External Sources / AI Attribution:
    Drafted with Claude (Anthropic). Uses Python, Flask, SQLite, and the
    project's db.py helpers (get_record, insert_record, and transaction).
Code Origin:
    Newly written for EECS 581 Project 3, Sprint 3, Requirements 22 and 19;
    extended in Sprint 4 for Requirements 32 and 33.
Preconditions:
    A Flask application context is active and DATABASE identifies an
    initialized database that includes the damage_reports and
    repair_tickets tables.
    Presentation routes enforce student or staff access and CSRF checks.
    Student functions receive the authenticated student's ID from the session.
Postconditions:
    A submitted report is saved with the 'submitted' status, the submitting
    student, the selected item, and a UTC creation time. A staff update saves
    the new status, notes, reviewing staff member, and update time together.
    Student reads return only that student's reports and never staff notes.
    A new repair ticket is saved with the 'open' status, the selected item,
    any linked report, and the creating staff member. A ticket update saves
    the description, status, notes, updating staff member, and update time
    together. Equipment status is never changed by ticket functions.
Errors:
    Missing or invalid report details and invalid staff updates raise
    DamageReportError. Invalid repair-ticket details raise RepairTicketError. Database errors propagate to callers. SQL values are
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


# ---------------------------------------------------------------------------
# Requirement 19: Staff repair tickets
# ---------------------------------------------------------------------------

class RepairTicketError(ValueError):
    """A repair ticket could not be created or updated with the submitted details."""


# Repair statuses staff can choose, in the order shown in the dropdown.
# 'open' is the default for a new ticket.
TICKET_STATUSES = {
    "open": "Open",
    "in_progress": "In progress",
    "completed": "Completed",
    "cancelled": "Cancelled",
}


def _require_staff(connection, staff_id):
    """Return the staff account for staff_id, or raise RepairTicketError.

    The ID comes from the session; rechecking the stored role keeps a stale or
    downgraded session from managing tickets.
    """
    staff = get_record(connection, "users", staff_id)
    if staff is None or staff["role"] != ROLE_STAFF:
        raise RepairTicketError("Only staff accounts can manage repair tickets.")
    return staff


def _ticket_description(form):
    """Return a validated ticket description, or raise RepairTicketError."""
    description = _form_text(form, "description")
    if not description:
        raise RepairTicketError("Describe the repair that is needed.")
    if len(description) > MAX_DESCRIPTION_LENGTH:
        raise RepairTicketError(
            f"Keep the description under {MAX_DESCRIPTION_LENGTH} characters.")
    return description


def repair_ticket_options():
    """Retrieve the choices for the new-ticket form.

    Returns:
        tuple: Two lists of SQLite rows. The first holds every registered item
            (id, name, asset_id, status), ordered by name. The second holds
            damage reports that are still open (submitted or in review), with
            the item's ID and name, so staff can link a ticket to a report.
    """
    with transaction(current_app.config["DATABASE"]) as connection:
        equipment = connection.execute(
            "SELECT id, name, asset_id, status FROM equipment ORDER BY name, id").fetchall()
        reports = connection.execute(
            """
            SELECT d.id, d.equipment_id, d.description,
                   e.name AS equipment_name, e.asset_id
            FROM damage_reports AS d
            JOIN equipment AS e ON e.id = d.equipment_id
            WHERE d.status IN ('submitted', 'in_review')
            ORDER BY d.id DESC
            """
        ).fetchall()
    return equipment, reports


def create_repair_ticket(staff_id, form):
    """Validate and save a new repair ticket for one equipment item.

    Args:
        staff_id (int): The authenticated staff member's user ID.
        form (Mapping): equipment_id and description, plus an optional
            damage_report_id. Any submitted status is ignored; new tickets
            always start as 'open'.

    Returns:
        dict: ticket_id, equipment_name, and asset_id, read from the database
            and returned after the transaction commits.

    Raises:
        RepairTicketError: If the account is not staff, the item is missing,
            the description is empty or too long, or the linked damage report
            does not exist or is for a different item.
    """
    description = _ticket_description(form)

    with transaction(current_app.config["DATABASE"]) as connection:
        staff = _require_staff(connection, staff_id)
        # The equipment ID comes from the form, so confirm the item exists.
        equipment = get_record(connection, "equipment", form.get("equipment_id"))
        if equipment is None:
            raise RepairTicketError("Select the equipment item that needs repair.")

        # An empty selection means the ticket is not linked to a report.
        report_id = form.get("damage_report_id", "").strip() or None
        if report_id is not None:
            report = get_record(connection, "damage_reports", report_id)
            if report is None:
                raise RepairTicketError("The selected damage report does not exist.")
            # A report about a different item would link the wrong records.
            if report["equipment_id"] != equipment["id"]:
                raise RepairTicketError(
                    "The selected damage report is for a different equipment item.")
            report_id = report["id"]

        ticket_id = insert_record(connection, "repair_tickets",
                                  equipment_id=equipment["id"],
                                  damage_report_id=report_id,
                                  description=description, created_by=staff["id"])

    # Reaching this line means the ticket was committed.
    return {"ticket_id": ticket_id, "equipment_name": equipment["name"],
            "asset_id": equipment["asset_id"]}


def _with_ticket_dates(rows):
    """Return ticket rows as dictionaries with campus-date display fields.

    Adds submitted_on and updated_on (from the damage-report helper) and
    completed_on, which is None for tickets that are not completed.
    """
    tickets = _with_campus_dates(rows)
    for ticket in tickets:
        ticket["completed_on"] = _campus_date(ticket.get("completed_at"))
    return tickets


# Columns and joins shared by the ticket list and the maintenance history.
TICKET_SELECT = """
    SELECT t.id, t.equipment_id, t.damage_report_id, t.description,
           t.status, t.staff_notes, t.created_at, t.updated_at, t.completed_at,
           e.name AS equipment_name, e.asset_id,
           e.status AS equipment_status,
           d.description AS report_description,
           c.name AS creator_name, u.name AS updater_name
    FROM repair_tickets AS t
    JOIN equipment AS e ON e.id = t.equipment_id
    JOIN users AS c ON c.id = t.created_by
    LEFT JOIN damage_reports AS d ON d.id = t.damage_report_id
    LEFT JOIN users AS u ON u.id = t.updated_by
"""

# Long search text cannot match a name or asset ID, so cap it before querying.
MAX_TICKET_SEARCH_LENGTH = 100


def get_repair_tickets(search="", equipment_id="", status=""):
    """Retrieve repair tickets for the staff list, optionally filtered.

    Args:
        search (str): Requirement 32. Part of an equipment name or asset ID;
            matching ignores capitalization. Empty means any item.
        equipment_id (str or int): Requirement 32. Keep only this item's
            tickets. Empty means any item.
        status (str): Requirement 32. A TICKET_STATUSES key. Empty or unknown
            values mean any status.

    Returns:
        list[dict]: Matching tickets with item, report, and staff details plus
            submitted_on, updated_on, and completed_on campus dates. Open and
            in-progress tickets come first, newest first. Filters only narrow
            the saved records; nothing is modified.
    """
    search = (search or "").strip()[:MAX_TICKET_SEARCH_LENGTH]
    # Fixed SQL pieces only; user values go into bound parameters.
    conditions, parameters = [], []
    if search:
        pattern = "%" + search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        conditions.append("(e.name LIKE ? ESCAPE '\\' OR e.asset_id LIKE ? ESCAPE '\\')")
        parameters += [pattern, pattern]
    if str(equipment_id or "").strip():
        conditions.append("t.equipment_id = ?")
        parameters.append(str(equipment_id).strip())
    if status in TICKET_STATUSES:
        conditions.append("t.status = ?")
        parameters.append(status)

    sql = TICKET_SELECT
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY t.status IN ('completed', 'cancelled'), t.created_at DESC, t.id DESC"
    with transaction(current_app.config["DATABASE"]) as connection:
        rows = connection.execute(sql, parameters).fetchall()
    return _with_ticket_dates(rows)


def ticketed_equipment():
    """Return the items that have at least one repair ticket, for the filter.

    Returns:
        list: SQLite rows with id, name, and asset_id, ordered by name.
    """
    with transaction(current_app.config["DATABASE"]) as connection:
        return connection.execute(
            """
            SELECT DISTINCT e.id, e.name, e.asset_id
            FROM equipment AS e
            JOIN repair_tickets AS t ON t.equipment_id = e.id
            ORDER BY e.name, e.id
            """
        ).fetchall()


def update_repair_ticket(staff_id, ticket_id, form):
    """Save a staff member's changes to one repair ticket.

    Args:
        staff_id (int): The authenticated staff member's user ID.
        ticket_id (int): The repair ticket being managed, from the URL.
        form (Mapping): description, status (a TICKET_STATUSES key), and
            staff_notes. The equipment and linked report cannot be changed.

    Returns:
        dict: equipment_name and the saved status label for the confirmation.

    Raises:
        RepairTicketError: If the status is unknown, the description is empty
            or too long, the notes are too long, the ticket does not exist,
            or the account is not staff.
    """
    status = form.get("status", "")
    if status not in TICKET_STATUSES:
        raise RepairTicketError("Select a valid ticket status.")
    description = _ticket_description(form)
    notes = _form_text(form, "staff_notes")
    if len(notes) > MAX_NOTES_LENGTH:
        raise RepairTicketError(f"Keep staff notes under {MAX_NOTES_LENGTH} characters.")

    with transaction(current_app.config["DATABASE"]) as connection:
        staff = _require_staff(connection, staff_id)
        ticket = connection.execute(
            """
            SELECT t.id, e.name AS equipment_name
            FROM repair_tickets AS t
            JOIN equipment AS e ON e.id = t.equipment_id
            WHERE t.id = ?
            """,
            (ticket_id,),
        ).fetchone()
        if ticket is None:
            raise RepairTicketError("That repair ticket no longer exists.")
        # Record who made the change and when, in UTC like created_at.
        connection.execute(
            """
            UPDATE repair_tickets
            SET description = ?, status = ?, staff_notes = ?, updated_by = ?,
                updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now'),
                -- Requirement 33: stamp the completion time when a ticket
                -- becomes completed, keep it while it stays completed, and
                -- clear it if the ticket is reopened or cancelled.
                completed_at = CASE
                    WHEN ? <> 'completed' THEN NULL
                    WHEN status = 'completed' AND completed_at IS NOT NULL THEN completed_at
                    ELSE strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                END
            WHERE id = ?
            """,
            (description, status, notes, staff["id"], status, ticket["id"]),
        )

    return {"equipment_name": ticket["equipment_name"],
            "status_label": TICKET_STATUSES[status]}


# ---------------------------------------------------------------------------
# Requirement 33: Equipment maintenance history
# ---------------------------------------------------------------------------

def get_maintenance_history(equipment_id):
    """Retrieve one item and every repair ticket ever opened for it.

    Args:
        equipment_id (str or int): The selected item, from the URL.

    Returns:
        tuple: (item, tickets). item is the equipment dictionary, or None if
            the item does not exist. tickets lists only this item's saved
            tickets, newest first, with descriptions, statuses, staff notes,
            linked reports, and the campus dates submitted_on, updated_on,
            and completed_on (None when the repair is not completed).
            Nothing is modified.
    """
    with transaction(current_app.config["DATABASE"]) as connection:
        item = get_record(connection, "equipment", equipment_id)
        if item is None:
            return None, []
        rows = connection.execute(
            TICKET_SELECT + " WHERE t.equipment_id = ? ORDER BY t.created_at DESC, t.id DESC",
            (item["id"],),
        ).fetchall()
    return item, _with_ticket_dates(rows)
