// Closed Browser journey, selector and sanitized diagnostic contract for IAM P01.
// Pure data/helpers only; no credential or DOM content is accepted or emitted.
export const JOURNEYS_SCHEMA = "iam-p01-browser-validation-v1";
export const DIAGNOSTICS_SCHEMA = "iam-p01-browser-validation-diagnostics-v1";
export const INSTALLED_REVISION = "acc01_008";

export const EXPECTED_CHECK_IDS = Object.freeze([
  "login",
  "users-heading",
  "seven-sections",
  "platform-directory-state-or-denied-honest",
  "create-user-dialog-receipt",
  "reload-stable-initialization",
  "shell-six-groups-twenty-three-entries",
  "no-credential-marker-in-dom",
]);

export const SELECTOR_IDS = Object.freeze([
  "login.form",
  "login.username",
  "login.password",
  "login.submit",
  "users.heading",
  "users.iamSectionsNav",
  "users.directoryTable",
  "users.createControl",
  "users.dialog",
  "users.dialogPrincipalInput",
  "users.dialogDisplayNameInput",
  "users.dialogPasswordInput",
  "users.dialogSubmit",
  "shell.sidebar",
  "shell.sixGroups",
  "shell.twentyThreeEntries",
  "health.heading",
]);

export const CLASSIFICATIONS = Object.freeze({
  INPUT_UNAVAILABLE: "INPUT_UNAVAILABLE",
  INPUT_EOF: "INPUT_EOF",
  INPUT_INVALID: "INPUT_INVALID",
  INPUT_CANCELLED: "INPUT_CANCELLED",
  INPUT_ERROR: "INPUT_ERROR",
  PROCESS_INVOCATION_FAILED: "PROCESS_INVOCATION_FAILED",
  BROWSER_LAUNCH_FAILED: "BROWSER_LAUNCH_FAILED",
  BROWSER_CDP_FAILED: "BROWSER_CDP_FAILED",
  NAVIGATION_FAILED: "NAVIGATION_FAILED",
  HTTP_RESPONSE_FAILED: "HTTP_RESPONSE_FAILED",
  UNEXPECTED_CONTENT_TYPE: "UNEXPECTED_CONTENT_TYPE",
  UNEXPECTED_ROUTE_OR_REDIRECT: "UNEXPECTED_ROUTE_OR_REDIRECT",
  BACKEND_UNAVAILABLE: "BACKEND_UNAVAILABLE",
  FRONTEND_UNAVAILABLE: "FRONTEND_UNAVAILABLE",
  STATIC_ASSET_LOADING_FAILED: "STATIC_ASSET_LOADING_FAILED",
  JAVASCRIPT_INITIALIZATION_FAILED: "JAVASCRIPT_INITIALIZATION_FAILED",
  DOM_READINESS_TIMEOUT: "DOM_READINESS_TIMEOUT",
  LOGIN_FORM_MISSING: "LOGIN_FORM_MISSING",
  LOGIN_FORM_SELECTOR_MISMATCH: "LOGIN_FORM_SELECTOR_MISMATCH",
  AUTHENTICATION_FAILED: "AUTHENTICATION_FAILED",
  BROWSER_JOURNEY_ASSERTION_FAILED: "BROWSER_JOURNEY_ASSERTION_FAILED",
  EVIDENCE_GENERATION_FAILED: "EVIDENCE_GENERATION_FAILED",
  UNEXPECTED_FAILURE: "UNEXPECTED_FAILURE",
});
export const ALLOWED_CLASSIFICATIONS = new Set(Object.values(CLASSIFICATIONS));

