import { defineConfig, devices } from "@playwright/test";

/** Stage 9 (Full browser E2E validation) - drives the real app against a real backend.
 * The manual project expects a backend already running at PLAYWRIGHT_API_BASE_URL; the
 * hermetic runner opts into having Playwright manage the backend with disposable test state.
 *
 * `npm run e2e` and CI run only the `hermetic` project. The manual project is included by
 * `npm run e2e:manual` and contains tests needing real AI calls or pre-seeded AI-generated
 * state; it remains a deliberate manual-verification step rather than being skipped in CI.
 */

/** Specs that need no *live* AI provider call, so they can run for real in CI: upload-limits
 * and ui-redesign-and-document-retry need no provider at all (the second drives a genuine
 * extraction failure, which happens before any AI call); the other five run against
 * AI_PROVIDER=fake (app.ai.providers.fake, backend-only, no network/API key) instead of a real
 * provider, since none of them actually assert on real AI response content - only on
 * structural/UI outcomes a deterministic fake response satisfies just as well. Keep this list
 * in sync with each spec's header.
 *
 * persistent-brain-memory.spec.ts stays manual-only: it depends on memory records seeded by an
 * earlier real conversation, a setup step this repo has no automated equivalent for yet. */
const HERMETIC_SPECS = [
  "**/upload-limits.spec.ts",
  "**/ui-redesign-and-document-retry.spec.ts",
  "**/chat-reply-failure.spec.ts",
  "**/persistent-brain-chat.spec.ts",
  "**/persistent-brain-documents.spec.ts",
  "**/persistent-brain-reset-and-formats.spec.ts",
  "**/writing-style-and-toast.spec.ts",
];

const frontendServer = {
  command: "npm run dev -- --port 5173 --host 127.0.0.1",
  url: "http://127.0.0.1:5173",
  reuseExistingServer: !process.env.CI,
  env: {
    VITE_API_BASE_URL: process.env.PLAYWRIGHT_API_BASE_URL ?? "http://127.0.0.1:8123",
  },
};

/** Started only when PLAYWRIGHT_START_BACKEND=1 (CI or the hermetic local runner). The full
 * manual suite continues to use a separately running backend.
 *
 * Credentials/DATABASE_URL/STORAGE_ROOT are inherited from the caller (`...process.env`) rather
 * than defaulted here: each hermetic spec needs its own genuinely fresh throwaway
 * user/database (its own header says so), and the caller is what gives it one per spec.
 */
const backendServer = {
  command: "python -m uvicorn app.main:app --host 127.0.0.1 --port 8123",
  cwd: "../backend",
  url: "http://127.0.0.1:8123/health",
  reuseExistingServer: !process.env.CI,
  timeout: 120_000,
  env: { ...process.env, ENVIRONMENT: process.env.ENVIRONMENT ?? "test" } as Record<string, string>,
};

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:5173",
    trace: "retain-on-failure",
  },
  webServer: process.env.PLAYWRIGHT_START_BACKEND === "1" ? [backendServer, frontendServer] : frontendServer,
  projects: [
    { name: "hermetic", testMatch: HERMETIC_SPECS, use: { ...devices["Desktop Chrome"] } },
    // Everything else stays in the manual project, including the memory test requiring
    // pre-seeded real AI data.
    { name: "manual", testIgnore: HERMETIC_SPECS, use: { ...devices["Desktop Chrome"] } },
  ],
});
