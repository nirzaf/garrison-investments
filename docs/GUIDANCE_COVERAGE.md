# Guidance coverage

Every screen in both portals, the guides and field help it shows, and what
decides whether a step appears. The design rules are in
[contextual guidance](UI_UX_REFINEMENT.md#contextual-guidance).

A guide is the closed **Guide** button beside a heading. Field help is the
information icon beside a control. A dash means the controls on that screen
explain themselves.

## Business portal

| Route | Screen | Guides | Field help | Steps depend on |
| --- | --- | --- | --- | --- |
| `/dashboard` | [Dashboard](../frontend/src/pages/dashboard/DashboardPage.tsx) | Dashboard | — | Numbers after they load. Quick create when a create action is offered. |
| `/projects` | [Projects](../frontend/src/pages/projects/ProjectListPage.tsx) | Projects, New project, Project details | Bill of quantities, Linked milestone, Project access, Task dependency, HR assignment requests | Create gate and the project’s projected actions |
| `/reports/daily` | [Daily reports](../frontend/src/pages/reports/DailyReportPage.tsx) | Daily reports | Local and server drafts, PDF evidence copy | Author or reader, draft state, report actions |
| `/reports/supervisor-update` | [Supervisor updates](../frontend/src/pages/reports/SupervisorUpdatePage.tsx) | Supervisor site update, or Supervisor update review | Site update drafts | Supervisor or reviewer, and the update’s projected actions |
| `/approvals` | [Approvals](../frontend/src/pages/approvals/ApprovalInboxPage.tsx) | Approvals | Submission revision | Open tab and the approval’s available actions |
| `/materials` | [Inventory and stores](../frontend/src/pages/inventory/InventoryPage.tsx) | Inventory and stores, Receive and move stock, Material request, Site inventory registrations | Material request quantities, Stock levels, Movement type | `inventory:manage`, eligible projects, request and registration actions |
| `/inventory/catalogue` | [Inventory catalogue](../frontend/src/pages/inventory/InventoryCataloguePage.tsx) | Inventory catalogue | Item type, Minimum stock, Reorder level | `inventory:catalogue:manage` for changes |
| `/suppliers` | [Suppliers](../frontend/src/pages/suppliers/SuppliersPage.tsx) | Suppliers | Compliance status, Technical data sheet | Each supplier’s `allowed_actions` |
| `/documents` | [Documents](../frontend/src/pages/documents/DocumentsPage.tsx) | Document library | Classification | `documents:manage` and each file’s `allowed_actions` |
| `/photos` | [Photos](../frontend/src/pages/photos/PhotosPage.tsx) | Photos and attachments | Classification | `reports:submit`, `documents:manage` and `can_delete` |
| `/quotations` | [Quotations](../frontend/src/pages/quotations/QuotationsPage.tsx) | Quotations | Quotation status, PDF preview, PDF history | Create gate, `can_edit` and the attachment |
| `/finance` | [Finance](../frontend/src/pages/finance/FinancePage.tsx) | Finance | Billable invoices | Read only. Invoice and payment changes are withheld. |
| `/analytics` | [Analytics](../frontend/src/pages/analytics/AnalyticsPage.tsx) | Analytics and exports | — | Route access |
| `/hr/site-attendance` | [Site attendance](../frontend/src/pages/hr/SiteAttendancePage.tsx) | Site attendance, Workforce attendance report | Attendance status | Supervisor, reviewer or HR Manager, and current or historical mode |
| `/hr/cases` | [Employee relations](../frontend/src/pages/hr/HRCasePage.tsx) | Employee relations | — | Restricted case permission. Update steps need an open case. |
| `/me/hr` | [My HR](../frontend/src/pages/hr/HRMePage.tsx) | My HR, Leave approvals, Line-manager reviews, My time requests, Performance reviews | Leave entitlement to date | Linked employee, open section and the request’s actions |
| `/admin/users` | [Users](../frontend/src/pages/admin/UserManagementPage.tsx) | Users | Business role, Temporary password | `users:manage` for changes |
| `/admin/imports` | [Data imports](../frontend/src/pages/admin/ImportPage.tsx) | Data imports | Queued import | Run step after a valid preview |
| `/admin/audit-logs` | [Audit logs](../frontend/src/pages/admin/AuditLogPage.tsx) | Audit logs | — | Route access. Read only. |
| `/security` | [Security and audit](../frontend/src/pages/security/SecurityPage.tsx) | Security and audit | — | Route access. Read only. |
| `/delivery` | [Launch readiness](../frontend/src/pages/delivery/DeliveryPlanPage.tsx) | Launch readiness | — | Route access. Read only. |
| `/roles` | [Roles and permissions](../frontend/src/pages/roles/RolesPermissionsPage.tsx) | Roles and permissions | — | Signed in |
| `/profile` | [My profile](../frontend/src/pages/profile/ProfilePage.tsx) | My profile | — | Signed in |
| `/change-password` | [Change password](../frontend/src/pages/auth/ChangePasswordPage.tsx) | Change password | — | Signed in |
| `/notifications` | [Notifications](../frontend/src/pages/notifications/NotificationsPage.tsx) | Notifications | — | Signed in |

The navigation drawer also explains **Offline access**. `/hr/employees` opens
the HR hub, `/reports` opens daily reports, and `/` opens the landing page.

### HR hub

These tabs are at `/hr`, in [HRWorkspacePage](../frontend/src/pages/hr/HRWorkspacePage.tsx).
The **HR workspace** guide on every tab describes the tab that is open.

| Tab | Guides | Field help | Steps depend on |
| --- | --- | --- | --- |
| Overview | HR workspace | — | `hr:reports:view` |
| Site Workforce | Site workforce, Site salary decisions, Workforce attendance report | Passport issuer, Shift dates | Site manager, allocation, HR identity and pay, or independent director decision grants |
| Directory & Org | HR workspace, Project assignment requests, Reviewed employment changes, Compensation, Employee advances, Benefits, Reimbursements | Private vault, Line-manager review, Coverage ceiling | `hr:employees:manage`, `hr:employees:sensitive`, payroll permissions, and who proposed each record |
| Access & Workbook | Portal access requests, Workbook reconciliation, Offboarding handover | — | Requester, second HR Manager or director |
| Recruitment | Recruitment, Candidate files, Applications and interviews, Recruitment offer, Onboarding checklist, Probation decision | Requested headcount | Application stage and the offer’s `allowed_actions` |
| Docs & Compliance | HR workspace | — | `hr:documents:manage` |
| Attendance | Attendance and time, Work calendars and shifts, Workforce roster, Attendance import | Attendance on rest days | `hr:attendance:approve` for shifts, publishing and review |
| Leave | Leave requests, Leave policies, Leave balance changes, Legacy leave work dates | Leave routing, Managed entitlement profile, Last working day, Opening leave balance | `hr:policy:manage`, `hr:leave:approve` and the request’s actions |
| Training | Training | — | `hr:documents:manage` for certificates |
| Performance | Review setup, Performance reviews | — | The review’s `allowed_actions` |
| Payroll | Prepare payroll, Payroll, Payroll policies, Payroll adjustments, Finance handoff, Payroll corrections | Payroll snapshot, Calculation basis, File checksum | Prepare, read and approve permissions, run state and who prepared it |
| Policies & Requests | HR letters, HR policies, Service requests, Offboarding | — | `hr:policy:manage`, `hr:requests:process`, `hr:offboarding:manage` |

No current role holds the payroll or restricted case permissions. Those guides
are ready for when a role does, and nobody sees them until then.

## Technical portal

These sections are in [SupportShell](../frontend/src/pages/support/SupportShell.tsx).

| Section | Guides | Field help | Steps depend on |
| --- | --- | --- | --- |
| Overview | Overview | — | Any technical session |
| People & Access | People & Access, User 360 | — | `company.directory.read`, `company.accounts.manage`, and the actions returned for the person |
| Projects & Operations | Projects & Operations | — | `overview.*`, `jobs.read`, `company.jobs.retry`, `company.data.inspect`, `health.read` |
| Support & Audit | Support & Audit, Support cases, Evidence export | View type, Permission key, Request ID | Case, directory, log and simulation capabilities, and the case status |
| Feedback inbox | Feedback inbox | — | `operator.manage` |
| Recovery | Recovery | Recovery posture | `backups.read`, `account.request` and the recovery feature |
| Settings | Settings | — | `config.read`, `company.settings.manage` |
| Owner Security | Owner Security, Operator custody | Custody mode | `operator.manage` for custody |

## Screens without a guide

| Screen | Reason |
| --- | --- |
| `/login`, `/password-reset` | Guidance needs a signed-in owner. The forms carry their own instructions. |
| `/manual` | The manual is itself the guidance. |
| Technical sign-in, passkey registration and CLI approval | They run before or outside a technical session and carry their own instructions. |
| View as User preview | A masked, read-only preview with a banner that explains its limits. |
| Send feedback dialog | One short form with its instructions at the top. |
| Access denied and page not found | Each states the reason and the way back. |
| Photo, document and PDF previews | Viewers with labelled controls. |

## Checks

- [selectors.test.ts](../frontend/src/guidance/selectors.test.ts) covers eligibility,
  copy length, unique labels and the evidence for every entry.
- [contextual-guidance.e2e.ts](../frontend/e2e/contextual-guidance.e2e.ts) covers
  roles, attendance modes, keyboard, touch, offline use, narrow screens and the
  technical portal.

The browser checks open the main guide on each business page and technical
section. They do not open every guide that appears only with a particular
record, such as User 360, probation decisions and offboarding handover. They
also do not open the payroll and compensation guides, because those need a
permission that no current role holds. The unit test checks the copy and
evidence for all of them.
