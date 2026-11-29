import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { delimiter, dirname, isAbsolute, join, resolve } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";

const frontendDir = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const backendDir = resolve(frontendDir, "../backend");
const backendBin = resolve(backendDir, ".venv", process.platform === "win32" ? "Scripts" : "bin");
const venvPython = resolve(backendBin, process.platform === "win32" ? "python.exe" : "python");
const python = existsSync(venvPython) ? venvPython : process.env.PYTHON ?? "python";
const pathEntries = [
  ...(existsSync(venvPython) ? [backendBin] : []),
  ...(isAbsolute(python) ? [dirname(python)] : []),
  process.env.PATH ?? "",
];
const envPath = [...new Set(pathEntries)].join(delimiter);

function runPython(args) {
  const result = spawnSync(python, args, {
    cwd: backendDir,
    env: { ...process.env, PATH: envPath },
    encoding: "utf8",
  });
  if (result.error) {
    throw result.error;
  }
  if (result.status !== 0) {
    throw new Error(result.stderr || `Python command failed with exit code ${result.status}.`);
  }
  return result.stdout.trim();
}

const pythonVersion = runPython(["-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"]);
if (pythonVersion !== "3.12") {
  throw new Error(`Backend E2E requires Python 3.12; found ${pythonVersion}.`);
}

const testPassword = "ManualVerify-Pass-1";
const passwordHash = runPython([
  "-c",
  `import bcrypt; print(bcrypt.hashpw(b"${testPassword}", bcrypt.gensalt()).decode())`,
]);

const specs = [
  { name: "upload-limits", noExecutor: true },
  { name: "ui-redesign-and-document-retry" },
  { name: "chat-reply-failure", fakeAiFails: true },
  { name: "persistent-brain-chat", fakeAi: true },
  { name: "persistent-brain-documents", fakeAi: true },
  { name: "persistent-brain-reset-and-formats", fakeAi: true },
  { name: "writing-style-and-toast", fakeAi: true },
];

const runRoot = mkdtempSync(join(tmpdir(), "scholaros-e2e-"));
const baseEnv = {
  ...process.env,
  PATH: envPath,
  CI: "1",
  PLAYWRIGHT_START_BACKEND: "1",
  PLAYWRIGHT_API_BASE_URL: "http://127.0.0.1:8123",
  ENVIRONMENT: "test",
  AUTH_USERNAME: "manual-verify-user",
  AUTH_PASSWORD_HASH: passwordHash,
  PLAYWRIGHT_AUTH_USERNAME: "manual-verify-user",
  PLAYWRIGHT_AUTH_PASSWORD: testPassword,
  WORK_ITEM_WORKER_COUNT: "1",
  STORAGE_BACKEND: "filesystem",
  AI_API_KEY: "",
  AI_API_KEYS: "[]",
  OPENALEX_API_KEY: "",
  TAVILY_API_KEY: "",
  GOOGLE_OAUTH_CLIENT_ID: "",
  TURNSTILE_SECRET_KEY: "",
  VIRUSTOTAL_API_KEY: "",
  SENTRY_DSN: "",
};
delete baseEnv.AI_FAKE_PROVIDER_FAIL;

const npx = process.platform === "win32" ? "npx.cmd" : "npx";
let failureCode = 0;

for (const spec of specs) {
  const env = {
    ...baseEnv,
    DATABASE_URL: `sqlite:///${join(runRoot, `${spec.name}.db`).replaceAll("\\", "/")}`,
    STORAGE_ROOT: join(runRoot, `${spec.name}-storage`),
    AI_PROVIDER: spec.fakeAi || spec.fakeAiFails ? "fake" : "google_genai",
  };

  if (spec.noExecutor) {
    env.DISABLE_WORK_ITEM_EXECUTOR = "1";
  } else {
    delete env.DISABLE_WORK_ITEM_EXECUTOR;
  }

  if (spec.fakeAiFails) {
    env.AI_FAKE_PROVIDER_FAIL = "1";
  } else {
    delete env.AI_FAKE_PROVIDER_FAIL;
  }

  console.log(`\n=== E2E: ${spec.name} ===`);
  const result = spawnSync(
    npx,
    ["playwright", "test", "--project=hermetic", `e2e/${spec.name}.spec.ts`],
    {
      cwd: frontendDir,
      env,
      stdio: "inherit",
      shell: process.platform === "win32",
    },
  );

  if (result.error) {
    console.error(result.error);
    failureCode = 1;
    break;
  }
  if (result.status !== 0) {
    failureCode = result.status ?? 1;
    break;
  }
}

if (failureCode === 0) {
  rmSync(runRoot, { recursive: true, force: true });
  console.log("\nAll hermetic E2E specs passed.");
} else {
  console.error(`\nE2E state and logs were kept at ${runRoot}`);
}

process.exitCode = failureCode;
