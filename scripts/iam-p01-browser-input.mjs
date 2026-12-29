// Owner-only Browser credential input protocol for IAM P01.
// Reads one bounded UTF-8 credential line from a supplied stdin-like stream.
// This module never logs, echoes or embeds the credential in thrown errors.
export const INPUT_CLASSIFICATIONS = Object.freeze({
  UNAVAILABLE: "INPUT_UNAVAILABLE",
  EOF: "INPUT_EOF",
  INVALID: "INPUT_INVALID",
  CANCELLED: "INPUT_CANCELLED",
  ERROR: "INPUT_ERROR",
});

export class BrowserInputError extends Error {
  constructor(classification, checkId, message) {
    super(message);
    this.name = "BrowserInputError";
    this.classification = classification;
    this.checkId = checkId;
  }
}

function safeInputError(classification, checkId, message) {
  return new BrowserInputError(classification, checkId, message);
}

function decodeLine(bytes, minLength, maxLength) {
  let value;
  try {
    value = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw safeInputError(
      INPUT_CLASSIFICATIONS.INVALID,
      "input.encoding",
      "Browser credential input is not valid UTF-8.",
    );
  }
  if (value.length === 0 || value.trim().length === 0) {
    throw safeInputError(
      INPUT_CLASSIFICATIONS.INVALID,
      "input.empty",
      "Browser credential input is empty.",
    );
  }
  if (value.length < minLength || value.length > maxLength) {
    throw safeInputError(
      INPUT_CLASSIFICATIONS.INVALID,
      "input.length",
      "Browser credential input length is invalid.",
    );
  }
  // The protocol accepts one printable line; control characters are malformed.
  if (/[\u0000-\u001f\u007f]/.test(value)) {
    throw safeInputError(
      INPUT_CLASSIFICATIONS.INVALID,
      "input.characters",
      "Browser credential input contains control characters.",
    );
  }
  return value;
}

/**
 * Read exactly one credential line from `stream`.
 * Resolves only after a valid line/EOF is observed; always settles exactly once
 * for success, EOF, empty/malformed input, cancellation, stream error or timeout.
 */
