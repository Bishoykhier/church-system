import { expect, test } from "@playwright/test";
import { ar, as, guest, type RoleName } from "./helpers";

const STAFF_NAV: Record<string, readonly RoleName[]> = {
  [ar.nav.vouching]: ["servant", "priest"],
  [ar.nav.register]: ["priest", "office"],
  [ar.nav.families]: ["priest", "office"],
  [ar.nav.changeRequests]: ["priest", "office"],
  [ar.nav.registrations]: ["priest", "office"],
  [ar.nav.joinRequests]: ["office"],
  [ar.nav.assisted]: ["office"],
  [ar.nav.invitations]: ["office"],
};

const SCREENS: Record<string, readonly RoleName[]> = {
  "/vouching": ["servant", "priest"],
  "/register": ["priest", "office"],
  "/register/new": ["priest", "office"],
  "/families": ["priest", "office"],
  "/change-requests": ["priest", "office"],
  "/registrations": ["priest", "office"],
  "/join-requests": ["office"],
  "/assisted": ["office"],
  "/invitations": ["office"],
};

for (const role of ["member", "servant", "office", "priest"] as const) {
  test(`${role} sees only their own navigation`, async ({ browser }) => {
    const page = await as(browser, role);
    await page.goto("/more");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    for (const [label, allowed] of Object.entries(STAFF_NAV)) {
      const links = page.getByRole("main").getByRole("link", { name: label, exact: true });
      await expect(links).toHaveCount(allowed.includes(role) ? 1 : 0);
    }
  });

  test(`${role} is refused screens outside their role`, async ({ browser }) => {
    const page = await as(browser, role);
    for (const [path, allowed] of Object.entries(SCREENS)) {
      if (allowed.includes(role)) continue;
      await page.goto(path);
      await expect(page.getByText(ar.errors.refused), path).toBeVisible();
    }
  });
}

test("only named publishers are offered and allowed to publish", async ({ browser }) => {
  for (const role of ["member", "servant"] as const) {
    const page = await as(browser, role);
    await page.goto("/posts");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByRole("link", { name: ar.posts.new })).toHaveCount(0);
    for (const path of ["/posts/new", "/schedule/new"]) {
      await page.goto(path);
      await expect(page.getByText(ar.errors.refused), path).toBeVisible();
    }
  }
});

test("a priest can pause but never sees the church link", async ({ browser }) => {
  const page = await as(browser, "priest");
  await page.goto("/registrations");
  await expect(page.getByRole("button", { name: ar.registrations.pause })).toBeVisible();
  await expect(page.getByTestId("church-link")).toHaveCount(0);
});

test("a family member's view holds contact details but no birth date", async ({ browser }) => {
  const page = await as(browser, "member");
  await page.goto("/family");
  await expect(page.getByText("مريم تجريبية")).toBeVisible();
  await expect(page.getByText("1987")).toHaveCount(0);
  await expect(page.getByText("١٩٨٧")).toHaveCount(0);
});

test("signed-out visitors go to sign-in with no session message", async ({ browser }) => {
  const page = await guest(browser);
  await page.goto("/");
  await expect(page).toHaveURL(/\/sign-in$/);
  await expect(page.getByText(ar.signIn.expired)).toHaveCount(0);
  await page.goto("/register");
  await expect(page).toHaveURL(/\/sign-in$/);
});
