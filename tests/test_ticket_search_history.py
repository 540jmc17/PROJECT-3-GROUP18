# Name: test_ticket_search_history.py
# Description: Tests for Requirement 32 (search and filter maintenance
#              tickets) and Requirement 33 (display equipment maintenance
#              history). Follows each requirement's verification steps.
# Programmer: Karim Lakhani and Ahmed Gharib, with code-drafting assistance
#             from Claude (Anthropic).
# Dates: December 11, 2026
# Revisions: None
# Preconditions: conftest.py seeds two students, staff (id 3), and equipment
#                KU-001 Raspberry Pi Kit (id 1) and KU-002 Camera Kit (id 2).
#                The fixture below adds a third item and repair tickets.
# Postconditions: Each test runs against its own temporary database.
# Errors: Assertion failures identify the broken acceptance criterion.

import re
import sqlite3

import pytest

from campusgear.db import initialize, insert_record, transaction
from conftest import STAFF, STUDENT_A, get_token, login


TICKETS = "/staff/repair-tickets"
HISTORY = "/staff/maintenance-history"


@pytest.fixture()
def ticket_app(seeded_app):
    """Add a Tripod (id 3, no tickets) and four tickets across two items."""
    with transaction(seeded_app.config["DATABASE"]) as connection:
        insert_record(connection, "equipment", asset_id="KU-003", name="Tripod",
                      category="Demo", description="Test item", status="available")
        for equipment_id, description, status in (
                (1, "Pi screen flickers", "open"),
                (1, "Pi fan replaced", "completed"),
                (2, "Camera lens stuck", "in_progress"),
                (2, "Camera strap torn", "open")):
            insert_record(connection, "repair_tickets", equipment_id=equipment_id,
                          description=description, status=status, created_by=3)
        # Give the completed ticket a completion time (UTC) for history checks.
        connection.execute("UPDATE repair_tickets SET completed_at = '2026-12-02T18:00:00.000Z' "
                           "WHERE description = 'Pi fan replaced'")
    return seeded_app


def shown(client, url=TICKETS, **params):
    """Return which ticket descriptions appear in the ticket list."""
    page = client.get(url, query_string=params).get_data(as_text=True)
    names = ["Pi screen flickers", "Pi fan replaced", "Camera lens stuck", "Camera strap torn"]
    return [name for name in names if f">{name}</textarea>" in page or f"<td>{name}</td>" in page], page


# --------------------------- Requirement 32 ---------------------------

def test_unfiltered_list_shows_all_tickets(client, ticket_app):
    login(client, STAFF)
    names, page = shown(client)
    assert sorted(names) == sorted(["Pi screen flickers", "Pi fan replaced",
                                    "Camera lens stuck", "Camera strap torn"])
    assert 'role="search"' in page and "Clear</a>" not in page


def test_filter_by_equipment_item(client, ticket_app):
    # AC 2 / Verification 3-4.
    login(client, STAFF)
    names, page = shown(client, equipment_id=2)
    assert sorted(names) == ["Camera lens stuck", "Camera strap torn"]
    assert "Showing 2 of 4 tickets." in page
    assert 'value="2" selected' in page
    # Only items that have tickets are offered in the filter.
    filter_menu = page.split('id="ticket-filter-equipment"')[1].split("</select>")[0]
    assert "Tripod" not in filter_menu


@pytest.mark.parametrize("search", ["camera", "CAM", "KU-002", "ku-00 2".replace(" ", "")])
def test_search_by_name_or_asset_id(client, ticket_app, search):
    login(client, STAFF)
    assert sorted(shown(client, q=search)[0]) == ["Camera lens stuck", "Camera strap torn"]


def test_filter_by_status(client, ticket_app):
    # AC 3 / Verification 5-6.
    login(client, STAFF)
    assert sorted(shown(client, status="open")[0]) == ["Camera strap torn", "Pi screen flickers"]
    assert shown(client, status="completed")[0] == ["Pi fan replaced"]
    # Unknown statuses are ignored instead of causing an error.
    assert len(shown(client, status="bogus")[0]) == 4


def test_filters_combine(client, ticket_app):
    # AC 4 / Verification 7-8.
    login(client, STAFF)
    assert shown(client, equipment_id=1, status="open")[0] == ["Pi screen flickers"]
    assert shown(client, q="camera", status="in_progress")[0] == ["Camera lens stuck"]


def test_no_matches_message_and_clear(client, ticket_app):
    # AC 7-8 / Verification 9-10.
    login(client, STAFF)
    names, page = shown(client, equipment_id=2, status="completed")
    assert names == []
    assert "No matching tickets" in page
    assert f'href="{TICKETS}">Clear search and filters' in page
    assert "No repair tickets have been opened yet." not in page
    assert len(shown(client)[0]) == 4


def test_results_reflect_saved_changes_and_filters_survive_save(client, ticket_app):
    # AC 5: an update shows up in the filtered list, and the save returns to it.
    login(client, STAFF)
    response = client.post(f"{TICKETS}/1", data=dict(
        description="Pi screen flickers", status="in_progress", staff_notes="",
        filter_equipment_id="1", filter_status="open", filter_q="",
        csrf_token=get_token(client)))
    assert response.status_code == 303
    assert response.headers["Location"].endswith(f"{TICKETS}?equipment_id=1&status=open")
    assert shown(client, equipment_id=1, status="open")[0] == []
    assert shown(client, equipment_id=1, status="in_progress")[0] == ["Pi screen flickers"]


