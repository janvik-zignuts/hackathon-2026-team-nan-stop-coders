'use client';

import { LoaderCircleIcon } from 'lucide-react';
import { useRouter } from 'next/navigation';

import { AsyncContent } from '@/components/asyncContent';
import { OptionCard } from '@/components/optionCard';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useSaveMonitoring } from '../../api/hooks/useSaveMonitoring';
import { usePublishCampaign } from '../../api/hooks/usePublishCampaign';
import { useMissing } from '../../api/hooks/useMissing';
import { errorText } from '../../display';
import { ReviewersPanel } from '../reviewersPanel';
import { NoticePreview } from './noticePreview';
import { PreparationPanel } from './preparationPanel';
import type { Campaign, MissingItem, Monitoring, Setup } from '../../types';

const MONITORING: { value: Monitoring; label: string; text: string }[] = [
  { value: 'screen', label: 'Screen only', text: 'Changes of tab and window are noted.' },
  { value: 'screen_camera', label: 'Screen and camera', text: 'The camera is checked too. People are told first.' },
];

type PublishStepProps = { campaign: Campaign; setup: Setup; onBack: () => void };

export function PublishStep({ campaign, setup, onBack }: PublishStepProps) {
  const router = useRouter();
  const missing = useMissing(campaign.id, setup.updated_at);
  const monitoring = useSaveMonitoring(campaign.id);
  const publish = usePublishCampaign();
  const isDraft = campaign.status === 'draft';
  const chosen = monitoring.isPending ? monitoring.variables : setup.monitoring;
  const states = new Map(setup.jobs.map((job) => [job.job_id, job.preparation]));
  const jobs = campaign.jobs.map((job) => ({ job, preparation: states.get(job.job_id) ?? 'none' }));
  // A job that takes people already works. A paused one in a draft is left out of the campaign.
  const toPrepare = jobs.filter(({ job, preparation }) =>
    isDraft ? job.status === 'active' : job.status === 'inactive' && preparation !== 'ready',
  );
  const ready = jobs.filter(({ preparation }) => preparation === 'ready').map(({ job }) => job);
  // What a job lacks until AI is done is not something to fix by hand.
  const canFix = (item: MissingItem) => item.step === 'job' || !item.job_id || states.get(item.job_id) === 'ready';

  return (
    <>
      {toPrepare.length > 0 && <PreparationPanel campaignId={campaign.id} jobs={toPrepare} />}

      <Panel aria-labelledby="monitoring-title">
        <h2 id="monitoring-title">Monitoring</h2>
        <p>The same for every step. Warnings are checked by a person, and never reject anyone by themselves.</p>
        {!setup.monitoring && <p className="text-muted-foreground">You can choose once a job is prepared.</p>}
        <fieldset disabled={monitoring.isPending || !setup.monitoring} className="flex min-w-0 flex-col gap-3">
          <legend className="sr-only">Monitoring</legend>
          {MONITORING.map(({ value, label, text }) => (
            <OptionCard
              key={value}
              type="radio"
              name="monitoring"
              checked={chosen === value}
              description={text}
              onChange={() => monitoring.mutate(value, { onError: (error) => notify.danger(errorText(error)) })}
            >
              {label}
            </OptionCard>
          ))}
        </fieldset>
      </Panel>

      <ReviewersPanel campaign={campaign} reviewers={setup.reviewers} />
      <NoticePreview key={ready.map((job) => job.job_id).join()} campaign={{ ...campaign, jobs: ready }} />

      {isDraft && (
        <Panel tone="sun" aria-labelledby="publish-title">
          <h2 id="publish-title">Publish</h2>
          <AsyncContent
            data={missing.data}
            error={missing.error}
            onRetry={() => void missing.refetch()}
            loadingLabel="Checking what is left…"
          >
            {({ missing: items }) => (
              <>
                {items.some(canFix) && (
                  <>
                    <p>These are still missing:</p>
                    <ul className="list-disc pl-5">
                      {items.filter(canFix).map((item) => (
                        <li key={`${item.step}-${item.job_id}-${item.text}`} className="wrap-break-word">
                          {item.text}
                        </li>
                      ))}
                    </ul>
                  </>
                )}
                {items.length > 0 && !items.some(canFix) && (
                  <p>You can publish when the test and interview of every job are ready.</p>
                )}
                {!items.length && (
                  <p>Everything is ready. After publishing, people can apply with the campaign&apos;s link.</p>
                )}
                <Button
                  type="button"
                  className="self-start max-sm:w-full"
                  disabled={items.length > 0 || missing.isFetching || publish.isPending}
                  aria-busy={publish.isPending}
                  onClick={() =>
                    publish.mutate(campaign.id, {
                      onSuccess: () => {
                        notify.success('Published.');
                        router.replace(`/campaigns/${campaign.id}`);
                      },
                      onError: (error) => notify.danger(errorText(error)),
                    })
                  }
                >
                  {publish.isPending && (
                    <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />
                  )}
                  Publish campaign
                </Button>
              </>
            )}
          </AsyncContent>
        </Panel>
      )}
      <Button type="button" variant="outline" className="self-start max-sm:w-full" onClick={onBack}>
        Back: details and jobs
      </Button>
    </>
  );
}
