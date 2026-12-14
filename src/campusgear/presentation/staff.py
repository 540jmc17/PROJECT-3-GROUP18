"""
Module Name: staff.py
Description:
    Staff Interface of CampusGear's Presentation Layer. Defines the staff
    landing page (Requirement 7), equipment registration (Requirement 2),
    reservation list (Requirement 10), reservation and direct checkout
    (Requirements 11 and 12), equipment returns (Requirement 13), the
    on-screen return confirmation (Requirement 29), damage-report management
    (Requirement 22), the equipment dashboard (Requirement 24), loan
    return-date extensions (Requirement 28), repair-ticket creation and
    management (Requirement 19), repair-ticket search and filters
    (Requirement 32), and equipment maintenance history (Requirement 33).

    Staff-role decorators protect every route (Requirement 6). POST handlers
    validate CSRF tokens before delegating writes to the business layer.
Inputs:
    HTTP requests from staff accounts, authenticated session details, and
    equipment registration, checkout, return, damage-report update, loan
    extension, or repair-ticket form fields with csrf_token.
Outputs:
    Rendered staff pages, validation errors, and redirects with confirmation
    messages after successful equipment registration, checkout, return,
    damage-report update, loan extension, or repair-ticket save.
Implementation Authors:
    Zema Samuel: original staff interface and reservation list.
    Ahmed (Mado) Gharib: equipment registration, with substantial
    code-drafting assistance from Claude (Anthropic).
    OpenAI Codex: original staff checkout implementation for Pranav Reddy.
    Karim Lakhani and Ahmed Gharib: return confirmation message
    (Requirement 29), with Claude (Anthropic) code-drafting assistance.
    Nathanael Getahun and Zema Samuel: damage-report management, dashboard,
    and loan extensions (Requirements 22, 24, and 28), with substantial
    code-drafting assistance from Claude (Anthropic).
    Karim Lakhani and Ahmed Gharib: repair tickets (Requirement 19), ticket
    search and filters (Requirement 32), and maintenance history
    (Requirement 33), with
    code-drafting assistance from Claude (Anthropic).
Creation Date:
    November 7, 2026: original staff interface.
Revisions:
    November 8, 2026: equipment registration added.
    November 19, 2026: staff checkout added.
    November 20, 2026: Requirement 13 returns added with OpenAI Codex assistance.
    November 22, 2026: preserved the reservation-list import and route while
    combining branches; standardized documentation with OpenAI Codex assistance.
    November 22, 2026: Karim Lakhani and Ahmed Gharib made the return
    confirmation name the equipment and return date (Requirement 29).
    December 2, 2026: Nathanael Getahun and Zema Samuel added Requirements
    22, 24, and 28.
    December 4, 2026: Req 23 implemented by Pranav Reddy and OpenAI Codex.
    December 5, 2026: Karim Lakhani and Ahmed Gharib added the Requirement 19
    repair-ticket routes.
    December 6, 2026: Jake Crawford and John Pannell added Requirement 17
    (equipment repair availability) and Requirement 20 (equipment information
    editing) with OpenAI Codex assistance.
    December 9, 2026: Zema Samuel added the Requirement 38-40 question
    routes and alerts, with Claude (Anthropic) assistance.
    December 10, 2026: Jake Crawford and John Pannell added Requirements 31 and 34
    for staff equipment dashboard and monthly activity with OpenAI Codex assistance.
    December 11, 2026: Karim Lakhani and Ahmed Gharib added repair-ticket
    filters (Requirement 32) and the maintenance-history route
    (Requirement 33) with Claude (Anthropic) assistance.
Review Status:
    Ahmed Gharib reviewed equipment registration; Pranav Reddy reviewed checkout.
Documentation Attribution:
    Pranav Reddy is credited for the original checkout documentation revision.
External Sources / AI Attribution:
    Equipment registration credits Claude (Anthropic). Staff checkout,
    returns, integration, and documentation revisions credit OpenAI Codex.
    Uses Flask, Jinja2 templates, and the project's existing business and
    authentication helpers.
Code Origin:
    Combined Sprint 1 and Sprint 2 implementations for EECS 581 Project 3.
Preconditions:
    create_app() registers the blueprint and initializes the database.
    The merged loan_management.py and reservation_management.py, along with
    the equipment-registration and authentication modules, are available.
    The staff, reservation, checkout, and return templates are present.
Postconditions:
    Authorized staff can view all reservations, register equipment, check out
    equipment, record returns, manage damage reports, view dashboard totals,
    extend active loans, and create and manage repair tickets. Successful writes commit in the business
    layer before confirmation messages are issued. Failed validation displays
    an error without reporting success.
Errors:
    Guests are redirected to login; non-staff accounts receive HTTP 403.
    Invalid CSRF tokens receive HTTP 400. Handled business-rule errors
    redisplay the relevant form with HTTP 400. Database exceptions propagate
    to Flask rather than being reported as successful actions.
"""

