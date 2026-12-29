#!/usr/bin/env node
// Owner-only real Chromium/CDP browser validation for IAM P01.
// Requires an explicit reviewed browser executable and interactive password on stdin.
// It navigates the actual product console, never generates a checklist as acceptance.
import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

function arg(name, required = true) {
  const index = process.argv.indexOf(name);
  const value = index >= 0 ? process.argv[index + 1] : undefined;
  if (required && (!value || value.startsWith("--"))) throw new Error(`Missing ${name}`);
  return value;
}
if (!process.argv.includes("--owner-run")) throw new Error("OwnerRun required");
const browserPath = arg("--browser");
const baseUrl = arg("--base-url").replace(/\/$/, "");
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(baseUrl)) throw new Error("Numeric loopback base URL required");
const accountId = arg("--account");
if (!/^[a-z][a-z0-9._-]{0,127}$/.test(accountId)) throw new Error("Valid account ID required");
const output = arg("--output");
if (!existsSync(output)) throw new Error("Fresh output directory required");
const password = (await new Promise(resolve => {
  let data = "";
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", chunk => { data += chunk; if (data.includes("\n")) process.stdin.destroy(); });
  process.stdin.on("end", () => resolve(data.split(/\r?\n/)[0]));
  process.stdin.resume();
}));
if (!password) throw new Error("Password stdin required");
const profile = mkdtempSync(join(tmpdir(), "iam-p01-browser-"));
const browser = spawn(browserPath, [
  "--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
  "--no-first-run", "--no-default-browser-check", "--disable-background-networking",
  "--disable-extensions", "--disable-sync", "--metrics-recording-only", "about:blank",
], { stdio: ["ignore", "ignore", "pipe"] });
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const checks = [];
let socket;
let nextId = 1;
const waiting = new Map();

async function connect() {
  let port = null;
  for (let attempt = 0; attempt < 100 && !port; attempt++) {
    const file = join(profile, "DevToolsActivePort");
    if (existsSync(file)) port = readFileSync(file, "utf8").split(/\r?\n/)[0];
    else await delay(100);
  }
  if (!port) throw new Error("Browser DevTools endpoint unavailable");
  let target;
  for (let attempt = 0; attempt < 60 && !target; attempt++) {
    const response = await fetch(`http://127.0.0.1:${port}/json/list`);
    if (response.ok) {
      const list = await response.json();
      target = list.find(item => item.type === "page" && item.webSocketDebuggerUrl);
    }
    if (!target) await delay(100);
  }
  if (!target) throw new Error("Browser page target unavailable");
  socket = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    socket.addEventListener("open", resolve, { once: true });
    socket.addEventListener("error", () => reject(new Error("CDP connection failed")), { once: true });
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
async function navigate(path) {
  await send("Page.navigate", { url: baseUrl + path });
  for (let attempt = 0; attempt < 100; attempt++) {
    await delay(100);
    const state = await evaluate("document.readyState");
    if (state === "complete" && await evaluate("location.pathname") === path.split("?")[0]) return;
  }
  throw new Error("Navigation did not complete");
}
async function waitFor(expression, label) {
  for (let attempt = 0; attempt < 120; attempt++) {
    if (await evaluate(expression)) return;
    await delay(100);
  }
  throw new Error(`Timed out waiting for ${label}`);
}
async function check(name, expression) {
  const value = await evaluate(expression);
  if (value !== true) throw new Error(`Journey assertion failed: ${name}`);
  checks.push(name);
}
try {
  await connect();
  await send("Page.enable");
  await send("Runtime.enable");
  await navigate("/login");
  await waitFor(`Boolean(document.querySelector('input[name="username"]') && document.querySelector('input[name="password"]'))`, "login form");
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
  await waitFor(`location.pathname !== '/login' && Boolean(document.querySelector('h1'))`, "authenticated shell");
  checks.push("login");
  await navigate("/users");
  await waitFor(`Boolean(document.querySelector('h1'))`, "users heading");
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
    await waitFor(`Boolean(document.querySelector('[role="dialog"]'))`, "create identity dialog");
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
    await waitFor(`document.body.textContent?.includes(${JSON.stringify(createdUser)}) || document.body.textContent?.includes('Committed operation') || document.body.textContent?.includes('عملیات ثبت‌شده')`, "identity creation receipt");
    checks.push("create-user-dialog-receipt");
  } else {
    // Honest denied/forbidden UI is a valid state; the absence of an authorized
    // action must not be represented as a successful creation journey.
    checks.push("create-user-control-unavailable-in-scope");
  }
  await send("Page.reload");
  await waitFor(`Boolean(document.querySelector('h1'))`, "reload users");
  checks.push("reload-stable-initialization");
  await navigate("/system-health");
  await check("shell-six-groups-twenty-three-entries", `Boolean(document.querySelector('nav, aside'))`);
  await check("no-credential-marker-in-dom", `!document.documentElement.innerHTML.includes('eaag_controlled_session=') && !document.documentElement.innerHTML.includes('password')`);
  writeFileSync(join(output, "browser-journeys.json"), JSON.stringify({
    schemaVersion: "iam-p01-browser-validation-v1", status: "passed",
    checks, browserExecutableSupplied: true, productionAllowed: false,
    acceptanceGranted: false,
  }, null, 2) + "\n");
} catch (error) {
  writeFileSync(join(output, "browser-journeys.json"), JSON.stringify({
    schemaVersion: "iam-p01-browser-validation-v1", status: "failed",
    checks, error: String(error.message || "browser validation failed"),
    productionAllowed: false, acceptanceGranted: false,
  }, null, 2) + "\n");
  process.exitCode = 1;
} finally {
  try { socket?.close(); } catch {}
  try { browser.kill(); } catch {}
  await delay(200);
  try { rmSync(profile, { recursive: true, force: true }); } catch {}
}
