"""
Module Name: waitlist_management.py
Description: Saves and reads student equipment waitlist entries (Req 36).
Inputs: An equipment ID and the signed-in student's account ID.
Outputs: Whether the student joined or is already on the item's waitlist.
Implementation author: Pranav Reddy, with assistance from OpenAI Codex.
Creation Date: December 9, 2026.
Reviewed by: Cameren Green.
External Sources / Attribution: Uses Flask, SQLite, and the project database helpers.
Code Origin: Newly written for EECS 581 Project 3, Requirement 36.
Preconditions: The route supplies the authenticated student ID and the database is initialized.
Postconditions: A successful join saves one entry for the student and item.
Errors: Missing equipment raises EquipmentNotFound. Available equipment raises WaitlistError.
"""

from flask import current_app

from ..db import get_record, transaction
from .equipment_management import EquipmentNotFound


class WaitlistError(ValueError):
    """The student cannot join this item's waitlist."""


def join_waitlist(equipment_id, student_id):
    """Join an unavailable item's waitlist. Return True if an entry was added."""
    with transaction(current_app.config["DATABASE"]) as connection:
        # Check the status while holding the same write lock used for returns and repairs.
        connection.execute("BEGIN IMMEDIATE")
        item = get_record(connection, "equipment", equipment_id)
        if item is None:
            raise EquipmentNotFound("That equipment item does not exist.")
        if item["status"] == "available":
            raise WaitlistError("This equipment is available to reserve.")

        # Repeated submissions keep the original entry.
        result = connection.execute("""
            INSERT INTO equipment_waitlist (equipment_id, user_id)
            VALUES (?, ?)
            ON CONFLICT (equipment_id, user_id) DO NOTHING
        """, (equipment_id, student_id))
        return result.rowcount == 1


def is_on_waitlist(equipment_id, student_id):
    """Check only the signed-in student's entry for this item."""
    with transaction(current_app.config["DATABASE"]) as connection:
        entry = connection.execute("""
            SELECT 1 FROM equipment_waitlist WHERE equipment_id = ? AND user_id = ?
        """, (equipment_id, student_id)).fetchone()
    return entry is not None