export const ERROR_CATEGORIES = Object.freeze({
  BROWSER_LAUNCH: "browser_launch",
  CDP_CONNECTION: "cdp_connection",
  NAVIGATION_ERROR: "navigation_error",
  HTTP_4XX: "http_4xx",
  HTTP_5XX: "http_5xx",
  HTTP_STATUS_ERROR: "http_status_error",
  UNEXPECTED_CONTENT_TYPE: "unexpected_content_type",
  UNEXPECTED_ROUTE: "unexpected_route",
  REDIRECT: "redirect",
  BACKEND_UNAVAILABLE: "backend_unavailable",
  FRONTEND_UNAVAILABLE: "frontend_unavailable",
  SERVING_DIRECTORY_MISMATCH: "serving_directory_mismatch",
  SERVING_IDENTITY_MISMATCH: "serving_identity_mismatch",
  OWNERSHIP_BINDING_MISMATCH: "ownership_binding_mismatch",
  RUNTIME_STATE_MISMATCH: "runtime_state_mismatch",
  STATIC_ASSET_FAILED: "static_asset_failed",
  JAVASCRIPT_ERROR: "javascript_error",
  DOM_READINESS_TIMEOUT: "dom_readiness_timeout",
  SELECTOR_MISSING: "selector_missing",
  SELECTOR_MISMATCH: "selector_mismatch",
  AUTHENTICATION_REJECTED: "authentication_rejected",
  JOURNEY_ASSERTION_FAILED: "journey_assertion_failed",
  EVIDENCE_GENERATION_FAILED: "evidence_generation_failed",
  INPUT_UNAVAILABLE: "input_unavailable",
  INPUT_EOF: "input_eof",
  INPUT_INVALID: "input_invalid",
  INPUT_CANCELLED: "input_cancelled",
  INPUT_ERROR: "input_error",
  PROCESS_INVOCATION_FAILED: "process_invocation_failed",
  UNEXPECTED_FAILURE: "unexpected_failure",
});
export const ALLOWED_ERROR_CATEGORIES = new Set(Object.values(ERROR_CATEGORIES));

export const TIMEOUT_CATEGORIES = Object.freeze({
  NONE: "none",
  INPUT: "input_timeout",
  BROWSER_LAUNCH: "browser_launch_timeout",
  CDP: "cdp_timeout",
  NAVIGATION: "navigation_timeout",
  DOCUMENT_READINESS: "document_readiness_timeout",
  LOGIN_FORM: "login_form_timeout",
  AUTHENTICATION: "authentication_timeout",
  JOURNEY: "journey_timeout",
});
const ALLOWED_TIMEOUTS = new Set(Object.values(TIMEOUT_CATEGORIES));

const CONTENT_TYPE_CLASSES = new Set([
  "html", "json", "javascript", "css", "font", "image", "text", "other", "missing",
]);
const DOC_READINESS = new Set(["loading", "interactive", "complete", "unknown"]);
const ROUTE_CLASSES = new Set([
  "/login", "/users", "/system-health", "/overview", "/organizations", "/",
  "other", "off_origin", "invalid",
]);

export const SAFE_MESSAGES = Object.freeze({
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
  [CLASSIFICATIONS.BROWSER_CDP_FAILED]:
    "Browser CDP connection or command failed.",
  [CLASSIFICATIONS.NAVIGATION_FAILED]:
    "Browser navigation failed before a response was available.",
  [CLASSIFICATIONS.HTTP_RESPONSE_FAILED]:
    "Browser navigation received an unsuccessful HTTP response.",
  [CLASSIFICATIONS.UNEXPECTED_CONTENT_TYPE]:
    "Browser navigation received an unexpected content type.",
  [CLASSIFICATIONS.UNEXPECTED_ROUTE_OR_REDIRECT]:
    "Browser navigation reached an unexpected route or redirect.",
  [CLASSIFICATIONS.BACKEND_UNAVAILABLE]:
    "Backend readiness did not pass.",
  [CLASSIFICATIONS.FRONTEND_UNAVAILABLE]:
    "Frontend application did not become available.",
  [CLASSIFICATIONS.STATIC_ASSET_LOADING_FAILED]:
    "Frontend static assets failed to load.",
  [CLASSIFICATIONS.JAVASCRIPT_INITIALIZATION_FAILED]:
    "Frontend JavaScript initialization failed.",
  [CLASSIFICATIONS.DOM_READINESS_TIMEOUT]:
    "Frontend document did not reach the required readiness state in time.",
  [CLASSIFICATIONS.LOGIN_FORM_MISSING]:
    "Login form was not present on the login route.",
  [CLASSIFICATIONS.LOGIN_FORM_SELECTOR_MISMATCH]:
    "Login form selector contract did not match the rendered login component.",
  [CLASSIFICATIONS.AUTHENTICATION_FAILED]:
    "Browser authentication did not complete.",
  [CLASSIFICATIONS.BROWSER_JOURNEY_ASSERTION_FAILED]:
    "Browser journey assertion failed.",
  [CLASSIFICATIONS.EVIDENCE_GENERATION_FAILED]:
    "Browser evidence could not be generated.",
  [CLASSIFICATIONS.UNEXPECTED_FAILURE]:
    "Browser validation failed safely.",
});

