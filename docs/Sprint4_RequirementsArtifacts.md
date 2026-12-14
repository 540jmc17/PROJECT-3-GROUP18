# CampusGear — Sprint 4 Plan and Requirements Artifacts

## Sprint Overview

**Sprint:** 4 of 4  
**Sprint Length:** 1 week  
**Total Product Backlog:** 189 story points  
**Sprint 4 Commitment:** 42 story points  

Sprint 4 focuses on improving equipment return reminders, displaying monthly reservation and equipment usage statistics, expanding maintenance-ticket management and history, providing students with equipment-use help information, implementing equipment waitlists and availability notifications, and supporting student questions and staff responses with notifications.

## Sprint 4 Requirements

| Requirement ID | Description | Story Points | Priority |
|---|---|---:|---:|
| 30 | Display reminders within the website for equipment approaching its expected return date or equipment that is already overdue. | 3 | 30 |
| 31 | Display equipment reservation statistics, including the number of reservations created during a selected month. | 3 | 31 |
| 32 | Allow staff to search and filter maintenance tickets by equipment item and repair status to locate specific maintenance records. | 3 | 32 |
| 33 | Allow staff to view an equipment item's maintenance history, including previous repair descriptions, statuses, and completion dates. | 3 | 33 |
| 34 | Staff can select a specific month on the dashboard and update the displayed equipment usage and reservation statistics for that month. | 3 | 34 |
| 35 | Students can open a help page explaining how reservations work, how long they can borrow equipment, and what to do if something gets damaged. | 1 | 35 |
| 36 | Allow students to join a waiting list for equipment that is currently unavailable. The system must save the student's waitlist entry and associate it with the selected equipment. | 8 | 36 |
| 37 | Display an in-app notification to students on an equipment waitlist when the equipment they are waiting for becomes available. | 5 | 37 |
| 38 | Students can submit questions about equipment reservations and procedures to the staff. | 3 | 38 |
| 39 | Staff can view student questions and respond. | 5 | 39 |
| 40 | Notify students and staff when there is a response or a question. | 5 | 40 |
| **Total** |  | **42** | |

## Sprint Goal

By the end of Sprint 4, CampusGear will provide improved communication, reporting, and equipment-management features. Students will receive website reminders about approaching return dates and overdue equipment, access a help page explaining equipment reservation and borrowing procedures, join waitlists for unavailable equipment, and submit questions to staff. Staff will be able to review and respond to student questions, receive notifications about new questions and responses, search and filter maintenance tickets, and view equipment maintenance history. The dashboard will also provide monthly reservation and equipment usage statistics that staff can update by selecting a specific month. Students on equipment waitlists will receive in-app notifications when the equipment they are waiting for becomes available.

# Sprint 4 Requirements Artifacts

## Requirement 30 — Display equipment return reminders within the website

**Story Points:** 3

### Description

The system must display reminders within the website for equipment that is approaching its expected return date or is already overdue. Students should be able to identify equipment they have borrowed and see reminders that indicate when the equipment is expected to be returned. Equipment that has passed its expected return date and has not been recorded as returned must be identified as overdue.

### Inputs

- Authenticated student account.
- Active loan records associated with the student.
- Equipment associated with each active loan.
- Expected return dates.
- Current application date.
- Reminder period used to determine when an expected return date is approaching.

### Expected Output

- A reminder displayed within the website when a student's borrowed equipment is approaching its expected return date.
- An overdue reminder displayed when the expected return date has passed and the equipment has not been returned.
- Reminder information identifying the equipment and its expected return date.
- Reminders removed or updated when the equipment is returned or the loan's expected return date changes.

### Acceptance Criteria

1. The website displays reminders for equipment borrowed by the authenticated student.
2. The system identifies equipment approaching its expected return date using the application's reminder period.
3. The system identifies active loans whose expected return dates have passed as overdue.
4. Reminders identify the relevant equipment and expected return date.
5. A student cannot see another student's private loan or reminder information.
6. Equipment that has been returned is no longer displayed as currently approaching its return date or overdue.
7. Changes to an expected return date are reflected in the displayed reminder information.
8. Reminders are based on saved loan records and the application's current-date convention.

