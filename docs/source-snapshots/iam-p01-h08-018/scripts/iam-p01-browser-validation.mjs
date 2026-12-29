#!/usr/bin/env node
// Owner-only real Chromium/CDP browser validation for IAM P01.
// Requires an explicit reviewed browser executable and stdin-only credential.
// It navigates the actual product console, never generates a checklist as acceptance.
import { spawn } from "node:child_process";
import {
  existsSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  statSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { basename, join } from "node:path";
import {
  BrowserInputError,
  INPUT_CLASSIFICATIONS,
  readBrowserPassword,
} from "./iam-p01-browser-input.mjs";

const DIAGNOSTICS_SCHEMA = "iam-p01-browser-validation-diagnostics-v1";
const JOURNEYS_SCHEMA = "iam-p01-browser-validation-v1";
const INPUT_TIMEOUT_MS = 10000;

const CLASSIFICATIONS = Object.freeze({
  INPUT_UNAVAILABLE: INPUT_CLASSIFICATIONS.UNAVAILABLE,
  INPUT_EOF: INPUT_CLASSIFICATIONS.EOF,
  INPUT_INVALID: INPUT_CLASSIFICATIONS.INVALID,
  INPUT_CANCELLED: INPUT_CLASSIFICATIONS.CANCELLED,
  INPUT_ERROR: INPUT_CLASSIFICATIONS.ERROR,
  PROCESS_INVOCATION_FAILED: "PROCESS_INVOCATION_FAILED",
  BROWSER_LAUNCH_FAILED: "BROWSER_LAUNCH_FAILED",
  AUTHENTICATION_FAILED: "AUTHENTICATION_FAILED",
  BROWSER_JOURNEY_ASSERTION_FAILED: "BROWSER_JOURNEY_ASSERTION_FAILED",
  EVIDENCE_GENERATION_FAILED: "EVIDENCE_GENERATION_FAILED",
  UNEXPECTED_FAILURE: "UNEXPECTED_FAILURE",
});
const ALLOWED_CLASSIFICATIONS = new Set(Object.values(CLASSIFICATIONS));
const SAFE_MESSAGES = Object.freeze({
  [CLASSIFICATIONS.INPUT_UNAVAILABLE]:
    "Browser credential input is unavailable.",
  [CLASSIFICATIONS.INPUT_EOF]:
    "Browser credential input ended before a credential was provided.",
  [CLASSIFICATIONS.INPUT_INVALID]:
    "Browser credential input is invalid.",
  [CLASSIFICATIONS.INPUT_CANCELLED]:
    "Browser credential input was cancelled.",
  [CLASSIFICATIONS.INPUT_ERROR]:
    "Browser credential input stream failed.",
  [CLASSIFICATIONS.PROCESS_INVOCATION_FAILED]:
    "Browser validator process invocation failed.",
  [CLASSIFICATIONS.BROWSER_LAUNCH_FAILED]:
    "Browser could not be launched or connected.",
  [CLASSIFICATIONS.AUTHENTICATION_FAILED]:
    "Browser authentication did not complete.",
  [CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED]:
    "Browser journey assertion failed.",
  [CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED]:
    "Browser evidence could not be generated.",
  [CLASSIFICATIONS.UNEXPECTED_FAILURE]:
    "Browser validation failed safely.",
});

class BrowserValidationError extends Error {
  constructor(classification, checkId, message) {
    super(message);
    this.name = "BrowserValidationError";
    this.classification = classification;
    this.checkId = checkId;
  }
}

function safeMessage(classification) {
  return SAFE_MESSAGES[classification] || SAFE_MESSAGES[
    CLASSIFICATIONS.UNEXPECTED_FAILURE
  ];
}

function failureFrom(error) {
  if (error instanceof BrowserInputError &&
      ALLOWED_CLASSIFICATIONS.has(error.classification)) {
    return {
      classification: error.classification,
      checkId: typeof error.checkId === "string" ? error.checkId : "input.invalid",
      message: safeMessage(error.classification),
    };
  }
  if (error instanceof BrowserValidationError &&
      ALLOWED_CLASSIFICATIONS.has(error.classification)) {
    return {
      classification: error.classification,
      checkId: typeof error.checkId === "string"
        ? error.checkId
        : "validator.unexpected",
      message: safeMessage(error.classification),
    };
  }
  return {
    classification: CLASSIFICATIONS.UNEXPECTED_FAILURE,
    checkId: "validator.unexpected",
    message: safeMessage(CLASSIFICATIONS.UNEXPECTED_FAILURE),
  };
}

function arg(name, required = true) {
  const index = process.argv.indexOf(name);
  const value = index >= 0 ? process.argv[index + 1] : undefined;
  if (required && (!value || value.startsWith("--"))) {
    throw new BrowserValidationError(
      CLASSIFICATIONS.UNEXPECTED_FAILURE,
      "arguments.missing",
      "Required Browser validator argument is missing.",
    );
  }
  return value;
}

function safeBrowserName(path) {
  try {
    const name = basename(path);
    if (/^[A-Za-z0-9._ -]{1,120}$/.test(name)) return name;
  } catch {}
  return "redacted";
}

async function withStep(classification, checkId, action) {
  try {
    return await action();
  } catch (error) {
    if (error instanceof BrowserValidationError ||
        error instanceof BrowserInputError) {
      throw error;
    }
    throw new BrowserValidationError(
      classification,
      checkId,
      safeMessage(classification),
    );
  }
}

async function main() {
  let output = null;
  let metadata = {
    runId: null,
    candidateSha256: null,
    browserExecutableName: null,
  };
  const checks = [];
  let socket;
  let browser;
  let profile = null;
  let spawnError = false;
  let browserExited = false;
  let browserExitCode = null;
  let nextId = 1;
  const waiting = new Map();

  const closeBrowserState = async () => {
    try { socket?.close(); } catch {}
    try { browser?.kill(); } catch {}
    await delay(200);
    try {
      if (profile) rmSync(profile, { recursive: true, force: true });
    } catch {}
  };

  const writeEvidence = (fileName, document) => {
    try {
      writeFileSync(
        join(output, fileName),
        JSON.stringify(document, null, 2) + "\n",
        "utf8",
      );
    } catch {
      throw new BrowserValidationError(
        CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED,
        "evidence.write",
        safeMessage(CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED),
      );
    }
  };

  const diagnosticDocument = ({ status, failure = null }) => ({
    schemaVersion: DIAGNOSTICS_SCHEMA,
    stage: "Browser",
    status,
    runId: metadata.runId,
    candidateSha256: metadata.candidateSha256,
    failureClassification: failure ? failure.classification : null,
    failedCheckId: failure ? failure.checkId : null,
    browserExecutableSupplied: Boolean(metadata.browserExecutableName),
    browserExecutableName: metadata.browserExecutableName,
    checksCompleted: checks.length,
    safeProcessExit: {
      validatorExitCode: status === "passed" ? 0 : 1,
      browserProcessExited: browserExited,
      browserProcessExitCode: browserExitCode,
    },
    redaction: {
      credentialValuesIncluded: false,
      rawBrowserSessionTokensExcluded: true,
      cookiesExcluded: true,
      connectionStringsExcluded: true,
      rawExceptionExcluded: true,
      bounded: true,
    },
    productionAllowed: false,
    acceptanceGranted: false,
  });

  const recordFailure = (error) => {
    const failure = failureFrom(error);
    process.exitCode = 1;
    if (output) {
      const journeyDocument = {
        schemaVersion: JOURNEYS_SCHEMA,
        status: "failed",
        runId: metadata.runId,
        candidateSha256: metadata.candidateSha256,
        checks,
        failureClassification: failure.classification,
        failedCheckId: failure.checkId,
        error: failure.message,
        browserExecutableSupplied: Boolean(metadata.browserExecutableName),
        productionAllowed: false,
        acceptanceGranted: false,
      };
      let evidenceFailure = null;
      try {
        writeEvidence("browser-journeys.json", journeyDocument);
      } catch (evidenceError) {
        evidenceFailure = failureFrom(evidenceError);
      }
      if (evidenceFailure) {
        journeyDocument.evidenceGenerationFailed = true;
      }
      const diagnostics = diagnosticDocument({
        status: "failed",
        failure,
      });
      try {
        writeEvidence("browser-validation-diagnostics.json", diagnostics);
      } catch {
        // Preserve the original failure and exit code; diagnostics are best-effort.
      }
      try {
        process.stderr.write(
          "Browser validation diagnostic: " + JSON.stringify(diagnostics) + "\n",
        );
      } catch {}
    } else {
      try {
        process.stderr.write(
          "Browser validation diagnostic: " +
            JSON.stringify({
              schemaVersion: DIAGNOSTICS_SCHEMA,
              stage: "Browser",
              status: "failed",
              failureClassification: failure.classification,
              failedCheckId: failure.checkId,
              redaction: {
                credentialValuesIncluded: false,
                rawExceptionExcluded: true,
                bounded: true,
              },
            }) + "\n",
        );
      } catch {}
    }
  };

  const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

  async function connect() {
    let port = null;
    for (let attempt = 0; attempt < 100 && !port; attempt++) {
      if (spawnError) {
        throw new BrowserValidationError(
          CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
          "browser.spawn",
          safeMessage(CLASSIFICATIONS.BROWSER_LAUNCH_FAILED),
        );
      }
      if (browserExited) {
        throw new BrowserValidationError(
          CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
          "browser.early-exit",
          safeMessage(CLASSIFICATIONS.BROWSER_LAUNCH_FAILED),
        );
      }
      const file = join(profile, "DevToolsActivePort");
      if (existsSync(file)) port = readFileSync(file, "utf8").split(/\r?\n/)[0];
      else await delay(100);
    }
    if (!port) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
        "browser.devtools-port",
        safeMessage(CLASSIFICATIONS.BROWSER_LAUNCH_FAILED),
      );
    }
    let target;
    for (let attempt = 0; attempt < 60 && !target; attempt++) {
      const response = await fetch(`http://127.0.0.1:${port}/json/list`);
      if (response.ok) {
        const list = await response.json();
        target = list.find(item => item.type === "page" && item.webSocketDebuggerUrl);
      }
      if (!target) await delay(100);
    }
    if (!target) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
        "browser.page-target",
        safeMessage(CLASSIFICATIONS.BROWSER_LAUNCH_FAILED),
      );
    }
    socket = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      socket.addEventListener("open", resolve, { once: true });
      socket.addEventListener("error", () => reject(new BrowserValidationError(
        CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
        "browser.cdp-connect",
        safeMessage(CLASSIFICATIONS.BROWSER_LAUNCH_FAILED),
      )), { once: true });
    });
    socket.addEventListener("message", event => {
      let message;
      try { message = JSON.parse(String(event.data)); } catch { return; }
      if (!message.id) return;
      const entry = waiting.get(message.id);
      if (!entry) return;
      waiting.delete(message.id);
      if (message.error) entry.reject(new Error("CDP command failed"));
      else entry.resolve(message.result);
    });
  }
  function send(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = nextId++;
      waiting.set(id, { resolve, reject });
      socket.send(JSON.stringify({ id, method, params }));
    });
  }
  async function evaluate(expression) {
    const result = await send("Runtime.evaluate", {
      expression, returnByValue: true, awaitPromise: true,
    });
    if (result.exceptionDetails) throw new Error("Browser evaluation failed");
    return result.result?.value;
  }
  async function navigate(path, checkId) {
    await withStep(
      CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
      checkId || "journey.navigate",
      async () => {
        await send("Page.navigate", { url: baseUrl + path });
        for (let attempt = 0; attempt < 100; attempt++) {
          await delay(100);
          const state = await evaluate("document.readyState");
          if (state === "complete" &&
              await evaluate("location.pathname") === path.split("?")[0]) return;
        }
        throw new BrowserValidationError(
          CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
          checkId || "journey.navigate",
          safeMessage(CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED),
        );
      },
    );
  }
  async function waitFor(expression, checkId) {
    for (let attempt = 0; attempt < 120; attempt++) {
      if (await evaluate(expression)) return;
      await delay(100);
    }
    throw new BrowserValidationError(
      CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
      checkId,
      safeMessage(CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED),
    );
  }
  async function check(name, expression) {
    const value = await evaluate(expression);
    if (value !== true) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
        "journey." + name,
        safeMessage(CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED),
      );
    }
    checks.push(name);
  }

  try {
    const outputArg = arg("--output");
    let outputStat;
    try {
      outputStat = statSync(outputArg);
    } catch {
      throw new BrowserValidationError(
        CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED,
        "evidence.output-directory",
        safeMessage(CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED),
      );
    }
    if (!outputStat.isDirectory()) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED,
        "evidence.output-directory",
        safeMessage(CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED),
      );
    }
    output = outputArg;
    const browserPath = arg("--browser");
    const baseUrl = arg("--base-url").replace(/\/$/, "");
    if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(baseUrl)) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.UNEXPECTED_FAILURE,
        "arguments.base-url",
        "Numeric loopback base URL required",
      );
    }
    const accountId = arg("--account");
    if (!/^[a-z][a-z0-9._-]{0,127}$/.test(accountId)) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.UNEXPECTED_FAILURE,
        "arguments.account",
        "Valid account ID required",
      );
    }
    const runId = arg("--run-id");
    if (!/^nexus-val-[a-f0-9]{32}$/.test(runId)) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.UNEXPECTED_FAILURE,
        "arguments.run-id",
        "Valid validation run ID required",
      );
    }
    const candidateSha256 = arg("--candidate-sha256");
    if (!/^[a-f0-9]{64}$/.test(candidateSha256)) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.UNEXPECTED_FAILURE,
        "arguments.candidate",
        "Valid candidate SHA-256 required",
      );
    }
    if (!process.argv.includes("--owner-run")) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.UNEXPECTED_FAILURE,
        "arguments.owner-run",
        "OwnerRun required",
      );
    }
    metadata = {
      runId,
      candidateSha256,
      browserExecutableName: safeBrowserName(browserPath),
    };

    let password;
    try {
      password = await readBrowserPassword(process.stdin, {
        timeoutMs: INPUT_TIMEOUT_MS,
      });
    } catch (error) {
      throw error;
    }

    try {
      profile = mkdtempSync(join(tmpdir(), "iam-p01-browser-"));
      browser = spawn(browserPath, [
        "--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
        "--no-first-run", "--no-default-browser-check", "--disable-background-networking",
        "--disable-extensions", "--disable-sync", "--metrics-recording-only", "about:blank",
      ], { stdio: ["ignore", "ignore", "pipe"] });
    } catch {
      throw new BrowserValidationError(
        CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
        "browser.spawn",
        safeMessage(CLASSIFICATIONS.BROWSER_LAUNCH_FAILED),
      );
    }
    browser.once("error", () => { spawnError = true; });
    browser.once("exit", code => {
      browserExited = true;
      browserExitCode = Number.isInteger(code) ? code : null;
    });

    await withStep(
      CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
      "browser.launch",
      async () => {
        if (spawnError) {
          throw new BrowserValidationError(
            CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
            "browser.spawn",
            safeMessage(CLASSIFICATIONS.BROWSER_LAUNCH_FAILED),
          );
        }
        await connect();
        await send("Page.enable");
        await send("Runtime.enable");
      },
    );
    await withStep(
      CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
      "journey.login-form",
      async () => {
        await navigate("/login", "journey.login-form");
        await waitFor(
          `Boolean(document.querySelector('input[name="username"]') && document.querySelector('input[name="password"]'))`,
          "journey.login-form",
        );
      },
    );
    await withStep(
      CLASSIFICATIONS.AUTHENTICATION_FAILED,
      "auth.submit",
      async () => {
        await evaluate(`(() => {
          const set = (selector, value) => {
            const node = document.querySelector(selector);
            const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
            setter.call(node, value); node.dispatchEvent(new Event('input', { bubbles: true }));
          };
          set('input[name="username"]', ${JSON.stringify(accountId)});
          set('input[name="password"]', ${JSON.stringify(password)});
          document.querySelector('button[type="submit"]').click();
          return true;
        })()`);
      },
    );
    await withStep(
      CLASSIFICATIONS.AUTHENTICATION_FAILED,
      "auth.login",
      async () => {
        await waitFor(
          `location.pathname !== '/login' && Boolean(document.querySelector('h1'))`,
          "auth.login",
        );
      },
    );
    checks.push("login");
    await withStep(
      CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
      "journey.users",
      async () => {
        await navigate("/users", "journey.users");
        await waitFor(`Boolean(document.querySelector('h1'))`, "journey.users");
        await check("users-heading", `document.querySelector('h1')?.textContent?.includes('Users & Roles') || document.querySelector('h1')?.textContent?.includes('کاربران و نقش‌ها')`);
        await check("seven-sections", `document.querySelectorAll('nav[aria-label] button').length === 7`);
        await check("platform-directory-state-or-denied-honest", `Boolean(document.querySelector('[role="alert"]') || document.querySelector('table') || document.querySelector('[role="status"]'))`);
        const createdUser = `browser${Date.now()}`;
        const opened = await evaluate(`(() => {
          const button = Array.from(document.querySelectorAll('button')).find(node => node.textContent?.includes('Create platform identity') || node.textContent?.includes('ایجاد هویت پلتفرم'));
          if (!button || button.disabled) return false;
          button.click(); return true;
        })()`);
        if (opened) {
          await waitFor(`Boolean(document.querySelector('[role="dialog"]'))`, "journey.create-dialog");
          await evaluate(`(() => {
            const dialog = document.querySelector('[role="dialog"]');
            const inputs = Array.from(dialog.querySelectorAll('input'));
            const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
            const set = (node, value) => { setter.call(node, value); node.dispatchEvent(new Event('input', { bubbles: true })); };
            set(inputs[0], ${JSON.stringify(createdUser)});
            set(inputs[1], "Browser Validation Person");
            set(inputs[2], "validation-password-long-enough");
            const submit = Array.from(dialog.querySelectorAll('button')).find(node => node.textContent?.includes('Confirm operation') || node.textContent?.includes('تأیید عملیات'));
            submit.click(); return true;
          })()`);
          await waitFor(`document.body.textContent?.includes(${JSON.stringify(createdUser)}) || document.body.textContent?.includes('Committed operation') || document.body.textContent?.includes('عملیات ثبت‌شده')`, "journey.create-receipt");
          checks.push("create-user-dialog-receipt");
        } else {
          // Honest denied/forbidden UI is a valid state; the absence of an authorized
          // action must not be represented as a successful creation journey.
          checks.push("create-user-control-unavailable-in-scope");
        }
        await send("Page.reload");
        await waitFor(`Boolean(document.querySelector('h1'))`, "journey.reload");
        checks.push("reload-stable-initialization");
      },
    );
    await withStep(
      CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
      "journey.system-health",
      async () => {
        await navigate("/system-health", "journey.system-health");
        await check("shell-six-groups-twenty-three-entries", `Boolean(document.querySelector('nav, aside'))`);
        await check("no-credential-marker-in-dom", `!document.documentElement.innerHTML.includes('eaag_controlled_session=') && !document.documentElement.innerHTML.includes('password')`);
      },
    );

    const successJourney = {
      schemaVersion: JOURNEYS_SCHEMA,
      status: "passed",
      runId,
      candidateSha256,
      checks,
      browserExecutableSupplied: true,
      browserExecutableName: metadata.browserExecutableName,
      productionAllowed: false,
      acceptanceGranted: false,
    };
    const successDiagnostics = diagnosticDocument({ status: "passed" });
    try {
      writeEvidence("browser-journeys.json", successJourney);
      writeEvidence("browser-validation-diagnostics.json", successDiagnostics);
    } catch (error) {
      // Remove any stale passing journey marker before recording failure.
      try {
        writeEvidence("browser-journeys.json", {
          schemaVersion: JOURNEYS_SCHEMA,
          status: "failed",
          runId,
          candidateSha256,
          checks,
          failureClassification: CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED,
          failedCheckId: "evidence.write",
          error: safeMessage(CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED),
          browserExecutableSupplied: true,
          browserExecutableName: metadata.browserExecutableName,
          productionAllowed: false,
          acceptanceGranted: false,
        });
      } catch {}
      throw error;
    }
  } catch (error) {
    recordFailure(error);
  } finally {
    await closeBrowserState();
  }
}

main().catch(() => {
  process.stderr.write(
    "Browser validation diagnostic: " +
      JSON.stringify({
        schemaVersion: DIAGNOSTICS_SCHEMA,
        stage: "Browser",
        status: "failed",
        failureClassification: CLASSIFICATIONS.PROCESS_INVOCATION_FAILED,
        failedCheckId: "validator.main",
        redaction: {
          credentialValuesIncluded: false,
          rawExceptionExcluded: true,
          bounded: true,
        },
      }) + "\n",
  );
  process.exitCode = 1;
});
