/** Below this a room counts as silent, also when the microphone filters its noise away. */
const MIN_FLOOR = 0.1;
/** The noise of a room goes up and down by about this much. */
const MARGIN = 0.04;
/** A voice this far above the noise fills the wave, so a quiet microphone does too. */
const MIN_RANGE = 0.2;
/** Learns the noise of the room quickly at first. Who already speaks then is corrected in the first gap. */
const LEARN_MS = 800;

/** Moves a part of the way, the same on every screen: 63% after `timeMs`. */
const follow = (from: number, to: number, passedMs: number, timeMs: number) =>
  from + (to - from) * (1 - Math.exp(-passedMs / timeMs));

/**
 * Turns the volume of the microphone into a height from 0 to 1. Learns how loud the room and the voice are, because
 * microphones differ so much that one fixed scale leaves the wave of a quiet one flat.
 */
export function createVoiceScale() {
  let floor = MIN_FLOOR;
  let peak = 0;
  let learnedMs = 0;
  return (level: number, passedMs: number): number => {
    // Down at once in a gap between two words, and up slowly, so that a long sentence does not become the noise.
    const riseMs = learnedMs < LEARN_MS ? 150 : 8000;
    learnedMs += passedMs;
    floor = Math.max(MIN_FLOOR, follow(floor, level, passedMs, level < floor ? 150 : riseMs));
    peak = follow(peak, level, passedMs, level > peak ? 60 : 4000);
    const start = floor + MARGIN;
    return Math.min(1, Math.max(0, (level - start) / Math.max(MIN_RANGE, peak - start)));
  };
}
