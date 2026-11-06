import { expect, test } from "@playwright/test";
import {
  ar,
  as,
  churchLink,
  confirm,
  emailCount,
  fillPerson,
  guest,
  linkFrom,
  nextEmail,
  signIn,
  uniqueEmail,
} from "./helpers";

const NEW_PASSWORD = "e2e-Fake-Password-for-tests-9";

test("a request goes from the form to a first sign-in", async ({ browser }) => {
  const link = await churchLink(browser);
  const email = uniqueEmail("applicant");
  const name = `FAKE Applicant ${Date.now()}`;

  const applicant = await guest(browser);
  await applicant.goto(link);
  await fillPerson(applicant, name);
  await applicant.getByLabel(ar.fields.email).fill(email);
  await applicant.getByLabel(ar.fields.voucher).selectOption({ label: "أنطون تجريبي" });
  await applicant.getByLabel(ar.join.consentAccept).check();
  await applicant.getByRole("button", { name: ar.join.submit }).click();
  await expect(applicant.getByText(ar.join.sent)).toBeVisible();

  // The token leaves the address bar as soon as the page has read it.
  await applicant.goto(linkFrom(await nextEmail(email, 0)).replace(":3000", ":3010"));
  await expect(applicant).toHaveURL(/\/join\/confirm$/);
  await applicant.getByRole("button", { name: ar.joinConfirm.submit }).click();
  await expect(applicant.getByText(ar.status.awaiting_vouch)).toBeVisible();
  await expect(applicant.getByText(name)).toBeVisible();

  const priest = await as(browser, "priest");
  await priest.goto("/vouching");
  await expect(priest.getByText(name, { exact: true })).toBeVisible();
  await confirm(priest, ar.vouching.vouch, ar.vouching.vouchConfirm);
  await expect(priest.getByText(name)).toHaveCount(0);

  const office = await as(browser, "office");
  await office.goto("/join-requests");
  await office.getByRole("link", { name }).click();
  await expect(office.getByRole("heading", { name: ar.joinRequests.duplicates })).toBeVisible();
  const seen = emailCount(email);
  await confirm(office, ar.joinRequests.approve, ar.joinRequests.approveConfirm);
  await expect(office.getByText(ar.joinRequests.approved)).toBeVisible();

  const setPassword = await guest(browser);
  await setPassword.goto(linkFrom(await nextEmail(email, seen)).replace(":3000", ":3010"));
  await expect(setPassword).toHaveURL(/\/reset-password$/);
  await setPassword.getByLabel(ar.fields.newPassword).fill(NEW_PASSWORD);
  await setPassword.getByRole("button", { name: ar.reset.submit }).click();
  await expect(setPassword.getByText(ar.reset.done)).toBeVisible();

  const member = await guest(browser);
  await signIn(member, email, NEW_PASSWORD);
  await expect(member.getByRole("heading", { level: 1 })).toContainText(name);
  await member.goto("/register");
  await expect(member.getByText(ar.errors.refused)).toBeVisible();
});

test("an invitation creates an account with no vouching", async ({ browser }) => {
  const email = uniqueEmail("invited");
  const office = await as(browser, "office");
  await office.goto("/invitations");
  await office.getByLabel(ar.fields.email).fill(email);
  await office.getByRole("button", { name: ar.invitations.submit }).click();
  await expect(office.getByText(ar.invitations.done)).toBeVisible();

  const invited = await guest(browser);
  await invited.goto(linkFrom(await nextEmail(email, 0)).replace(":3000", ":3010"));
  await expect(invited).toHaveURL(/\/join\/invitation$/);
  await fillPerson(invited, "FAKE Invited");
  await invited.getByLabel(ar.fields.password, { exact: true }).fill(NEW_PASSWORD);
  await invited.getByLabel(ar.join.consentAccept).check();
  await invited.getByRole("button", { name: ar.invitation.submit }).click();
  await expect(invited.getByText(ar.invitation.done)).toBeVisible();

  const member = await guest(browser);
  await signIn(member, email, NEW_PASSWORD);
  await expect(member.getByRole("heading", { level: 1 })).toContainText("FAKE Invited");
});

test("assisted registration needs vouching and creates no login", async ({ browser }) => {
  const name = `FAKE Assisted ${Date.now()}`;
  const office = await as(browser, "office");
  await office.goto("/assisted");
  await fillPerson(office, name);
  await office.getByLabel(ar.fields.voucher).selectOption({ label: "أنطون تجريبي" });
  await office.getByLabel(ar.assisted.paper).check();
  await office.getByRole("button", { name: ar.assisted.submit }).click();
  await expect(office.getByText(ar.assisted.done)).toBeVisible();

  const priest = await as(browser, "priest");
  await priest.goto("/vouching");
  await expect(priest.getByText(name, { exact: true })).toBeVisible();
  await priest.getByRole("listitem").filter({ hasText: name }).getByRole("button", { name: ar.vouching.vouch, exact: true }).click();
  await priest.locator("dialog[open]").getByRole("button", { name: ar.vouching.vouchConfirm }).click();

  await office.goto("/join-requests");
  await office.getByRole("link", { name }).click();
  await confirm(office, ar.joinRequests.approve, ar.joinRequests.approveConfirm);
  await office.goto("/register");
  await office.getByLabel(ar.register.search).fill(name);
  await office.getByRole("button", { name: ar.common.search }).click();
  await office.getByRole("link", { name }).click();
  await expect(office.getByLabel(ar.fields.email)).toBeVisible();
  await expect(office.getByText(ar.register.emailLocked)).toHaveCount(0);
});

