/*
 * Module Name: schema.sql
 * Description: Defines the CampusGear tables and their relationships.
 *
 * Inputs: SQLite schema initialization and subsequent record writes.
 * Outputs: Tables with required fields and relationship constraints.
 *
 * Implementation authors: Pranav Reddy and Cameren Green, with Codex drafting assistance.
 * Creation Date: November 3, 2026.
 * Reviewed by: Pranav Reddy and Cameren Green. Schema accepted; readability changes requested.
 * Documentation author: Pranav Reddy, with assistance from OpenAI Codex.
 * External Sources / Attribution: Created with assistance from OpenAI Codex.
 * Uses standard SQLite table definitions and constraints.
 * Code Origin: Newly written for EECS 581 Project 3, Requirement 1.
 *
 * Revisions:
 *   December 2, 2026: Nathanael Getahun and Zema Samuel added the
 *   damage_reports table for Requirement 22, with code-drafting assistance
 *   from Claude (Anthropic). Existing tables are unchanged.
 *   December 9, 2026: Reqs 36 and 37 tables added by Pranav Reddy, with
 *   assistance from OpenAI Codex.
 *   December 9, 2026: Zema Samuel added the student_questions and
 *   question_notifications tables for Requirements 38-40, with Claude
 *   (Anthropic) assistance. Existing tables are unchanged.
 *
 * Preconditions: Run by db.initialize() on a SQLite connection.
 * Postconditions: The tables exist and existing records are kept.
 * Errors: SQLite raises an error if a statement fails; later writes that break
 *   a constraint raise sqlite3.IntegrityError.
 *
 */

-- IF NOT EXISTS makes initialization safe to repeat; it does not alter old tables.
-- INTEGER PRIMARY KEY assigns an ID when an INSERT leaves it out.
-- NOT NULL requires a value. CHECK rejects values that break its rule.
-- trim(value) <> '' rejects empty text and text containing only spaces.
-- Account hashes are generated/checked by the login team. Roles are stored here.
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (trim(name) <> ''),
    -- UNIQUE prevents duplicate emails; NOCASE ignores letter casing.
    email TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK (trim(email) <> ''),
    -- Store the hash supplied by the login team, never the plain password.
    password_hash TEXT NOT NULL CHECK (trim(password_hash) <> ''),
    role TEXT NOT NULL CHECK (role IN ('student', 'staff'))
);

-- Each row represents one physical item or complete kit; asset_id is its label.
CREATE TABLE IF NOT EXISTS equipment (
    id INTEGER PRIMARY KEY,
    asset_id TEXT NOT NULL UNIQUE CHECK (trim(asset_id) <> ''),
    name TEXT NOT NULL CHECK (trim(name) <> ''),
    category TEXT NOT NULL CHECK (trim(category) <> ''),
    description TEXT NOT NULL,
    condition TEXT NOT NULL DEFAULT 'good' CHECK (trim(condition) <> ''),
    -- DEFAULT supplies a value if omitted; IN limits the allowed choices.
    status TEXT NOT NULL DEFAULT 'available'
        CHECK (status IN ('available', 'reserved', 'checked_out', 'maintenance'))
);

-- A reservation records the plan to borrow an item.
-- Dates use YYYY-MM-DD, so comparing their text also compares their dates.
-- date(value, '+0 days') normalizes a date; comparing it with the original
-- rejects impossible dates such as February 30. IS also rejects a NULL result:
-- using = alone could let an unparseable date pass SQLite's CHECK.
-- The length check requires the ten-character date format.
CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY,
    -- REFERENCES requires an existing user/item. RESTRICT prevents deleting
    -- that parent record while this record still refers to it.
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    equipment_id INTEGER NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    pickup_date TEXT NOT NULL CHECK (
        length(pickup_date) = 10 AND date(pickup_date, '+0 days') IS pickup_date),
    return_date TEXT NOT NULL CHECK (
        length(return_date) = 10 AND date(return_date, '+0 days') IS return_date
        AND return_date > pickup_date),
    status TEXT NOT NULL DEFAULT 'reserved'
        CHECK (status IN ('reserved', 'checked_out', 'cancelled', 'completed')),
    -- Automatically record creation time in UTC; Z means UTC.
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    -- SQLite needs this UNIQUE group for the three-column reference below.
    UNIQUE (id, user_id, equipment_id)
);

