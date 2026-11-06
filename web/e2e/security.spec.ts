import { expect, test } from "@playwright/test";
import { ar, as, guest } from "./helpers";

test("pages send the protective headers", async ({ request }) => {
  const response = await request.get("/sign-in");
  const headers = response.headers();
  expect(headers["x-robots-tag"]).toContain("noindex");
  expect(headers["cache-control"]).toContain("no-store");
  expect(headers["referrer-policy"]).toBe("no-referrer");
  expect(headers["x-frame-options"]).toBe("DENY");
  expect(headers["x-powered-by"]).toBeUndefined();

  const policy = headers["content-security-policy"];
  expect(policy).toMatch(/script-src 'self' 'nonce-[^']+' 'strict-dynamic'/);
  expect(policy).not.toContain("unsafe-eval");
  expect(policy.match(/script-src[^;]*/)?.[0]).not.toContain("unsafe-inline");
  expect(policy).toContain("frame-ancestors 'none'");
});

test("each page gets a fresh nonce", async ({ request }) => {
  const nonce = async () =>
    (await request.get("/sign-in")).headers()["content-security-policy"].match(/nonce-([^']+)/)?.[1];
  expect(await nonce()).not.toEqual(await nonce());
});

test("search engines are told to stay away", async ({ request }) => {
  const body = await (await request.get("/robots.txt")).text();
  expect(body).toMatch(/Disallow: \//);
});

test("private tokens leave the address bar", async ({ browser }) => {
  const page = await guest(browser);
  for (const path of [
    "/reset-password?uid=abc&token=secret-value",
    "/join/confirm?token=secret-value",
    "/join/invitation?token=secret-value",
    "/confirm-email?token=secret-value",
  ]) {
    await page.goto(path);
    await expect(page).not.toHaveURL(/secret-value/);
  }
});

test("no request leaves for an outside site", async ({ browser }) => {
  const page = await as(browser, "office");
  const outside: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).hostname !== "localhost") outside.push(request.url());
  });
  for (const path of ["/", "/register", "/join-requests", "/registrations"]) {
    await page.goto(path);
    await page.waitForLoadState("networkidle");
  }
  expect(outside).toEqual([]);
});

test("the page runs with no content security violations", async ({ browser }) => {
  const page = await guest(browser);
  const violations: string[] = [];
  page.on("console", (message) => {
    if (message.text().includes("Content Security Policy")) violations.push(message.text());
  });
  await page.goto("/sign-in");
  await page.waitForLoadState("networkidle");
  expect(violations).toEqual([]);
  await expect(page.getByRole("button").first()).toBeEnabled();
});

test("a session that ends mid-visit returns to sign-in with a message", async ({ browser }) => {
  const page = await as(browser, "member");
  await page.goto("/");
  await expect(page.getByRole("link", { name: "بياناتي" }).first()).toBeVisible();
  await page.context().clearCookies({ name: "sessionid" });
  await page.getByRole("link", { name: "بياناتي" }).first().click();
  await expect(page).toHaveURL(/\/sign-in/);
  await expect(page.getByText(ar.signIn.expired)).toBeVisible();
});

test("the gold line's animation respects the reduced-motion setting", async ({ browser }) => {
  const context = await browser.newContext({
    storageState: ".e2e/state/member.json",
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const duration = await page.evaluate(() => {
    const drawn = [...document.querySelectorAll("svg path")].find(
      (path) => getComputedStyle(path).animationName !== "none",
    );
    return drawn ? parseFloat(getComputedStyle(drawn).animationDuration) : 0;
  });
  expect(duration).toBeLessThan(0.01);
});
