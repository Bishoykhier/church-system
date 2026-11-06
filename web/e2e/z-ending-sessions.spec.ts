// These end the shared test sessions, so this file's name makes it run last.
import { expect, test } from "@playwright/test";
import { ar, as, emailCount, emailFor, guest, linkFrom, nextEmail } from "./helpers";

test("signing out ends access", async ({ browser }) => {
  const page = await as(browser, "member");
  await page.goto("/settings");
  await page.getByRole("button", { name: ar.settings.signOut }).click();
  await expect(page).toHaveURL(/\/sign-in/);
  await page.goto("/record");
  await expect(page).toHaveURL(/\/sign-in/);
});

test("a password reset works once", async ({ browser }) => {
  const email = emailFor("servant");
  const seen = emailCount(email);
  const page = await guest(browser);
  await page.goto("/forgot-password");
  await page.getByLabel(ar.fields.email).fill(email);
  await page.getByRole("button", { name: ar.forgot.submit }).click();
  await expect(page.getByText(ar.forgot.done)).toBeVisible();

  const link = linkFrom(await nextEmail(email, seen)).replace(":3000", ":3010");
  await page.goto(link);
  await page.getByLabel(ar.fields.newPassword).fill("e2e-Fake-Password-for-tests-9");
  await page.getByRole("button", { name: ar.reset.submit }).click();
  await expect(page.getByText(ar.reset.done)).toBeVisible();

  await page.goto(link);
  await page.getByLabel(ar.fields.newPassword).fill("e2e-Fake-Password-for-tests-8");
  await page.getByRole("button", { name: ar.reset.submit }).click();
  await expect(page.getByRole("main").getByRole("alert")).toBeVisible();
});
