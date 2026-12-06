"""
Module Name: equipment_management.py
Description: Equipment Management component (Business Logic Layer).
             Registers new equipment (Requirement 2) and returns the
             equipment catalog (Requirement 3). Uses the Data Access helpers
             in db.py; never builds SQL from user input.
Inputs: Equipment name, category, description, and unique asset ID.
Outputs: Saved equipment ID, or a list of equipment dictionaries.
Implementation Author: Ahmed (Mado) Gharib, with substantial code-drafting assistance from Claude (Anthropic).
Creation Date: November 8, 2026.
Revisions:
    December 6, 2026: Jake Crawford and John Pannell added Requirement 17
    (equipment repair availability), Requirement 20 (equipment information
    editing), and Requirement 27 (equipment details and history) with
    OpenAI Codex assistance.
Reviewed by: Ahmed Gharib.
Documentation Author: Ahmed Gharib, with assistance from Claude.
External Sources / Attribution: Created with assistance from Claude (Anthropic). Uses standard Flask, Jinja, and SQLite functionality.
Code Origin: Newly written for EECS 581 Project 3, Requirements 2 and 3.
Errors: EquipmentError is raised for missing fields or a duplicate asset ID.
"""

import sqlite3

from flask import current_app

from ..db import get_record, insert_record, list_equipment, transaction

REQUIRED_FIELDS = ("name", "category", "description", "asset_id")
MAX_LENGTH = 200


class EquipmentError(ValueError):
    """Raised when equipment registration input is invalid."""


class EquipmentNotFound(EquipmentError):
    """The requested equipment does not exist (mapped to HTTP 404)."""


def _db_path():
    return current_app.config["DATABASE"]


def clean_form(form):
    """Strip whitespace and check that every required field is filled in."""
    data = {field: (form.get(field) or "").strip() for field in REQUIRED_FIELDS}
    missing = [field.replace("_", " ") for field, value in data.items() if not value]
    if missing:
        raise EquipmentError("Please fill in: " + ", ".join(missing) + ".")
    if any(len(value) > MAX_LENGTH for key, value in data.items() if key != "description"):
        raise EquipmentError(f"Name, category, and asset ID must be under {MAX_LENGTH} characters.")
    return data


def register_equipment(form):
    """Save a new available equipment item and return its database ID."""
    data = clean_form(form)
    try:
        with transaction(_db_path()) as connection:
            return insert_record(connection, "equipment", status="available", **data)
    except sqlite3.IntegrityError as err:
        # The UNIQUE constraint on asset_id rejects duplicates.
        if "asset_id" in str(err):
            raise EquipmentError(
                f"Asset ID {data['asset_id']} is already registered. Use a unique asset ID.") from err
        raise


def get_catalog():
    """Return all equipment so the catalog can show each item's real status."""
    with transaction(_db_path()) as connection:
        return list_equipment(connection)

# Requirements 17, 20, and 27. Staff routes authorize all writes and check CSRF;
# history receives the authenticated viewer, never a role supplied in a form.
def get_equipment(equipment_id):
    """Read one item's public details, returning None for an unknown ID."""
    with transaction(_db_path()) as connection:
        return get_record(connection, "equipment", equipment_id)


