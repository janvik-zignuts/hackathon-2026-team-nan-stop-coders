import { Initials } from '@/components/initials';
import { LineList } from '@/components/lineList';

import type { Round } from '../types';

/** The rounds as a candidate reads them: no weights and no questions. */
export function CandidatePreview({ rounds }: { rounds: Round[] }) {
  return (
    <LineList as="ol">
      {rounds.map(({ id, name, minutes, description }, index) => (
        <li key={id} className="flex items-center gap-3">
          <Initials>{index + 1}</Initials>
          <div className="min-w-0">
            <strong>{name}</strong>
            <p className="break-words text-muted-foreground">
              {minutes} min. {description}
            </p>
          </div>
        </li>
      ))}
    </LineList>
  );
}
