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
import type { SetupStepName } from '../../searchParams';
import { isSuggested } from '../../suggested';
import { ReviewersPanel } from '../reviewersPanel';
import { NoticePreview } from './noticePreview';
import type { Campaign, MissingItem, Monitoring, Setup } from '../../types';

const MONITORING: { value: Monitoring; label: string; text: string }[] = [
  { value: 'screen', label: 'Screen only', text: 'Changes of tab and window are noted.' },
  { value: 'screen_camera', label: 'Screen and camera', text: 'The camera is checked too. People are told first.' },
];

/** Which screen fixes each missing item. */
const FIX_STEPS: Record<MissingItem['step'], SetupStepName> = {
  job: 'details',
  suggestions: 'skills',
  questions: 'questions',
};

type PublishStepProps = {
  campaign: Campaign;
  setup: Setup;
  onFix: (step: SetupStepName, jobId: string | null) => void;
};

/** The server says "approve". Where there is no Approve button, the person saves instead. */
function missingText({ text, job_id: jobId }: MissingItem, setup: Setup) {
  const jobs = jobId ? setup.jobs.filter((job) => job.job_id === jobId) : setup.jobs;
  if (jobs.some(isSuggested)) return text;
  return text
    .replace('Approve who can apply', 'Save who can apply')
    .replace('Approve the skills', 'Save the skills')
    .replace('Approve what candidates will do', 'Save the hiring steps');
}

export function PublishStep({ campaign, setup, onFix }: PublishStepProps) {
  const router = useRouter();
  const missing = useMissing(campaign.id);
  const monitoring = useSaveMonitoring(campaign.id);
  const publish = usePublishCampaign();
  const isDraft = campaign.status === 'draft';
  const chosen = monitoring.isPending ? monitoring.variables : setup.monitoring;

  return (
    <>
      <Panel aria-labelledby="monitoring-title">
        <h2 id="monitoring-title">Monitoring</h2>
        <p>The same for every step. Warnings are checked by a person, and never reject anyone by themselves.</p>
        <fieldset disabled={monitoring.isPending} className="flex min-w-0 flex-col gap-3">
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
      <NoticePreview campaign={campaign} />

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
                {items.length ? (
                  <>
                    <p>These are still missing:</p>
                    <ul className="flex flex-col gap-2">
                      {items.map((item) => (
                        <li
                          key={`${item.step}-${item.job_id}-${item.text}`}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border bg-card p-3 text-foreground"
                        >
                          <span className="min-w-0 wrap-break-word">{missingText(item, setup)}</span>
                          <Button
                            type="button"
                            variant="outline"
                            onClick={() => onFix(FIX_STEPS[item.step], item.job_id)}
                          >
                            Fix<span className="sr-only">: {missingText(item, setup)}</span>
                          </Button>
                        </li>
                      ))}
                    </ul>
                  </>
                ) : (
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
    </>
  );
}
