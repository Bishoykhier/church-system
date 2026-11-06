import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Browser, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { ar, en, statePath, type RoleName } from "./helpers";

const SHOTS = ".e2e/shots";
const PHONE = { width: 375, height: 812 };
const DESKTOP = { width: 1280, height: 800 };

const PUBLIC = ["/sign-in", "/forgot-password", "/reset-password", "/confirm-email", "/join/confirm", "/join/invitation"];
const MEMBER = [
  "/",
  "/record",
  "/family",
  "/sacraments",
  "/settings",
  "/more",
  "/posts",
  "/schedule",
  "/bible",
  "/bible/arb-vd/PSA",
  "/bible/arb-vd/PSA/23",
  "/bible/eng-kjv/JHN/1",
];
const SERVANT = ["/vouching"];
const OFFICE = [
  "/register",
  "/register/new",
  "/families",
  "/change-requests",
  "/join-requests",
  "/assisted",
  "/invitations",
  "/registrations",
  "/posts/new",
  "/schedule/new",
];

async function open(browser: Browser, locale: "ar" | "en", size: typeof PHONE, role?: RoleName) {
  const context = await browser.newContext({
    viewport: size,
    storageState: role ? statePath(role) : undefined,
  });
  await context.addCookies([{ name: "locale", value: locale, url: "http://localhost:3010" }]);
  return context.newPage();
}

async function check(page: Page, path: string, locale: "ar" | "en", size: typeof PHONE) {
  const problems: string[] = [];
  page.on("console", (message) => {
    if (message.text().includes("MISSING_MESSAGE")) problems.push(message.text());
  });
  await page.goto(path);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.waitForLoadState("networkidle");

  expect(await page.locator("html").getAttribute("dir")).toBe(locale === "ar" ? "rtl" : "ltr");
  expect(await page.locator("html").getAttribute("lang")).toBe(locale);
  expect(problems, "missing translations").toEqual([]);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow, "sideways scrolling").toBeLessThanOrEqual(0);

  const results = await new AxeBuilder({ page }).analyze();
  const serious = results.violations
    .filter((violation) => ["serious", "critical"].includes(violation.impact ?? ""))
    .map((violation) => `${violation.id}: ${violation.nodes[0]?.target}`);
  expect(serious, `accessibility on ${path}`).toEqual([]);

  mkdirSync(SHOTS, { recursive: true });
  const name = `${path === "/" ? "home" : path.slice(1).replaceAll("/", "-")}-${locale}-${size.width}`;
  await page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage: true });
}

test("both languages have the same wording keys", () => {
  const keys = (value: object, prefix = ""): string[] =>
    Object.entries(value).flatMap(([key, child]) =>
      typeof child === "object" ? keys(child, `${prefix}${key}.`) : [`${prefix}${key}`],
    );
  expect(keys(ar).sort()).toEqual(keys(en).sort());
});

for (const locale of ["ar", "en"] as const) {
  for (const [label, size] of [
    ["phone", PHONE],
    ["desktop", DESKTOP],
  ] as const) {
    test(`public screens, ${locale}, ${label}`, async ({ browser }) => {
      const page = await open(browser, locale, size);
      for (const path of PUBLIC) await check(page, path, locale, size);
    });

    test(`member screens, ${locale}, ${label}`, async ({ browser }) => {
      const page = await open(browser, locale, size, "member");
      for (const path of MEMBER) await check(page, path, locale, size);
    });

    test(`servant screens, ${locale}, ${label}`, async ({ browser }) => {
      const page = await open(browser, locale, size, "servant");
      for (const path of SERVANT) await check(page, path, locale, size);
    });

    test(`office screens, ${locale}, ${label}`, async ({ browser }) => {
      const page = await open(browser, locale, size, "office");
      for (const path of OFFICE) await check(page, path, locale, size);

      const people = await page.request.get("/api/register/persons/");
      const person = (await people.json()).results[0];
      await check(page, `/register/${person.id}`, locale, size);

      const families = await page.request.get("/api/register/families/");
      await check(page, `/families/${(await families.json()).results[0].id}`, locale, size);

      const settings = await (await page.request.get("/api/joining/settings/")).json();
      await check(page, `/join/${settings.link_token}`, locale, size);
    });
  }
}
