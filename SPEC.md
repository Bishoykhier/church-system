# Orthodox Church System: Project Spec

As of 2026-11-05. For product requirements, see [PRD.md](PRD.md).

## Summary and goals

This system gives an Orthodox church one reliable register of its people and families, and gives members a reason to open it every week. It starts with one church in Egypt and is designed to serve many separate Orthodox churches later.

**Stage 1 succeeds when**, within 3 months of launch:

- 70% of the pilot church's 2,000+ families are registered and approved, about 1,400 families.
- The office uses the system as its main register.
- There are no open serious security findings.

**Who it serves:** clergy, office staff, servants and members, in Arabic and English.

**What it never does:** store anything said in confession, record who attends Divine Liturgy, publish a member directory, or rank students publicly.

## Stages

The system ships in three stages, and the most sensitive data arrives only after an independent review and legal advice. Each stage waits behind a gate that must be passed first.

| Gate to pass first | Stage | Who | What ships |
| --- | --- | --- | --- |
| **Before any real data:** legal advice, independent security review, and one successful backup restore | **Stage 1: your church, adults only** | Clergy, office staff, servants and adult members, with a whole-church announcement | Member register, sacrament records, posts with push notifications, schedule, Bible |
| **Before adding children:** 70% of families confirmed in 3 months, guardian consent cleared, security review repeated | **Stage 2: children, pastoral data and classes** | Your church, with guardians, students and teaching servants added | Accounts for children, pastoral notes, classes, curriculum by year, online exams, class attendance |
| **Before other churches:** the pilot has proven itself, and automated tests prove no church can see another church | **Stage 3: other churches** | Many separate Orthodox churches on one system | Strict data separation between churches, plus onboarding for each new church |

Stage 1 launches to the whole church at once, with no rehearsal, so its gate is the last check before real use.

## Technical decisions

The system is two front ends sharing one custom Django API and one PostgreSQL database. The developer maintains the backend alone, so its sign-in, access rules, backups and patches are the main ongoing responsibility.

| Area | Decision | What it means in practice |
| --- | --- | --- |
| Website | Next.js | Used by staff, servants and members; it forwards `/api/` to Django, so the browser sees one site |
| Website privacy | No public page, no search indexing, no caching of signed-in pages, no analytics or outside scripts, a strict content security policy | Signed-in data is only fetched in the browser; private tokens leave the address bar once read |
| Mobile app | Expo, for Android and iOS | Requires Apple and Google developer accounts and store reviews |
| Backend | Django API | Every access rule is enforced here, never only in the screens |
| Office tools | Django admin panel | Internal tasks only, with restricted accounts |
| Database | PostgreSQL | Every church-owned record carries a church ID from day one |
| Hosting | Managed cloud in a nearby region such as the EU | Encrypted storage and automatic backups; needs legal clearance first |
| Sign-in | Email and password, plus a code sent by email for staff, priests and servants | Members use a password only; under-18s without email use a guardian-issued username |
| Staying signed in | Server-stored sessions: a secure cookie on the website, an opaque token in the app | Suspending or closing an account cuts access on the next request; members stay signed in for 30 days, and staff, priests and servants for 24 hours |
| Email | Django's standard email system; development prints emails to the server log | The real provider gets chosen with hosting |
| Languages | Arabic and English | Full right-to-left layout; names stored in both scripts |
| Notifications | Push on the app, feed on the website | Used for posts in stage 1 |

## Data model

A person record and a login are separate things, so someone can exist in the register before they have an account. Each record below belongs to one church, apart from the shared Bible text.

| Record | Main contents | Stage |
| --- | --- | --- |
| Church | Name, default language, settings | 1 |
| Person | Names in Arabic and English, date of birth, gender, phone, email, address | 1 |
| Family | Links between family members; adults only in stage 1 | 1 |
| User account | Login, role, status (pending, active, suspended, closed), link to one person | 1 |
| Consent record | Wording version, date, source (online or signed paper), who recorded it; links to the request, person and login | 1 |
| Consent wording | Version, Arabic and English text, whether it's current | 1 |
| Invitation | Email, names, role, who invited, expiry; only a hash of its link is stored | 1 |
| Join settings | The church's replaceable link, and whether registrations are paused | 1 |
| Join request | Applicant details until decided, named priest or servant, status, who vouched, who decided, dates; only a hash of its private link is stored | 1 |
| Sacrament record | Baptism, chrismation or marriage, with date and place | 1 |
| Change request | Proposed change to a church record, with reviewer and outcome | 1 |
| Audit log | Who changed or viewed sensitive data, and when | 1 |
| Post | Title, body, publisher, publish time | 1 |
| Schedule item | Divine Liturgy, class or event, with time and place | 1 |
| Bible text and bookmarks | Shared text and each person's own bookmarks | 1 |
| Guardian link | Guardian, child, consent date and wording version | 2 |
| Confession-father link | Member and priest | 2 |
| Pastoral note | Author, member, note, follow-up status | 2 |
| Class | Year, name, teaching servants, students; children or adults | 2 |
| Curriculum item | Class year, lesson content, order | 2 |
| Exam, question and result | Time limit, multiple-choice and true/false questions, score | 2 |
| Class attendance | Class session, student, present or absent, marked by | 2 |

