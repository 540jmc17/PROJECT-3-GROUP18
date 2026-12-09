"""
Module Name: routes.py

Description:
    Defines the public website routes and navigation for CampusGear.
    Uses a Flask Blueprint to organize page routes and render the
    corresponding HTML templates.

    These routes support Sprint 1, Requirement #4 (Navigation Menu).
    The catalog and login pages are currently placeholders until
    their respective features are integrated.

Inputs:
    HTTP GET requests to the public website URLs:
        - /
        - /catalog
        - /about
        (/login is provided by presentation/login.py)

Outputs:
    HTML pages rendered through Flask templates, with the active
    navigation page identified using the active_page variable.

Implementation Author: Jake Crawford and John Pannell, with substantial code-drafting assistance from ChatGPT Pro-6.
Creation Date: 11/6/26.
Revisions:
    December 6, 2026: Jake Crawford and John Pannell added Requirement 27 (equipment details and history) with
    OpenAI Codex assistance.
    December 9, 2026: Req 36 waitlist status implemented by Pranav Reddy,
    with assistance from OpenAI Codex.
Reviewed by: Jake Crawford and John Pannell.
Documentation Author: Jake Crawford and John Pannell.
External Sources / Attribution: Flask documentation - Blueprints and Application Routing.
Code Origin: Newly written for EECS 581 Project 3 with assistance from ChatGPT.
Revisions: November 8, 2026 - Ahmed Gharib connected /catalog to the database
    (Requirement #3) using get_catalog(), with code-drafting assistance from
    Claude (Anthropic). Reviewed by Ahmed Gharib.
    December 5, 2026 - Karim Lakhani and Ahmed Gharib added catalog search
    and filters (Requirement #21) using search_catalog(), with code-drafting
    assistance from Claude (Anthropic). The catalog reads the optional
    query-string values q (name search), category, and availability.
Preconditions: create_app() registers this Blueprint and initializes the database.
Postconditions: Pages render without modifying any records.
Errors: Unknown filter values are ignored or produce an empty result with a
    message; they never cause an error page.
"""

# Import Blueprint to organize the website's routes.
# Import render_template to display the HTML pages.
from flask import Blueprint, abort, render_template, request

from .business_logic.equipment_management import (
    AVAILABILITY_FILTERS, get_equipment, get_equipment_history, search_catalog,
)
from .business_logic.user_access import current_user
from .business_logic.waitlist_management import is_on_waitlist
from .config import ROLE_STUDENT

# Create a Blueprint named "site" to group our website routes.
# This Blueprint is registered in __init__.py.
site = Blueprint("site", __name__)


# Homepage Route
# Opens the Homepage when users visit the main website URL.
# active_page highlights Home in the navigation menu.
@site.get("/")
def home():
    return render_template("home.html", active_page="home")


# Equipement Catalog Route
# Opens the equipement catalog when users select it from the menu.
# The actual equipement database will be connnected by the catalog team.
@site.get("/catalog")
def catalog():
    # Requirement #3 (Ahmed Gharib): load equipment from the database.
    # Requirement #21 (Karim Lakhani and Ahmed Gharib): apply the optional
    # search text and filters from the URL. A GET form keeps the filters in
    # the address, so refreshing or sharing the page keeps the same results,
    # and visiting /catalog with no values clears them.
    result = search_catalog(search=request.args.get("q", ""),
                            category=request.args.get("category", ""),
                            availability=request.args.get("availability", ""))
    return render_template("catalog.html", active_page="catalog",
                           availability_filters=AVAILABILITY_FILTERS, **result)

# Requirement 27: display equipment details and history
@site.get("/equipment/<int:equipment_id>")
def equipment_details(equipment_id):
    """Show public item details and history authorized for the current viewer.

    The business layer filters history before it reaches the template: staff
    see all records, students see only their own, and guests see no history.
    The viewer comes from the authenticated session, never request parameters.
    """
    # Retrieve the equipment record and return 404 if the requested ID does not exist.
    item = get_equipment(equipment_id)
    if item is None:
        abort(404)
    viewer = current_user()
    on_waitlist = False
    if viewer and viewer["role"] == ROLE_STUDENT:
        on_waitlist = is_on_waitlist(equipment_id, viewer["id"])

    # Pass the authenticated viewer to the business layer so it can filter history.
    # Only the records permitted for that viewer are sent to the template.
    return render_template(
        "equipment_details.html", active_page="catalog", item=item,
        history=get_equipment_history(equipment_id, viewer), on_waitlist=on_waitlist, error=None,
    )

# About Page Route
# Displays information about CampusGear and its purpose.
# Highlights About in the navigation menu.
@site.get("/about")
def about():
    return render_template("about.html", active_page="about")


# NOTE: The /login route now lives in presentation/login.py (Requirement #5),
# registered as the "auth" Blueprint. The old navigation-only placeholder
# route was removed to avoid two handlers for the same URL.