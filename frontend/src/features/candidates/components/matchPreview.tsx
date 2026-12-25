'use client';

import { useWatch } from 'react-hook-form';

import { Panel } from '@/components/panel';
import { ScoreRing } from '@/components/scoreRing';
import { Badge } from '@/components/ui/badge';

import { getMatch } from '../match';
import type { CandidateInput } from '../schema';
import type { NeededSkill, SkillItem } from '../types';

/** The match with the chosen job while the skills are edited. Use inside FormProvider. */
export function MatchPreview({ neededSkills, hasError }: { neededSkills: readonly NeededSkill[]; hasError: boolean }) {
  const skills = useWatch<CandidateInput, 'skills'>({ name: 'skills' });
  const { items, hits, percent } = getMatch(neededSkills, skills);

  return (
    <Panel tone="mint" aria-label="Match with the position" aria-live="polite">
      {neededSkills.length && skills.length ? (
        <>
          <ScoreRing
            percent={percent}
            value={`${percent}%`}
            caption="match"
            label={`${percent}% match`}
            className="self-center"
          />
          <h2>
            {hits} of {neededSkills.length} skills match
          </h2>
          <ul className="flex flex-col gap-2">
            {items.map(({ name, skill }) => (
              <li key={name} className="flex items-center justify-between gap-3">
                {name}
                <SkillOrigin skill={skill} />
              </li>
            ))}
          </ul>
          <p>
            Skills you add are marked, so your team can tell them from the resume. The match does not affect the
            interview score.
          </p>
        </>
      ) : (
        <>
          <h2>Match with the position</h2>
          <p>
            {hasError
              ? 'The skills of this position could not be loaded. You can still save the candidate.'
              : 'Choose a position and add skills, or upload the resume, to see what matches.'}
          </p>
        </>
      )}
    </Panel>
  );
}

function SkillOrigin({ skill }: { skill: SkillItem | undefined }) {
  if (!skill) return <Badge variant="warning">Gap</Badge>;
  return skill.from_resume ? <Badge variant="success">In resume</Badge> : <Badge variant="sun">Added by you</Badge>;
}