### Verification Steps

1. Prepare an active loan associated with a student whose expected return date is approaching.
2. Sign in as that student and open the website's reminder or notification area.
3. Confirm that a reminder identifies the equipment and expected return date.
4. Prepare another active loan with an expected return date in the past.
5. Confirm that the overdue equipment is identified as overdue.
6. Sign in as a different student and verify that the first student's private loan reminders are not displayed.
7. Record the overdue loan as returned and refresh the website.
8. Confirm that the returned equipment is no longer displayed as overdue.
9. Extend an active loan's expected return date and verify that the reminder reflects the updated date.

## Requirement 31 — Display monthly equipment reservation statistics

**Story Points:** 3

### Description

The system must display equipment reservation statistics, including the number of reservations created during a selected month. The statistics must be calculated from the reservation records stored in CampusGear. Staff should be able to review the number of reservations created during a particular month and see statistics that correspond to the selected reporting period.

### Inputs

- Selected calendar month and year.
- Saved equipment reservation records.
- Reservation creation dates.
- Reservation information used to calculate the displayed statistics.

### Expected Output

- Monthly equipment reservation statistics.
- The total number of reservations created during the selected month.
- The month and year associated with the displayed statistics.
- Updated statistics when a different month is selected.

### Acceptance Criteria

1. The system displays equipment reservation statistics for a selected month.
2. The statistics include the number of reservations created during that month.
3. Reservation counts are calculated from saved reservation records rather than hard-coded values.
4. Reservations are counted according to their recorded creation dates.
5. Reservations created in another month are not included in the selected month's creation total.
6. The system correctly handles months with no reservations by displaying zero.
7. The displayed statistics identify the selected month and year.
8. The statistics reflect relevant saved reservation changes when the page is refreshed or the selected month is updated.

### Verification Steps

1. Sign in using a staff account.
2. Open the equipment reservation statistics or staff dashboard.
3. Select a month that contains existing reservation records.
4. Verify that the displayed reservation total matches the reservations created during that month.
5. Select a different month and verify that the displayed total changes accordingly.
6. Compare the displayed totals against the stored reservation creation dates.
7. Select a month with no reservations and verify that the system displays zero.
8. Create another reservation and verify that the appropriate month's statistics reflect the new record after refreshing or updating the report.

## Requirement 32 — Search and filter maintenance tickets

**Story Points:** 3

### Description

The system must allow staff to search and filter maintenance tickets using the associated equipment item and repair status. Staff should be able to locate specific maintenance records without manually reviewing every repair ticket. Search and filter results must reflect the maintenance tickets currently stored in the system.

### Inputs

- Authenticated staff account.
- Equipment item selected for searching or filtering.
- Repair status selected for filtering.
- Existing maintenance and repair ticket records.
- Available equipment information associated with each ticket.

### Expected Output

- A list of maintenance tickets matching the selected equipment item.
- A list of maintenance tickets matching the selected repair status.
- Results that satisfy both selected filters when they are used together.
- An understandable message when no maintenance tickets match the selected criteria.
- The ability to clear the filters and return to the full maintenance-ticket list.

### Acceptance Criteria

1. Only authorized staff can access maintenance-ticket search and filtering.
2. Staff can search or filter maintenance tickets by their associated equipment item.
3. Staff can filter maintenance tickets by their repair status.
4. Equipment and repair-status filters can be applied together.
5. Search and filter results reflect saved maintenance-ticket records.
6. Each result provides enough information to identify the associated equipment and repair status.
7. The system displays an appropriate message when no maintenance tickets match the selected criteria.
8. Staff can clear the filters and return to the complete maintenance-ticket list.
9. Students cannot access staff maintenance-ticket search or filtering.

### Verification Steps

