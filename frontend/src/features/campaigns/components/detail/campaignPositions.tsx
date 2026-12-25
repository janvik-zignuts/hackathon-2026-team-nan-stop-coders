'use client';

import Link from 'next/link';

import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';

import { useCampaignProgress } from '../../api/hooks/useCampaignProgress';
import { count, describeSteps, getTitle, joinWords, POSITION_STATUS } from '../../display';
import { getSetupPath } from '../../searchParams';
import type { Campaign } from '../../types';

/** The positions of the campaign. Skills and the link to change them need `campaigns.update`. */
export function CampaignPositions({ campaign }: { campaign: Campaign }) {
  const { data: progress } = useCampaignProgress(campaign.id);
  const { jobs: positions, setup, status } = campaign;

  return (
    <section aria-labelledby="campaign-positions" className="flex flex-col gap-4">
      <div>
        <h2 id="campaign-positions">Positions</h2>
        <p className="text-muted-foreground">Each position has its own skills, rounds and questions.</p>
      </div>
      <ul className="grid grid-cols-[repeat(auto-fit,minmax(min(20rem,100%),1fr))] gap-4">
        {positions.map((position) => {
          const { job_id: id } = position;
          const { label, badge } = POSITION_STATUS[position.status];
          const applied = progress?.jobs.find((job) => job.job_id === id)?.applied;
          const skills = setup?.jobs.find((job) => job.job_id === id)?.skills ?? [];
          return (
            <li key={id}>
              <Panel as="article" className="h-full">
                <div className="space-y-2">
                  {status !== 'closed' && <Badge variant={badge}>{label}</Badge>}
                  <h3 className="wrap-anywhere">{getTitle(position)}</h3>
                </div>
                <div className="space-y-1">
                  <p className="font-bold tabular-nums">
                    {count(position.openings, 'opening')}
                    {applied !== undefined && ` · ${count(applied, 'person', 'people')} applied`}
                  </p>
                  <p>{describeSteps(position.steps)}</p>
                  {skills.length > 0 && (
                    <p className="wrap-anywhere text-muted-foreground">
                      Skills: {joinWords(skills.map(({ name }) => name))}
                    </p>
                  )}
                </div>
                {setup && status !== 'closed' && (
                  <Button
                    variant="outline"
                    className="mt-auto self-start"
                    nativeButton={false}
                    render={<Link href={getSetupPath(campaign.id, 'rounds', id)} />}
                  >
                    Rounds and questions<span className="sr-only"> of {getTitle(position)}</span>
                  </Button>
                )}
              </Panel>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
