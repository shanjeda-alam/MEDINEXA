# Medinexa AI: Implementation Roadmap

Adapted from the phases in your master prompt to fit what the audit found.

**Two changes from your original order**
1. Phase 1 is split. **1A** fixes live problems; **1B** builds the foundation. 1A should not wait for roles and migrations.
2. AI consent and photo-location removal (H5) move forward to the first public launch.

## Overview

```text
1A Urgent fixes ──► 1B Foundation ──► 2 Admin ──► 3 Doctors ──► 4 Appointments
        │                                 │            │
        │                                 │            └──► 6 Records, prescriptions
        │                                 └──► 5 Real blood donors
        └──► Launch checklist ──► first public release (patient app only)

7 AI and maps: after 1A        8 Optional: after 4        9 Hardening: before each launch
```

| Phase | Status | Depends on |
|---|---|---|
| 0 Audit | **Complete** | None |
| 1A Urgent fixes | **Built and tested locally on 25 December 2026. Not deployed**; live checks open | See docs/IMPLEMENTATION_REPORT.md |
| 1B Foundation | Not started | 1A |
| 2 Admin MVP | Not started | 1B |
| 3 Doctor accounts | Not started | 2 |
| 4 Appointments | Not started | 3 |
| 5 Blood bank | Not started | 2 |
| 6 Patient records | Not started | 3, legal and clinical review |
| 7 AI and discovery | Not started | 1A, Google billing decision |
| 8 Optional services | Not started | 4 |
| 9 Hardening | Not started | Before each public launch |

---

## Acceptance criteria

### 1A Urgent fixes
- [ ] No real credentials in any example file; old keys no longer work
- [ ] A public database role reads 0 rows from every table, and the backend still works
- [ ] The pre-registration attack no longer gives access
- [ ] A matching email alone never signs in to, or reveals, an existing account
- [ ] Recovery ends every old session and the old password
- [ ] With the AI switched off, "severe chest pain" still shows emergency guidance
- [ ] Every missed emergency phrase in audit C4b is recognised
- [ ] "My blood pressure is 180/120" gets a health answer, not donors
- [ ] "Find a cardiologist in Dhanmondi" and "O+ donor in Dhaka" still work
- [ ] Google sign-in reaches the dashboard, tested with a real account
- [ ] Repeated wrong passwords are slowed down
- [ ] The newest chat messages appear after 100 or more messages
- [ ] All tests pass; screenshots of 10 pages at 3 sizes show no unapproved change

### 1B Foundation
- [ ] Migrations upgrade and downgrade cleanly on a throwaway database
- [ ] Nobody can raise their own role through any API
- [ ] Directory results from the database match the current JSON results
- [ ] Doctor IDs stay the same after re-import
- [ ] "Verified" appears only when a person verified the record

### 2 Admin MVP
- [ ] Patients, doctors and signed-out visitors are refused by every admin route
- [ ] Doctors and hospitals can be added, edited, archived and verified
- [ ] Blood requests can be reviewed and closed
- [ ] Every admin change is logged with who, what and when
- [ ] No screen shows chats, images or medical notes

### 3 Doctor accounts
- [ ] A doctor can apply, and an admin can approve or reject with a reason
- [ ] Unverified doctors cannot be booked or shown as verified
- [ ] Weekly schedule and days off work in Asia/Dhaka time

### 4 Appointments
- [ ] 50 simultaneous attempts at one slot create exactly 1 booking
- [ ] Book, cancel and reschedule keep a full history
- [ ] A doctor sees only their own appointments

### 5 Blood bank
- [ ] No donor phone or exact address appears without recorded consent
- [ ] Donors can opt out and stop appearing immediately
- [ ] Requests expire, and duplicates are blocked
- [ ] Demo and real donors are never mixed

### 6 Patient records
- [ ] Legal and clinical review complete **before** real data is stored
- [ ] Files are private, and links expire
- [ ] Revoking a doctor's access works immediately
- [ ] Finalised prescriptions change only by a recorded amendment

### 7 AI and discovery
- [ ] Follow-up questions keep context
- [ ] A second vision model takes over if the first is withdrawn
- [ ] Google is used first, OpenStreetMap when it fails
- [ ] A daily quota and billing alert are active

### 9 Hardening
- [ ] A backup has been restored successfully, not only created
- [ ] CI runs lint, tests and build on each change
- [ ] Monitoring is active and logs contain no health content
- [ ] Rollback has been practised

---

## Launch checklist: patient app only

You can host the existing patient app before building admin or doctor features. Minimum:

- [ ] Phase 1A complete
- [ ] AI consent notice shown, and location data removed from photos (H5)
- [ ] Privacy policy and terms published
- [ ] Password reset, plus account and chat deletion (M3)
- [ ] "Verified specialists" on the landing page corrected, or made true
- [ ] Permission confirmed for the `doctorsindhaka.com` data, or the data replaced
- [ ] Emergency wording reviewed by a clinician
- [ ] Bangladesh data-protection duties checked with a lawyer
- [ ] HTTPS, `COOKIE_SECURE=true`, correct `FRONTEND_ORIGIN`
- [ ] Frontend and API on the same main domain, for example `medinexa-ai.tech` and `api.medinexa-ai.tech`. The login cookie will not work across unrelated domains
- [ ] Database backup restored once as a test
- [ ] AI and Maps spending limits set

**Blood bank:** donors are demo-only and nobody receives requests. Before launch, say so clearly on the request form or hide the form. A patient could otherwise wait for help that is not coming.

---

## Current position

Phase 1A is built and tested in a local rehearsal. It is not deployed. Items that need live accounts are still open: see "Remaining blockers" in `docs/IMPLEMENTATION_REPORT.md`. Phase 1B starts only after the first release is stable and you approve it.