1. Sign in using a staff account.
2. Open the maintenance-ticket management area.
3. Search for or select an equipment item that has an existing maintenance ticket.
4. Verify that only tickets associated with the selected equipment are displayed.
5. Select a repair status such as Open, In Progress, or Resolved, depending on the statuses supported by the application.
6. Verify that only tickets matching the selected status are displayed.
7. Apply an equipment filter and repair-status filter together.
8. Verify that the results satisfy both criteria.
9. Select search or filter criteria that produce no results and verify that an appropriate message appears.
10. Clear the filters and confirm that the complete maintenance-ticket list returns.
11. Sign in as a student and verify that maintenance-ticket search and filtering are unavailable or denied.

## Requirement 33 — Display equipment maintenance history

**Story Points:** 3

### Description

The system must allow staff to view the maintenance history associated with an equipment item. The maintenance history must include previous repair descriptions, repair statuses, and completion dates when available. Staff should be able to review previous repair activity to understand the maintenance work performed on a particular equipment item.

### Inputs

- Authenticated staff account.
- Selected equipment item.
- Saved repair and maintenance ticket records associated with that equipment.
- Previous repair descriptions.
- Recorded repair statuses.
- Repair completion dates.

### Expected Output

- A maintenance-history view for the selected equipment item.
- Previous repair descriptions associated with that equipment.
- The recorded status of each repair or maintenance ticket.
- Repair completion dates when available.
- An appropriate empty-state message when no maintenance history exists.

### Acceptance Criteria

1. Only authorized staff can access the staff maintenance-history view.
2. Staff can select an equipment item and view its associated maintenance history.
3. The history displays previous repair descriptions.
4. The history displays the recorded status of each repair or maintenance ticket.
5. The history displays repair completion dates when those dates are available.
6. Maintenance history is limited to records associated with the selected equipment item.
7. The system displays saved maintenance records rather than fabricated or hard-coded history entries.
8. The system displays an appropriate message when the equipment has no recorded maintenance history.
9. Existing maintenance-history records remain available when additional repair tickets are created or updated.

### Verification Steps

1. Sign in using a staff account.
2. Open the equipment-management or maintenance-management area.
3. Select an equipment item with previous repair tickets.
4. Open its maintenance-history view.
5. Confirm that previous repair descriptions are displayed.
6. Confirm that the recorded repair statuses are displayed.
7. Confirm that completion dates appear for repairs that have been completed.
8. Select a different equipment item and verify that its maintenance history contains only its own repair records.
9. Open an equipment item with no previous maintenance records and verify that an appropriate empty-state message appears.
10. Update an existing repair ticket and verify that the maintenance information remains available after refreshing the page.

## Requirement 34 — Select a month to update dashboard equipment usage and reservation statistics

**Story Points:** 3

### Description

The system must allow staff members to select a specific month on the equipment dashboard and update the displayed equipment usage and reservation statistics for that month. The dashboard must use the selected month to determine which recorded equipment and reservation activity is included in the statistics. Staff should be able to change the selected month and view the corresponding updated results.

### Inputs

- Authenticated staff account.
- Selected calendar month and year.
- Equipment usage records associated with the selected month.
- Equipment checkout and return activity.
- Reservation records and their relevant dates.
- Existing dashboard statistics.

### Expected Output

- A month-selection control on the staff dashboard.
- Equipment usage statistics for the selected month.
- Reservation statistics for the selected month.
- Updated statistics after staff selects a different month.
- The selected month and year displayed with the corresponding statistics.

### Acceptance Criteria

1. The staff dashboard provides a way to select a specific month and year.
2. Only authorized staff can access the dashboard's monthly statistics.
3. Selecting a month updates the displayed equipment usage statistics.
4. Selecting a month updates the displayed reservation statistics.
5. The displayed reservation statistics include the number of reservations created during the selected month, as required by Requirement 31.
6. Equipment usage statistics are calculated from the saved equipment activity associated with the selected reporting period.
7. The displayed information corresponds to the selected month rather than a different reporting period.
8. The system correctly handles months with no recorded equipment usage or reservations.
9. Changing the selected month updates the statistics without requiring staff to manually change individual records.
10. Students cannot access the staff dashboard's monthly statistics.

### Verification Steps

