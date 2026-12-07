# Name: test_catalog_search.py
# Description: Tests for Requirement 21 (search the catalog by name and filter
#              it by category or current availability). Follows the
#              Requirement 21 verification steps: full and partial name
#              search, capitalization, category and availability filters,
#              combined filters, the no-matches message, and clearing.
# Programmer: Karim Lakhani and Ahmed Gharib, with code-drafting assistance
#             from Claude (Anthropic).
# Dates: December 5, 2026
# Revisions: None
# Preconditions: conftest.py seeds two checked-out items (Raspberry Pi Kit and
#                Camera Kit, category "Demo"). The fixture below adds three
#                more items so every filter has something to include and exclude.
# Postconditions: Each test runs against its own temporary database.
# Errors: Assertion failures identify the broken acceptance criterion.

import pytest

from campusgear.db import insert_record, transaction
from conftest import STUDENT_A, login


CATALOG = "/catalog"
ALL_NAMES = ["Raspberry Pi Kit", "Camera Kit", "Canon DSLR Camera", "Tripod", "50% Off Sign"]


@pytest.fixture()
def catalog_app(seeded_app):
    """Add items across categories and statuses to the seeded catalog."""
    with transaction(seeded_app.config["DATABASE"]) as connection:
        for asset, name, category, status in (
                ("KU-003", "Canon DSLR Camera", "Cameras", "available"),
                ("KU-004", "Tripod", "cameras", "maintenance"),
                ("KU-005", "50% Off Sign", "Signage", "available")):
            insert_record(connection, "equipment", asset_id=asset, name=name,
                          category=category, description="Test item", status=status)
    return seeded_app


def shown(client, **params):
    """Return the names of the items the catalog shows for these parameters."""
    page = client.get(CATALOG, query_string=params).get_data(as_text=True)
    return [name for name in ALL_NAMES if f"<td>{name}</td>" in page], page


def test_unfiltered_catalog_shows_everything(client, catalog_app):
    names, page = shown(client)
    assert names == ALL_NAMES
    assert "2 of 5 items available." in page
    assert 'role="search"' in page and "Clear</a>" not in page


@pytest.mark.parametrize("search", ["Tripod", "trip", "TRIPOD", "  tRiPo  "])
def test_name_search_full_partial_and_any_case(client, catalog_app, search):
    # AC 1 and 2: full, partial, and differently capitalized names all match.
    names, page = shown(client, q=search)
    assert names == ["Tripod"]
    assert "Showing 1 of 5 items." in page
    assert f'value="{search.strip()}"' in page


def test_partial_search_returns_every_match(client, catalog_app):
    names, _ = shown(client, q="camera")
    assert names == ["Camera Kit", "Canon DSLR Camera"]


def test_search_matches_names_only(client, catalog_app):
    # The description "Test item" is not searched; only names are.
    names, _ = shown(client, q="Test item")
    assert names == []


def test_wildcard_characters_match_literally(client, catalog_app):
    # % and _ are LIKE wildcards; escaped, they only match themselves.
    assert shown(client, q="50%")[0] == ["50% Off Sign"]
    assert shown(client, q="%")[0] == ["50% Off Sign"]
    assert shown(client, q="_")[0] == []


def test_category_filter_ignores_capitalization(client, catalog_app):
    # AC 3: "Cameras" and "cameras" are one category in the dropdown and filter.
    names, page = shown(client, category="CAMERAS")
    assert names == ["Canon DSLR Camera", "Tripod"]
    assert page.count('<option value="Cameras"') == 1
    assert 'value="cameras"' not in page
    assert 'value="Cameras" selected' in page


@pytest.mark.parametrize("availability,expected", [
    ("available", ["Canon DSLR Camera", "50% Off Sign"]),
    ("unavailable", ["Raspberry Pi Kit", "Camera Kit", "Tripod"]),
    ("bogus", ALL_NAMES),
])
def test_availability_filter(client, catalog_app, availability, expected):
    # AC 4: unknown values are ignored instead of causing an error.
    assert shown(client, availability=availability)[0] == expected


def test_search_and_filters_combine(client, catalog_app):
    # AC 5: every selected criterion must hold.
    assert shown(client, q="camera", category="cameras")[0] == ["Canon DSLR Camera"]
    assert shown(client, q="camera", availability="unavailable")[0] == ["Camera Kit"]
    assert shown(client, category="Cameras", availability="unavailable")[0] == ["Tripod"]


def test_results_reflect_current_saved_status(client, catalog_app):
    # AC 6: a status change shows up on the next search.
    assert shown(client, q="tripod", availability="available")[0] == []
    with transaction(catalog_app.config["DATABASE"]) as connection:
        connection.execute("UPDATE equipment SET status = 'available' WHERE asset_id = 'KU-004'")
    assert shown(client, q="tripod", availability="available")[0] == ["Tripod"]


def test_no_matches_message_and_clear(client, catalog_app):
    # AC 7 and 8: an understandable empty message with a way back.
    names, page = shown(client, q="microscope", category="Signage")
    assert names == []
    assert "No matching equipment" in page
    assert 'href="/catalog">Clear search and filters' in page
    assert "No equipment yet" not in page
    # Clearing is just the plain catalog URL.
    assert shown(client)[0] == ALL_NAMES


def test_students_keep_reserve_links_in_filtered_results(client, catalog_app):
    login(client, STUDENT_A)
    _, page = shown(client, availability="available")
    assert 'aria-label="Reserve Canon DSLR Camera"' in page
    assert "Reserve Tripod" not in page


def test_empty_catalog_has_no_filter_bar(app):
    page = app.test_client().get(CATALOG).get_data(as_text=True)
    assert "No equipment yet" in page and 'role="search"' not in page