from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from ..business_logic.dashboard_management import get_dashboard_totals, get_monthly_activity
from ..business_logic.equipment_management import (
    EquipmentError, EquipmentNotFound, get_equipment, get_equipment_history,
    register_equipment, set_repair_status, update_equipment,
)
from ..business_logic.loan_management import (
    CheckoutError, ExtensionError, ReturnError, RETURN_CONDITIONS,
    check_out_equipment, checkout_options, extend_loan, extension_options,
    get_overdue_loans, return_equipment, return_options,
)
from ..business_logic.maintenance_damage_management import (
    DamageReportError, REPORT_STATUSES, RepairTicketError, TICKET_STATUSES,
    create_repair_ticket, get_all_damage_reports, get_maintenance_history,
    get_repair_tickets, repair_ticket_options, ticketed_equipment,
    update_damage_report, update_repair_ticket,
)
from ..business_logic.message_notification import get_question_notifications
from ..business_logic.question_management import (
    QuestionError, get_all_questions, respond_to_question,
)
from ..business_logic.reservation_management import get_reservations_for_user
from ..business_logic.user_access import csrf_is_valid, current_user, role_required
from ..config import ROLE_STAFF

# Blueprint endpoints use the "staff." prefix in templates and redirects.
staff_bp = Blueprint("staff", __name__)


# ---------------------------------------------------------------------------
# Requirements 6 and 7: Staff access and landing page
# ---------------------------------------------------------------------------


@staff_bp.get("/staff")
@role_required(ROLE_STAFF)
def staff_home():
    """Render the landing page for an authenticated staff member."""
    return render_template("staff_home.html", active_page="staff",
                           user=current_user(), overdue_loans=get_overdue_loans(),
                           question_notifications=get_question_notifications(
                               current_user()["id"]))


# ---------------------------------------------------------------------------
# Requirement 2: Equipment registration
# ---------------------------------------------------------------------------

@staff_bp.get("/staff/equipment/new")
@role_required(ROLE_STAFF)
def new_equipment():
    """Render the blank equipment registration form for staff."""
    return render_template("register_equipment.html", active_page="staff",
                           user=current_user(), form={}, error=None)


@staff_bp.post("/staff/equipment/new")
@role_required(ROLE_STAFF)
def create_equipment():
    """Register an equipment item or redisplay the submitted form with an error."""
    # Validate CSRF before allowing the business layer to write a new item.
    if not csrf_is_valid():
        abort(400)
    try:
        register_equipment(request.form)
    except EquipmentError as err:
        # Preserve submitted values so staff can correct the rejected fields.
        return render_template("register_equipment.html", active_page="staff",
                               user=current_user(), form=request.form,
                               error=str(err)), 400
    # The business operation succeeded; confirm the saved item and open the catalog.
    flash(f"Equipment \"{request.form.get('name', '').strip()}\" was registered.", "success")
    return redirect(url_for("site.catalog"))

# ---------------------------------------------------------------------------
# Requirements 17 and 20: Repair availability and equipment editing
# ---------------------------------------------------------------------------

@staff_bp.route("/staff/equipment/<int:equipment_id>/edit", methods=["GET", "POST"])
@role_required(ROLE_STAFF)
def edit_equipment(equipment_id):
    """Edit descriptive information while preserving the item's identity/status."""
    # Reject POST requests with an invalid CSRF token before processing changes.
    if request.method == "POST" and not csrf_is_valid():
        abort(400)
    # Load the existing item so the form can be populated and unknown IDs return 404.
    item = get_equipment(equipment_id)
    if item is None:
        abort(404)
    error = None
    if request.method == "POST":
        # Delegate validation and saving to the business-logic layer.
        try:
            saved = update_equipment(equipment_id, request.form)
        except EquipmentNotFound:
            abort(404)
        except EquipmentError as err:
            error = str(err)
        else:
            flash(f'Equipment "{saved["name"]}" was updated.', "success")
            return redirect(url_for("site.equipment_details", equipment_id=equipment_id))
    # Preserve submitted values after validation errors so staff can correct them.
    return render_template(
        "edit_equipment.html", active_page="staff", item=item,
        form=request.form if request.method == "POST" else item, error=error,
    ), 400 if error else 200


