# Orthodox Church System: Product Requirements

As of 2026-11-05. For technical design, data model and build order, see [SPEC.md](SPEC.md).

## Problem

The pilot church has 2,000+ families and no single reliable list of them, because its records are scattered. Clergy and staff cannot easily find accurate contact details or sacrament records. Members also have no one place for church news, service times, the Bible or their classes.

General church software does not fit Orthodox needs such as sacrament records, confession fathers and servant roles. The register also needs to work in Arabic and to protect highly sensitive religious data.

## Goals

- Replace scattered records with one trusted register of people and families.
- Give members a reason to open the system every week.
- Protect religious data, children's data and pastoral relationships from the start.
- Prove the product with one church before offering it to other Orthodox churches.

## Non-goals

These are permanent product rules:

- Storing anything said in confession.
- Recording who attends Divine Liturgy.
- Publishing a member directory.
- Ranking students publicly.
- Using webcams or other cheating surveillance during exams.

These are out of scope for now:

- Donations and finances.
- Sending posts to selected groups rather than the whole church.
- Written exam answers.
- Booking places at Divine Liturgy.

## Success measures

Stage 1 succeeds when, within 3 months of launch:

| Measure | Target |
| --- | --- |
| Families registered and approved | 70%, about 1,400 families |
| Main register | The office uses this system as its main register |
| Security | No open serious findings |

No success targets are set yet for stages 2 and 3, other than that the pilot must prove itself before stage 3.

## Users

| User | What they need | Arrives in |
| --- | --- | --- |
| Member | See and update their own and family's details, read news, the schedule and the Bible | Stage 1 |
| Office staff | Keep the register accurate, and approve joins and record changes | Stage 1 |
| Priest | Vouch for people, approve record changes, and later follow their own penitents | Stage 1 |
| Servant | Vouch for people they know, and later teach classes and follow up members | Stage 1 |
| Named publisher | Tell the whole church what's new, and keep the schedule current | Stage 1 |
| Guardian | Consent for a child, manage the child's account and see their results | Stage 2 |
| Student | Follow the curriculum, take exams and see their own results | Stage 2 |
| Other church's staff | Run their own church's register, separate from all others | Stage 3 |

## Stage 1 requirements

Priority key: **Must** is required for launch, **Should** is expected but can slip, and **Could** is the first to be cut.

### Accounts and joining

| ID | Requirement | Priority |
| --- | --- | --- |
| A1 | Each adult has their own login, using email and password | Must |
| A2 | Users can reset a forgotten password | Must |
| A3 | Staff can invite a person, which activates their account without vouching | Must |
| A4 | A person can request access through a church link and must name a priest or servant | Must |
| A5 | Applicants have no account until approved, and can see only their own request form through a private link | Must |
| A6 | The named priest or servant can vouch for or decline a request | Must |
| A7 | Office staff approve requests only after someone has vouched | Must |
| A8 | The system logs who vouched and who approved | Must |
| A9 | Staff can pause new registrations at any time | Must |
| A10 | Office staff can enter a request for a member who struggles with email, recording a signed paper consent form; vouching and approval still apply, and the person gets no login | Should |
| A11 | Everyone accepts the lawyer-approved consent wording before getting access, on the request form or at first sign-in after an invitation; the date and wording version are recorded | Must |
| A12 | Staff, priests and servants enter a code sent by email at sign-in; members use a password only | Must |
| A13 | An email must be confirmed before anyone sees a request; unconfirmed requests are deleted after 2 days | Must |
| A14 | Unanswered requests expire after 30 days, and the office can reassign a request to another priest or servant | Must |
| A15 | Office staff can replace the church link at any time | Must |
| A16 | The office sees possible duplicates before approving | Should |
| A17 | Expiring, declining, cancelling or approving a request removes the applicant's details from it | Must |

**Acceptance criteria**

- An applicant or declined person has no account, and so can't retrieve any church data, including through the API directly.
- A reply from the public form is the same whether or not the email already has an account.
- A person and login appear only after approval, and no step can be skipped.
- A request without a named priest or servant cannot be submitted.
- While registrations are paused, no new request can be submitted, and staff can resume them.
- An account without recorded consent cannot retrieve church data.
- A staff, priest or servant account cannot sign in without a valid code.

