"""
Module Name: db.py
Description: Provides SQLite initialization, transactions, and save/read functions.

Inputs: Database path, allowed table/field names, and record values.
Outputs: Saved record IDs and retrieved records as dictionaries.

Implementation author: Pranav Reddy, with substantial code-drafting assistance
from OpenAI Codex.
Creation Date: November 3, 2026.
Reviewed by: Pranav Reddy and Cameren Green. Accepted during the file-by-file review.
Documentation author: Pranav Reddy, with assistance from OpenAI Codex.
External Sources / Attribution: OpenAI Codex drafted the reusable Python
connection and SQL helper code for team review and integration.
Uses standard Python and SQLite APIs.
Code Origin: Newly written for EECS 581 Project 3, Requirement 1.
Revisions: December 2, 2026: Nathanael Getahun and Zema Samuel added the
damage_reports fields (Requirement 22), with Claude (Anthropic) assistance.
December 5, 2026: Karim Lakhani and Ahmed Gharib added the repair_tickets
fields (Requirement 19), with Claude (Anthropic) assistance.
December 9, 2026: Zema Samuel added the student_questions and
question_notifications fields (Requirements 38-40), with Claude (Anthropic)
assistance.
December 11, 2026: Karim Lakhani and Ahmed Gharib added repair_tickets
completed_at (Requirement 33) and a column upgrade in initialize() so existing
databases gain it without losing records, with Claude (Anthropic) assistance.
Preconditions: The database path is writable and schema.sql sits beside this file.
Postconditions: Each transaction commits or rolls back, then closes.
Errors: Unknown tables or fields raise ValueError; sqlite3 errors propagate.

"""

from contextlib import contextmanager
from pathlib import Path
import sqlite3


# Layout note: db.py lives in <repo>/src/campusgear/, so parents[2] is the repo root.
DEFAULT_PATH = Path(__file__).resolve().parents[2] / 'instance' / 'campusgear.sqlite3'
FIELDS = {
    'users': {'name', 'email', 'password_hash', 'role'},
    'equipment': {'asset_id', 'name', 'category', 'description', 'condition', 'status'},
    'reservations': {'user_id', 'equipment_id', 'pickup_date', 'return_date', 'status'},
    'loans': {'user_id', 'equipment_id', 'reservation_id', 'checkout_date',
              'due_date', 'actual_return_date', 'status'},
    # Requirement 22 (December 2, 2026): student damage reports.
    'damage_reports': {'user_id', 'equipment_id', 'description', 'status',
                       'staff_notes', 'reviewed_by', 'updated_at'},
    # Requirement 19 (December 5, 2026): staff repair tickets.
    'repair_tickets': {'equipment_id', 'damage_report_id', 'description', 'status',
                       'staff_notes', 'created_by', 'updated_by', 'updated_at',
                       'completed_at'},
    # Requirements 38-40 (December 9, 2026): student questions and their alerts.
    'student_questions': {'user_id', 'subject', 'body', 'response',
                          'responded_by', 'responded_at'},
    'question_notifications': {'user_id', 'question_id', 'kind', 'message'},
}


@contextmanager
def transaction(path=DEFAULT_PATH):
    """Open a connection, enforce references, commit/rollback, and always close."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    # SQLite requires foreign-key enforcement on each new connection.
    connection.execute('PRAGMA foreign_keys = ON')
    try:
        # The connection context commits on success and rolls back on failure.
        with connection:
            yield connection
    finally:
        connection.close()


# Columns added after a table was first released. CREATE TABLE IF NOT EXISTS
# skips existing tables, so initialize() adds any of these that are missing.
# The table, column, and type values are fixed here, never user input.
ADDED_COLUMNS = (
    ('repair_tickets', 'completed_at', 'TEXT'),  # Requirement 33
)


def initialize(path=DEFAULT_PATH):
    """Create missing tables and add missing columns without deleting records."""
    with transaction(path) as connection:
        connection.executescript(Path(__file__).with_name('schema.sql').read_text())
        for table, column, column_type in ADDED_COLUMNS:
            existing = {row['name'] for row in connection.execute(f'PRAGMA table_info({table})')}
            if column not in existing:
                connection.execute(f'ALTER TABLE {table} ADD COLUMN {column} {column_type}')


def _validate(table, fields=()):
    """Restrict SQL identifiers to the known schema before building a query."""
    if table not in FIELDS or not set(fields).issubset(FIELDS[table]):
        raise ValueError('Unknown table or field')


def insert_record(connection, table, **fields):
    """Insert one record; return its ID. Caller owns the transaction boundary."""
    _validate(table, fields)
    if not fields:
        raise ValueError('At least one field is required')
    # Only allowlisted identifiers enter SQL; all user values use placeholders.
    columns = ', '.join(fields)
    placeholders = ', '.join('?' for _ in fields)
    cursor = connection.execute(
        f'INSERT INTO {table} ({columns}) VALUES ({placeholders})', tuple(fields.values()))
    return cursor.lastrowid


def get_record(connection, table, record_id):
    """Retrieve one record as a dictionary, or None if its ID does not exist.

    Internal access only: callers must authorize reads and avoid returning a
    user record's password_hash to a browser.
    """
    _validate(table)
    row = connection.execute(f'SELECT * FROM {table} WHERE id = ?', (record_id,)).fetchone()
    return dict(row) if row else None


def list_equipment(connection, available_only=False):
    """Return equipment dictionaries in ID order, optionally only available items.

    Reads current stored status; this does not check future reservation dates.
    """
    sql = 'SELECT * FROM equipment'
    parameters = ()
    if available_only:
        sql += ' WHERE status = ?'
        parameters = ('available',)
    rows = connection.execute(sql + ' ORDER BY id', parameters).fetchall()
    return [dict(row) for row in rows]
