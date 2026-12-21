import type { JobState } from "../../lib/api";

/** States a job never leaves (Doc 03 s11): polling stops. */
export const TERMINAL_STATES: readonly JobState[] = ["completed", "failed", "cancelled"];

export function isTerminal(state: JobState): boolean {
  return TERMINAL_STATES.includes(state);
}

export const FIRST_DELAY_MS = 1_000;
export const MAX_DELAY_MS = 10_000;
const GROWTH = 1.5;

/**
 * How long to wait before asking again: starts quickly, slows to a ceiling, and is spread by
 * jitter so many open tabs do not ask in step. `unchangedPolls` is how many answers in a row
 * showed no change. Returns false once the job is over.
 *
 * `random` is injectable so the schedule is testable; it must return a number in [0, 1).
 */
export function nextPollDelay(
  state: JobState,
  unchangedPolls: number,
  random: () => number = Math.random,
): number | false {
  if (isTerminal(state)) return false;
  const base = Math.min(MAX_DELAY_MS, FIRST_DELAY_MS * GROWTH ** Math.max(0, unchangedPolls));
  return Math.round(base * (0.75 + random() * 0.5)); // within a quarter either way
}