-- A loan always names its borrower/item. Its optional reservation supports Req 12
-- walk-ins; the composite reference prevents linking a different borrower/item.
CREATE TABLE IF NOT EXISTS loans (
    id INTEGER PRIMARY KEY,
    -- REFERENCES requires an existing user/item. RESTRICT prevents deleting
    -- that parent record while this record still refers to it.
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    equipment_id INTEGER NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    -- NULL means no reservation (a walk-in). UNIQUE allows at most one loan
    -- per reservation, while SQLite still permits multiple NULL values.
    reservation_id INTEGER UNIQUE,
    checkout_date TEXT NOT NULL CHECK (
        length(checkout_date) = 10 AND date(checkout_date, '+0 days') IS checkout_date),
    due_date TEXT NOT NULL CHECK (
        length(due_date) = 10 AND date(due_date, '+0 days') IS due_date
        AND due_date > checkout_date),
    -- Leave this NULL until return; a return cannot precede checkout.
    actual_return_date TEXT CHECK (actual_return_date IS NULL OR (
        length(actual_return_date) = 10
        AND date(actual_return_date, '+0 days') IS actual_return_date
        AND actual_return_date >= checkout_date)),
    status TEXT NOT NULL DEFAULT 'checked_out'
        CHECK (status IN ('checked_out', 'returned')),
    -- A recorded return and the loan status must agree.
    CHECK ((status = 'returned' AND actual_return_date IS NOT NULL)
        OR (status = 'checked_out' AND actual_return_date IS NULL)),
    -- All three values must match the SAME reservation row, preventing a
    -- loan from linking to someone else's reservation or a different item.
    -- When reservation_id is NULL, this group check is skipped; the separate
    -- user/item references above still apply.
    FOREIGN KEY (reservation_id, user_id, equipment_id)
        REFERENCES reservations(id, user_id, equipment_id) ON DELETE RESTRICT
);

-- Requirement 22: a student's report that an equipment item is damaged.
-- Reports are separate from repair tickets (Requirement 19); staff read a
-- report when deciding whether a repair ticket is needed. Added December 2,
-- 2026 by Nathanael Getahun and Zema Samuel with Claude (Anthropic) assistance.
CREATE TABLE IF NOT EXISTS damage_reports (
    id INTEGER PRIMARY KEY,
    -- The submitting student and the reported item must both exist.
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    equipment_id INTEGER NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    description TEXT NOT NULL CHECK (trim(description) <> ''),
    -- Handling status that staff update while managing the report.
    status TEXT NOT NULL DEFAULT 'submitted'
        CHECK (status IN ('submitted', 'in_review', 'resolved', 'dismissed')),
    -- Staff-only notes; never shown on student pages.
    staff_notes TEXT NOT NULL DEFAULT '',
    -- The staff member who last updated the report (NULL until reviewed).
    reviewed_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    -- Automatically record submission time in UTC; Z means UTC.
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT
);

-- Requirement 19: a staff repair ticket that tracks the repair of one item.
-- A ticket may point to the damage report that prompted it (Requirement 22);
-- damage_reports itself is unchanged. Opening or updating a ticket does not
-- change the equipment's status; marking an item unavailable while it is
-- repaired is Requirement 17. Added December 5, 2026 by Karim Lakhani and
-- Ahmed Gharib with Claude (Anthropic) assistance.
CREATE TABLE IF NOT EXISTS repair_tickets (
    id INTEGER PRIMARY KEY,
    -- The item being repaired must exist.
    equipment_id INTEGER NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    -- Optional link to the student report that led to this ticket.
    damage_report_id INTEGER REFERENCES damage_reports(id) ON DELETE RESTRICT,
    description TEXT NOT NULL CHECK (trim(description) <> ''),
    -- Repair progress that staff update while managing the ticket.
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'in_progress', 'completed', 'cancelled')),
    -- Staff-only notes, such as parts ordered or the technician's findings.
    staff_notes TEXT NOT NULL DEFAULT '',
    -- The staff member who opened the ticket and the one who last changed it.
    created_by INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    updated_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    -- Automatically record creation time in UTC; Z means UTC.
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT,
    -- Requirement 33 (December 11, 2026, Karim Lakhani and Ahmed Gharib):
    -- when the ticket was marked completed, in UTC. NULL while not completed.
    -- Databases created before this column are upgraded by db.initialize().
    completed_at TEXT
);

-- Requirement 36: Each student can be on an item's waitlist once.
CREATE TABLE IF NOT EXISTS equipment_waitlist (
    equipment_id INTEGER NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY (equipment_id, user_id)
);

-- Requirement 37: Save alerts so students can read them after signing in.
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    equipment_id INTEGER REFERENCES equipment(id) ON DELETE RESTRICT,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS notifications_by_user
    ON notifications (user_id, id);

-- Requirement 38: Questions students send to staff, with the staff response.
CREATE TABLE IF NOT EXISTS student_questions (
    id INTEGER PRIMARY KEY,
    -- The asker comes from the session, never from the form.
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    subject TEXT NOT NULL CHECK (trim(subject) <> ''),
    body TEXT NOT NULL CHECK (trim(body) <> ''),
    -- Requirement 39: NULL until staff respond; then text, staff member, and time.
    response TEXT,
    responded_by INTEGER REFERENCES users(id) ON DELETE RESTRICT,
    responded_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS student_questions_by_user
    ON student_questions (user_id, id);

-- Requirement 40: Saved alerts about questions and responses. kind is
-- 'question' (sent to staff) or 'response' (sent to the asking student).
CREATE TABLE IF NOT EXISTS question_notifications (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    question_id INTEGER NOT NULL REFERENCES student_questions(id) ON DELETE RESTRICT,
    kind TEXT NOT NULL CHECK (kind IN ('question', 'response')),
    message TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS question_notifications_by_user
    ON question_notifications (user_id, id);