There is deliberately no record of Divine Liturgy attendance.

## Roles and permissions

Each person sees the least the role needs, and every rule is enforced by the backend. Members see only themselves and their own family.

| Data | Member | Guardian | Servant | Office staff | Priest |
| --- | --- | --- | --- | --- | --- |
| Own and family record | View, edit contact details | View and edit their child's record | Not by default | View and edit | View and edit |
| Sacrament records | View own, request changes | View child's, request changes | No access | Approve changes | Approve changes |
| Join requests | Own only | Own only | Vouch when named | Approve | Vouch when named |
| Confession-father link (stage 2) | Own only | To be decided | Contact name only | No access | Own penitents only |
| Pastoral notes (stage 2) | No access | No access | Own notes, plus follow-up status | No access | Own notes, plus those on assigned members |
| Exam results (stage 2) | Own only | Child's, if under 18 | Own class only | No access | To be decided |
| Class attendance (stage 2) | Own only | Child's | Mark for own class | No access | To be decided |
| Posts and schedule | Read | Read | Read | Publish, if named | Publish, if named |

**People who aren't approved yet** have no account. They can see only their own request form, through a private link.

**Other churches:** no user can ever see another church's data. Automated tests must prove this before stage 3.

**Register rules:**

- Adult family members see each other's names, phone, email and address. Date of birth and sacrament records stay private, except a marriage record, which both spouses see.
- Nobody approves a change to their own records; someone else must.
- Office staff and priests add and correct sacrament records directly, and it's logged. Change requests are for members.
- The register refuses anyone under 18 until stage 2, so date of birth is required for now.
- A record outside your reach, whether another person's or another church's, returns "not found" to staff, so a response never confirms that it exists.

**Joining rules:**

- An applicant has no account until they're approved, so there's nothing to sign in to and no password stored for someone unapproved.
- An email must be confirmed before anyone sees a request, and unconfirmed requests are deleted after 2 days.
- Unanswered requests expire after 30 days, and the office can reassign one to another priest or servant. Expiring, declining, cancelling or approving a request removes the applicant's details from it.
- The church link only opens the request form, and office staff can replace it at any time. It shows the names of priests and servants, with no contact details.
- A reply from the public form never reveals whether an email already has an account.
- Only office staff invite, approve, reassign and replace the link. Office staff and priests can pause registrations. Pausing stops new requests, but not reviews in progress.
- The office sees possible duplicates, by name, date of birth or email, before approving. It's a warning, and the office decides.
- An account with no consent record can't retrieve church data.

**Audit log:** it records every change, plus staff or priests viewing another person's record or searching the register. People viewing their own record isn't logged. Events hold field names but no old or new values, and a database trigger blocks changing or deleting them. Reading the log takes a server command, and that is logged too.

## Key flows

Joining is the main security check in stage 1, because the office cannot know 2,000+ families by sight. The approval record logs who vouched and who approved. Everyone accepts the lawyer-approved consent wording before getting access, on the request form or when accepting an invitation, and the date and wording version are recorded. For members who struggle with email, office staff enter the request and record a signed paper form; the vouching and approval are the same, and the person gets no login.

```mermaid
flowchart LR
    A["Request through church link<br/>Accepts consent on the form"] --> B["Email confirmed<br/>Private link, no account"]
    B --> C{Priest or servant vouches?}
    C -- yes --> D{Office approves?}
    C -- no --> E[Declined, no access]
    D -- no --> E
    D -- yes --> F["Account active<br/>Access set by role"]
    G["Staff invitation<br/>Accepts consent with the link"] -- "staff already know this person, so no vouching step" --> F
```

**Member edits (stage 1)**