@staff_bp.post("/staff/equipment/<int:equipment_id>/repair")
@role_required(ROLE_STAFF)
def repair_equipment(equipment_id):
    """Save repair availability; errors leave the saved item status unchanged."""
    # Only staff may submit repair-status changes, and every POST must pass CSRF validation.
    if not csrf_is_valid():
        abort(400)
    # The business-logic function validates the requested status and updates the database.
    try:
        saved = set_repair_status(equipment_id, request.form.get("status", ""))
    except EquipmentNotFound:
        abort(404)
    # Keep the staff member on the equipment details page when a status change is rejected.
    except EquipmentError as err:
        # Reload the saved item so the page displays its unchanged database state.
        item = get_equipment(equipment_id)
        if item is None:
            abort(404)
        return render_template(
            "equipment_details.html", active_page="catalog", item=item,
            history=get_equipment_history(equipment_id, current_user()),
            error=str(err),
        ), 400
    # Build the success notification from the status actually saved in the database.
    message = ("marked unavailable while under repair"
               if saved["status"] == "maintenance" else "returned to available status")
    flash(f'Equipment "{saved["name"]}" was {message}.', "success")
    return redirect(url_for("site.equipment_details", equipment_id=equipment_id))

# ---------------------------------------------------------------------------
# Requirement 10: Staff reservation list
# ---------------------------------------------------------------------------

@staff_bp.get("/staff/reservations")
@role_required(ROLE_STAFF)
def staff_reservations():
    """Render every student's reservations for an authorized staff member."""
    # The staff-role decorator authorizes the unfiltered reservation view.
    reservations = get_reservations_for_user(current_user()["id"], "staff")
    # The shared template includes borrower names and omits student-only controls.
    return render_template("reservations.html", active_page="staff",
                           user=current_user(), reservations=reservations,
                           is_staff=True)


# ---------------------------------------------------------------------------
# Requirements 11 and 12: Reservation and direct checkout
# ---------------------------------------------------------------------------

@staff_bp.route("/staff/checkout", methods=["GET", "POST"])
@role_required(ROLE_STAFF)
def checkout():
    """Render both checkout options or process a staff checkout submission."""
    error = None
    if request.method == "POST":
        # Reject an invalid CSRF token before validating or saving the checkout.
        if not csrf_is_valid():
            abort(400)
        try:
            check_out_equipment(request.form)
        except CheckoutError as err:
            error = str(err)
        else:
            # Confirm the committed checkout and redirect to avoid resubmission.
            flash("Equipment checked out.", "success")
            return redirect(url_for("staff.checkout"))

    # Refresh eligible reservations, borrowers, and items for GET or a rejected POST.
    reservations, students, items = checkout_options()
    page = render_template("checkout.html", active_page="staff", error=error,
                           reservations=reservations, students=students, items=items)
    return page, 400 if error else 200


# ---------------------------------------------------------------------------
# Requirement 13: Equipment returns
# ---------------------------------------------------------------------------

@staff_bp.route("/staff/returns", methods=["GET", "POST"])
@role_required(ROLE_STAFF)
def returns():
    """Render active loans or process a staff equipment-return submission."""
    error = None
    if request.method == "POST":
        # The business layer verifies the loan, return date, and item condition.
        if not csrf_is_valid():
            abort(400)
        try:
            saved = return_equipment(request.form)
        except ReturnError as err:
            error = str(err)
        else:
            # Requirement 29: confirm only after the loan and related status
            # updates commit, naming the item and date read back from the database.
            flash(f"Equipment return recorded. {saved['equipment_name']} "
                  f"({saved['asset_id']}) was returned on {saved['return_date']}.",
                  "success")
            return redirect(url_for("staff.returns"))

    # Preserve return form values on errors and refresh the active-loan choices.
    page = render_template("returns.html", active_page="staff", error=error,
                           loans=return_options(), conditions=RETURN_CONDITIONS,
                           form=request.form if request.method == "POST" else {})
    return page, 400 if error else 200


# ---------------------------------------------------------------------------
# Requirement 22: Staff damage-report management
# ---------------------------------------------------------------------------

@staff_bp.get("/staff/damage-reports")
@role_required(ROLE_STAFF)
def damage_reports():
    """Render every submitted damage report with its management controls."""
    return render_template("staff_damage_reports.html", active_page="staff",
                           reports=get_all_damage_reports(), statuses=REPORT_STATUSES)


