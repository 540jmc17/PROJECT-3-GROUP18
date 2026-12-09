"""
Module Name: message_notification.py
Description: Saves and retrieves equipment availability notifications (Req 37).
Inputs: An equipment ID on release and the signed-in student's ID on display.
Outputs: Saved alerts for the students waiting for the item and a private list for display.
Implementation author: Pranav Reddy, with assistance from OpenAI Codex.
Creation Date: December 9, 2026.
Reviewed by: Cameren Green.
External Sources / Attribution: Uses Flask, SQLite, and the project database helpers.
Code Origin: Implemented the existing module for EECS 581 Project 3, Requirement 37.
Preconditions: The caller has changed the item from unavailable to available in its transaction.
Postconditions: The availability change and the alerts commit together.
Errors: Database errors propagate to the caller so the transaction can roll back.
"""

from flask import current_app

from ..db import transaction


def notify_waitlisted_students(connection, equipment_id):
    """Save one alert for each student waiting when an item becomes available."""
    # The return or repair release calls this once inside its write transaction.
    connection.execute("""
        INSERT INTO notifications (user_id, equipment_id, message)
        SELECT w.user_id, e.id, e.name || ' (' || e.asset_id || ') became available.'
        FROM equipment_waitlist AS w
        JOIN equipment AS e ON e.id = w.equipment_id
        WHERE w.equipment_id = ?
    """, (equipment_id,))


def get_notifications(user_id):
    """Read the signed-in student's alerts, newest first."""
    with transaction(current_app.config["DATABASE"]) as connection:
        return connection.execute("""
            SELECT message FROM notifications
            WHERE user_id = ? ORDER BY id DESC
        """, (user_id,)).fetchall()
