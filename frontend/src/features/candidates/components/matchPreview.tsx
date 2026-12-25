'use client';

import { useWatch } from 'react-hook-form';

import { Panel } from '@/components/panel';
import { ScoreRing } from '@/components/scoreRing';
import { Badge } from '@/components/ui/badge';

import { getMatch } from '../match';
import type { CandidateInput } from '../schema';
import type { CandidateSkill, OpenJob } from '../types';

/** The match with the chosen job while the skills are edited. Use inside FormProvider. */
export function MatchPreview({ jobs }: { jobs: OpenJob[] }) {
  const [job, skills] = useWatch<CandidateInput, ['job', 'skills']>({ name: ['job', 'skills'] });
  const needed = jobs.find(({ title }) => title === job)?.skills ?? [];
  const { items, hits, percent } = getMatch(needed, skills);

  return (
    <Panel tone="mint" aria-label="Match with the position" aria-live="polite">
      {needed.length && skills.length ? (
        <>
          <ScoreRing
            percent={percent}
            value={`${percent}%`}
            caption="match"
            label={`${percent}% match`}
            className="self-center"
          />
          <h2>
            {hits} of {needed.length} skills match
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
          <p>Choose a position and add skills, or upload the resume, to see what matches.</p>
        </>
      )}
    </Panel>
  );
}

function SkillOrigin({ skill }: { skill: CandidateSkill | undefined }) {
  if (!skill) return <Badge variant="warning">Gap</Badge>;
  return skill.isFromResume ? <Badge variant="success">In resume</Badge> : <Badge variant="sun">Added by you</Badge>;
}
