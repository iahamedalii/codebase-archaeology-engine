import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { assertPublishableKey, buildPolicy, withPolicy } from "../vite-csp";

describe("build-time security policy", () => {
  const env = {
    VITE_API_BASE_URL: "https://api.example.test/api/v1",
    VITE_SUPABASE_URL: "https://ref.supabase.co",
  };

  it("allows connections only to itself, the API and Supabase", () => {
    expect(buildPolicy(env)).toContain(
      "connect-src 'self' https://api.example.test https://ref.supabase.co;",
    );
    expect(buildPolicy({ VITE_API_BASE_URL: "/api/v1" })).toContain("connect-src 'self';");
  });

  it("allows no inline or third-party script", () => {
    expect(buildPolicy(env)).toContain("script-src 'self';");
    expect(buildPolicy(env)).not.toContain("unsafe");
  });

  it("goes into the block that covers every page of the real headers file", () => {
    const headers = readFileSync(resolve(import.meta.dirname, "../public/_headers"), "utf-8");
    const result = withPolicy(headers, "default-src 'self'");
    expect(result).toMatch(/^\/\*\r?\n {2}Content-Security-Policy: default-src 'self'$/m);
    expect(result).toContain("X-Content-Type-Options: nosniff");
  });

  it("refuses to build a secret or legacy key into the bundle, without printing it", () => {
    for (const key of ["sb_secret_abc123", "eyJhbGciOiJIUzI1NiJ9.payload.sig"]) {
      const attempt = (): void => {
        assertPublishableKey({ VITE_SUPABASE_PUBLISHABLE_KEY: key });
      };
      expect(attempt).toThrow(/publishable key/);
      expect(attempt).not.toThrow(key);
    }
    expect(() => {
      assertPublishableKey({ VITE_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_abc" });
    }).not.toThrow();
    expect(() => {
      assertPublishableKey({});
    }).not.toThrow();
  });
});
