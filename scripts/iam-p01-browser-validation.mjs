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
import {
  CLASSIFICATIONS,
  DIAGNOSTICS_SCHEMA,
  ERROR_CATEGORIES,
  EXPECTED_CHECK_IDS,
  INSTALLED_REVISION,
  JOURNEYS_SCHEMA,
  TIMEOUT_CATEGORIES,
  buildDiagnosticsDocument,
  classifyContentType,
  classifyLoginFormResult,
  classifyNavigationResult,
  classifyRoutePath,
  journeyPredicates,
  safeMessage,
} from "./iam-p01-browser-contract.mjs";

const INPUT_TIMEOUT_MS = 10000;
const BROWSER_LAUNCH_TIMEOUT_MS = 10000;
const BROWSER_TARGET_TIMEOUT_MS = 6000;
const CDP_CONNECT_TIMEOUT_MS = 10000;
const NAVIGATION_TIMEOUT_MS = 15000;
const LOGIN_FORM_TIMEOUT_MS = 12000;
const AUTH_TIMEOUT_MS = 12000;
const JOURNEY_TIMEOUT_MS = 12000;
const ASSET_TYPES = new Set([
  "Script", "Stylesheet", "Font", "Image", "Media", "Manifest",
]);

class BrowserValidationError extends Error {
  constructor(classification, checkId, message, context = {}) {
    super(message);
    this.name = "BrowserValidationError";
    this.classification = classification;
    this.checkId = checkId;
    this.context = context;
  }
}

function authErrorCategory(checkId) {
  if (checkId === "auth.submit") return ERROR_CATEGORIES.JOURNEY_ASSERTION_FAILED;
  return ERROR_CATEGORIES.AUTHENTICATION_REJECTED;
}

