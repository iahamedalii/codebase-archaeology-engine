/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Where the browser finds the API. Absolute (https://host/api/v1) when deployed; unset locally. */
  readonly VITE_API_BASE_URL?: string;
  /** "demo" shows the demo-tier hosting notice (ADR-0010). Public build-time value, never a secret. */
  readonly VITE_HOSTING_TIER?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