### Member register

| ID | Requirement | Priority |
| --- | --- | --- |
| R1 | Store names in Arabic and English, date of birth, gender, phone, email and address | Must |
| R2 | Link adult family members together | Must |
| R3 | Store baptism, chrismation and marriage records with date and place | Must |
| R4 | Members can view only themselves and their own family | Must |
| R5 | Members' phone and address changes apply instantly and are logged | Must |
| R6 | Members request changes to church records, which office staff or a priest approves or declines | Must |
| R7 | Log who changed or viewed sensitive data, and when | Must |
| R8 | Staff can search and maintain person and family records | Must |
| R9 | An email change takes effect only after the member re-enters their password and clicks a confirmation link sent to the new address; the old address gets a notice, and the change is logged | Must |
| R10 | When a person leaves or asks to be removed, their account closes, and their contact details, family links, date of birth, gender and login email are removed; names and sacrament entries stay, restricted to office staff and priests, subject to legal advice; after a death, the account closes and church records stay | Must |
| R11 | Adult family members see each other's names and contact details only; a marriage record is visible to both spouses | Must |
| R12 | Nobody approves a change to their own records, and an out-of-date request can't overwrite a newer correction | Must |
| R13 | The register refuses anyone under 18 until stage 2 | Must |
| R14 | Staff can find a person by Arabic or English name, including Arabic spelling variants | Must |

**Acceptance criteria**

- A member who requests another person's record outside their family is refused by the backend.
- A sacrament record does not change until the request is approved.
- Each logged change shows who made it and when.
- An unconfirmed email change does not alter the login.
- After removal, the person's contact details are gone, and only office staff and priests can see the kept sacrament entries.

### Posts

| ID | Requirement | Priority |
| --- | --- | --- |
| P1 | Only named publishers can publish posts to the whole church | Must |
| P2 | Active members see posts in a feed on the app and website | Must |
| P3 | Publishing a post sends a push notification on the app | Must |
| P4 | Each post and its publisher are logged | Must |

**Acceptance criteria**

- An account that is not a named publisher cannot publish, including through the API directly.
- A published post appears in the feed on both the app and the website.
- A photo can't be published without its description and the publisher's consent confirmation, and its hidden data, such as GPS location, is removed.
- A withdrawn post disappears for everyone, and its photo is permanently deleted.
- Only signed-in members of that church can fetch a post's photo.

### Schedule

| ID | Requirement | Priority |
| --- | --- | --- |
| S1 | Show Divine Liturgy, class and event times and places; class times are plain schedule entries, with no link to class records or students until stage 2 | Must |
| S2 | Named publishers can add, change and remove schedule items | Must |

**Acceptance criteria**

- Weekly entries fall on the right dates, and cancelling one date leaves the others.
- People who aren't approved members can't see the schedule.

### Bible

| ID | Requirement | Priority |
| --- | --- | --- |
| B1 | Include Arabic Van Dyck and a public-domain English translation such as the KJV | Must |
| B2 | Include the deuterocanonical books from a confirmed source | Must |
| B3 | Your priest approves the final text before release | Must |
| B4 | Read the Bible offline on the app | Should |
| B5 | Search the Bible | Could |
| B6 | Save personal bookmarks | Could |

**Acceptance criteria**

- A translation stays invisible to a church's members until that church's priest approves it.
- Reading, searching and bookmarking create no audit entries.
- B2 stays open until a priest names an Arabic deuterocanon edition and written permission is obtained.

### Platform and language

| ID | Requirement | Priority |
| --- | --- | --- |
| L1 | Available as a website and as Android and iOS apps | Must |
| L2 | Every screen works in Arabic with full right-to-left layout, and in English | Must |
| L3 | The website has no public page and isn't listed by search engines | Must |
| L4 | Every screen works by keyboard, has no serious accessibility issues, and fits a 375px-wide phone | Must |

## Stage 2 requirements