export function readBrowserPassword(stream = process.stdin, options = {}) {
  const timeoutMs = Number.isInteger(options.timeoutMs) && options.timeoutMs > 0
    ? options.timeoutMs
    : 10000;
  const minLength = Number.isInteger(options.minLength) ? options.minLength : 15;
  const maxLength = Number.isInteger(options.maxLength) ? options.maxLength : 1024;
  const maxBytes = Number.isInteger(options.maxBytes) && options.maxBytes > 0
    ? options.maxBytes
    : 4096;
  const signal = options.signal;

  return new Promise((resolve, reject) => {
    let settled = false;
    let ended = false;
    let byteLength = 0;
    const chunks = [];
    let timer = null;

    const cleanup = () => {
      if (timer !== null) {
        clearTimeout(timer);
        timer = null;
      }
      try { stream?.removeListener?.("data", onData); } catch {}
      try { stream?.removeListener?.("end", onEnd); } catch {}
      try { stream?.removeListener?.("close", onClose); } catch {}
      try { stream?.removeListener?.("error", onError); } catch {}
      try { stream?.removeListener?.("aborted", onAborted); } catch {}
      try { signal?.removeEventListener?.("abort", onSignalAbort); } catch {}
    };

    const stopStream = () => {
      try { stream?.pause?.(); } catch {}
      try {
        if (stream && typeof stream.destroy === "function" && !stream.destroyed) {
          stream.destroy();
        }
      } catch {}
    };

    const settle = (callback, value) => {
      if (settled) return;
      settled = true;
      cleanup();
      stopStream();
      callback(value);
    };
    const succeed = value => settle(resolve, value);
    const fail = (classification, checkId, message) => {
      settle(reject, safeInputError(classification, checkId, message));
    };

    const onSignalAbort = () => {
      fail(
        INPUT_CLASSIFICATIONS.CANCELLED,
        "input.cancelled",
        "Browser credential input was cancelled.",
      );
    };
    const onError = () => {
      fail(
        INPUT_CLASSIFICATIONS.ERROR,
        "input.error",
        "Browser credential input stream failed.",
      );
    };
    const onAborted = () => {
      fail(
        INPUT_CLASSIFICATIONS.CANCELLED,
        "input.cancelled",
        "Browser credential input was cancelled.",
      );
    };
    const onClose = () => {
      if (!settled && !ended) {
        fail(
          INPUT_CLASSIFICATIONS.CANCELLED,
          "input.cancelled",
          "Browser credential input closed before completion.",
        );
      }
    };

    const acceptBytes = (lineBytes) => {
      try {
        succeed(decodeLine(lineBytes, minLength, maxLength));
      } catch (error) {
        if (error instanceof BrowserInputError) {
          settle(reject, error);
        } else {
          fail(
            INPUT_CLASSIFICATIONS.INVALID,
            "input.malformed",
            "Browser credential input is malformed.",
          );
        }
      }
    };

    const onData = chunk => {
      if (settled) return;
      let bytes;
      try {
        bytes = typeof chunk === "string"
          ? Buffer.from(chunk, "utf8")
          : Buffer.from(chunk);
      } catch {
        fail(
          INPUT_CLASSIFICATIONS.INVALID,
          "input.encoding",
          "Browser credential input could not be decoded.",
        );
        return;
      }
      byteLength += bytes.length;
      if (byteLength > maxBytes) {
        fail(
          INPUT_CLASSIFICATIONS.INVALID,
          "input.size",
          "Browser credential input exceeds the maximum size.",
        );
        return;
      }
      chunks.push(bytes);
      const combined = Buffer.concat(chunks, byteLength);
      const newline = combined.indexOf(0x0a);
      if (newline < 0) return;
      if (newline + 1 !== combined.length) {
        fail(
          INPUT_CLASSIFICATIONS.INVALID,
          "input.malformed",
          "Browser credential input must be exactly one line.",
        );
        return;
      }
      let lineEnd = newline;
      if (lineEnd > 0 && combined[lineEnd - 1] === 0x0d) lineEnd -= 1;
      acceptBytes(combined.subarray(0, lineEnd));
    };

    const onEnd = () => {
      if (settled) return;
      ended = true;
      if (byteLength === 0) {
        fail(
          INPUT_CLASSIFICATIONS.EOF,
          "input.eof",
          "Browser credential input ended before a credential was provided.",
        );
        return;
      }
      const combined = Buffer.concat(chunks, byteLength);
      if (combined.includes(0x0a)) {
        // A complete line is handled by onData; this guards malformed streams.
        fail(
          INPUT_CLASSIFICATIONS.INVALID,
          "input.malformed",
          "Browser credential input is malformed.",
        );
        return;
      }
      let lineEnd = combined.length;
      if (lineEnd > 0 && combined[lineEnd - 1] === 0x0d) lineEnd -= 1;
      acceptBytes(combined.subarray(0, lineEnd));
    };

    if (!stream || typeof stream.on !== "function" ||
        typeof stream.resume !== "function" || stream.destroyed ||
        stream.readableEnded) {
      fail(
        INPUT_CLASSIFICATIONS.UNAVAILABLE,
        "input.unavailable",
        "Browser credential input is unavailable.",
      );
      return;
    }
    if (signal?.aborted) {
      onSignalAbort();
      return;
    }
    try {
      stream.on("data", onData);
      stream.on("end", onEnd);
      stream.on("close", onClose);
      stream.on("error", onError);
      stream.on("aborted", onAborted);
      signal?.addEventListener?.("abort", onSignalAbort, { once: true });
      timer = setTimeout(() => {
        fail(
          INPUT_CLASSIFICATIONS.UNAVAILABLE,
          "input.timeout",
          "Browser credential input was not provided before timeout.",
        );
      }, timeoutMs);
      stream.resume();
    } catch {
      fail(
        INPUT_CLASSIFICATIONS.UNAVAILABLE,
        "input.unavailable",
        "Browser credential input could not be attached.",
      );
    }
  });
}