function failureFrom(error) {
  if (error instanceof BrowserInputError) {
    const map = {
      [INPUT_CLASSIFICATIONS.UNAVAILABLE]:
        ERROR_CATEGORIES.INPUT_UNAVAILABLE,
      [INPUT_CLASSIFICATIONS.EOF]: ERROR_CATEGORIES.INPUT_EOF,
      [INPUT_CLASSIFICATIONS.INVALID]: ERROR_CATEGORIES.INPUT_INVALID,
      [INPUT_CLASSIFICATIONS.CANCELLED]: ERROR_CATEGORIES.INPUT_CANCELLED,
      [INPUT_CLASSIFICATIONS.ERROR]: ERROR_CATEGORIES.INPUT_ERROR,
    };
    return {
      classification: error.classification,
      checkId: typeof error.checkId === "string" ? error.checkId : "input.invalid",
      errorCategories: [map[error.classification] || ERROR_CATEGORIES.INPUT_INVALID],
      context: { journeyPhase: "input", timeoutCategory: TIMEOUT_CATEGORIES.NONE },
    };
  }
  if (error instanceof BrowserValidationError) {
    const context = error.context || {};
    return {
      classification: error.classification,
      checkId: typeof error.checkId === "string"
        ? error.checkId
        : "validator.unexpected",
      errorCategories: Array.isArray(context.errorCategories)
        ? context.errorCategories : [],
      context,
    };
  }
  return {
    classification: CLASSIFICATIONS.UNEXPECTED_FAILURE,
    checkId: "validator.unexpected",
    errorCategories: [ERROR_CATEGORIES.UNEXPECTED_FAILURE],
    context: { journeyPhase: "unexpected", timeoutCategory: TIMEOUT_CATEGORIES.NONE },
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
      { errorCategories: [ERROR_CATEGORIES.UNEXPECTED_FAILURE] },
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

async function main() {
  let output = null;
  let baseUrl = null;
  let metadata = {
    runId: null,
    candidateSha256: null,
    installedRevision: INSTALLED_REVISION,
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
  let mainFrameId = null;
  let activeNavigation = null;
  let currentPhase = "initialization";
  const startedAt = Date.now();
  let exceptionCount = 0;
  let lastPageAlertKind = "none";
  let mutationRequestId = null;
  let mutationObservation = {
    attempted: false, completed: false, status: null, failed: false,
  };
  const failedAssetIds = new Set();
  const assetRequestIds = new Set();
  const lastNavigationInfo = {
    expectedRoute: null,
    observedRoute: null,
    httpStatus: null,
    contentTypeClass: null,
    documentReadiness: "unknown",
    timeoutCategory: TIMEOUT_CATEGORIES.NONE,
  };

  const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
  const elapsedMs = () => Math.min(Math.max(Date.now() - startedAt, 0), 999999);
  const failedAssetCount = () => Math.min(failedAssetIds.size, 999);
  const javascriptErrorCount = () => Math.min(exceptionCount, 999);

  const closeBrowserState = async () => {
    try { socket?.close(); } catch {}
    try { browser?.kill(); } catch {}
    if (browser) await delay(200);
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
        { errorCategories: [ERROR_CATEGORIES.EVIDENCE_GENERATION_FAILED] },
      );
    }
  };

  function diagnosticInput({ status, failure }) {
    const context = failure?.context || {};
    return {
      schemaVersion: DIAGNOSTICS_SCHEMA,
      status,
      runId: metadata.runId,
      candidateSha256: metadata.candidateSha256,
      installedRevision: metadata.installedRevision,
      failureClassification: failure ? failure.classification : null,
      failedCheckId: failure ? failure.checkId : null,
      journeyPhase: context.journeyPhase || currentPhase,
      expectedRoute: context.expectedRoute ?? lastNavigationInfo.expectedRoute,
      observedRoute: context.observedRoute ?? lastNavigationInfo.observedRoute,
      loopbackOrigin: baseUrl,
      httpStatus: context.httpStatus ?? lastNavigationInfo.httpStatus,
      contentTypeClass: context.contentTypeClass ?? lastNavigationInfo.contentTypeClass,
      documentReadiness: context.documentReadiness ??
        lastNavigationInfo.documentReadiness,
      expectedSelectorIds: context.expectedSelectorIds || [],
      selectorPresence: context.selectorPresence || {},
      failedAssetCount: context.failedAssetCount ?? failedAssetCount(),
      javascriptErrorCount: context.javascriptErrorCount ?? javascriptErrorCount(),
      errorCategories: failure?.errorCategories ||
        context.errorCategories || [],
      elapsedMs: context.elapsedMs ?? elapsedMs(),
      timeoutCategory: context.timeoutCategory || TIMEOUT_CATEGORIES.NONE,
      interactionState: context.interactionState || {
        apiMutationAttempted: mutationObservation.attempted,
        apiMutationCompleted: mutationObservation.completed,
        apiMutationStatus: mutationObservation.status,
        apiMutationFailed: mutationObservation.failed,
        pageAlertKind: lastPageAlertKind,
      },
      completedCheckIds: checks,
      browserExecutableSupplied: Boolean(metadata.browserExecutableName),
      browserExecutableName: metadata.browserExecutableName,
      validatorExitCode: status === "passed" ? 0 : 1,
      browserProcessExited: browserExited,
      browserProcessExitCode: browserExitCode,
    };
  }

  const recordFailure = (error) => {
    const failure = failureFrom(error);
    process.exitCode = 1;
    if (output) {
      const diagnostics = buildDiagnosticsDocument(
        diagnosticInput({ status: "failed", failure }),
      );
      const journeyDocument = {
        schemaVersion: JOURNEYS_SCHEMA,
        status: "failed",
        runId: metadata.runId,
        candidateSha256: metadata.candidateSha256,
        installedRevision: metadata.installedRevision,
        expectedChecks: EXPECTED_CHECK_IDS,
        checks,
        completedChecks: [...checks],
        failureClassification: diagnostics.failureClassification,
        failedCheckId: diagnostics.failedCheckId,
        errorCategories: diagnostics.errorCategories,
        error: safeMessage(diagnostics.failureClassification),
        browserExecutableSupplied: Boolean(metadata.browserExecutableName),
        productionAllowed: false,
        acceptanceGranted: false,
      };
      let journeyWriteFailed = false;
      try {
        writeEvidence("browser-journeys.json", journeyDocument);
      } catch {
        journeyWriteFailed = true;
      }
      try {
        writeEvidence("browser-validation-diagnostics.json", diagnostics);
      } catch {
        // Preserve original failure and authoritative nonzero exit code.
      }
      if (journeyWriteFailed) {
        try {
          process.stderr.write(
            "Browser validation diagnostic: " +
              JSON.stringify({
                schemaVersion: DIAGNOSTICS_SCHEMA,
                stage: "Browser",
                status: "failed",
                failureClassification: diagnostics.failureClassification,
                failedCheckId: diagnostics.failedCheckId,
                errorCategories: [ERROR_CATEGORIES.EVIDENCE_GENERATION_FAILED],
                redaction: {
                  credentialValuesIncluded: false,
                  rawExceptionExcluded: true,
                  bounded: true,
                },
              }) + "\n",
          );
        } catch {}
        return;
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
            JSON.stringify(buildDiagnosticsDocument({
              status: "failed",
              failureClassification: failure.classification,
              failedCheckId: failure.checkId,
              journeyPhase: failure.context?.journeyPhase || "initialization",
              installedRevision: metadata.installedRevision,
              errorCategories: failure.errorCategories,
              timeoutCategory: failure.context?.timeoutCategory ||
                TIMEOUT_CATEGORIES.NONE,
              validatorExitCode: 1,
              browserExecutableSupplied: Boolean(metadata.browserExecutableName),
              browserExecutableName: metadata.browserExecutableName,
            })) + "\n",
        );
      } catch {}
    }
  };

  function handleEvent(method, params) {
    if (method === "Network.requestWillBeSent") {
      const request = params.request || {};
      if (baseUrl && params.type === "Fetch" && request.method === "POST" &&
          request.url === baseUrl + "/api/v1/iam/operations") {
        mutationRequestId = params.requestId;
        mutationObservation = {
          attempted: true, completed: false, status: null, failed: false,
        };
      }
      if (params.type === "Document") {
        if (!activeNavigation) return;
        if (mainFrameId && params.frameId && params.frameId !== mainFrameId) return;
        activeNavigation.requestId = params.requestId;
        if (params.redirectResponse) {
          activeNavigation.redirected = true;
          activeNavigation.redirectStatus = params.redirectResponse.status;
        }
      } else if (ASSET_TYPES.has(params.type) && params.requestId) {
        assetRequestIds.add(params.requestId);
      }
      return;
    }
    if (method === "Network.responseReceived") {
      const response = params.response || {};
      if (mutationRequestId && params.requestId === mutationRequestId) {
        mutationObservation = {
          ...mutationObservation,
          completed: true,
          status: Number.isInteger(response.status) ? response.status : null,
        };
      }
      if (params.type === "Document") {
        if (!activeNavigation) return;
        if (mainFrameId && params.frameId && params.frameId !== mainFrameId) return;
        if (activeNavigation.requestId &&
            params.requestId !== activeNavigation.requestId) return;
        activeNavigation.requestId = params.requestId;
        activeNavigation.response = {
          status: Number.isInteger(response.status) ? response.status : null,
          mimeType: typeof response.mimeType === "string" ? response.mimeType : "",
          url: typeof response.url === "string" ? response.url : "",
        };
      } else if (ASSET_TYPES.has(params.type) && params.requestId) {
        assetRequestIds.add(params.requestId);
        if (Number.isInteger(response.status) && response.status >= 400) {
          failedAssetIds.add(params.requestId);
        }
      }
      return;
    }
    if (method === "Network.loadingFailed") {
      if (mutationRequestId && params.requestId === mutationRequestId) {
        mutationObservation = { ...mutationObservation, failed: true };
      }
      if (params.requestId && activeNavigation &&
          params.requestId === activeNavigation.requestId) {
        activeNavigation.failed = true;
      } else if (params.requestId && assetRequestIds.has(params.requestId) &&
          params.type && ASSET_TYPES.has(params.type)) {
        failedAssetIds.add(params.requestId);
      }
      return;
    }
    if (method === "Runtime.exceptionThrown") {
      exceptionCount = Math.min(exceptionCount + 1, 999);
    }
  }

  async function connect() {
    let port = null;
    const launchDeadline = Date.now() + BROWSER_LAUNCH_TIMEOUT_MS;
    while (Date.now() < launchDeadline && !port) {
      if (spawnError) {
        throw new BrowserValidationError(
          CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
          "browser.spawn",
          safeMessage(CLASSIFICATIONS.BROWSER_LAUNCH_FAILED),
          { errorCategories: [ERROR_CATEGORIES.BROWSER_LAUNCH] },
        );
      }
      if (browserExited) {
        throw new BrowserValidationError(
          CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
          "browser.early-exit",
          safeMessage(CLASSIFICATIONS.BROWSER_LAUNCH_FAILED),
          { errorCategories: [ERROR_CATEGORIES.BROWSER_LAUNCH] },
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
        { errorCategories: [ERROR_CATEGORIES.BROWSER_LAUNCH] },
      );
    }
    let target;
    const targetDeadline = Date.now() + BROWSER_TARGET_TIMEOUT_MS;
    while (Date.now() < targetDeadline && !target) {
      try {
        const response = await fetch(`http://127.0.0.1:${port}/json/list`);
        if (response.ok) {
          const list = await response.json();
          target = list.find(item => item.type === "page" &&
            item.webSocketDebuggerUrl);
        }
      } catch {}
      if (!target) await delay(100);
    }
    if (!target) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
        "browser.page-target",
        safeMessage(CLASSIFICATIONS.BROWSER_LAUNCH_FAILED),
        { errorCategories: [ERROR_CATEGORIES.BROWSER_LAUNCH] },
      );
    }
    socket = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
      let settled = false;
      const timer = setTimeout(() => {
        if (settled) return;
        settled = true;
        reject(new BrowserValidationError(
          CLASSIFICATIONS.BROWSER_CDP_FAILED,
          "browser.cdp-connect-timeout",
          safeMessage(CLASSIFICATIONS.BROWSER_CDP_FAILED),
          { errorCategories: [ERROR_CATEGORIES.CDP_CONNECTION] },
        ));
      }, CDP_CONNECT_TIMEOUT_MS);
      const finish = (fn, value) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        fn(value);
      };
      socket.addEventListener("open", () => finish(resolve), { once: true });
      socket.addEventListener(
        "error",
        () => finish(reject, new BrowserValidationError(
          CLASSIFICATIONS.BROWSER_CDP_FAILED,
          "browser.cdp-connect",
          safeMessage(CLASSIFICATIONS.BROWSER_CDP_FAILED),
          { errorCategories: [ERROR_CATEGORIES.CDP_CONNECTION] },
        )),
        { once: true },
      );
    });
    socket.addEventListener("message", event => {
      let message;
      try { message = JSON.parse(String(event.data)); } catch { return; }
      if (message.id) {
        const entry = waiting.get(message.id);
        if (!entry) return;
        waiting.delete(message.id);
        if (message.error) entry.reject(new BrowserValidationError(
          CLASSIFICATIONS.BROWSER_CDP_FAILED,
          "browser.cdp-command",
          safeMessage(CLASSIFICATIONS.BROWSER_CDP_FAILED),
          { errorCategories: [ERROR_CATEGORIES.CDP_CONNECTION] },
        ));
        else entry.resolve(message.result);
        return;
      }
      if (typeof message.method === "string") {
        handleEvent(message.method, message.params || {});
      }
    });
    await send("Page.enable");
    await send("Runtime.enable");
    await send("Network.enable");
    try {
      const frameTree = await send("Page.getFrameTree");
      mainFrameId = frameTree?.frameTree?.frame?.id || null;
    } catch {
      mainFrameId = null;
    }
  }

  function send(method, params = {}) {
    return new Promise((resolve, reject) => {
      if (!socket) {
        reject(new BrowserValidationError(
          CLASSIFICATIONS.BROWSER_CDP_FAILED,
          "browser.cdp-disconnected",
          safeMessage(CLASSIFICATIONS.BROWSER_CDP_FAILED),
          { errorCategories: [ERROR_CATEGORIES.CDP_CONNECTION] },
        ));
        return;
      }
      const id = nextId++;
      waiting.set(id, { resolve, reject });
      try {
        socket.send(JSON.stringify({ id, method, params }));
      } catch {
        waiting.delete(id);
        reject(new BrowserValidationError(
          CLASSIFICATIONS.BROWSER_CDP_FAILED,
          "browser.cdp-send",
          safeMessage(CLASSIFICATIONS.BROWSER_CDP_FAILED),
          { errorCategories: [ERROR_CATEGORIES.CDP_CONNECTION] },
        ));
      }
    });
  }

  async function evaluate(expression) {
    const result = await send("Runtime.evaluate", {
      expression, returnByValue: true, awaitPromise: true,
    });
    if (result.exceptionDetails) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.BROWSER_CDP_FAILED,
        "browser.evaluate",
        safeMessage(CLASSIFICATIONS.BROWSER_CDP_FAILED),
        { errorCategories: [ERROR_CATEGORIES.CDP_CONNECTION] },
      );
    }
    return result.result?.value;
  }

  const snapshotExpression = `(() => {
    const q = selector => document.querySelector(selector);
    const root = q('#root');
    const boot = q('#root .nexus-boot');
    const dialog = q('[role="dialog"]');
    const dialogForm = dialog ? dialog.querySelector('form') : null;
    const directInputs = dialogForm
      ? Array.from(dialogForm.querySelectorAll(':scope > label > input'))
      : [];
    const nonPasswordInputs = directInputs.filter(node => node.type !== 'password');
    const dialogPassword = dialogForm
      ? dialogForm.querySelector('input[type="password"]') : null;
    const dialogSubmit = dialogForm
      ? dialogForm.querySelector('button[type="submit"]') : null;
    const createButton = Array.from(document.querySelectorAll('button')).find(node => {
      const text = node.textContent || '';
      return text.includes('Create platform identity') || text.includes('ایجاد هویت پلتفرم');
    });
    const table = q('main#main-content table[aria-label]');
    const loginUsername = q('input[name="username"]');
    const loginPassword = q('input[name="password"]');
    const loginSubmit = q('form button[type="submit"]');
    const groups = document.querySelectorAll('[data-nexus-sidebar] [data-nav-group]').length;
    const entries = document.querySelectorAll('[data-nexus-sidebar] a[data-availability]').length;
    const alerts = Array.from(document.querySelectorAll('[role="alert"]'))
      .map(node => node.textContent || '');
    let pageAlertKind = 'none';
    if (alerts.some(text => text.includes('Request validation failed'))) {
      pageAlertKind = 'request_invalid';
    } else if (alerts.some(text => text.includes('Unavailable or forbidden'))) {
      pageAlertKind = 'forbidden';
    } else if (alerts.some(text => text.includes('Backend unavailable'))) {
      pageAlertKind = 'backend_unavailable';
    } else if (alerts.some(text => text.includes('Revision conflict'))) {
      pageAlertKind = 'conflict';
    } else if (alerts.some(text => text.includes('Outcome uncertain'))) {
      pageAlertKind = 'uncertain';
    } else if (alerts.some(text => text.includes('Recovery storage unavailable'))) {
      pageAlertKind = 'recovery_unavailable';
    } else if (alerts.length) {
      pageAlertKind = 'other';
    }
    return {
      readyState: document.readyState,
      pathname: location.pathname,
      contentType: document.contentType,
      formPresent: !!q('form'),
      rootRendered: !!root && root.children.length > 0 && !boot,
      loginReady: Boolean(
        loginUsername && loginPassword && loginSubmit &&
        !loginUsername.disabled && !loginPassword.disabled && !loginSubmit.disabled
      ),
      loginAlertPresent: Boolean(q('[role="alert"]')),
      pageAlertKind,
      dialogPresent: !!dialog,
      dialogFormPresent: !!dialogForm,
      createButtonPresent: !!createButton,
      createButtonDisabled: !!createButton && createButton.disabled,
      selectorPresence: {
        'login.form': !!q('form'),
        'login.username': !!loginUsername,
        'login.password': !!loginPassword,
        'login.submit': !!loginSubmit,
        'users.heading': !!q('main#main-content h1'),
        'users.iamSectionsNav': !!q('main#main-content section > nav'),
        'users.directoryTable': !!table,
        'users.createControl': !!createButton,
        'users.dialog': !!dialog,
        'users.dialogPrincipalInput': !!nonPasswordInputs[0],
        'users.dialogDisplayNameInput': !!nonPasswordInputs[1],
        'users.dialogPasswordInput': !!dialogPassword,
        'users.dialogSubmit': !!dialogSubmit,
        'shell.sidebar': !!q('[data-nexus-sidebar]'),
        'shell.sixGroups': groups === 6,
        'shell.twentyThreeEntries': entries === 23,
        'health.heading': !!q('main#main-content h1')
      }
    };
  })()`;

  async function safeSnapshot() {
    try {
      const value = await evaluate(snapshotExpression);
      if (value && typeof value === "object") {
        if (typeof value.pageAlertKind === "string") {
          lastPageAlertKind = value.pageAlertKind;
        }
        return value;
      }
      return null;
    } catch {
      return null;
    }
  }

  async function makeFailure(classification, checkId, options = {}) {
    const snapshot = options.snapshot || await safeSnapshot();
    const context = {
      journeyPhase: options.journeyPhase || currentPhase,
      expectedRoute: options.expectedRoute ?? lastNavigationInfo.expectedRoute,
      observedRoute: options.observedRoute ??
        (snapshot?.pathname ? classifyRoutePath(snapshot.pathname)
          : lastNavigationInfo.observedRoute),
      httpStatus: options.httpStatus ?? lastNavigationInfo.httpStatus,
      contentTypeClass: options.contentTypeClass ??
        lastNavigationInfo.contentTypeClass,
      documentReadiness: options.documentReadiness ??
        (snapshot?.readyState || lastNavigationInfo.documentReadiness),
      expectedSelectorIds: options.expectedSelectorIds || [],
      selectorPresence: options.selectorPresence || snapshot?.selectorPresence || {},
      failedAssetCount: failedAssetCount(),
      javascriptErrorCount: javascriptErrorCount(),
      errorCategories: options.errorCategories ||
        [ERROR_CATEGORIES.JOURNEY_ASSERTION_FAILED],
      timeoutCategory: options.timeoutCategory || TIMEOUT_CATEGORIES.NONE,
      elapsedMs: elapsedMs(),
      interactionState: {
        apiMutationAttempted: mutationObservation.attempted,
        apiMutationCompleted: mutationObservation.completed,
        apiMutationStatus: mutationObservation.status,
        apiMutationFailed: mutationObservation.failed,
        pageAlertKind: snapshot?.pageAlertKind || lastPageAlertKind,
      },
    };
    return new BrowserValidationError(
      classification,
      checkId,
      safeMessage(classification),
      context,
    );
  }

  async function waitForCondition(expression, timeoutMs) {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      try {
        if (await evaluate(expression)) return true;
      } catch {}
      await delay(100);
    }
    return false;
  }

  async function navigate(path, checkId) {
    currentPhase = "navigation";
    const expectedRoute = classifyRoutePath(path);
    const nav = {
      requestId: null,
      response: null,
      failed: false,
      redirected: false,
      timeoutCategory: TIMEOUT_CATEGORIES.NONE,
    };
    activeNavigation = nav;
    failedAssetIds.clear();
    assetRequestIds.clear();
    exceptionCount = 0;
    lastNavigationInfo.expectedRoute = expectedRoute;
    lastNavigationInfo.observedRoute = null;
    lastNavigationInfo.httpStatus = null;
    lastNavigationInfo.contentTypeClass = null;
    lastNavigationInfo.documentReadiness = "unknown";
    lastNavigationInfo.timeoutCategory = TIMEOUT_CATEGORIES.NONE;
    let navResult;
    try {
      navResult = await send("Page.navigate", { url: baseUrl + path });
    } catch (error) {
      if (error instanceof BrowserValidationError) throw error;
      throw await makeFailure(
        CLASSIFICATIONS.NAVIGATION_FAILED,
        checkId + ".navigation",
        {
          journeyPhase: "navigation",
          expectedRoute,
          errorCategories: [ERROR_CATEGORIES.NAVIGATION_ERROR],
          timeoutCategory: TIMEOUT_CATEGORIES.NAVIGATION,
          expectedSelectorIds: [],
        },
      );
    }
    if (navResult && typeof navResult.frameId === "string" && !mainFrameId) {
      mainFrameId = navResult.frameId;
    }
    if (navResult && typeof navResult.errorText === "string" &&
        navResult.errorText.length > 0) {
      throw await makeFailure(
        CLASSIFICATIONS.NAVIGATION_FAILED,
        checkId + ".navigation",
        {
          journeyPhase: "navigation",
          expectedRoute,
          errorCategories: [ERROR_CATEGORIES.NAVIGATION_ERROR],
          timeoutCategory: TIMEOUT_CATEGORIES.NAVIGATION,
          expectedSelectorIds: [],
        },
      );
    }
    const deadline = Date.now() + NAVIGATION_TIMEOUT_MS;
    let snapshot = null;
    let readyState = "unknown";
    while (Date.now() < deadline) {
      snapshot = await safeSnapshot();
      readyState = snapshot?.readyState || "unknown";
      if (readyState === "complete" && (nav.response || nav.failed)) break;
      await delay(100);
    }
    const timedOut = !(readyState === "complete" && (nav.response || nav.failed));
    const observedRoute = classifyRoutePath(snapshot?.pathname || "");
    const mimeType = nav.response?.mimeType ||
      (typeof snapshot?.contentType === "string" ? snapshot.contentType : "");
    const diagnosis = classifyNavigationResult({
      status: nav.response?.status ?? null,
      mimeType,
      expectedRoute,
      observedRoute,
      readyState,
      navigationError: nav.failed && !nav.response,
      timedOut,
      redirected: nav.redirected,
    });
    lastNavigationInfo.expectedRoute = expectedRoute;
    lastNavigationInfo.observedRoute = observedRoute;
    lastNavigationInfo.httpStatus = diagnosis.httpStatus;
    lastNavigationInfo.contentTypeClass = diagnosis.contentTypeClass;
    lastNavigationInfo.documentReadiness = diagnosis.documentReadiness;
    lastNavigationInfo.timeoutCategory = diagnosis.timeoutCategory;
    if (diagnosis.classification) {
      throw await makeFailure(
        diagnosis.classification,
        diagnosis.checkId || checkId + ".navigation",
        {
          journeyPhase: "navigation",
          expectedRoute,
          observedRoute,
          httpStatus: diagnosis.httpStatus,
          contentTypeClass: diagnosis.contentTypeClass,
          documentReadiness: diagnosis.documentReadiness,
          errorCategories: diagnosis.errorCategories,
          timeoutCategory: diagnosis.timeoutCategory,
          expectedSelectorIds: [],
          snapshot,
        },
      );
    }
    activeNavigation = null;
    return { diagnosis, snapshot };
  }

  async function check(name, expression, expectedSelectors = []) {
    const value = await evaluate(expression);
    if (value !== true) {
      throw await makeFailure(
        CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
        "journey." + name,
        {
          journeyPhase: "journey." + name,
          errorCategories: [ERROR_CATEGORIES.JOURNEY_ASSERTION_FAILED],
          expectedSelectorIds: expectedSelectors,
        },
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
        { errorCategories: [ERROR_CATEGORIES.EVIDENCE_GENERATION_FAILED] },
      );
    }
    if (!outputStat.isDirectory()) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED,
        "evidence.output-directory",
        safeMessage(CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED),
        { errorCategories: [ERROR_CATEGORIES.EVIDENCE_GENERATION_FAILED] },
      );
    }
    output = outputArg;
    const browserPath = arg("--browser");
    baseUrl = arg("--base-url").replace(/\/$/, "");
    if (!/^http:\/\/127\.0\.0\.1:\d{1,5}$/.test(baseUrl)) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.UNEXPECTED_FAILURE,
        "arguments.base-url",
        "Numeric loopback base URL required",
        { errorCategories: [ERROR_CATEGORIES.UNEXPECTED_FAILURE] },
      );
    }
    const accountId = arg("--account");
    if (!/^[a-z][a-z0-9._-]{0,127}$/.test(accountId)) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.UNEXPECTED_FAILURE,
        "arguments.account",
        "Valid account ID required",
        { errorCategories: [ERROR_CATEGORIES.UNEXPECTED_FAILURE] },
      );
    }
    const runId = arg("--run-id");
    if (!/^nexus-val-[a-f0-9]{32}$/.test(runId)) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.UNEXPECTED_FAILURE,
        "arguments.run-id",
        "Valid validation run ID required",
        { errorCategories: [ERROR_CATEGORIES.UNEXPECTED_FAILURE] },
      );
    }
    const candidateSha256 = arg("--candidate-sha256");
    if (!/^[a-f0-9]{64}$/.test(candidateSha256)) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.UNEXPECTED_FAILURE,
        "arguments.candidate",
        "Valid candidate SHA-256 required",
        { errorCategories: [ERROR_CATEGORIES.UNEXPECTED_FAILURE] },
      );
    }
    const installedRevision = arg("--installed-revision", false) ||
      INSTALLED_REVISION;
    if (!/^acc01_\d{3}$/.test(installedRevision)) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.UNEXPECTED_FAILURE,
        "arguments.installed-revision",
        "Valid installed revision required",
        { errorCategories: [ERROR_CATEGORIES.UNEXPECTED_FAILURE] },
      );
    }
    if (!process.argv.includes("--owner-run")) {
      throw new BrowserValidationError(
        CLASSIFICATIONS.UNEXPECTED_FAILURE,
        "arguments.owner-run",
        "OwnerRun required",
        { errorCategories: [ERROR_CATEGORIES.UNEXPECTED_FAILURE] },
      );
    }
    metadata = {
      runId,
      candidateSha256,
      installedRevision,
      browserExecutableName: safeBrowserName(browserPath),
    };

    let password;
    currentPhase = "input";
    try {
      password = await readBrowserPassword(process.stdin, {
        timeoutMs: INPUT_TIMEOUT_MS,
      });
    } catch (error) {
      if (error instanceof BrowserInputError &&
          error.checkId === "input.timeout") {
        error.checkId = "input.timeout";
      }
      throw error;
    }

    try {
      profile = mkdtempSync(join(tmpdir(), "iam-p01-browser-"));
      browser = spawn(browserPath, [
        "--headless=new", "--remote-debugging-port=0",
        `--user-data-dir=${profile}`, "--window-size=1440,900",
        "--no-first-run", "--no-default-browser-check",
        "--disable-background-networking", "--disable-extensions",
        "--disable-sync", "--metrics-recording-only", "about:blank",
      ], { stdio: ["ignore", "ignore", "pipe"] });
    } catch {
      throw new BrowserValidationError(
        CLASSIFICATIONS.BROWSER_LAUNCH_FAILED,
        "browser.spawn",
        safeMessage(CLASSIFICATIONS.BROWSER_LAUNCH_FAILED),
        { errorCategories: [ERROR_CATEGORIES.BROWSER_LAUNCH] },
      );
    }
    browser.once("error", () => { spawnError = true; });
    browser.once("exit", code => {
      browserExited = true;
      browserExitCode = Number.isInteger(code) ? code : null;
    });

    currentPhase = "browser.connect";
    try {
      await connect();
    } catch (error) {
      if (error instanceof BrowserValidationError) throw error;
      throw await makeFailure(
        CLASSIFICATIONS.BROWSER_CDP_FAILED,
        "browser.cdp-connect",
        {
          journeyPhase: "browser.connect",
          errorCategories: [ERROR_CATEGORIES.CDP_CONNECTION],
        },
      );
    }

    currentPhase = "login.navigation";
    await navigate("/login", "journey.login-form");
    currentPhase = "login.form";
    const loginReadyExpression = `(() => {
      const username = document.querySelector('input[name="username"]');
      const password = document.querySelector('input[name="password"]');
      const form = document.querySelector('form');
      const submit = form ? form.querySelector('button[type="submit"]') : null;
      return Boolean(
        username && password && submit &&
        !username.disabled && !password.disabled && !submit.disabled
      );
    })()`;
    const loginReady = await waitForCondition(
      loginReadyExpression, LOGIN_FORM_TIMEOUT_MS,
    );
    if (!loginReady) {
      const snapshot = await safeSnapshot();
      const diagnosis = classifyLoginFormResult({
        selectorPresence: snapshot?.selectorPresence || {},
        loginReady: false,
        formPresent: snapshot?.formPresent,
        rootRendered: snapshot?.rootRendered,
        failedAssetCount: failedAssetCount(),
        javascriptErrorCount: javascriptErrorCount(),
      });
      throw await makeFailure(
        diagnosis.classification,
        diagnosis.checkId,
        {
          journeyPhase: "login.form",
          expectedRoute: "/login",
          observedRoute: snapshot?.pathname
            ? classifyRoutePath(snapshot.pathname)
            : lastNavigationInfo.observedRoute,
          contentClass: lastNavigationInfo.contentTypeClass,
          contentTypeClass: lastNavigationInfo.contentTypeClass,
          documentReadiness: snapshot?.readyState ||
            lastNavigationInfo.documentReadiness,
          expectedSelectorIds: [
            "login.form", "login.username", "login.password", "login.submit",
          ],
          selectorPresence: snapshot?.selectorPresence || {},
          errorCategories: diagnosis.errorCategories,
          timeoutCategory: TIMEOUT_CATEGORIES.LOGIN_FORM,
          snapshot,
        },
      );
    }

    currentPhase = "auth.submit";
    const filledLogin = await evaluate(`(() => {
      const setter = Object.getOwnPropertyDescriptor(
        HTMLInputElement.prototype, 'value'
      ).set;
      const username = document.querySelector('input[name="username"]');
      const password = document.querySelector('input[name="password"]');
      if (!username || !password) return false;
      setter.call(username, ${JSON.stringify(accountId)});
      username.dispatchEvent(new Event('input', { bubbles: true }));
      setter.call(password, ${JSON.stringify(password)});
      password.dispatchEvent(new Event('input', { bubbles: true }));
      return true;
    })()`);
    if (filledLogin !== true) {
      throw await makeFailure(
        CLASSIFICATIONS.LOGIN_FORM_SELECTOR_MISMATCH,
        "journey.login-form.selector",
        {
          journeyPhase: "auth.submit",
          expectedRoute: "/login",
          expectedSelectorIds: ["login.username", "login.password"],
          errorCategories: [ERROR_CATEGORIES.SELECTOR_MISMATCH],
          timeoutCategory: TIMEOUT_CATEGORIES.NONE,
        },
      );
    }
    await evaluate(
      `new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true))))`,
    );
    const submittedLogin = await evaluate(`(() => {
      const form = document.querySelector('form');
      const submit = form ? form.querySelector('button[type="submit"]') : null;
      if (!form || !submit || submit.disabled || !form.reportValidity()) return false;
      submit.click();
      return true;
    })()`);
    if (submittedLogin !== true) {
      throw await makeFailure(
        CLASSIFICATIONS.AUTHENTICATION_FAILED,
        "auth.submit",
        {
          journeyPhase: "auth.submit",
          expectedRoute: "/login",
          expectedSelectorIds: ["login.username", "login.password", "login.submit"],
          errorCategories: [authErrorCategory("auth.submit")],
          timeoutCategory: TIMEOUT_CATEGORIES.NONE,
        },
      );
    }
    currentPhase = "auth.login";
    const authenticated = await waitForCondition(
      `location.pathname !== '/login' && Boolean(document.querySelector('h1'))`,
      AUTH_TIMEOUT_MS,
    );
    if (!authenticated) {
      const snapshot = await safeSnapshot();
      throw await makeFailure(
        CLASSIFICATIONS.AUTHENTICATION_FAILED,
        "auth.login",
        {
          journeyPhase: "auth.login",
          expectedRoute: "/system-health",
          expectedSelectorIds: ["users.heading"],
          selectorPresence: snapshot?.selectorPresence || {},
          errorCategories: [
            snapshot?.loginAlertPresent
              ? ERROR_CATEGORIES.AUTHENTICATION_REJECTED
              : ERROR_CATEGORIES.JOURNEY_ASSERTION_FAILED,
          ],
          timeoutCategory: TIMEOUT_CATEGORIES.AUTHENTICATION,
          snapshot,
        },
      );
    }
    checks.push("login");

    currentPhase = "users.navigation";
    await navigate("/users", "journey.users");
    currentPhase = "journey.users";
    const usersHeadingReady = await waitForCondition(
      `Boolean(document.querySelector('main#main-content h1'))`,
      JOURNEY_TIMEOUT_MS,
    );
    if (!usersHeadingReady) {
      throw await makeFailure(
        CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
        "journey.users",
        {
          journeyPhase: "journey.users",
          expectedRoute: "/users",
          expectedSelectorIds: ["users.heading"],
          errorCategories: [ERROR_CATEGORIES.JOURNEY_ASSERTION_FAILED],
          timeoutCategory: TIMEOUT_CATEGORIES.JOURNEY,
        },
      );
    }
    await check(
      "users-heading",
      `document.querySelector('main#main-content h1')?.textContent?.includes('Users & Roles') || document.querySelector('main#main-content h1')?.textContent?.includes('کاربران و نقش‌ها')`,
      ["users.heading"],
    );
    await check(
      "seven-sections",
      `document.querySelectorAll('main#main-content section > nav button').length === 7`,
      ["users.iamSectionsNav"],
    );
    const directoryReady = await waitForCondition(
      `(() => {
        const table = document.querySelector('main#main-content table[aria-label]');
        const alert = document.querySelector('main#main-content [role="alert"]');
        const status = document.querySelector('main#main-content [role="status"]');
        return Boolean((table && !table.hasAttribute('aria-busy')) || alert || status);
      })()`,
      JOURNEY_TIMEOUT_MS,
    );
    if (!directoryReady) {
      throw await makeFailure(
        CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
        "journey.platform-directory-state",
        {
          journeyPhase: "journey.platform-directory-state",
          expectedRoute: "/users",
          expectedSelectorIds: ["users.directoryTable"],
          errorCategories: [ERROR_CATEGORIES.JOURNEY_ASSERTION_FAILED],
          timeoutCategory: TIMEOUT_CATEGORIES.JOURNEY,
        },
      );
    }
    await check(
      "platform-directory-state-or-denied-honest",
      `Boolean(document.querySelector('main#main-content [role="alert"]') || document.querySelector('main#main-content table[aria-label]') || document.querySelector('main#main-content [role="status"]'))`,
      ["users.directoryTable"],
    );

    currentPhase = "journey.create-user";
    const createdUser = `browser${Date.now()}`;
    const opened = await evaluate(`(() => {
      const button = Array.from(document.querySelectorAll('button')).find(node =>
        node.textContent?.includes('Create platform identity') ||
        node.textContent?.includes('ایجاد هویت پلتفرم'));
      if (!button || button.disabled) return false;
      button.click();
      return true;
    })()`);
    if (opened) {
      const dialogReady = await waitForCondition(
        `Boolean(document.querySelector('[role="dialog"] form'))`,
        JOURNEY_TIMEOUT_MS,
      );
      if (!dialogReady) {
        throw await makeFailure(
          CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
          "journey.create-user-dialog",
          {
            journeyPhase: "journey.create-user-dialog",
            expectedRoute: "/users",
            expectedSelectorIds: [
              "users.dialog", "users.dialogPrincipalInput",
              "users.dialogDisplayNameInput", "users.dialogPasswordInput",
              "users.dialogSubmit",
            ],
            errorCategories: [ERROR_CATEGORIES.JOURNEY_ASSERTION_FAILED],
            timeoutCategory: TIMEOUT_CATEGORIES.JOURNEY,
          },
        );
      }
      const filledCreate = await evaluate(`(() => {
        const dialog = document.querySelector('[role="dialog"]');
        const form = dialog ? dialog.querySelector('form') : null;
        if (!form) return false;
        const setter = Object.getOwnPropertyDescriptor(
          HTMLInputElement.prototype, 'value'
        ).set;
        const set = (node, value) => {
          if (!node) return false;
          setter.call(node, value);
          node.dispatchEvent(new Event('input', { bubbles: true }));
          return true;
        };
        const direct = Array.from(
          form.querySelectorAll(':scope > label > input')
        ).filter(node => node.type !== 'password');
        const password = form.querySelector('input[type="password"]');
        return set(direct[0], ${JSON.stringify(createdUser)}) &&
          set(direct[1], "Browser Validation Person") &&
          set(password, "validation-password-long-enough");
      })()`);
      if (filledCreate !== true) {
        throw await makeFailure(
          CLASSIFICATIONS.LOGIN_FORM_SELECTOR_MISMATCH,
          "journey.create-user-form.selector",
          {
            journeyPhase: "journey.create-user-form",
            expectedRoute: "/users",
            expectedSelectorIds: [
              "users.dialogPrincipalInput", "users.dialogDisplayNameInput",
              "users.dialogPasswordInput", "users.dialogSubmit",
            ],
            errorCategories: [ERROR_CATEGORIES.SELECTOR_MISMATCH],
            timeoutCategory: TIMEOUT_CATEGORIES.NONE,
          },
        );
      }
      await evaluate(
        `new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true))))`,
      );
      mutationRequestId = null;
      mutationObservation = {
        attempted: false, completed: false, status: null, failed: false,
      };
      lastPageAlertKind = "none";
      const submittedCreate = await evaluate(`(() => {
        const dialog = document.querySelector('[role="dialog"]');
        const form = dialog ? dialog.querySelector('form') : null;
        const submit = form ? form.querySelector('button[type="submit"]') : null;
        if (!form || !submit || submit.disabled || !form.reportValidity()) return false;
        submit.click();
        return true;
      })()`);
      if (submittedCreate !== true) {
        throw await makeFailure(
          CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
          "journey.create-user-submit",
          {
            journeyPhase: "journey.create-user-submit",
            expectedRoute: "/users",
            expectedSelectorIds: ["users.dialogSubmit"],
            errorCategories: [ERROR_CATEGORIES.JOURNEY_ASSERTION_FAILED],
            timeoutCategory: TIMEOUT_CATEGORIES.NONE,
          },
        );
      }
      const receiptReady = await waitForCondition(
        `(() => {
          if (document.querySelector('[role="dialog"]')) return false;
          const body = document.body.textContent || '';
          const statuses = Array.from(
            document.querySelectorAll('main#main-content [role="status"]')
          ).map(node => node.textContent || '');
          return body.includes(${JSON.stringify(createdUser)}) ||
            statuses.some(text =>
              text.includes('Committed operation') ||
              text.includes('عملیات ثبت‌شده')) ||
            body.includes('Committed operation') ||
            body.includes('عملیات ثبت‌شده');
        })()`,
        JOURNEY_TIMEOUT_MS,
      );
      if (!receiptReady) {
        throw await makeFailure(
          CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
          "journey.create-user-dialog-receipt",
          {
            journeyPhase: "journey.create-user-dialog-receipt",
            expectedRoute: "/users",
            expectedSelectorIds: ["users.dialog"],
            errorCategories: [ERROR_CATEGORIES.JOURNEY_ASSERTION_FAILED],
            timeoutCategory: TIMEOUT_CATEGORIES.JOURNEY,
          },
        );
      }
      checks.push("create-user-dialog-receipt");
    } else {
      // Honest denied/forbidden UI is a valid state for a general journey; the
      // targeted fixture expects the authorized creation branch and its runner
      // rejects any non-matching completed inventory.
      checks.push("create-user-control-unavailable-in-scope");
    }

    currentPhase = "journey.reload";
    try {
      await send("Page.reload");
    } catch (error) {
      if (error instanceof BrowserValidationError) throw error;
      throw await makeFailure(
        CLASSIFICATIONS.NAVIGATION_FAILED,
        "journey.reload.navigation",
        {
          journeyPhase: "journey.reload",
          expectedRoute: "/users",
          errorCategories: [ERROR_CATEGORIES.NAVIGATION_ERROR],
          timeoutCategory: TIMEOUT_CATEGORIES.NAVIGATION,
        },
      );
    }
    const reloadReady = await waitForCondition(
      `(() => {
        if (!document.querySelector('main#main-content h1')) return false;
        const table = document.querySelector('main#main-content table[aria-label]');
        return Boolean(
          (table && !table.hasAttribute('aria-busy')) ||
          document.querySelector('main#main-content [role="alert"]')
        );
      })()`,
      JOURNEY_TIMEOUT_MS,
    );
    if (!reloadReady) {
      throw await makeFailure(
        CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
        "journey.reload-stable-initialization",
        {
          journeyPhase: "journey.reload",
          expectedRoute: "/users",
          expectedSelectorIds: ["users.heading", "users.directoryTable"],
          errorCategories: [ERROR_CATEGORIES.JOURNEY_ASSERTION_FAILED],
          timeoutCategory: TIMEOUT_CATEGORIES.JOURNEY,
        },
      );
    }
    checks.push("reload-stable-initialization");

    currentPhase = "journey.system-health";
    await navigate("/system-health", "journey.system-health");
    const shellReadyExpression = `(() => {
      const groups = document.querySelectorAll(
        '[data-nexus-sidebar] [data-nav-group]'
      ).length;
      const entries = document.querySelectorAll(
        '[data-nexus-sidebar] a[data-availability]'
      ).length;
      return groups === 6 && entries === 23 &&
        Boolean(document.querySelector('main#main-content h1'));
    })()`;
    const shellReady = await waitForCondition(
      shellReadyExpression, JOURNEY_TIMEOUT_MS,
    );
    if (!shellReady) {
      throw await makeFailure(
        CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED,
        "journey.system-health",
        {
          journeyPhase: "journey.system-health",
          expectedRoute: "/system-health",
          expectedSelectorIds: [
            "shell.sidebar", "shell.sixGroups", "shell.twentyThreeEntries",
            "health.heading",
          ],
          errorCategories: [ERROR_CATEGORIES.JOURNEY_ASSERTION_FAILED],
          timeoutCategory: TIMEOUT_CATEGORIES.JOURNEY,
        },
      );
    }
    await check(
      "shell-six-groups-twenty-three-entries",
      `document.querySelectorAll('[data-nexus-sidebar] [data-nav-group]').length === 6 && document.querySelectorAll('[data-nexus-sidebar] a[data-availability]').length === 23`,
      ["shell.sidebar", "shell.sixGroups", "shell.twentyThreeEntries"],
    );
    await check(
      "no-credential-marker-in-dom",
      `!document.documentElement.innerHTML.includes('eaag_controlled_session=') && !document.documentElement.innerHTML.includes('password')`,
      [],
    );

    const successSnapshot = await safeSnapshot();
    const successDiagnostics = buildDiagnosticsDocument(
      diagnosticInput({ status: "passed", failure: null }),
    );
    // Provide the final shell snapshot selector presence on success.
    const finalDiagnostics = buildDiagnosticsDocument({
      ...successDiagnostics,
      schemaVersion: successDiagnostics.schemaVersion,
      status: "passed",
      journeyPhase: "complete",
      expectedRoute: "/system-health",
      observedRoute: successSnapshot?.pathname
        ? classifyRoutePath(successSnapshot.pathname)
        : lastNavigationInfo.observedRoute,
      httpStatus: lastNavigationInfo.httpStatus,
      contentTypeClass: lastNavigationInfo.contentTypeClass,
      documentReadiness: successSnapshot?.readyState ||
        lastNavigationInfo.documentReadiness,
      expectedSelectorIds: [
        "shell.sidebar", "shell.sixGroups", "shell.twentyThreeEntries",
        "health.heading",
      ],
      selectorPresence: successSnapshot?.selectorPresence || {},
      failedAssetCount: failedAssetCount(),
      javascriptErrorCount: javascriptErrorCount(),
      errorCategories: [],
      elapsedMs: elapsedMs(),
      timeoutCategory: TIMEOUT_CATEGORIES.NONE,
      completedCheckIds: checks,
      validatorExitCode: 0,
      browserProcessExited: browserExited,
      browserProcessExitCode: browserExitCode,
    });
    const successJourney = {
      schemaVersion: JOURNEYS_SCHEMA,
      status: "passed",
      runId,
      candidateSha256,
      installedRevision,
      expectedChecks: EXPECTED_CHECK_IDS,
      checks,
      completedChecks: [...checks],
      journeyPredicates: journeyPredicates(checks),
      authenticationEvidence: {
        authenticatedShellReached: checks.includes("login"),
        sessionCredentialMarkerAbsent: checks.includes(
          "no-credential-marker-in-dom",
        ),
      },
      authorizationEvidence: {
        directoryStateOrHonestDenial: checks.includes(
          "platform-directory-state-or-denied-honest",
        ),
        platformIdentityCreationCommitted: checks.includes(
          "create-user-dialog-receipt",
        ),
      },
      browserExecutableSupplied: true,
      browserExecutableName: metadata.browserExecutableName,
      productionAllowed: false,
      acceptanceGranted: false,
    };
    try {
      writeEvidence("browser-journeys.json", successJourney);
      writeEvidence("browser-validation-diagnostics.json", finalDiagnostics);
    } catch (error) {
      try {
        writeEvidence("browser-journeys.json", {
          schemaVersion: JOURNEYS_SCHEMA,
          status: "failed",
          runId,
          candidateSha256,
          installedRevision,
          expectedChecks: EXPECTED_CHECK_IDS,
          checks,
          completedChecks: [...checks],
          failureClassification: CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED,
          failedCheckId: "evidence.write",
          errorCategories: [ERROR_CATEGORIES.EVIDENCE_GENERATION_FAILED],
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
  try {
    process.stderr.write(
      "Browser validation diagnostic: " +
        JSON.stringify({
          schemaVersion: DIAGNOSTICS_SCHEMA,
          stage: "Browser",
          status: "failed",
          failureClassification: CLASSIFICATIONS.PROCESS_INVOCATION_FAILED,
          failedCheckId: "validator.main",
          errorCategories: [ERROR_CATEGORIES.PROCESS_INVOCATION_FAILED],
          redaction: {
            credentialValuesIncluded: false,
            rawExceptionExcluded: true,
            bounded: true,
          },
        }) + "\n",
    );
  } catch {}
  process.exitCode = 1;
});
