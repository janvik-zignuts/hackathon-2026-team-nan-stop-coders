import { LineList } from '@/components/lineList';
import { ProgressBar } from '@/components/progressBar';

import type { Report } from '../types';

/** Each scoring point with its score, the reason and the words it is based on. */
export const InterviewReasons = ({ points }: { points: Report['interviewPoints'] }) => (
  <LineList>
    {points.map(({ name, score, reason, quote }) => (
      <li key={name} className="flex flex-col gap-2">
        <div className="grid grid-cols-[7rem_minmax(0,1fr)_3.25rem] items-center gap-3 panel:grid-cols-[10rem_minmax(0,1fr)_3.5rem] panel:gap-4">
          <h3 className="text-lg">{name}</h3>
          <ProgressBar value={(score / 5) * 100} label={`${name} score`} />
          <span className="text-right font-bold tabular-nums">{score} of 5</span>
        </div>
        <p>{reason}</p>
        <blockquote className="rounded-lg bg-muted px-3.5 py-2.5">“{quote}”</blockquote>
      </li>
    ))}
  </LineList>
);