| ID | Requirement | Priority |
| --- | --- | --- |
| C1 | Under-18s can have a login at any age, only after a linked guardian consents and activates it | Must |
| C2 | Consent is recorded with its date and wording version | Must |
| C3 | A child without email gets a guardian-issued username, with resets going to the guardian's email | Must |
| C4 | The guardian keeps access to the child's account until the child turns 18 | Must |
| D1 | Link a member to a confession father, visible to the member and that priest | Must |
| D2 | Pastoral notes are visible only to their author and the assigned priest | Must |
| D3 | Servants see only a contact name and follow-up status | Must |
| E1 | Create classes for children and adults by year, with teaching servants and students | Must |
| E2 | Publish curriculum lessons by class and year | Must |
| E3 | Students take timed exams with multiple-choice and true/false questions, marked automatically | Must |
| E4 | Results are visible only to the student, their guardian if under 18, and the class's servants | Must |
| E5 | Servants mark attendance for their own classes | Must |

**Acceptance criteria**

- A child's account cannot sign in until guardian consent is recorded.
- A servant cannot read the content of pastoral notes written by someone else.
- A servant cannot see exam results or attendance for another class.
- The system holds no field or report for Divine Liturgy attendance.

## Stage 3 requirements

| ID | Requirement | Priority |
| --- | --- | --- |
| M1 | Many separate churches use one system, with strictly separated data | Must |
| M2 | A new church can be onboarded with its own settings and staff accounts | Must |
| M3 | Automated tests prove that no church can see another church's data | Must |

## Quality requirements

| Area | Requirement |
| --- | --- |
| Security | Every access rule is enforced by the backend, with automated tests for each rule |
| Security | Sign-in, code and reset attempts are rate limited, and suspending or closing an account cuts access on the next request |
| Security | An independent review passes with no serious findings open before real data goes in, and is repeated before stage 2 |
| Privacy | Each role sees the least it needs, and sensitive access is logged |
| Legal | An Egyptian lawyer confirms consent wording, religious and children's data handling, keeping sacrament entries after someone leaves, and whether data can be stored outside Egypt |
| Data safety | Storage is encrypted, backups are automatic, and a restore has been tested before launch |
| Testing | Only made-up test data is used until the stage 1 launch conditions are met |

The legal points in this document are an unverified working understanding of Egypt's Personal Data Protection Law (No. 151 of 2020), not legal advice.

## Release plan

| Stage | Who | Must be true first |
| --- | --- | --- |
| 1 | Your church, adults only, whole-church announcement with no rehearsal | Legal advice, independent security review, and one successful backup restore |
| 2 | Your church, adding children, guardians and classes | 70% of families confirmed in 3 months, guardian consent cleared, security review repeated |
| 3 | Other Orthodox churches | The pilot has proven itself, and automated tests prove data separation |

## Dependencies

- An Egyptian lawyer and an independent security reviewer, with a budget for both.
- Apple and Google developer accounts for the mobile apps.
- Your priest, to approve the Bible text and book order, and to name an Arabic deuterocanon edition.
- Office staff, priests and servants with time for vouching and approvals, likely 250+ individual approvals a week if families average two adults.
- A named person to write and enter curriculum and exam questions before stage 2.

## Risks

| Risk | Response |
| --- | --- |
| A data leak exposes Christian families and children in Egypt | No directory, least-access roles, independent review |
| A first-time developer owns all backend security alone | Budget for the review; revisit the custom backend first if stuck |
| A hacked email account can receive both the password reset and the two-step code, exposing a staff account | The security reviewer assesses it before launch |
| Approvals back up during the whole-church launch | Use the vouching log to spot backlogs; add servant approval if needed |
| The first real test involves the whole church | Use the registration pause switch on announcement day |
| Elderly members struggle with email sign-up, threatening the 70% target | Office-assisted registration (A10) |
| Scope is too large for one person | Cut Could requirements first, starting with B5 and B6 |

## Open questions

- Is the publisher's promise enough consent for photos of identifiable people?
- Can a guardian see a child's confession-father link?
- Can priests see exam results and class attendance?
- Who writes and enters the curriculum, and do existing materials need a publisher's permission?
- Is a signed paper form valid consent for assisted registration?
- Is showing priest and servant names to anyone with the church link acceptable?
- What happens when the consent wording changes? For now, earlier consent stays valid.
- Which email provider will the system use? This gets decided with hosting.
- Who may assign roles? For now, it takes a server command, with no API.
- Who oversees the audit log? For now, reading it takes a server command, with no API.
