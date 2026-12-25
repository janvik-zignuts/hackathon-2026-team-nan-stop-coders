'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { BarList } from '@/components/barList';
import { ConfirmDialog } from '@/components/confirmDialog';
import { KeyValueList } from '@/components/keyValueList';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { stageDisplay, STAGES } from '@/lib/candidateStage';
import { notify } from '@/lib/notify';
import { plural } from '@/lib/plural';
import { Can } from '@/lib/rbac/can';

import { useSetStatus } from '../api/hooks/useSetStatus';
import { useCopyCampaign } from '../api/hooks/useCopyCampaign';
import { useCampaign } from '../api/hooks/useCampaign';
import { useProgress } from '../api/hooks/useProgress';
import { campaignStatusDisplay, datesText, errorText, stepLabels } from '../display';
import { type Campaign, type CampaignJob, type CampaignStatus } from '../types';
import { ApplyLinkPanel } from './applyLinkPanel';
import { CampaignCandidatesSection } from './campaignCandidatesSection';
import { CampaignResultsSection } from './campaignResultsSection';
import { ReviewersPanel } from './reviewersPanel';

export function CampaignDetailSection({ campaignId }: { campaignId: string }) {
  const campaign = useCampaign(campaignId);
  return (
    <AsyncContent
      data={campaign.data}
      error={campaign.error}
      onRetry={() => void campaign.refetch()}
      loadingLabel="Loading the campaign…"
    >
      {(data) => <CampaignDetail campaign={data} />}
    </AsyncContent>
  );
}

type StatusChange = { status: CampaignStatus; title: string; description: string; label: string };

const PAUSE: StatusChange = {
  status: 'paused',
  title: 'Pause this campaign?',
  description: 'No one new can apply until you resume it.',
  label: 'Pause',
};
const RESUME: StatusChange = {
  status: 'published',
  title: 'Resume this campaign?',
  description: 'People can apply again.',
  label: 'Resume',
};
const CLOSE: StatusChange = {
  status: 'closed',
  title: 'Close this campaign?',
  description: 'It stops taking applications and cannot be opened again.',
  label: 'Close campaign',
};

