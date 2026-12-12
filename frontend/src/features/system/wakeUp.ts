/**
 * A sleeping free-tier API takes about a minute to wake (ADR-0010), so requests that may wake it
 * wait far longer than the client's 10 s default, and pages explain the wait after a few seconds.
 */
export const WAKE_UP_TIMEOUT_MS = 90_000;
export const SLOW_NOTICE_AFTER_MS = 4_000;