test("a member's change request reaches the record only after approval", async ({ browser }) => {
  const place = `FAKE corrected ${Date.now()}`;
  const member = await as(browser, "member");
  await member.goto("/sacraments");
  await member.getByRole("button", { name: ar.sacraments.fix }).first().click();
  await member.getByLabel(ar.fields.place).fill(place);
  await member.getByRole("button", { name: ar.sacraments.requestSubmit }).click();
  await expect(member.getByText(ar.sacraments.requestDone)).toBeVisible();
  await expect(member.getByRole("listitem").filter({ hasText: ar.status.pending })).toBeVisible();

  const office = await as(browser, "office");
  await office.goto("/change-requests");
  const row = office.getByRole("listitem").filter({ hasText: place });
  await row.getByRole("button", { name: ar.changeRequests.approve }).click();
  await office.locator("dialog[open]").getByRole("button", { name: ar.changeRequests.approveConfirm }).click();
  await expect(office.getByText(place)).toHaveCount(0);

  await member.reload();
  await expect(member.getByRole("listitem").filter({ hasText: ar.status.approved })).toBeVisible();
});

test("Arabic search finds spelling variants", async ({ browser }) => {
  const office = await as(browser, "office");
  await office.goto("/register");
  await office.getByLabel(ar.register.search).fill("احمد");
  await office.getByRole("button", { name: ar.common.search }).click();
  await expect(office.getByRole("link", { name: "أحمد تجريبي" })).toBeVisible();
});

test("removing someone asks first, then keeps only their name", async ({ browser }) => {
  const name = `FAKE Leaver ${Date.now()}`;
  const office = await as(browser, "office");
  await office.goto("/register/new");
  await fillPerson(office, name);
  await office.getByRole("button", { name: ar.common.save }).click();
  await expect(office.getByRole("heading", { level: 1, name })).toBeVisible();

  await office.getByRole("button", { name: ar.register.leave, exact: true }).click();
  const dialog = office.locator("dialog[open]");
  await expect(dialog).toContainText(name);
  await dialog.getByRole("button", { name: ar.common.cancel }).click();
  await expect(office.getByLabel(ar.fields.phone)).toHaveValue("+20 100 123 4567");

  await confirm(office, ar.register.leave, ar.register.leaveConfirm);
  await expect(office.getByText(ar.register.inactive)).toBeVisible();
  await expect(office.getByText("+20 100 123 4567")).toHaveCount(0);
  await expect(office.getByText(name).first()).toBeVisible();
});

test("pausing closes the form, and replacing the link stops the old one", async ({ browser }) => {
  const link = await churchLink(browser);
  const priest = await as(browser, "priest");
  await priest.goto("/registrations");
  await confirm(priest, ar.registrations.pause, ar.registrations.pauseConfirm);
  await expect(priest.getByText(ar.registrations.paused)).toBeVisible();

  const visitor = await guest(browser);
  await visitor.goto(link);
  await expect(visitor.getByText(ar.join.closed)).toBeVisible();

  await confirm(priest, ar.registrations.resume, ar.registrations.resumeConfirm);
  await visitor.reload();
  await expect(visitor.getByRole("button", { name: ar.join.submit })).toBeVisible();

  const office = await as(browser, "office");
  await office.goto("/registrations");
  await confirm(office, ar.registrations.replace, ar.registrations.replaceConfirm);
  await expect(office.getByTestId("church-link")).not.toContainText(link);
  await visitor.reload();
  await expect(visitor.getByText(ar.join.invalid)).toBeVisible();
});

test("what someone typed stays when a form fails", async ({ browser }) => {
  const page = await guest(browser);
  await page.goto("/sign-in");
  await page.getByLabel(ar.signIn.identifier).fill("nobody@example.test");
  await page.getByLabel(ar.fields.password).fill("wrong-password-value");
  await page.getByRole("button", { name: ar.signIn.submit }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page.getByLabel(ar.signIn.identifier)).toHaveValue("nobody@example.test");
});

test("sign-in works by keyboard alone", async ({ browser }) => {
  const page = await guest(browser);
  await page.goto("/sign-in");
  await page.getByLabel(ar.signIn.identifier).focus();
  await page.keyboard.type("nobody@example.test");
  await page.keyboard.press("Tab");
  await page.keyboard.type("wrong-password-value");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("alert")).toBeVisible();
});