function CampaignDetail({ campaign }: { campaign: Campaign }) {
  const router = useRouter();
  const { label, variant } = campaignStatusDisplay[campaign.status];
  const isDraft = campaign.status === 'draft';
  const setStatus = useSetStatus(campaign.id);
  const copy = useCopyCampaign();
  const [change, setChange] = useState<StatusChange | null>(null);
  const link = campaign.setup?.public_url;
  const onError = (error: unknown) => notify.danger(errorText(error));

  const changes =
    campaign.status === 'published' ? [PAUSE, CLOSE] : campaign.status === 'paused' ? [RESUME, CLOSE] : [];

  return (
    <>
      <PageHeader
        title={campaign.name || 'Untitled campaign'}
        description={`${plural(campaign.jobs.length, 'job')}, ${plural(campaign.openings, 'opening')}. ${datesText(campaign)}.`}
        actions={
          <>
            <Badge variant={variant}>{label}</Badge>
            <Can permissions={['campaigns.update']}>
              {campaign.status !== 'closed' && (
                <Button
                  variant={isDraft ? 'default' : 'outline'}
                  nativeButton={false}
                  render={<Link href={`/campaigns/${campaign.id}/setup${isDraft ? '' : '?step=details'}`} />}
                >
                  {isDraft ? 'Finish setup' : 'Edit campaign'}
                </Button>
              )}
              {changes.map((item) => (
                <Button key={item.status} type="button" variant="outline" onClick={() => setChange(item)}>
                  {item.label}
                </Button>
              ))}
            </Can>
            <Can permissions={['campaigns.create']}>
              <Button
                type="button"
                variant="ghost"
                disabled={copy.isPending || copy.isSuccess}
                onClick={() =>
                  copy.mutate(campaign.id, {
                    onSuccess: (created) => {
                      notify.success('Copied. This is the new draft.');
                      router.push(`/campaigns/${created.id}/setup`);
                    },
                    onError,
                  })
                }
              >
                Copy campaign
              </Button>
            </Can>
          </>
        }
      />

      {!isDraft && (
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-2">
          {link && <ApplyLinkPanel campaign={campaign} link={link} />}
          <ProgressPanel campaignId={campaign.id} />
        </div>
      )}

      {!isDraft && (
        <Can permissions={['dashboard.read']}>
          <CampaignResultsSection campaign={campaign} />
        </Can>
      )}

      {campaign.rules_in_words.length > 0 && (
        <Panel aria-labelledby="who-title">
          <h2 id="who-title">Who can apply</h2>
          <ul className="list-disc pl-5">
            {campaign.rules_in_words.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </Panel>
      )}

      {campaign.setup && !isDraft && <ReviewersPanel campaign={campaign} reviewers={campaign.setup.reviewers} />}

      <section aria-labelledby="jobs-title" className="flex flex-col gap-4">
        <h2 id="jobs-title">Jobs in this campaign</h2>
        {campaign.jobs.length ? (
          <ul className="grid grid-cols-[repeat(auto-fit,minmax(min(16rem,100%),1fr))] gap-3">
            {campaign.jobs.map((job) => (
              <JobSummary key={job.job_id} job={job} />
            ))}
          </ul>
        ) : (
          <p className="text-muted-foreground">No jobs yet.</p>
        )}
      </section>

      {!isDraft && (
        <Can anyPermission={['candidates.read', 'candidates.review']}>
          <CampaignCandidatesSection campaign={campaign} />
        </Can>
      )}

      <ConfirmDialog
        open={!!change}
        onOpenChange={(open) => !open && setChange(null)}
        title={change?.title ?? ''}
        description={change?.description}
        confirmLabel={change?.label}
        confirmVariant={change?.status === 'closed' ? 'destructive' : 'default'}
        isConfirming={setStatus.isPending}
        onConfirm={() => change && setStatus.mutate(change.status, { onError, onSettled: () => setChange(null) })}
      />
    </>
  );
}

function ProgressPanel({ campaignId }: { campaignId: string }) {
  const progress = useProgress(campaignId);
  return (
    <Panel aria-labelledby="progress-title">
      <h2 id="progress-title">Progress</h2>
      <AsyncContent data={progress.data} error={progress.error} onRetry={() => void progress.refetch()}>
        {({ applied, tested, interviewed, selected, on_hold: onHold, stages }) => {
          if (!applied)
            return <p className="text-muted-foreground">No one has applied yet. Share the link to start.</p>;
          const most = Math.max(1, ...Object.values(stages));
          return (
            <>
              <KeyValueList
                items={[
                  { label: 'Applied', value: applied },
                  ...(tested === null ? [] : [{ label: 'Finished the test', value: tested }]),
                  ...(interviewed === null ? [] : [{ label: 'Finished the interview', value: interviewed }]),
                  { label: 'Selected', value: selected },
                  { label: 'On hold', value: onHold },
                ]}
              />
              <h3>Where they are now</h3>
              <BarList
                items={STAGES.map((stage) => {
                  const count = stages[stage] ?? 0;
                  const text = stageDisplay[stage].label;
                  return {
                    key: stage,
                    label: text,
                    percent: (count / most) * 100,
                    value: count,
                    barLabel: `${text}: ${count}`,
                  };
                })}
              />
            </>
          );
        }}
      </AsyncContent>
    </Panel>
  );
}

function JobSummary({ job }: { job: CampaignJob }) {
  return (
    <li className="flex min-w-0 flex-col gap-3 rounded-xl border bg-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <strong className="text-lg wrap-break-word">{job.title || 'Untitled job'}</strong>
        <Badge variant={job.status === 'active' ? 'success' : 'secondary'}>
          {job.status === 'active' ? 'Open' : 'Not taking new people'}
        </Badge>
      </div>
      <p>{plural(job.openings, 'opening')}</p>
      <p className="text-muted-foreground">
        {job.steps.map((step) => `${stepLabels[step.kind]}, ${step.minutes} min`).join('. ') || 'No steps yet'}
      </p>
    </li>
  );
}
