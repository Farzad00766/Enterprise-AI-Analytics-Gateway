import { resolve } from "node:path";
import { readdirSync, readFileSync } from "node:fs";
import type { ServerResponse } from "node:http";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { developmentBoundary, identityMethods, isAPIRequest, proxyFailureBody } from "./dev/health-boundary.ts";
import { managementMethod } from "./dev/management-boundary.ts";

export default defineConfig(({ mode }) => ({
  define: { __EAAG_STUDIO_BUILD__: JSON.stringify(mode === "studio") },
  plugins: [
    react(), tailwindcss(),
    {
      name: "eaag-loopback-health-boundary",
      configureServer(server) {
        server.middlewares.use(developmentBoundary(5173, true, true, true));
        server.httpServer?.prependListener("upgrade", (request, socket) => {
          if (request.headers.host !== "127.0.0.1:5173" || isAPIRequest(request.url ?? "")) socket.destroy();
        });
      },
      configurePreviewServer(server) {
        server.middlewares.use(developmentBoundary(5174, false, mode === "studio"));
      },
      generateBundle() {
        if (mode === "studio") return;
        const directory = resolve(import.meta.dirname, "public/third-party-notices");
        for (const name of readdirSync(directory).filter((value) => value.endsWith(".txt"))) {
          this.emitFile({ type: "asset", fileName: `third-party-notices/${name}`, source: readFileSync(resolve(directory, name)) });
        }
      },
    },
  ],
  build: {
    outDir: mode === "studio" ? "studio-dist" : "dist",
    copyPublicDir: mode === "studio",
  },
  preview: {
    host: "127.0.0.1", port: 5174, strictPort: true, proxy: {},
    headers: mode === "studio" ? {
      "Content-Security-Policy": "default-src 'self'; connect-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data:; frame-src 'self'",
    } : {},
  },
  resolve: {
    alias: {
      "@": resolve(import.meta.dirname, "src"),
    },
  },
  server: {
    cors: false,
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8765",
        changeOrigin: true,
        configure(proxy) {
          proxy.on("proxyReq", (request, incoming) => {
            for (const header of ["authorization", "forwarded", "x-forwarded-host", "x-forwarded-proto", "x-forwarded-for"]) request.removeHeader(header);
            if (!identityMethods.has(incoming.url ?? "") && !managementMethod(incoming.url ?? "", incoming.method)) request.removeHeader("cookie");
          });
          // Deterministic, sanitized development-proxy error for an unreachable
          // backend, distinct from an invalid application response. No
          // correlation ID is fabricated here.
          proxy.on("error", (_error, _request, rawResponse) => {
            const response = rawResponse as ServerResponse;
            if (typeof response.writeHead !== "function") {
              return;
            }
            if (response.headersSent || response.writableEnded) {
              response.destroy();
              return;
            }
            response.writeHead(502, {
              "Content-Type": "application/json",
              "Content-Length": Buffer.byteLength(proxyFailureBody),
              "Cache-Control": "no-store",
              "X-EAAG-Dev-Proxy": "backend_unavailable",
            });
            response.end(proxyFailureBody);
          });
        },
      },
    },
  },
}));