1. A member changes their phone or address, and it updates instantly and is logged.
2. A member changes their email, which is also their login. It takes effect only after they re-enter their password and click a confirmation link sent to the new address. The old address gets a notice, and the change is logged.
3. A member requests a change to a church record, such as a baptism date.
4. Office staff or a priest approves or declines it, and only then does the record change.

**Publishing a post (stage 1)**

1. A named publisher writes and publishes a post to the whole church.
2. It appears in the feed, and the app sends a push notification.
3. The post and its publisher are logged.

**Leaving or removal (stage 1)**

1. A person leaves the church or asks to be removed, and the account is closed.
2. Their contact details, family links, date of birth, gender and login email are removed.
3. Their names and sacrament entries stay, restricted to office staff and priests, subject to legal advice.
4. After a death, the account closes and the church records stay.

**Child account (stage 2)**

1. A guardian is linked to the child, and staff confirm the link.
2. The guardian gives recorded consent and activates the account.
3. A child without email gets a guardian-issued username, and resets go to the guardian's email.
4. The guardian keeps access until the child turns 18.

## Feature requirements

**Posts (stage 1).** Only named publishers can post, to the whole church. Each post appears in the feed, sends a push notification on the app, and is logged. Arabic is required and English is optional, and readers fall back to the other language.

- A post can have one photo, with a written description for people who can't see it.
- The publisher must confirm that everyone identifiable has agreed and that no children are shown. The system can't check this, so it's a recorded promise, and it's on the lawyer's list.
- Photos are checked, rebuilt without hidden data such as GPS location, and stored outside any public folder. Only signed-in members of that church can fetch them.
- Withdrawing a post hides it from everyone and permanently deletes its photo.

**Schedule (stage 1).** Divine Liturgy, class and event times, maintained by the named publishers. In stage 1, class times are plain schedule entries, with no link to class records or students until stage 2. Entries are one-off or weekly, a single date can be cancelled, and members see the next 60 days. Feasts are entered by hand, with no calculated Coptic calendar. The schedule is for members only, so visitors can't see it.

**Bible (stage 1).** Arabic Van Dyck and a public-domain English translation such as the KJV. Offline reading is expected but can slip, and search and bookmarks are the first to be cut.

- Each church sees a translation only after its priest approves it, and that approval is recorded with `approve_bible`. Book order and the canon follow what the priest approves.
- The deuterocanonical books need their own source. The Arabic text has none yet, and the importer accepts another text later with no code changes.
- What someone reads, searches or bookmarks is never put in the audit log, because that would be a record of their religious practice. The reading position stays on their device.

**Curriculum (stage 2).** Lessons organized by class and year, for children and adults. A named church member owns writing and entering the content.

**Online exams (stage 2).**

- Multiple-choice and true/false questions, marked automatically.
- A time limit, but no webcam or cheating surveillance.
- Results visible only to the student, their guardian if under 18, and the class's servants.
- No public rankings.

**Class attendance (stage 2).** Servants mark attendance for their own classes. Divine Liturgy attendance is never recorded.

## Website design

The website is Arabic-first, built for phones and older eyes, in lapis and gold leaf with Coptic details. Its one bold element is a lapis arch, drawn from monastery doorways, which holds each screen's title.

- **Colours:** lapis `#1B3A82`, limewash `#EDEEE8`, ink `#16213D`, gold leaf `#B5892E` for thin decorative lines only, cinnabar `#A32A1E` for errors and irreversible actions, verdigris `#2F6B5E` for success.
- **Type:** Reem Kufi for headings and Readex Pro for everything else, stored with the site, with body text at 18px or more.
- **Layout:** plain rows rather than cards, using logical CSS so Arabic and English mirror correctly. Phones get bottom navigation, and desktops a side panel.
- **Motion:** only the gold line drawing around the arch on the home screen, which respects the reduced-motion setting.
- **Sacred images:** none. The cross and woven band are simple drawn patterns, and the cross is a placeholder until a priest approves the final form.

## Launch conditions and risks

No real member data goes in until all three stage 1 conditions below are met.

**Before stage 1:**

- [ ] An Egyptian lawyer confirms the consent wording, the handling of religious data, keeping sacrament entries after someone leaves, and whether data can be stored outside Egypt.
- [ ] An independent reviewer checks the custom backend, including sign-in and access rules, and no serious findings remain open.
- [ ] A backup has been restored successfully at least once.

**Before stage 2:**