1. Sign in using a staff account.
2. Open the equipment dashboard.
3. Locate the month-selection control.
4. Select a month that contains equipment usage and reservation activity.
5. Verify that the dashboard displays statistics for the selected month.
6. Compare the reservation statistics with the saved reservations created during that month.
7. Compare the equipment usage statistics with the relevant saved equipment activity.
8. Select a different month and verify that the displayed statistics update.
9. Select a month with no recorded activity and verify that the dashboard handles the empty results appropriately.
10. Sign in as a student and verify that the staff dashboard is not accessible.

## Requirement 35 — Provide students with an equipment help page

**Story Points:** 1

### Description

The system must provide students with a help page explaining how equipment reservations work, how long equipment can be borrowed, and what students should do if equipment becomes damaged. The help page should make important equipment-use procedures easy for students to find and understand.

### Inputs

- Student account.
- Help-page content describing equipment reservation procedures.
- Current equipment borrowing-duration rules.
- Instructions for reporting damaged equipment.
- Student-facing website navigation.

### Expected Output

- A help page that students can open through the website.
- Information explaining how to reserve equipment.
- Information explaining how long equipment can be borrowed.
- Instructions explaining what to do if borrowed equipment is damaged.
- A clear way for students to return to the catalog or other student pages.

### Acceptance Criteria

1. Students can access the help page through the website.
2. The help page explains the equipment reservation process.
3. The help page explains the applicable equipment borrowing duration or loan-period rules.
4. The help page explains how students should report damaged equipment.
5. The instructions reflect the procedures and rules currently supported by CampusGear.
6. The help page presents information in a clear and understandable format.
7. The help page is available after navigating away from and returning to the page.
8. Students do not receive misleading instructions about reservation, checkout, or damage-reporting procedures.

### Verification Steps

1. Sign in using a student account.
2. Locate the Help option in the student-facing website navigation.
3. Open the help page.
4. Verify that the page explains how to make an equipment reservation.
5. Verify that the page explains the applicable borrowing duration or return-date rules.
6. Verify that the page explains what to do if equipment becomes damaged.
7. Compare the instructions with the actual reservation, loan, and damage-reporting workflows.
8. Navigate to another page and return to Help to confirm that the page remains accessible.

## Requirement 36 — Allow students to join equipment waiting lists

**Story Points:** 8

### Description

The system must allow students to join a waiting list for equipment that is currently unavailable. When a student joins a waiting list, the system must save an entry associating the student's account with the selected equipment item. The saved entry must remain available so the system can identify which students are waiting for each equipment item.

### Inputs

- Authenticated student account.
- Equipment item selected by the student.
- Equipment's current availability status.
- Student's request to join the equipment waiting list.
- Existing waiting-list records.

### Expected Output

- A waiting-list entry associated with the selected equipment item.
- The student's account associated with the saved waiting-list entry.
- A confirmation that the student successfully joined the waiting list.
- The saved waiting-list entry remains available after the page is refreshed or the student signs in again.

### Acceptance Criteria

1. An authenticated student can join a waiting list for equipment that is currently unavailable.
2. The student can select the equipment item they want to join the waiting list for.
3. The system associates the waiting-list entry with the correct equipment record.
4. The system associates the waiting-list entry with the authenticated student's account.
5. The waiting-list entry is saved to persistent storage.
6. The system displays a confirmation after the student successfully joins a waiting list.
7. The saved waiting-list entry remains available after refreshing the page or signing in again.
8. Students cannot create waiting-list entries on behalf of another student by submitting a different user ID or account identifier.
9. A student cannot access staff-only waiting-list management functions.
10. The system does not treat joining a waiting list as an automatic reservation or checkout.

### Verification Steps

1. Identify an equipment item that is currently unavailable.
2. Sign in using a student account.
3. Open the equipment catalog and select the unavailable equipment item.
4. Use the waiting-list option to join the equipment's waiting list.
5. Verify that a confirmation message appears.
6. Refresh the page and verify that the waiting-list entry remains saved.
7. Sign out and sign back in as the same student.
8. Verify that the student remains associated with the selected equipment's waiting list.
9. Sign in using a different student account and verify that the first student's private waiting-list information is not exposed.
10. Attempt to join the waiting list for an available equipment item and verify that the option behaves according to the application's waiting-list rules.

