import type { Report } from './types';

/** The weighted sum of the rounds, out of 100. Not rounded. */
export const getOverallPoints = (rounds: Report['rounds']) =>
  rounds.reduce((sum, { score, weight }) => sum + (score * weight) / 100, 0);
