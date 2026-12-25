import type { ProblemLevel } from './types';

export const levelDisplay: Record<ProblemLevel, { label: string; bars: 1 | 2 | 3 }> = {
  easy: { label: 'Easy', bars: 1 },
  medium: { label: 'Medium', bars: 2 },
  hard: { label: 'Hard', bars: 3 },
};