## Requirement 37 — Notify waiting-list students when equipment becomes available

**Story Points:** 5

### Description

The system must display an in-app notification to students who are on the waiting list for an equipment item when that equipment becomes available. The notification must identify the equipment item that has become available so the student knows which waiting-list entry the notification concerns. Notifications must be associated with the correct students and equipment items.

### Inputs

- Saved waiting-list entries.
- Student accounts associated with the waiting-list entries.
- Equipment item associated with each waiting-list entry.
- Equipment availability status.
- Event indicating that the equipment has become available.
- Existing in-app notification records.

### Expected Output

- An in-app notification displayed to students waiting for the equipment item.
- The notification identifies the equipment that has become available.
- The notification is associated with the correct student and equipment item.
- Students can view the notification after signing in or refreshing the website.
- Students who are not waiting for the equipment do not receive that equipment's waitlist notification.

### Acceptance Criteria

1. The system identifies students associated with the waiting list for an equipment item.
2. When an equipment item changes from unavailable to available, the system creates an in-app notification for the students waiting for that item.
3. The notification identifies the equipment item that has become available.
4. The notification is associated with the correct student account.
5. Students can view their waiting-list availability notifications within the website.
6. Students cannot view another student's private notification records.
7. Students who are not on the waiting list for the equipment do not receive its waiting-list notification.
8. Repeated page refreshes do not create uncontrolled duplicate notifications for the same availability event.
9. The notification does not automatically create a reservation or checkout for the student.

### Verification Steps

1. Sign in as Student A and join the waiting list for an unavailable equipment item.
2. Sign in as Student B and join the waiting list for the same equipment item.
3. Sign in as another student who is not on that equipment's waiting list.
4. Sign in using a staff account and change the equipment's status so that it becomes available.
5. Sign in as Student A and verify that an in-app availability notification appears.
6. Sign in as Student B and verify that the same equipment's availability notification appears.
7. Sign in as the student who did not join the waiting list and verify that the notification does not appear.
8. Verify that each notification identifies the correct equipment item.
9. Refresh the student pages multiple times and verify that duplicate notifications are not repeatedly created for the same availability event.
10. Verify that receiving the notification does not automatically reserve or check out the equipment.

## Requirement 38 — Allow students to submit questions to staff

**Story Points:** 3

### Description

The system must allow students to submit questions to staff about equipment reservations and procedures. Students should be able to enter a question through the website and submit it so authorized staff can review it. The system must save the submitted question and associate it with the student who submitted it.

### Inputs

- Authenticated student account.
- Question text entered by the student.
- Question submission date/time.
- Question category or subject, if supported.
- Existing student question records.

### Expected Output

- A saved student question associated with the submitting student.
- A confirmation that the question was successfully submitted.
- The submitted question available for authorized staff to review.
- The question remains saved after the student refreshes the page or signs in again.

### Acceptance Criteria

1. An authenticated student can access a question-submission option through the website.
2. Students can enter questions about equipment reservations and procedures.
3. The system validates that the student provides the required question information.
4. The submitted question is saved to persistent storage.
5. The question is associated with the authenticated student's account.
6. The system records the question's submission date/time.
7. The student receives confirmation after successfully submitting a question.
8. The question remains available to staff after refreshing the page.
9. Students cannot submit questions on behalf of another student by changing submitted account information.
10. Students cannot view another student's private questions.

### Verification Steps

1. Sign in using a student account.
2. Open the student question or contact-staff option.
3. Enter a question about equipment reservations or borrowing procedures.
4. Submit the question.
5. Verify that a confirmation message appears.
6. Refresh the page and verify that the question remains saved where student question history is provided.
7. Attempt to submit an empty question and verify that the system displays a validation message.
8. Sign in using a different student account and verify that the first student's private question information is not exposed.
9. Sign in as staff and verify that the submitted question is available for review.