def update_equipment(equipment_id, form):
    """Save the four editable fields without changing asset ID or availability.

    Required text is trimmed, and name/category/condition follow the existing
    200-character limit. Invalid input leaves the entire item unchanged.
    """
    fields = ("name", "category", "description", "condition")
    # Trim submitted values so validation and database updates use consistent input.
    data = {field: (form.get(field) or "").strip() for field in fields}
    with transaction(_db_path()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        if get_record(connection, "equipment", equipment_id) is None:
            raise EquipmentNotFound("That equipment item does not exist.")
        # Validates all required fields before updating anything to prevent partial saves. 
        missing = [field for field, value in data.items() if not value]
        if missing:
            raise EquipmentError("Please fill in: " + ", ".join(missing) + ".")
        # Confirm the shared character limit for the equipment's identifying fields.
        if any(len(data[field]) > MAX_LENGTH for field in ("name", "category", "condition")):
            raise EquipmentError(
                f"Name, category, and condition must be {MAX_LENGTH} characters or fewer.")
        # Explicit columns prevent a forged form from changing status or identity.
        connection.execute("""
            UPDATE equipment SET name = ?, category = ?, description = ?, condition = ?
            WHERE id = ?
        """, (data["name"], data["category"], data["description"],
              data["condition"], equipment_id))
        saved = get_record(connection, "equipment", equipment_id)
    return saved


def set_repair_status(equipment_id, status):
    """Mark an in-stock item under repair or release it after repair (Req 17).

    Use the existing 'maintenance' status, already understood by reservation
    and checkout services. Lock before reading to serialize with checkout and
    return operations. An active loan must be returned first; this prevents a
    later return from silently clearing a staff member's repair designation.
    Existing reservations and loans are preserved, never cancelled or deleted.
    """
    with transaction(_db_path()) as connection:
        # Find the write lock before reading so concurrent checkouts or returns cannot change
        # the equipment state during this update.
        connection.execute("BEGIN IMMEDIATE")
        equipment = get_record(connection, "equipment", equipment_id)
        if equipment is None:
            raise EquipmentNotFound("That equipment item does not exist.")
        if status not in ("maintenance", "available"):
            raise EquipmentError("Choose under repair or available after repair.")
        # Check for an active loan before changing availability so equipment cannot be for repair
        # while it is still checked out.
        active_loan = connection.execute("""
            SELECT 1 FROM loans WHERE equipment_id = ? AND status = 'checked_out'
        """, (equipment_id,)).fetchone()
        if active_loan or equipment["status"] == "checked_out":
            raise EquipmentError(
                "Record the equipment's return before changing its repair availability.")
        # Only release equipment from maintenance after its repair condition has been corrected.
        if status == "available":
            if equipment["status"] != "maintenance":
                raise EquipmentError("Only equipment under repair can be released from repair.")
            condition = equipment["condition"].strip().lower().replace(" ", "_")
            if condition in ("damaged", "needs_repair"):
                raise EquipmentError(
                    "Update the equipment condition after repair before marking it available.")
        connection.execute("UPDATE equipment SET status = ? WHERE id = ?",
                           (status, equipment_id))
        saved = get_record(connection, "equipment", equipment_id)
    return saved


def get_equipment_history(equipment_id, viewer):
    """Read reservation and loan records, newest activity first (Req 27).

    Staff see all activity and borrower names. Students see only their own
    records; guests see none. Filter before fetching so other students' records
    never reach their template. Maintenance history belongs to Requirement 33.
    Reservation dates use creation time; loans use their latest known event
    (return date, or checkout date when still active). IDs break date ties.
    """
    if viewer is None or viewer.get("role") not in ("staff", "student"):
        return []
    is_staff = viewer["role"] == "staff"
    # These SQL fragments are constants selected by a trusted account role;
    # equipment and student IDs are always bound parameters.
    student_column = ", u.name AS student_name" if is_staff else ""
    student_join = " JOIN users AS u ON u.id = h.user_id" if is_staff else ""
    owner_filter = "" if is_staff else " AND h.user_id = ?"
    parameters = (equipment_id,) if is_staff else (equipment_id, viewer["id"])
    with transaction(_db_path()) as connection:
        # Both reads share a snapshot, avoiding a mixed pre/post-return view.
        connection.execute("BEGIN")
        reservations = connection.execute(f"""
            SELECT 'Reservation' AS type, h.id, h.created_at AS activity_date,
                   h.pickup_date AS start_date, h.return_date AS end_date,
                   NULL AS actual_return_date, h.status{student_column}
            FROM reservations AS h{student_join}
            WHERE h.equipment_id = ?{owner_filter}
        """, parameters).fetchall()
        loans = connection.execute(f"""
            SELECT 'Loan' AS type, h.id,
                   COALESCE(h.actual_return_date, h.checkout_date) AS activity_date,
                   h.checkout_date AS start_date, h.due_date AS end_date,
                   h.actual_return_date, h.status{student_column}
            FROM loans AS h{student_join}
            WHERE h.equipment_id = ?{owner_filter}
        """, parameters).fetchall()
    history = [dict(row) for row in (*reservations, *loans)]
    return sorted(history, key=lambda row: (row["activity_date"], row["type"], row["id"]),
                  reverse=True)