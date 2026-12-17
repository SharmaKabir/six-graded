# Scenario Verification Sheet

Scenario → Swagger screenshot → application.log entry (entries copied from the log lines the running app wrote during each request).

| Scenario ID | Scenario | Executed (Yes/No) | HTTP (expected → actual) | Screenshot filename | Log verified (Yes/No) | Log entry |
|---|---|---|---|---|---|---|
| P01 | Register a new normal user | Yes | 201 → 201 | Positive/P01_Register.png | Yes | `2026-12-17 16:22:28,515 / INFO / support_tickets / New user registered: user_id=2 email=asha@example.com` |
| P02 | Login using valid credentials | Yes | 200 → 200 | Positive/P02_Login.png | Yes | `2026-12-17 16:22:35,077 / INFO / support_tickets / User logged in successfully: user_id=2 role=user` |
| P03 | Access user dashboard | Yes | 200 → 200 | Positive/P03_UserDashboard.png | Yes | `2026-12-17 16:22:36,318 / INFO / support_tickets / User dashboard accessed: user_id=2` |
| P04 | Create a support ticket | Yes | 201 → 201 | Positive/P04_CreateTicket.png | Yes | `2026-12-17 16:22:41,183 / INFO / support_tickets / Ticket created successfully: ticket_id=1 user_id=2` |
| P05 | Retrieve all personal tickets | Yes | 200 → 200 | Positive/P05_GetMyTickets.png | Yes | `2026-12-17 16:22:43,548 / INFO / support_tickets / Tickets retrieved: user_id=2 count=2` |
| P06 | Retrieve individual ticket | Yes | 200 → 200 | Positive/P06_GetTicket.png | Yes | `2026-12-17 16:22:45,821 / INFO / support_tickets / Ticket retrieved: ticket_id=1 user_id=2` |
| P07 | Update ticket using PUT | Yes | 200 → 200 | Positive/P07_PutTicket.png | Yes | `2026-12-17 16:22:47,053 / INFO / support_tickets / Ticket updated successfully: ticket_id=1 user_id=2` |
| P08 | Partially update ticket using PATCH | Yes | 200 → 200 | Positive/P08_PatchTicket.png | Yes | `2026-12-17 16:22:48,261 / INFO / support_tickets / Ticket updated successfully: ticket_id=1 user_id=2` |
| P09 | Delete own ticket | Yes | 200 → 200 | Positive/P09_DeleteOwnTicket.png | Yes | `2026-12-17 16:23:05,415 / INFO / support_tickets / Ticket deleted: ticket_id=1 user_id=2` |
| P10 | Logout | Yes | 200 → 200 | Positive/P10_Logout.png | Yes | `2026-12-17 16:23:06,624 / INFO / support_tickets / User logged out: user_id=2` |
| P11 | Administrator login | Yes | 200 → 200 | Positive/P11_AdminLogin.png | Yes | `2026-12-17 16:23:09,238 / INFO / support_tickets / User logged in successfully: user_id=1 role=admin` |
| P12 | Access admin dashboard | Yes | 200 → 200 | Positive/P12_AdminDashboard.png | Yes | `2026-12-17 16:23:10,533 / INFO / support_tickets / Admin dashboard accessed: admin_id=1` |
| P13 | Retrieve all registered users | Yes | 200 → 200 | Positive/P13_AdminUsers.png | Yes | `2026-12-17 16:23:11,730 / INFO / support_tickets / Admin retrieved users: admin_id=1 count=3` |
| P14 | Retrieve all tickets | Yes | 200 → 200 | Positive/P14_AdminTickets.png | Yes | `2026-12-17 16:23:12,928 / INFO / support_tickets / Admin retrieved all tickets: admin_id=1 count=2` |
| P15 | Administrator updates ticket status | Yes | 200 → 200 | Positive/P15_AdminUpdateStatus.png | Yes | `2026-12-17 16:23:14,136 / INFO / support_tickets / Administrator updated ticket: admin_id=1 ticket_id=2 changes={'status': 'In Progress'}` |
| P16 | Administrator updates priority | Yes | 200 → 200 | Positive/P16_AdminUpdatePriority.png | Yes | `2026-12-17 16:23:15,343 / INFO / support_tickets / Administrator updated ticket: admin_id=1 ticket_id=2 changes={'priority': 'High'}` |
| P17 | Administrator deletes ticket | Yes | 200 → 200 | Positive/P17_AdminDeleteTicket.png | Yes | `2026-12-17 16:23:16,620 / INFO / support_tickets / Ticket deleted: ticket_id=3 user_id=1` |
| N01 | Register with invalid email | Yes | 422 → 422 | Negative/N01_InvalidEmail.png | Yes | `2026-12-17 16:22:24,582 / WARNING / support_tickets / Invalid request data: POST /register - body.email (value_error)` |
| N02 | Register with duplicate email | Yes | 409 → 409 | Negative/N02_DuplicateEmail.png | Yes | `2026-12-17 16:22:29,742 / WARNING / support_tickets / Registration rejected: email already registered (asha@example.com)` |
| N03 | Register without mandatory fields | Yes | 422 → 422 | Negative/N03_MissingFields.png | Yes | `2026-12-17 16:22:25,812 / WARNING / support_tickets / Invalid request data: POST /register - body.name (missing)` |
| N04 | Login with incorrect password | Yes | 401 → 401 | Negative/N04_WrongPassword.png | Yes | `2026-12-17 16:22:31,195 / WARNING / support_tickets / Invalid login credentials: email=asha@example.com` |
| N05 | Login with unregistered email | Yes | 401 → 401 | Negative/N05_UnknownEmail.png | Yes | `2026-12-17 16:22:32,463 / WARNING / support_tickets / Invalid login credentials: email=unknown@example.com` |
| N06 | Access dashboard without login | Yes | 401 → 401 | Negative/N06_DashboardWithoutLogin.png | Yes | `2026-12-17 16:22:33,660 / WARNING / support_tickets / Unauthorized access attempt: GET /dashboard - Authentication required` |
| N07 | Access admin dashboard as normal user | Yes | 403 → 403 | Negative/N07_AdminDashboardAsUser.png | Yes | `2026-12-17 16:23:00,525 / WARNING / support_tickets / Forbidden access: GET /admin/dashboard by user_id=3 role=user` |
| N08 | Access another user's ticket (403 policy) | Yes | 403 → 403 | Negative/N08_AnotherUsersTicket.png | Yes | `2026-12-17 16:22:59,332 / WARNING / support_tickets / Forbidden access: GET /tickets/2 by user_id=3 role=user` |
| N09 | Create ticket with missing title | Yes | 422 → 422 | Negative/N09_MissingTitle.png | Yes | `2026-12-17 16:22:37,494 / WARNING / support_tickets / Invalid request data: POST /tickets - body.title (missing)` |
| N10 | Create ticket with empty description | Yes | 422 → 422 | Negative/N10_EmptyDescription.png | Yes | `2026-12-17 16:22:38,713 / WARNING / support_tickets / Invalid request data: POST /tickets - body.description (value_error)` |
| N11 | Create ticket with invalid priority | Yes | 422 → 422 | Negative/N11_InvalidPriority.png | Yes | `2026-12-17 16:22:39,944 / WARNING / support_tickets / Invalid request data: POST /tickets - body.priority (enum)` |
| N12 | Retrieve a non-existing ticket | Yes | 404 → 404 | Negative/N12_GetMissingTicket.png | Yes | `2026-12-17 16:22:50,717 / WARNING / support_tickets / Ticket not found: GET /tickets/9999` |
| N13 | Update a non-existing ticket | Yes | 404 → 404 | Negative/N13_UpdateMissingTicket.png | Yes | `2026-12-17 16:22:51,926 / WARNING / support_tickets / Ticket not found: PUT /tickets/9999` |
| N14 | Delete a non-existing ticket | Yes | 404 → 404 | Negative/N14_DeleteMissingTicket.png | Yes | `2026-12-17 16:22:53,147 / WARNING / support_tickets / Ticket not found: DELETE /tickets/9999` |
| N15 | Update ticket with invalid category | Yes | 422 → 422 | Negative/N15_InvalidCategory.png | Yes | `2026-12-17 16:22:49,493 / WARNING / support_tickets / Invalid request data: PUT /tickets/1 - body.category (enum)` |
| N16 | Access protected endpoint after logout | Yes | 401 → 401 | Negative/N16_AccessAfterLogout.png | Yes | `2026-12-17 16:23:07,807 / WARNING / support_tickets / Unauthorized access attempt: GET /tickets - Authentication required` |
| N17 | Normal user attempts administrator ticket update | Yes | 403 → 403 | Negative/N17_AdminTicketUpdateAsUser.png | Yes | `2026-12-17 16:23:01,749 / WARNING / support_tickets / Forbidden access: PATCH /admin/tickets/2 by user_id=3 role=user` |
| N18 | Public registration attempts to assign admin role | Yes | 422 → 422 | Negative/N18_AdminRoleRejected.png | Yes | `2026-12-17 16:22:27,045 / WARNING / support_tickets / Invalid request data: POST /register - body.role (extra_forbidden)` |
| E01 | Database operation fails during ticket creation | Yes | 500 → 500 | Exceptions/E01_DatabaseFailure.png | Yes | `2026-12-17 16:23:21,576 / ERROR / support_tickets / Database operation failed while creating ticket` |
| E02 | Database operation fails during ticket retrieval | Yes | 500 → 500 | Exceptions/E02_RetrievalFailure.png | Yes | `2026-12-17 16:23:24,975 / ERROR / support_tickets / Database operation failed while retrieving tickets` |
| E03 | Unexpected exception during ticket update | Yes | 500 → 500 | Exceptions/E03_UpdateException.png | Yes | `2026-12-17 16:23:28,294 / ERROR / support_tickets / Unexpected exception while updating ticket` |
| E04 | Unexpected exception during ticket deletion | Yes | 500 → 500 | Exceptions/E04_DeleteException.png | Yes | `2026-12-17 16:23:31,750 / ERROR / support_tickets / Unexpected exception while deleting ticket` |
| E05 | Mocked dependency raises an exception | Yes | 500 → 500 | Exceptions/E05_MockedDependencyException.png | Yes | `2026-12-17 16:23:35,067 / ERROR / support_tickets / Unexpected exception while retrieving ticket` |
| E06 | Database session or dependency fails | Yes | 500 → 500 | Exceptions/E06_DatabaseSessionFailure.png | Yes | `2026-12-17 16:23:38,323 / ERROR / support_tickets / Database operation failed: GET /dashboard` |
