import { BarList } from '@/components/barList';
import { Panel } from '@/components/panel';

import type { SkillFinding } from '../../types';

const GROUPS = [
  { group: 'strength', title: 'Strengths' },
  { group: 'worth_exploring', title: 'Worth asking about' },
] as const;

/** The score of each skill, with the candidate's own words behind it. */
export function SkillsPanel({ skills }: { skills: SkillFinding[] }) {
  if (!skills.some((skill) => skill.score !== null || skill.group)) return null;
  return (
    <Panel aria-labelledby="skills-title">
      <h2 id="skills-title">Skills</h2>
      <BarList
        items={skills.map((skill) => ({
          key: skill.skill_id,
          label: <span className="wrap-break-word">{skill.name}</span>,
          percent: skill.score ?? 0,
          value: skill.score ?? 'None',
          barLabel: `${skill.name}: ${skill.score === null ? 'no score yet' : `${skill.score} of 100`}`,
        }))}
      />
      {GROUPS.map(({ group, title }) => {
        const items = skills.filter((skill) => skill.group === group);
        return (
          items.length > 0 && (
            <div key={group} className="flex flex-col gap-2">
              <h3>{title}</h3>
              <ul className="flex flex-col gap-3">
                {items.map((skill) => (
                  <li key={skill.skill_id} className="wrap-break-word">
                    <strong>{skill.name}</strong>
                    {skill.no_evidence && <p className="text-muted-foreground">No answer shows this skill yet.</p>}
                    {skill.quote && (
                      <blockquote className="border-l-4 border-primary pl-3">
                        {skill.quote}
                        {skill.question && (
                          <span className="block text-sm text-muted-foreground">To: {skill.question}</span>
                        )}
                      </blockquote>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )
        );
      })}
    </Panel>
  );
}