def test_unknown_filter_keys_are_not_copied_to_redirect(client, ticket_app):
    login(client, STAFF)
    response = client.post(f"{TICKETS}/1", data=dict(
        description="Pi screen flickers", status="open", staff_notes="",
        filter_next="https://evil.example", csrf_token=get_token(client)))
    assert response.headers["Location"].endswith(TICKETS)


def test_results_identify_equipment_and_status(client, ticket_app):
    # AC 6: each result names its item and status, and links to its history.
    login(client, STAFF)
    _, page = shown(client, equipment_id=2, status="in_progress")
    assert "Camera Kit<br><small>KU-002</small>" in page
    assert '<span class="status-badge ticket-in_progress">In progress</span>' in page
    assert f'href="{HISTORY}?equipment_id=2">Maintenance history' in page


def test_students_cannot_search_tickets(client, ticket_app):
    # AC 1 and 9 / Verification 11.
    assert client.get(TICKETS, query_string={"status": "open"}).status_code == 302
    login(client, STUDENT_A)
    assert client.get(TICKETS, query_string={"status": "open"}).status_code == 403


# --------------------------- Requirement 33 ---------------------------

def test_history_shows_descriptions_statuses_and_completion(client, ticket_app):
    # AC 2-5 / Verification 3-7. 18:00 UTC on Dec 2 is Dec 2 in Kansas.
    login(client, STAFF)
    assert HISTORY in client.get("/staff").get_data(as_text=True)
    names, page = shown(client, HISTORY, equipment_id=1)
    assert sorted(names) == ["Pi fan replaced", "Pi screen flickers"]
    assert "Maintenance history: Raspberry Pi Kit" in page
    assert re.search(r"<td>Pi fan replaced</td>\s*<td><span class=\"status-badge ticket-completed\">"
                     r"Completed</span></td>\s*<td>\s*<time datetime=\"2026-12-02T18:00:00.000Z\">"
                     r"2026-12-02</time>", page)
    assert re.search(r"<td>Pi screen flickers</td>\s*<td><span class=\"status-badge ticket-open\">"
                     r"Open</span></td>\s*<td>\s*<small>Not completed</small>", page)


def test_history_limited_to_selected_item(client, ticket_app):
    # AC 6 / Verification 8.
    login(client, STAFF)
    assert sorted(shown(client, HISTORY, equipment_id=2)[0]) == ["Camera lens stuck",
                                                                 "Camera strap torn"]


def test_item_without_history_shows_empty_message(client, ticket_app):
    # AC 8 / Verification 9.
    login(client, STAFF)
    page = client.get(HISTORY, query_string={"equipment_id": 3}).get_data(as_text=True)
    assert "No maintenance history" in page and "Maintenance history: Tripod" in page


def test_selector_page_and_unknown_item(client, ticket_app):
    login(client, STAFF)
    page = client.get(HISTORY).get_data(as_text=True)
    assert "Tripod (KU-003)" in page and "No maintenance history" not in page
    response = client.get(HISTORY, query_string={"equipment_id": 999})
    assert response.status_code == 404
    assert "does not exist" in response.get_data(as_text=True)


def test_completion_date_set_kept_and_cleared(client, ticket_app):
    # AC 9 / Verification 10: records stay available as tickets change.
    database = ticket_app.config["DATABASE"]

    def completed_at():
        with transaction(database) as connection:
            return connection.execute(
                "SELECT completed_at FROM repair_tickets WHERE id = 1").fetchone()[0]

    login(client, STAFF)
    def save(status, notes=""):
        client.post(f"{TICKETS}/1", data=dict(description="Pi screen flickers", status=status,
                                              staff_notes=notes, csrf_token=get_token(client)))
    save("completed")
    first = completed_at()
    assert first is not None
    save("completed", notes="Retested.")          # editing notes keeps the date
    assert completed_at() == first
    page = client.get(HISTORY, query_string={"equipment_id": 1}).get_data(as_text=True)
    assert "Retested." in page and "Pi fan replaced" in page
    save("in_progress")                            # reopening clears it
    assert completed_at() is None


def test_equipment_details_links_staff_to_history(client, ticket_app):
    login(client, STAFF)
    page = client.get("/equipment/1").get_data(as_text=True)
    assert f'href="{HISTORY}?equipment_id=1">Maintenance history' in page


def test_students_cannot_view_history(client, ticket_app):
    # AC 1.
    assert client.get(HISTORY).status_code == 302
    login(client, STUDENT_A)
    assert client.get(HISTORY, query_string={"equipment_id": 1}).status_code == 403
    assert HISTORY not in client.get("/equipment/1").get_data(as_text=True)


def test_existing_database_gains_completed_at(tmp_path):
    # Databases created before Requirement 33 are upgraded without data loss.
    path = tmp_path / "old.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE repair_tickets (id INTEGER PRIMARY KEY, description TEXT)")
        connection.execute("INSERT INTO repair_tickets (description) VALUES ('kept')")
    initialize(path)
    initialize(path)   # running twice is safe
    with sqlite3.connect(path) as connection:
        columns = [row[1] for row in connection.execute("PRAGMA table_info(repair_tickets)")]
        assert "completed_at" in columns
        assert connection.execute("SELECT description FROM repair_tickets").fetchone()[0] == "kept"
