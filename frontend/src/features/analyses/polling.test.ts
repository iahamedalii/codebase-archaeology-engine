import { FIRST_DELAY_MS, MAX_DELAY_MS, isTerminal, nextPollDelay } from "./polling";

describe("nextPollDelay", () => {
  it("stops for every terminal state and never for a live one", () => {
    for (const state of ["completed", "failed", "cancelled"] as const) {
      expect(isTerminal(state)).toBe(true);
      expect(nextPollDelay(state, 0)).toBe(false);
    }
    for (const state of ["queued", "running", "cancel_requested"] as const) {
      expect(isTerminal(state)).toBe(false);
      expect(nextPollDelay(state, 0)).not.toBe(false);
    }
  });

  it("starts quickly and slows down while nothing changes", () => {
    const middle = () => 0.5; // no jitter
    const delays = [0, 1, 2, 3].map((n) => nextPollDelay("running", n, middle) as number);
    expect(delays[0]).toBe(FIRST_DELAY_MS);
    expect(delays).toEqual([...delays].sort((a, b) => a - b));
    expect(new Set(delays).size).toBe(4);
  });

  it("never waits longer than the ceiling, plus its jitter", () => {
    const delay = nextPollDelay("running", 50, () => 0.999) as number;
    expect(delay).toBeLessThanOrEqual(MAX_DELAY_MS * 1.25);
    expect(delay).toBeGreaterThanOrEqual(MAX_DELAY_MS * 0.75);
  });

  it("spreads callers apart with jitter", () => {
    const low = nextPollDelay("running", 2, () => 0) as number;
    const high = nextPollDelay("running", 2, () => 0.999) as number;
    expect(high).toBeGreaterThan(low);
  });
});