## Requirement 39 — Allow staff to view and respond to student questions

**Story Points:** 5

### Description

The system must allow authorized staff members to view questions submitted by students and respond to those questions. Staff should be able to open a submitted question, review its content and the relevant student information, enter a response, and save that response. The response must remain associated with the original question so the student can receive and review the staff reply.

### Inputs

- Authenticated staff account.
- Existing student question records.
- Student account associated with each question.
- Question text and submission date/time.
- Response text entered by staff.
- Response submission date/time.

### Expected Output

- A staff view displaying submitted student questions.
- Staff can open and review an individual question.
- Staff can enter and submit a response.
- The saved response remains associated with the original student question.
- The student can access the staff response through the website.

### Acceptance Criteria

1. Only authorized staff can access the student question-management area.
2. Staff can view questions submitted by students.
3. Staff can identify the student associated with a question.
4. Staff can open an individual question and review its contents.
5. Staff can submit a response to a student's question.
6. The system validates that a required response is provided before saving.
7. The response is saved and associated with the correct original question.
8. The system records when the response was submitted.
9. The response remains available after refreshing the staff page.
10. The student who submitted the question can view the associated staff response.
11. Students cannot access staff-only question-management or response-submission controls.
12. A student cannot view another student's private questions or responses.

### Verification Steps

1. Sign in using Student A's account.
2. Submit a question about an equipment reservation or procedure.
3. Sign in using a staff account.
4. Open the student question-management area.
5. Verify that Student A's question appears.
6. Open the question and enter a response.
7. Submit the response and verify that the system confirms the update.
8. Refresh the staff page and verify that the response remains saved.
9. Sign back in using Student A's account.
10. Open the submitted question and verify that the staff response is displayed.
11. Sign in as a different student and verify that Student A's private question and response are not exposed.
12. Attempt to access the staff question-management area as a student and verify that access is denied.

## Requirement 40 — Notify students and staff about questions and responses

**Story Points:** 5

### Description

The system must notify staff when a student submits a question and notify students when staff respond to their questions. Notifications must identify the relevant question or response and direct the recipient to the appropriate information within CampusGear. Notifications must be associated with the correct staff members, students, and question records.

### Inputs

- New student question records.
- Student account associated with each question.
- Staff members authorized to review student questions.
- Staff response records.
- Question and response submission dates/times.
- Existing notification records.

### Expected Output

- A notification to staff when a student submits a new question.
- A notification to the student when staff submit a response to that student's question.
- Notifications identifying the relevant question or response.
- Notifications associated with the correct recipient and question record.
- Recipients can access the relevant question or response through the website.

### Acceptance Criteria

1. When a student submits a question, the system notifies the appropriate staff recipients.
2. Staff notifications identify the new student question and provide access to its contents.
3. When staff submit a response, the system notifies the student who originally submitted the question.
4. Student notifications identify that a response has been submitted and provide access to the response.
5. Notifications are associated with the correct question and recipient.
6. Students cannot receive notifications containing another student's private question or response information.
7. Staff notifications do not expose student information to unauthorized users.
8. Notifications remain available to the appropriate recipients after refreshing the website or signing in again, when persistent notifications are supported.
9. Repeated page refreshes do not create uncontrolled duplicate notifications for the same question or response event.
10. The system does not notify unrelated students when a question is submitted or answered.

### Verification Steps

1. Sign in using Student A's account.
2. Submit a new question about an equipment reservation or procedure.
3. Sign in using a staff account.
4. Verify that staff receive a notification about the newly submitted question.
5. Open the notification and confirm that it leads to the correct question.
6. Submit a response to Student A's question.
7. Sign in again as Student A.
8. Verify that the student receives a notification indicating that staff have responded.
9. Open the notification and verify that the correct response is displayed.
10. Sign in as Student B and verify that Student A's question and response notifications are not visible.
11. Refresh the staff and student pages multiple times and verify that duplicate notifications are not repeatedly created for the same event.
12. Verify that unrelated questions and responses do not generate notifications for users who are not associated with them.