@staff_bp.post("/staff/damage-reports/<int:report_id>")
@role_required(ROLE_STAFF)
def update_damage_report_route(report_id):
    """Save a report's handling status and staff notes, then reload the list.

    Args:
        report_id (int): The damage report ID supplied by the URL.

    Returns:
        Response: A redirect to the damage-report list with feedback.
    """
    if not csrf_is_valid():
        abort(400)
    try:
        # The reviewing staff member comes from the session, not the form.
        saved = update_damage_report(current_user()["id"], report_id, request.form)
    except DamageReportError as err:
        flash(str(err), "error")
    else:
        # Confirm only after the update commits; redirect to avoid resubmission.
        flash(f"Damage report #{report_id} for {saved['equipment_name']} saved as "
              f"{saved['status_label']}.", "success")
    return redirect(url_for("staff.damage_reports"), code=303)


# ---------------------------------------------------------------------------
# Requirements 24, 31, and 34: Staff equipment dashboard and monthly activity
# ---------------------------------------------------------------------------

@staff_bp.get("/staff/dashboard")
@role_required(ROLE_STAFF)
def dashboard():
    """Render current equipment totals and activity for the selected month."""
    # Totals are recalculated on every request, so a reload shows updates.
    totals = get_dashboard_totals()
    current_month = date.fromisoformat(totals["as_of"]).replace(day=1)
    selected_month = request.args.get("month", current_month.isoformat()[:7])
    error = None
    try:
        month = date.fromisoformat(f"{selected_month}-01")
    except ValueError:
        month = current_month
        error = "Enter a valid month and year in YYYY-MM format. Showing the current month."

    return render_template(
        "staff_dashboard.html", active_page="staff", totals=totals,
        month=month, monthly_activity=get_monthly_activity(month), month_error=error,
    ), 400 if error else 200


# ---------------------------------------------------------------------------
# Requirement 28: Extend an active loan's return date
# ---------------------------------------------------------------------------

@staff_bp.route("/staff/loans/extend", methods=["GET", "POST"])
@role_required(ROLE_STAFF)
def extend_loan_route():
    """Render active loans or save a staff extension of one loan's due date."""
    error = None
    if request.method == "POST":
        if not csrf_is_valid():
            abort(400)
        try:
            # The business layer checks the loan, the date, and reservation conflicts.
            saved = extend_loan(request.form)
        except ExtensionError as err:
            error = str(err)
        else:
            flash(f"Return date extended. {saved['equipment_name']} ({saved['asset_id']}) "
                  f"for {saved['student_name']} is now due {saved['new_due_date']} "
                  f"(was {saved['old_due_date']}).", "success")
            return redirect(url_for("staff.extend_loan_route"), code=303)

    # Show current due dates; keep submitted values after a rejected extension.
    page = render_template("extend_loan.html", active_page="staff", error=error,
                           loans=extension_options(),
                           form=request.form if request.method == "POST" else {})
    return page, 400 if error else 200


# ---------------------------------------------------------------------------
# Requirement 19: Staff repair tickets
# ---------------------------------------------------------------------------

# Requirement 32: query-string names for the ticket search and filters.
TICKET_FILTER_KEYS = ("q", "equipment_id", "status")


def _ticket_filters(source):
    """Return the ticket search and filter values from a request mapping."""
    return {key: (source.get(key) or "").strip() for key in TICKET_FILTER_KEYS}


def _repair_tickets_url(filters):
    """Return the ticket-list URL, keeping any non-empty filters (Req 32)."""
    return url_for("staff.repair_tickets",
                   **{key: value for key, value in filters.items() if value})


def _render_repair_tickets(form=None, error=None):
    """Render the repair-ticket page with fresh choices and the ticket list.

    Args:
        form (Mapping or None): Submitted new-ticket values to redisplay
            after a rejected create, or None for a blank form.
        error (str or None): The create error to show, if any.

    Returns:
        tuple: The rendered page and HTTP 400 after an error, otherwise 200.
    """
    equipment, reports = repair_ticket_options()
    # Requirement 32: filters come from the URL so they survive a refresh.
    filters = _ticket_filters(request.args)
    tickets = get_repair_tickets(search=filters["q"], equipment_id=filters["equipment_id"],
                                 status=filters["status"])
    is_filtered = any(filters.values())
    total_count = len(get_repair_tickets()) if is_filtered else len(tickets)
    page = render_template("repair_tickets.html", active_page="staff",
                           tickets=tickets, statuses=TICKET_STATUSES,
                           equipment=equipment, reports=reports,
                           ticketed_equipment=ticketed_equipment(),
                           filters=filters, is_filtered=is_filtered,
                           total_count=total_count,
                           form=form or {}, error=error)
    return page, 400 if error else 200


