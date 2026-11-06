import { expect, type Browser, type Page } from "@playwright/test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import ar from "../messages/ar.json";
import en from "../messages/en.json";

export { ar, en };

const OUTPUT = join(__dirname, "..", ".e2e");

export const ROLES = ["member", "servant", "office", "priest"] as const;
export type RoleName = (typeof ROLES)[number];

export const emailFor = (role: RoleName) => `fake.${role}@example.test`;
export const statePath = (role: RoleName) => join(OUTPUT, "state", `${role}.json`);

export function passwordFor(email: string): string {
  return JSON.parse(readFileSync(join(OUTPUT, "credentials.json"), "utf8"))[email];
}

type Email = { to: string; body: string };

function allEmails(): Email[] {
  const folder = join(OUTPUT, "emails");
  return readdirSync(folder)
    .map((name) => join(folder, name))
    .sort((a, b) => statSync(a).mtimeMs - statSync(b).mtimeMs)
    .flatMap((file) => readFileSync(file, "utf8").split(/^-{20,}$/m))
    .map((raw) => {
      const to = raw.match(/^To: (.+)$/m)?.[1]?.trim() ?? "";
      return { to, body: raw.split(/\r?\n\r?\n/).slice(1).join("\n") };
    })
    .filter((email) => email.to);
}

/** Wait for a new email to this address, after `seen` earlier ones. */
export async function nextEmail(to: string, seen: number) {
  let found: Email[] = [];
  await expect
    .poll(() => {
      found = allEmails().filter((email) => email.to === to);
      return found.length;
    })
    .toBeGreaterThan(seen);
  return found.at(-1)!.body;
}

export const emailCount = (to: string) => allEmails().filter((email) => email.to === to).length;

export function linkFrom(body: string) {
  const match = body.match(/https?:\/\/\S+/);
  if (!match) throw new Error("No link in this email");
  return match[0];
}

export async function signIn(page: Page, email: string, password = passwordFor(email)) {
  const seen = emailCount(email);
  await page.goto("/sign-in");
  await page.getByLabel(ar.signIn.identifier).fill(email);
  await page.getByLabel(ar.fields.password).fill(password);
  await page.getByRole("button", { name: ar.signIn.submit }).click();
  const code = page.getByLabel(ar.signIn.code);
  const home = page.getByRole("link", { name: ar.nav.record }).first();
  await expect(code.or(home).first()).toBeVisible();
  if (await code.isVisible()) {
    const body = await nextEmail(email, seen);
    await code.fill(body.match(/\b\d{6}\b/)![0]);
    await page.getByRole("button", { name: ar.signIn.verify }).click();
    await expect(home).toBeVisible();
  }
}

export async function as(browser: Browser, role: RoleName) {
  const context = await browser.newContext({ storageState: statePath(role), locale: "ar-EG" });
  return context.newPage();
}

export async function guest(browser: Browser) {
  const context = await browser.newContext({ locale: "ar-EG" });
  return context.newPage();
}

/** Press a confirming button and its dialog's final button. */
export async function confirm(page: Page, label: string, finalLabel: string) {
  await page.getByRole("button", { name: label, exact: true }).first().click();
  await page.locator("dialog[open]").getByRole("button", { name: finalLabel, exact: true }).click();
  await expect(page.locator("dialog[open]")).toHaveCount(0);
}

export async function churchLink(browser: Browser) {
  const page = await as(browser, "office");
  await page.goto("/registrations");
  const text = await page.getByTestId("church-link").innerText();
  await page.context().close();
  return new URL(text.trim()).pathname;
}

export function uniqueEmail(prefix: string) {
  return `fake.${prefix}.${Date.now()}@example.test`;
}

export async function fillPerson(page: Page, nameEn: string) {
  await page.getByLabel(ar.fields.nameEn).fill(nameEn);
  await page.getByLabel(ar.fields.dateOfBirth).fill("1984-07-09");
  await page.getByLabel(ar.fields.phone).fill("+20 100 123 4567");
  await page.getByLabel(ar.fields.address).fill("FAKE test street");
}
