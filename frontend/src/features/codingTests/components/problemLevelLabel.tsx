import { LevelBars } from '@/components/levelBars';

import { levelDisplay } from '../problemLevels';
import type { ProblemLevel } from '../types';

export function ProblemLevelLabel({ level }: { level: ProblemLevel }) {
  const { label, bars } = levelDisplay[level];
  return (
    <span className="inline-flex items-center gap-2">
      <LevelBars level={bars} />
      {label}
    </span>
  );
}
