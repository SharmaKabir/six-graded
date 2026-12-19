# Scenario Verification Sheet

Scenario → Swagger screenshot → application.log entry (entries copied from the log lines the running app wrote during each request).

| Scenario ID | Scenario | Executed (Yes/No) | HTTP (expected → actual) | Screenshot filename | Log verified (Yes/No) | Log entry |
|---|---|---|---|---|---|---|
| P01 | Register a new normal user | Yes | 201 → 201 | Positive/register_user.png | Yes | `2026-12-19 12:24:38,053 / INFO / support_tickets / New user registered: user_id=2 email=asha@example.com` |
| P02 | Login using valid credentials | Yes | 200 → 200 | Positive/login.png | Yes | `2026-12-19 12:24:44,817 / INFO / support_tickets / User logged in successfully: user_id=2 role=user` |
| P03 | Access user dashboard | Yes | 200 → 200 | Positive/user_dashboard.png | Yes | `2026-12-19 12:24:46,051 / INFO / support_tickets / User dashboard accessed: user_id=2` |
| P04 | Create a support ticket | Yes | 201 → 201 | Positive/create_ticket.png | Yes | `2026-12-19 12:24:50,983 / INFO / support_tickets / Ticket created successfully: ticket_id=1 user_id=2` |
| P05 | Retrieve all personal tickets | Yes | 200 → 200 | Positive/get_my_tickets.png | Yes | `2026-12-19 12:24:53,323 / INFO / support_tickets / Tickets retrieved: user_id=2 count=2` |
| P06 | Retrieve individual ticket | Yes | 200 → 200 | Positive/get_ticket.png | Yes | `2026-12-19 12:24:55,630 / INFO / support_tickets / Ticket retrieved: ticket_id=1 user_id=2` |
| P07 | Update ticket using PUT | Yes | 200 → 200 | Positive/put_update_ticket.png | Yes | `2026-12-19 12:24:56,858 / INFO / support_tickets / Ticket updated successfully: ticket_id=1 user_id=2` |
| P08 | Partially update ticket using PATCH | Yes | 200 → 200 | Positive/patch_update_ticket.png | Yes | `2026-12-19 12:24:58,072 / INFO / support_tickets / Ticket updated successfully: ticket_id=1 user_id=2` |
| P09 | Delete own ticket | Yes | 200 → 200 | Positive/delete_own_ticket.png | Yes | `2026-12-19 12:25:15,226 / INFO / support_tickets / Ticket deleted: ticket_id=1 user_id=2` |
| P10 | Logout | Yes | 200 → 200 | Positive/logout.png | Yes | `2026-12-19 12:25:16,400 / INFO / support_tickets / User logged out: user_id=2` |
| P11 | Administrator login | Yes | 200 → 200 | Positive/admin_login.png | Yes | `2026-12-19 12:25:18,955 / INFO / support_tickets / User logged in successfully: user_id=1 role=admin` |
| P12 | Access admin dashboard | Yes | 200 → 200 | Positive/admin_dashboard.png | Yes | `2026-12-19 12:25:20,203 / INFO / support_tickets / Admin dashboard accessed: admin_id=1` |
| P13 | Retrieve all registered users | Yes | 200 → 200 | Positive/admin_list_users.png | Yes | `2026-12-19 12:25:21,371 / INFO / support_tickets / Admin retrieved users: admin_id=1 count=3` |
| P14 | Retrieve all tickets | Yes | 200 → 200 | Positive/admin_list_tickets.png | Yes | `2026-12-19 12:25:22,554 / INFO / support_tickets / Admin retrieved all tickets: admin_id=1 count=2` |
| P15 | Administrator updates ticket status | Yes | 200 → 200 | Positive/admin_update_status.png | Yes | `2026-12-19 12:25:23,760 / INFO / support_tickets / Administrator updated ticket: admin_id=1 ticket_id=2 changes={'status': 'In Progress'}` |
| P16 | Administrator updates priority | Yes | 200 → 200 | Positive/admin_update_priority.png | Yes | `2026-12-19 12:25:25,032 / INFO / support_tickets / Administrator updated ticket: admin_id=1 ticket_id=2 changes={'priority': 'High'}` |
| P17 | Administrator deletes ticket | Yes | 200 → 200 | Positive/admin_delete_ticket.png | Yes | `2026-12-19 12:25:26,297 / INFO / support_tickets / Ticket deleted: ticket_id=3 user_id=1` |
| N01 | Register with invalid email | Yes | 422 → 422 | Negative/invalid_email.png | Yes | `2026-12-19 12:24:33,950 / WARNING / support_tickets / Invalid request data: POST /register - body.email (value_error)` |
| N02 | Register with duplicate email | Yes | 409 → 409 | Negative/duplicate_email.png | Yes | `2026-12-19 12:24:39,289 / WARNING / support_tickets / Registration rejected: email already registered (asha@example.com)` |
| N03 | Register without mandatory fields | Yes | 422 → 422 | Negative/missing_fields.png | Yes | `2026-12-19 12:24:35,223 / WARNING / support_tickets / Invalid request data: POST /register - body.name (missing)` |
| N04 | Login with incorrect password | Yes | 401 → 401 | Negative/wrong_password.png | Yes | `2026-12-19 12:24:40,791 / WARNING / support_tickets / Invalid login credentials: email=asha@example.com` |
| N05 | Login with unregistered email | Yes | 401 → 401 | Negative/unknown_email.png | Yes | `2026-12-19 12:24:42,045 / WARNING / support_tickets / Invalid login credentials: email=unknown@example.com` |
| N06 | Access dashboard without login | Yes | 401 → 401 | Negative/dashboard_without_login.png | Yes | `2026-12-19 12:24:43,288 / WARNING / support_tickets / Unauthorized access attempt: GET /dashboard - Authentication required` |
| N07 | Access admin dashboard as normal user | Yes | 403 → 403 | Negative/admin_dashboard_as_user.png | Yes | `2026-12-19 12:25:10,337 / WARNING / support_tickets / Forbidden access: GET /admin/dashboard by user_id=3 role=user` |
| N08 | Access another user's ticket (403 policy) | Yes | 403 → 403 | Negative/another_users_ticket.png | Yes | `2026-12-19 12:25:09,126 / WARNING / support_tickets / Forbidden access: GET /tickets/2 by user_id=3 role=user` |
| N09 | Create ticket with missing title | Yes | 422 → 422 | Negative/missing_title.png | Yes | `2026-12-19 12:24:47,289 / WARNING / support_tickets / Invalid request data: POST /tickets - body.title (missing)` |
| N10 | Create ticket with empty description | Yes | 422 → 422 | Negative/empty_description.png | Yes | `2026-12-19 12:24:48,523 / WARNING / support_tickets / Invalid request data: POST /tickets - body.description (value_error)` |
| N11 | Create ticket with invalid priority | Yes | 422 → 422 | Negative/invalid_priority.png | Yes | `2026-12-19 12:24:49,736 / WARNING / support_tickets / Invalid request data: POST /tickets - body.priority (enum)` |
| N12 | Retrieve a non-existing ticket | Yes | 404 → 404 | Negative/get_missing_ticket.png | Yes | `2026-12-19 12:25:00,538 / WARNING / support_tickets / Ticket not found: GET /tickets/9999` |
| N13 | Update a non-existing ticket | Yes | 404 → 404 | Negative/update_missing_ticket.png | Yes | `2026-12-19 12:25:01,753 / WARNING / support_tickets / Ticket not found: PUT /tickets/9999` |
| N14 | Delete a non-existing ticket | Yes | 404 → 404 | Negative/delete_missing_ticket.png | Yes | `2026-12-19 12:25:02,958 / WARNING / support_tickets / Ticket not found: DELETE /tickets/9999` |
| N15 | Update ticket with invalid category | Yes | 422 → 422 | Negative/invalid_category.png | Yes | `2026-12-19 12:24:59,286 / WARNING / support_tickets / Invalid request data: PUT /tickets/1 - body.category (enum)` |
| N16 | Access protected endpoint after logout | Yes | 401 → 401 | Negative/access_after_logout.png | Yes | `2026-12-19 12:25:17,551 / WARNING / support_tickets / Unauthorized access attempt: GET /tickets - Authentication required` |
| N17 | Normal user attempts administrator ticket update | Yes | 403 → 403 | Negative/admin_ticket_update_as_user.png | Yes | `2026-12-19 12:25:11,553 / WARNING / support_tickets / Forbidden access: PATCH /admin/tickets/2 by user_id=3 role=user` |
| N18 | Public registration attempts to assign admin role | Yes | 422 → 422 | Negative/admin_role_rejected.png | Yes | `2026-12-19 12:24:36,543 / WARNING / support_tickets / Invalid request data: POST /register - body.role (extra_forbidden)` |
| E01 | Database operation fails during ticket creation | Yes | 500 → 500 | Exceptions/database_failure.png | Yes | `2026-12-19 12:25:30,870 / ERROR / support_tickets / Database operation failed: POST /tickets` |
| E02 | Database operation fails during ticket retrieval | Yes | 500 → 500 | Exceptions/retrieval_failure.png | Yes | `2026-12-19 12:25:34,169 / ERROR / support_tickets / Database operation failed: GET /tickets` |
| E03 | Unexpected exception during ticket update | Yes | 500 → 500 | Exceptions/update_exception.png | Yes | `2026-12-19 12:25:37,456 / ERROR / support_tickets / Unexpected application exception: PUT /tickets/2` |
| E04 | Unexpected exception during ticket deletion | Yes | 500 → 500 | Exceptions/delete_exception.png | Yes | `2026-12-19 12:25:40,826 / ERROR / support_tickets / Unexpected application exception: DELETE /tickets/2` |
| E05 | Mocked dependency raises an exception | Yes | 500 → 500 | Exceptions/mocked_dependency_exception.png | Yes | `2026-12-19 12:25:44,198 / ERROR / support_tickets / Unexpected application exception: GET /tickets/2` |
| E06 | Database session or dependency fails | Yes | 500 → 500 | Exceptions/database_session_failure.png | Yes | `2026-12-19 12:25:47,646 / ERROR / support_tickets / Database operation failed: GET /dashboard` |