export function safeMessage(classification) {
  return SAFE_MESSAGES[classification] ||
    SAFE_MESSAGES[CLASSIFICATIONS.UNEXPECTED_FAILURE];
}

export function classifyContentType(value) {
  if (value === null || value === undefined) return "missing";
  const normalized = String(value).split(";", 1)[0].trim().toLowerCase();
  if (!normalized) return "missing";
  if (normalized === "text/html" || normalized === "application/xhtml+xml") return "html";
  if (normalized === "application/json" || normalized.endsWith("+json")) return "json";
  if (normalized === "text/javascript" || normalized === "application/javascript" ||
      normalized === "application/ecmascript" || normalized === "text/ecmascript") {
    return "javascript";
  }
  if (normalized === "text/css") return "css";
  if (normalized.startsWith("font/") || normalized.includes("font-woff") ||
      normalized.includes("font/woff")) {
    return "font";
  }
  if (normalized.startsWith("image/")) return "image";
  if (normalized === "text/plain") return "text";
  return "other";
}

export function classifyRoutePath(pathname) {
  if (typeof pathname !== "string" || !pathname.startsWith("/") ||
      /[\u0000-\u001f\u007f?#\\]/.test(pathname) || pathname.length > 512) {
    return "invalid";
  }
  if (ROUTE_CLASSES.has(pathname) && !["other", "off_origin", "invalid"].includes(pathname)) {
    return pathname;
  }
  return "other";
}

export function classifyUrlRoute(rawUrl, loopbackOrigin) {
  if (typeof rawUrl !== "string" || typeof loopbackOrigin !== "string") return "invalid";
  let parsed;
  try {
    parsed = new URL(rawUrl);
  } catch {
    return "invalid";
  }
  if (parsed.origin !== loopbackOrigin) return "off_origin";
  return classifyRoutePath(parsed.pathname);
}

export function classifyNavigationResult(input) {
  const status = Number.isInteger(input.status) ? input.status : null;
  const contentTypeClass = classifyContentType(input.mimeType);
  const expectedRoute = classifyRoutePath(input.expectedRoute);
  const observedRoute = classifyRoutePath(input.observedRoute);
  const readyState = DOC_READINESS.has(input.readyState) ? input.readyState : "unknown";
  const errorCategories = new Set();
  if (input.navigationError || status === null) {
    errorCategories.add(ERROR_CATEGORIES.NAVIGATION_ERROR);
    return {
      classification: CLASSIFICATIONS.NAVIGATION_FAILED,
      checkId: "journey.navigation",
      errorCategories: [...errorCategories],
      timeoutCategory: input.timedOut ? TIMEOUT_CATEGORIES.NAVIGATION
        : TIMEOUT_CATEGORIES.NONE,
      contentTypeClass, expectedRoute, observedRoute, httpStatus: status,
      documentReadiness: readyState,
    };
  }
  if (status >= 400 && status < 500) errorCategories.add(ERROR_CATEGORIES.HTTP_4XX);
  else if (status >= 500) errorCategories.add(ERROR_CATEGORIES.HTTP_5XX);
  else if (status < 200 || status >= 300) errorCategories.add(ERROR_CATEGORIES.HTTP_STATUS_ERROR);
  if (contentTypeClass !== "html") errorCategories.add(ERROR_CATEGORIES.UNEXPECTED_CONTENT_TYPE);
  if (observedRoute !== expectedRoute) errorCategories.add(ERROR_CATEGORIES.UNEXPECTED_ROUTE);
  if (input.redirected || observedRoute !== expectedRoute) {
    errorCategories.add(ERROR_CATEGORIES.REDIRECT);
  }
  let classification = null;
  let checkId = null;
  if (status < 200 || status >= 300) {
    classification = CLASSIFICATIONS.HTTP_RESPONSE_FAILED;
    checkId = "journey.navigation.http";
  } else if (contentTypeClass !== "html") {
    classification = CLASSIFICATIONS.UNEXPECTED_CONTENT_TYPE;
    checkId = "journey.navigation.content-type";
  } else if (observedRoute !== expectedRoute) {
    classification = CLASSIFICATIONS.UNEXPECTED_ROUTE_OR_REDIRECT;
    checkId = "journey.navigation.route";
  } else if (input.timedOut || readyState !== "complete") {
    classification = CLASSIFICATIONS.DOM_READINESS_TIMEOUT;
    checkId = "journey.navigation.readiness";
    errorCategories.add(ERROR_CATEGORIES.DOM_READINESS_TIMEOUT);
  }
  if (classification) {
    return {
      classification,
      checkId,
      errorCategories: [...errorCategories],
      timeoutCategory: classification === CLASSIFICATIONS.DOM_READINESS_TIMEOUT
        ? TIMEOUT_CATEGORIES.DOCUMENT_READINESS : TIMEOUT_CATEGORIES.NONE,
      contentTypeClass, expectedRoute, observedRoute, httpStatus: status,
      documentReadiness: readyState,
    };
  }
  return {
    classification: null, checkId: null, errorCategories: [],
    timeoutCategory: TIMEOUT_CATEGORIES.NONE, contentTypeClass,
    expectedRoute, observedRoute, httpStatus: status,
    documentReadiness: readyState,
  };
}

export function classifyLoginFormResult(input) {
  const presence = input.selectorPresence || {};
  const errorCategories = new Set();
  if (input.loginReady) {
    return { classification: null, checkId: null, errorCategories: [] };
  }
  const username = presence["login.username"] === true;
  const password = presence["login.password"] === true;
  const submit = presence["login.submit"] === true;
  const form = presence["login.form"] === true;
  if (input.failedAssetCount > 0) {
    errorCategories.add(ERROR_CATEGORIES.STATIC_ASSET_FAILED);
    return {
      classification: CLASSIFICATIONS.STATIC_ASSET_LOADING_FAILED,
      checkId: "journey.login-form.assets",
      errorCategories: [...errorCategories],
    };
  }
  if (input.javascriptErrorCount > 0) {
    errorCategories.add(ERROR_CATEGORIES.JAVASCRIPT_ERROR);
    return {
      classification: CLASSIFICATIONS.JAVASCRIPT_INITIALIZATION_FAILED,
      checkId: "journey.login-form.javascript",
      errorCategories: [...errorCategories],
    };
  }
  if (username && password && submit) {
    errorCategories.add(ERROR_CATEGORIES.DOM_READINESS_TIMEOUT);
    return {
      classification: CLASSIFICATIONS.DOM_READINESS_TIMEOUT,
      checkId: "journey.login-form.readiness",
      errorCategories: [...errorCategories],
    };
  }
  if (form || username || password || submit) {
    errorCategories.add(ERROR_CATEGORIES.SELECTOR_MISMATCH);
    return {
      classification: CLASSIFICATIONS.LOGIN_FORM_SELECTOR_MISMATCH,
      checkId: "journey.login-form.selector",
      errorCategories: [...errorCategories],
    };
  }
  if (!input.rootRendered) {
    errorCategories.add(ERROR_CATEGORIES.FRONTEND_UNAVAILABLE);
    return {
      classification: CLASSIFICATIONS.FRONTEND_UNAVAILABLE,
      checkId: "journey.login-form.frontend",
      errorCategories: [...errorCategories],
    };
  }
  errorCategories.add(ERROR_CATEGORIES.SELECTOR_MISSING);
  return {
    classification: CLASSIFICATIONS.LOGIN_FORM_MISSING,
    checkId: "journey.login-form",
    errorCategories: [...errorCategories],
  };
}

function boundedCount(value) {
  if (!Number.isFinite(value) || value < 0) return 0;
  return Math.min(Math.floor(value), 999);
}

function safeIdentifier(value, fallback = null) {
  return typeof value === "string" && /^[a-z][a-z0-9_.-]{0,127}$/.test(value)
    ? value : fallback;
}

export function sanitizeSelectorPresence(value) {
  const result = {};
  for (const id of SELECTOR_IDS) {
    result[id] = Boolean(value && value[id] === true);
  }
  return result;
}

export function buildDiagnosticsDocument(input) {
  const status = input.status === "passed" ? "passed" : "failed";
  const failureClassification = status === "passed" ? null : (
    ALLOWED_CLASSIFICATIONS.has(input.failureClassification)
      ? input.failureClassification : CLASSIFICATIONS.UNEXPECTED_FAILURE
  );
  const failedCheckId = status === "passed" ? null
    : safeIdentifier(input.failedCheckId, "validator.unexpected");
  const routeValue = value => (
    ROUTE_CLASSES.has(value) && !["invalid"].includes(value) ? value : null
  );
  const loopbackOrigin = typeof input.loopbackOrigin === "string" &&
    /^http:\/\/127\.0\.0\.1:\d{1,5}$/.test(input.loopbackOrigin)
    ? input.loopbackOrigin : null;
  const httpStatus = Number.isInteger(input.httpStatus) &&
    input.httpStatus >= 0 && input.httpStatus <= 999 ? input.httpStatus : null;
  const contentTypeClass = CONTENT_TYPE_CLASSES.has(input.contentTypeClass)
    ? input.contentTypeClass : null;
  const documentReadiness = DOC_READINESS.has(input.documentReadiness)
    ? input.documentReadiness : "unknown";
  const timeoutCategory = ALLOWED_TIMEOUTS.has(input.timeoutCategory)
    ? input.timeoutCategory : TIMEOUT_CATEGORIES.NONE;
  const completedCheckIds = Array.isArray(input.completedCheckIds)
    ? [...new Set(input.completedCheckIds.filter(
      id => EXPECTED_CHECK_IDS.includes(id),
    ))]
    : [];
  const expectedSelectorIds = Array.isArray(input.expectedSelectorIds)
    ? [...new Set(input.expectedSelectorIds.filter(id => SELECTOR_IDS.includes(id)))]
    : [];
  const errorCategories = Array.isArray(input.errorCategories)
    ? [...new Set(input.errorCategories.filter(
      category => ALLOWED_ERROR_CATEGORIES.has(category),
    ))].slice(0, 16)
    : [];
  const runId = typeof input.runId === "string" &&
    /^nexus-val-[a-f0-9]{32}$/.test(input.runId) ? input.runId : null;
  const candidateSha256 = typeof input.candidateSha256 === "string" &&
    /^[a-f0-9]{64}$/.test(input.candidateSha256) ? input.candidateSha256 : null;
  const installedRevision = typeof input.installedRevision === "string" &&
    /^acc01_\d{3}$/.test(input.installedRevision)
    ? input.installedRevision : INSTALLED_REVISION;
  const browserExecutableName = typeof input.browserExecutableName === "string" &&
    /^[A-Za-z0-9._ -]{1,120}$/.test(input.browserExecutableName)
    ? input.browserExecutableName : "redacted";
  const validatorExitCode = Number.isInteger(input.validatorExitCode) &&
    input.validatorExitCode >= 0 && input.validatorExitCode <= 255
    ? input.validatorExitCode : (status === "passed" ? 0 : 1);
  const browserExitCode = Number.isInteger(input.browserProcessExitCode)
    ? input.browserProcessExitCode : null;
  const elapsedMs = Number.isFinite(input.elapsedMs)
    ? Math.min(Math.max(Math.floor(input.elapsedMs), 0), 999999)
    : 0;
  const interactionKinds = new Set([
    "none", "request_invalid", "forbidden", "backend_unavailable",
    "conflict", "uncertain", "recovery_unavailable", "other",
  ]);
  const interaction = input.interactionState &&
    typeof input.interactionState === "object" ? input.interactionState : {};
  const apiMutationStatus = Number.isInteger(interaction.apiMutationStatus) &&
    interaction.apiMutationStatus >= 0 && interaction.apiMutationStatus <= 999
    ? interaction.apiMutationStatus : null;
  return {
    schemaVersion: DIAGNOSTICS_SCHEMA,
    stage: "Browser",
    status,
    runId,
    candidateSha256,
    installedRevision,
    failureClassification,
    failedCheckId,
    journeyPhase: safeIdentifier(input.journeyPhase, "unknown"),
    expectedRoute: routeValue(input.expectedRoute),
    observedRoute: routeValue(input.observedRoute),
    loopbackOrigin,
    httpStatus,
    contentTypeClass,
    documentReadiness,
    expectedSelectorIds,
    selectorPresence: sanitizeSelectorPresence(input.selectorPresence),
    failedAssetCount: boundedCount(input.failedAssetCount),
    javascriptErrorCount: boundedCount(input.javascriptErrorCount),
    errorCategories,
    elapsedMs,
    timeoutCategory,
    completedCheckIds,
    completedCheckCount: completedCheckIds.length,
    checksCompleted: completedCheckIds.length,
    browserExecutableSupplied: Boolean(input.browserExecutableSupplied),
    browserExecutableName,
    safeProcessExit: {
      validatorExitCode,
      browserProcessExited: Boolean(input.browserProcessExited),
      browserProcessExitCode: browserExitCode,
    },
    interactionState: {
      apiMutationAttempted: interaction.apiMutationAttempted === true,
      apiMutationCompleted: interaction.apiMutationCompleted === true,
      apiMutationStatus,
      apiMutationFailed: interaction.apiMutationFailed === true,
      pageAlertKind: interactionKinds.has(interaction.pageAlertKind)
        ? interaction.pageAlertKind : "none",
    },
    redaction: {
      credentialValuesIncluded: false,
      rawBrowserSessionTokensExcluded: true,
      cookiesExcluded: true,
      connectionStringsExcluded: true,
      rawExceptionExcluded: true,
      rawDomOrRequestBodyExcluded: true,
      bounded: true,
    },
    productionAllowed: false,
    acceptanceGranted: false,
  };
}

export function isExpectedJourneyInventory(checks) {
  return Array.isArray(checks) &&
    checks.length === EXPECTED_CHECK_IDS.length &&
    checks.every((id, index) => id === EXPECTED_CHECK_IDS[index]);
}

export function journeyPredicates(checks) {
  const result = {};
  for (const id of EXPECTED_CHECK_IDS) {
    result[id] = Array.isArray(checks) && checks.includes(id);
  }
  return result;
}

export { CONTENT_TYPE_CLASSES, DOC_READINESS, ROUTE_CLASSES };
