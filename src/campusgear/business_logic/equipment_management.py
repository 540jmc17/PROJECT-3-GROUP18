"""
Module Name: equipment_management.py
Description: Equipment Management component (Business Logic Layer).
             Registers new equipment (Requirement 2), returns the
             equipment catalog (Requirement 3), and searches and filters the
             catalog by name, category, and current availability
             (Requirement 21). Uses the Data Access helpers in db.py; user
             input is only ever passed to SQL as bound parameters.
Inputs: Equipment name, category, description, and unique asset ID; catalog
        search text, category filter, and availability filter.
Outputs: Saved equipment ID, a list of equipment dictionaries, or the
         filtered catalog with its category choices and counts.
Implementation Author: Ahmed (Mado) Gharib, with substantial code-drafting assistance from Claude (Anthropic).
    Karim Lakhani and Ahmed Gharib: catalog search and filters
    (Requirement 21), with code-drafting assistance from Claude (Anthropic).
Creation Date: November 8, 2026.
Revisions: December 5, 2026: Karim Lakhani and Ahmed Gharib added
    search_catalog() for Requirement 21.
Reviewed by: Ahmed Gharib.
Documentation Author: Ahmed Gharib, with assistance from Claude.
External Sources / Attribution: Created with assistance from Claude (Anthropic). Uses standard Flask, Jinja, and SQLite functionality.
Code Origin: Newly written for EECS 581 Project 3, Requirements 2, 3, and 21.
Preconditions: A Flask application context is active and DATABASE identifies
    an initialized database with the equipment table.
Postconditions: Registration saves one available item. Catalog reads,
    including searches and filters, never modify records.
Errors: EquipmentError is raised for missing fields or a duplicate asset ID.
    Unknown availability filter values are ignored rather than raising.
"""

import sqlite3

from flask import current_app

from ..db import insert_record, list_equipment, transaction

REQUIRED_FIELDS = ("name", "category", "description", "asset_id")
MAX_LENGTH = 200


class EquipmentError(ValueError):
    """Raised when equipment registration input is invalid."""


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


# ---------------------------------------------------------------------------
# Requirement 21: Search and filter the equipment catalog
# ---------------------------------------------------------------------------

# Availability filter choices shown in the catalog, in dropdown order.
# 'unavailable' covers every status other than available (reserved, checked
# out, maintenance, and any repair status added later), so the filter never
# needs updating when a new unavailable status is introduced.
AVAILABILITY_FILTERS = {
    "available": "Available now",
    "unavailable": "Unavailable",
}

# Long search text cannot match a name, so cap it before querying.
MAX_SEARCH_LENGTH = 100


def _escape_like(text):
    """Escape LIKE wildcards so % and _ in the search text match literally."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_catalog(search="", category="", availability=""):
    """Return catalog items that match the search text and every chosen filter.

    Args:
        search (str): Full or partial equipment name. Matching ignores
            capitalization and surrounding spaces. Empty means any name.
        category (str): A category to keep, matched without regard to
            capitalization. Empty means every category.
        availability (str): 'available' or 'unavailable'. Empty or unknown
            values mean any availability.

    Returns:
        dict: items (matching equipment dictionaries in ID order),
            categories (each distinct category once, sorted for the
            dropdown), filters (the cleaned search, category, and
            availability values actually applied), total_count and
            available_count (across the whole catalog), and is_filtered
            (True when any search or filter was applied).
    """
    search = (search or "").strip()[:MAX_SEARCH_LENGTH]
    category = (category or "").strip()
    availability = (availability or "").strip()
    if availability not in AVAILABILITY_FILTERS:
        availability = ""

    # Build the WHERE clause from fixed SQL pieces; user text only goes into
    # the bound parameters list, never into the SQL string itself.
    conditions, parameters = [], []
    if search:
        # SQLite LIKE ignores capitalization for English letters (AC 2).
        conditions.append("name LIKE ? ESCAPE '\\'")
        parameters.append(f"%{_escape_like(search)}%")
    if category:
        conditions.append("category = ? COLLATE NOCASE")
        parameters.append(category)
    if availability == "available":
        conditions.append("status = 'available'")
    elif availability == "unavailable":
        conditions.append("status <> 'available'")

    sql = "SELECT * FROM equipment"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)

    with transaction(_db_path()) as connection:
        items = [dict(row) for row in connection.execute(sql + " ORDER BY id", parameters)]
        # Group categories that differ only by capitalization into one choice.
        categories = [row["category"] for row in connection.execute(
            "SELECT MIN(category) AS category FROM equipment "
            "GROUP BY category COLLATE NOCASE ORDER BY category COLLATE NOCASE")]
        counts = connection.execute(
            "SELECT COUNT(*) AS total, "
            "COALESCE(SUM(status = 'available'), 0) AS available FROM equipment").fetchone()

    return {
        "items": items,
        "categories": categories,
        "filters": {"search": search, "category": category, "availability": availability},
        "total_count": counts["total"],
        "available_count": counts["available"],
        "is_filtered": bool(search or category or availability),
    }
