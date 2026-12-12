/**
 * Build-time security: a Content-Security-Policy for the deployed site, and a refusal to compile
 * a secret Supabase key into the public bundle (ADR-0013).
 */
import { readFile, writeFile } from "node:fs/promises";
import { resolve } from "node:path";

import type { Plugin } from "vite";

type Env = Record<string, string | undefined>;

function originOf(url: string | undefined): string[] {
  // A relative API path ("/api/v1") is already covered by 'self'.
  return url !== undefined && /^https?:\/\//.test(url) ? [new URL(url).origin] : [];
}

export function buildPolicy(env: Env): string {
  const connect = [
    "'self'",
    ...originOf(env["VITE_API_BASE_URL"]),
    ...originOf(env["VITE_SUPABASE_URL"]),
  ];
  return [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data:",
    `connect-src ${connect.join(" ")}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}

export function assertPublishableKey(env: Env): void {
  const key = env["VITE_SUPABASE_PUBLISHABLE_KEY"]?.trim() ?? "";
  if (key !== "" && !key.startsWith("sb_publishable_")) {
    // The value is deliberately not printed: it may be a secret.
    throw new Error(
      "VITE_SUPABASE_PUBLISHABLE_KEY must be a publishable key (sb_publishable_...). " +
        "Never put a secret or service_role key in a VITE_ variable.",
    );
  }
}

/** Adds the policy to the "/*" block of a Cloudflare `_headers` file. */
export function withPolicy(headers: string, policy: string): string {
  const block = /^\/\*\r?\n/m;
  if (!block.test(headers)) throw new Error('_headers has no "/*" block');
  return headers.replace(block, (line) => `${line}  Content-Security-Policy: ${policy}\n`);
}

export function securityPolicy(env: Env): Plugin {
  assertPublishableKey(env);
  let outDir = "dist";
  return {
    name: "cae-security-policy",
    apply: "build",
    configResolved(config) {
      outDir = resolve(config.root, config.build.outDir);
    },
    async writeBundle() {
      const file = resolve(outDir, "_headers");
      const headers = await readFile(file, "utf-8");
      if (headers.includes("Content-Security-Policy:")) return;
      await writeFile(file, withPolicy(headers, buildPolicy(env)), "utf-8");
    },
  };
}
