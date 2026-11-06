// Starts Django for the browser tests, on its own throwaway database with fake data only.
import { execFileSync, execSync, spawn } from "node:child_process";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const web = resolve(here, "..");
const root = resolve(web, "..");
const backend = join(root, "backend");
const output = join(web, ".e2e");
const emails = join(output, "emails");

rmSync(output, { recursive: true, force: true });
mkdirSync(emails, { recursive: true });

const env = {
  ...process.env,
  POSTGRES_DB: "church_e2e",
  DJANGO_DEBUG: "true",
  DJANGO_ALLOWED_HOSTS: "localhost,127.0.0.1",
  DJANGO_EMAIL_BACKEND: "django.core.mail.backends.filebased.EmailBackend",
  DJANGO_EMAIL_FILE_PATH: emails,
  DJANGO_PRIVATE_MEDIA_ROOT: join(output, "media"),
  DJANGO_FRONTEND_URL: "http://localhost:3010",
  PYTHONUTF8: "1",
  UV_LINK_MODE: "copy",
};

execFileSync(
  "docker",
  [
    "compose",
    "exec",
    "-T",
    "db",
    "sh",
    "-c",
    'dropdb -U "$POSTGRES_USER" --if-exists -f church_e2e && createdb -U "$POSTGRES_USER" church_e2e',
  ],
  { cwd: root, stdio: "pipe" },
);
execSync("uv run python manage.py migrate", { cwd: backend, env, stdio: "pipe" });

const seeded = execSync("uv run python manage.py seed_test_data", {
  cwd: backend,
  env,
  encoding: "utf8",
});
const passwords = Object.fromEntries(
  [...seeded.matchAll(/Created: (\S+) with password (\S+)/g)].map((match) => [match[1], match[2]]),
);
writeFileSync(join(output, "credentials.json"), JSON.stringify(passwords));

const server = spawn("uv", ["run", "python", "manage.py", "runserver", "--noreload", "127.0.0.1:8010"], {
  cwd: backend,
  env,
  stdio: "inherit",
  shell: process.platform === "win32",
});
server.on("exit", (code) => process.exit(code ?? 0));
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => server.kill(signal));
