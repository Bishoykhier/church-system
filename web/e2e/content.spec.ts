import { expect, test } from "@playwright/test";
import { ar, as, confirm } from "./helpers";

// A real one-pixel PNG, so the test exercises the backend's actual image checks.
const PIXEL = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==",
  "base64",
);

function nextWeekday() {
  const day = new Date(Date.now() + 3 * 864e5);
  return day.toISOString().slice(0, 10);
}

test("a post with a photo reaches a member, then disappears when withdrawn", async ({ browser }) => {
  const title = `خبر تجريبي ${Date.now()}`;
  const office = await as(browser, "office");
  await office.goto("/posts/new");
  await office.getByLabel(ar.posts.titleAr).fill(title);
  await office.getByLabel(ar.posts.bodyAr).fill("نص الخبر التجريبي");
  await office.getByLabel(ar.posts.photo, { exact: true }).setInputFiles({
    name: "photo.png",
    mimeType: "image/png",
    buffer: PIXEL,
  });

  // Each safeguard is refused on the way to a complete post.
  await office.getByRole("button", { name: ar.posts.publish }).click();
  await expect(office.getByRole("main").getByRole("alert")).toBeVisible();
  await expect(office.getByLabel(ar.posts.titleAr)).toHaveValue(title);
  await office.getByLabel(ar.posts.photoDescription).fill("صورة تجريبية للمبنى");
  await office.getByLabel(ar.posts.photoConsent).check();
  await office.getByRole("button", { name: ar.posts.publish }).click();
  await expect(office.getByRole("heading", { level: 1, name: title })).toBeVisible();
  const address = office.url();

  const member = await as(browser, "member");
  await member.goto("/");
  await member.getByRole("link", { name: title }).click();
  await expect(member.getByText("نص الخبر التجريبي")).toBeVisible();
  const photo = member.getByRole("img", { name: "صورة تجريبية للمبنى" });
  await expect(photo).toBeVisible();
  await expect
    .poll(() => photo.evaluate((image: HTMLImageElement) => image.naturalWidth))
    .toBeGreaterThan(0);
  await expect(member.getByRole("button", { name: ar.posts.withdraw })).toHaveCount(0);
  const photoAddress = await photo.getAttribute("src");

  const stranger = await browser.newContext();
  const signedOut = await stranger.request.get(new URL(photoAddress!, address).toString());
  expect(signedOut.status()).toBe(401);

  await confirm(office, ar.posts.withdraw, ar.posts.withdrawConfirm);
  await expect(office).toHaveURL(/\/posts$/);
  await member.goto("/posts");
  await expect(member.getByRole("link", { name: title })).toHaveCount(0);
  await member.goto(address);
  await expect(member.getByText(ar.errors.notFound)).toBeVisible();
});

test("a fake image is refused with a clear message", async ({ browser }) => {
  const office = await as(browser, "office");
  await office.goto("/posts/new");
  await office.getByLabel(ar.posts.titleAr).fill("خبر");
  await office.getByLabel(ar.posts.bodyAr).fill("نص");
  await office.getByLabel(ar.posts.photo, { exact: true }).setInputFiles({
    name: "photo.png",
    mimeType: "image/png",
    buffer: Buffer.from("<script>alert(1)</script>"),
  });
  await office.getByLabel(ar.posts.photoDescription).fill("وصف");
  await office.getByLabel(ar.posts.photoConsent).check();
  await office.getByRole("button", { name: ar.posts.publish }).click();
  await expect(office).toHaveURL(/\/posts\/new$/);
  await expect(office.getByRole("main").getByRole("alert")).toBeVisible();
});

