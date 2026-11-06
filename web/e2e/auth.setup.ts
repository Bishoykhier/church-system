import { mkdirSync } from "node:fs";
import { dirname } from "node:path";
import { test as setup } from "@playwright/test";
import { emailFor, ROLES, signIn, statePath } from "./helpers";

for (const role of ROLES) {
  setup(`sign in as ${role}`, async ({ page }) => {
    await signIn(page, emailFor(role));
    mkdirSync(dirname(statePath(role)), { recursive: true });
    await page.context().storageState({ path: statePath(role) });
  });
}