- [ ] The lawyer confirms guardian consent wording and the handling of children's data.
- [ ] The security review is repeated for children's accounts, pastoral notes, exam results and attendance.

The legal points in this spec are an unverified working understanding of Egypt's Personal Data Protection Law (No. 151 of 2020), not legal advice.

| Risk | Why it matters | Response |
| --- | --- | --- |
| Data leak | Could expose Christian families and children in Egypt | No directory, least-access roles, independent review |
| Solo custom backend | A first-time developer owns all security work and patches | Budget for the review; revisit the custom backend first if stuck |
| Email-based two-step codes | A hacked email account can receive both the password reset and the code, exposing a staff account | The security reviewer assesses it before launch |
| Approval workload | About 110 families a week, likely 250+ individual approvals if families average two adults | Use the vouching log to spot backlogs; add servant approval if needed |
| No rehearsal | The first real test involves the whole church | Keep a switch to pause new registrations on announcement day |
| Elderly members and email | Many may struggle with sign-up, which threatens the 70% target | Office-assisted registration with signed paper consent |
| Scope for one person | Web, mobile and backend, in two programming languages | Cut Bible search and bookmarks first if time runs short |

## Build order

Build the backend and its permission tests first, because every screen depends on them and they carry most of the risk. Use only made-up test data until the stage 1 conditions are met.

1. **Foundations:** Django, PostgreSQL, a church ID on church-owned records, Arabic and English support, automated backups.
2. **Accounts and roles:** sign-in, password reset, email codes for staff, priests and servants, roles, and automated tests for every rule in the permissions table.
3. **Register:** person, family and sacrament records, change requests and the audit log.
4. **Joining and leaving:** consent records, invitations, join requests, vouching, office approval, closing accounts and a switch to pause registrations.
5. **Website:** Next.js screens for staff and members, with full right-to-left layout.
6. **Stage 1 content:** posts, schedule and Bible.
7. **Mobile app:** Expo screens for members, and push notifications.
8. **Launch checks:** legal advice, independent review and a backup restore, then the whole-church announcement.
9. **Stage 2:** guardian consent and children's accounts, pastoral data, classes, curriculum, exams and class attendance, followed by the repeat review before release.

## Open items and assumptions

These need an answer before the work that depends on them starts.

**Decisions and tasks:**

- [ ] Find an Egyptian lawyer and an independent security reviewer, and set a budget for both.
- [ ] Name the person who writes and enters the curriculum and exam questions.
- [ ] Ask the lawyer whether a signed paper form is valid consent for assisted registration.
- [ ] Ask the lawyer whether showing priest and servant names to anyone with the church link is acceptable.
- [ ] Get the real consent wording from the lawyer, and load it with `set_consent_wording`.
- [ ] Decide what happens when the consent wording changes. For now, earlier consent stays valid.
- [ ] Run `expire_join_requests` on a schedule once hosting exists. Until then, expired requests can't be acted on, but their details stay until it runs.
- [ ] Ask the lawyer to confirm the Bible licences (Arabic Van Dyck and KJV, both listed as public domain on eBible.org, the KJV outside the UK only).
- [ ] Ask the lawyer whether the publisher's photo promise is enough consent for photos of identifiable people.
- [ ] Have a priest approve the Bible text and book order, and name an Arabic deuterocanon edition with written permission. Until then, requirement B2 stays open.
- [ ] Decide where photos are stored and backed up once hosted.
- [ ] Check whether existing curriculum materials need a publisher's permission.
- [ ] Decide whether a guardian can see a child's confession-father link.
- [ ] Decide whether priests can see exam results and class attendance.
- [ ] Have a priest approve the cross and woven band on the website's arch.
- [ ] Have a church member review all the Arabic wording in `web/messages/ar.json`.
- [ ] Choose an email provider, at the same time as hosting.
- [ ] Decide who may assign roles. For now, it takes a server command, with no API.
- [ ] Decide who oversees the audit log. For now, reading it takes a server command, with no API.
- [ ] Ask the lawyer about search terms in the audit log: staff may type a person's name, and because the log can't be changed, that name stays after the person is removed.
- [ ] Send password-reset emails in the background before launch, so response time can't reveal which addresses have accounts.
- [ ] Ask the security reviewer about the sign-in limit: someone can block an account's sign-in for up to an hour by repeatedly failing on purpose.

**Assumptions to confirm:**

- The named publishers who post also maintain the schedule.
- Confession-father links arrive in stage 2, with pastoral notes.
- Guardian access arrives in stage 2, with children's accounts.