test("a schedule entry reaches members, and one date can be cancelled", async ({ browser }) => {
  const title = `اجتماع تجريبي ${Date.now()}`;
  const office = await as(browser, "office");
  await office.goto("/schedule/new");
  await office.getByLabel(ar.schedule.kind).selectOption("event");
  await office.getByLabel(ar.schedule.titleAr).fill(title);
  await office.getByLabel(ar.schedule.date).fill(nextWeekday());
  await office.getByLabel(ar.schedule.start).fill("18:30");
  await office.getByLabel(ar.schedule.repeats).check();
  await office.getByRole("button", { name: ar.schedule.add }).click();
  await expect(office).toHaveURL(/\/schedule$/);
  const rows = office.getByRole("listitem").filter({ hasText: title });
  await expect(rows.first()).toBeVisible();
  const before = await rows.count();
  expect(before).toBeGreaterThan(1);

  const member = await as(browser, "member");
  await member.goto("/schedule");
  await expect(member.getByRole("listitem").filter({ hasText: title })).toHaveCount(before);
  await expect(member.getByRole("button", { name: ar.schedule.cancelDate })).toHaveCount(0);

  await rows.first().getByRole("button", { name: ar.schedule.cancelDate }).click();
  await office.locator("dialog[open]").getByRole("button", { name: ar.schedule.cancelDateConfirm }).click();
  await expect(rows).toHaveCount(before - 1);
  await member.reload();
  await expect(member.getByRole("listitem").filter({ hasText: title })).toHaveCount(before - 1);
});

test("the home screen shows the next Divine Liturgy", async ({ browser }) => {
  const member = await as(browser, "member");
  await member.goto("/");
  await expect(member.getByRole("heading", { name: ar.home.nextLiturgy })).toBeVisible();
  await expect(member.getByRole("link", { name: /قداس الأحد التجريبي/ })).toBeVisible();
});

test("the Bible can be read, searched and bookmarked in Arabic", async ({ browser }) => {
  const member = await as(browser, "member");
  await member.goto("/bible");
  await member.getByRole("link", { name: "اَلْمَزَامِيرُ" }).click();
  await member.getByRole("link", { name: /الأصحاح ٢٣$/ }).click();
  await expect(member).toHaveURL(/\/bible\/arb-vd\/PSA\/23$/);
  await expect(member.locator('div[lang="ar"]')).toContainText("فَلَا يُعْوِزُنِي شَيْءٌ");

  const verse = member.getByRole("button", { name: "حفظ الآية ١", exact: true });
  await verse.click();
  await expect(verse).toHaveAttribute("aria-pressed", "true");

  await member.goto("/bible");
  await expect(member.getByRole("link", { name: /اَلْمَزَامِيرُ ٢٣/ }).first()).toBeVisible();
  await member.getByLabel(ar.bible.searchLabel).fill("الرب راعي");
  await member.getByRole("button", { name: ar.common.search }).click();
  await expect(member.getByRole("status")).toBeVisible();
  await expect(member.getByRole("link", { name: /اَلْمَزَامِيرُ ٢٣:١/ }).first()).toBeVisible();

  await member.getByRole("button", { name: ar.bible.bookmarkRemove }).first().click();
  await expect(member.getByText(ar.bible.noBookmarks)).toBeVisible();
});

test("the English translation reads left to right inside the Arabic site", async ({ browser }) => {
  const member = await as(browser, "member");
  await member.goto("/bible/eng-kjv/JHN/1");
  const scripture = member.locator('div[lang="en"]');
  await expect(scripture).toHaveAttribute("dir", "ltr");
  await expect(scripture).toContainText("In the beginning was the Word");
  await expect(scripture).not.toContainText("strong=");
});

test("a member sees a plain message when no translation is approved", async ({ browser }) => {
  const member = await as(browser, "member");
  await member.route("**/api/bible/translations/", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: "[]" }),
  );
  await member.goto("/bible");
  await expect(member.getByText(ar.bible.notApproved)).toBeVisible();
});

test("an unapproved book or chapter address shows not found", async ({ browser }) => {
  const member = await as(browser, "member");
  await member.goto("/bible/not-a-translation/GEN/1");
  await expect(member.getByText(ar.errors.notFound)).toBeVisible();
  await member.goto("/bible/arb-vd/TOB/1");
  await expect(member.getByText(ar.errors.notFound)).toBeVisible();
});
