/** Where to go after signing in. Only paths inside this application are ever accepted. */
const KEY = "cae.returnTo";
const FALLBACK = "/account";

export function safeReturnTo(value: unknown): string {
  if (typeof value !== "string") return FALLBACK;
  // "//host" and "/\host" are read by browsers as another site.
  const internal = value.startsWith("/") && !value.startsWith("//") && !value.includes("\\");
  const loop = value.startsWith("/signin") || value.startsWith("/auth/");
  return internal && !loop ? value : FALLBACK;
}

export function rememberReturnTo(path: string): void {
  try {
    sessionStorage.setItem(KEY, safeReturnTo(path));
  } catch {
    // Storage can be unavailable (privacy modes); the fallback page is then used.
  }
}

export function readReturnTo(): string {
  try {
    return safeReturnTo(sessionStorage.getItem(KEY));
  } catch {
    return FALLBACK;
  }
}