@staff_bp.get("/staff/repair-tickets")
@role_required(ROLE_STAFF)
def repair_tickets():
    """Render the new-ticket form and the (optionally filtered) ticket list."""
    return _render_repair_tickets()


@staff_bp.post("/staff/repair-tickets")
@role_required(ROLE_STAFF)
def create_repair_ticket_route():
    """Create a repair ticket, or redisplay the form with an error."""
    if not csrf_is_valid():
        abort(400)
    try:
        # The creating staff member comes from the session, not the form.
        saved = create_repair_ticket(current_user()["id"], request.form)
    except RepairTicketError as err:
        # Keep the submitted values so staff can correct the rejected field.
        return _render_repair_tickets(form=request.form, error=str(err))
    # Confirm only after the ticket commits; redirect to avoid resubmission.
    flash(f"Repair ticket #{saved['ticket_id']} opened for {saved['equipment_name']} "
          f"({saved['asset_id']}).", "success")
    return redirect(url_for("staff.repair_tickets"), code=303)


@staff_bp.post("/staff/repair-tickets/<int:ticket_id>")
@role_required(ROLE_STAFF)
def update_repair_ticket_route(ticket_id):
    """Save a ticket's description, status, and notes, then reload the list.

    Args:
        ticket_id (int): The repair ticket ID supplied by the URL.

    Returns:
        Response: A redirect to the repair-ticket list with feedback.
    """
    if not csrf_is_valid():
        abort(400)
    try:
        # The updating staff member comes from the session, not the form.
        saved = update_repair_ticket(current_user()["id"], ticket_id, request.form)
    except RepairTicketError as err:
        flash(str(err), "error")
    else:
        flash(f"Repair ticket #{ticket_id} for {saved['equipment_name']} saved as "
              f"{saved['status_label']}.", "success")
    # Requirement 32: return to the same filtered list. Hidden fields carry
    # the filters; only the known filter names are copied into the URL.
    filters = _ticket_filters({key: request.form.get(f"filter_{key}") for key in TICKET_FILTER_KEYS})
    return redirect(_repair_tickets_url(filters), code=303)


# ---------------------------------------------------------------------------
# Requirement 33: Equipment maintenance history
# ---------------------------------------------------------------------------

@staff_bp.get("/staff/maintenance-history")
@role_required(ROLE_STAFF)
def maintenance_history():
    """Show an equipment selector and, once chosen, that item's repair history.

    The item comes from the equipment_id query value, so links from the
    ticket list and the equipment details page open a specific history.

    Returns:
        tuple: The rendered page, with 404 when the chosen item does not exist.
    """
    equipment, _ = repair_ticket_options()
    selected = (request.args.get("equipment_id") or "").strip()
    item, tickets = get_maintenance_history(selected) if selected else (None, [])
    page = render_template("maintenance_history.html", active_page="staff",
                           equipment=equipment, selected=selected, item=item,
                           tickets=tickets, statuses=TICKET_STATUSES)
    return page, 404 if selected and item is None else 200


# ---------------------------------------------------------------------------
# Requirement 39: Staff view and respond to student questions
# ---------------------------------------------------------------------------

@staff_bp.get("/staff/questions")
@role_required(ROLE_STAFF)
def questions():
    """Render every student question with a response form for unanswered ones."""
    return render_template("staff_questions.html", active_page="staff",
                           questions=get_all_questions())


@staff_bp.post("/staff/questions/<int:question_id>")
@role_required(ROLE_STAFF)
def respond_to_question_route(question_id):
    """Save a staff response, then reload the list.

    Args:
        question_id (int): The question ID supplied by the URL.

    Returns:
        Response: A redirect to the question list with feedback.
    """
    if not csrf_is_valid():
        abort(400)
    try:
        # The responder comes from the session, not the form.
        respond_to_question(current_user()["id"], question_id, request.form)
    except QuestionError as err:
        flash(str(err), "error")
    else:
        flash(f"Response to question #{question_id} sent to the student.", "success")
    return redirect(url_for("staff.questions") + f"#question-{question_id}", code=303)
