'use client';

import { LoaderCircleIcon, SparklesIcon } from 'lucide-react';
import { useState } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { MIN_DESCRIPTION_WORDS } from '@/lib/jobDescription';
import { notify } from '@/lib/notify';

import { useSuggest } from '../../api/hooks/useSuggest';
import { useSuggestionWork } from '../../api/hooks/useSuggestionWork';
import { errorText } from '../../display';
import type { Campaign, CampaignJob, JobSetup } from '../../types';

/** The backend's own limit, in characters. Older descriptions can be shorter than the 40 words asked for now. */
const MIN_DESCRIPTION = 40;

type SuggestionsProps = { campaign: Campaign; job: CampaignJob; setup: JobSetup };

/** Asks AI for skills, steps and questions, then waits for them. */
export function Suggestions({ campaign, job, setup }: SuggestionsProps) {
  const suggest = useSuggest(campaign.id, job.job_id);
  const [isConfirming, setIsConfirming] = useState(false);
  const latest = setup.suggestion_job;
  const isRunningThere = latest?.status === 'queued' || latest?.status === 'running';
  // Also set when the page is opened while the work is still going on.
  const workId = suggest.data?.job_id ?? (isRunningThere ? latest.id : null);
  const work = useSuggestionWork(workId);
  const status = work.data?.status;
  const isWorking = suggest.isPending || (!!workId && status !== 'done' && status !== 'failed' && !work.isError);
  const failed = status === 'failed' || (!workId && latest?.status === 'failed');
  const hasDescription = job.description.trim().length >= MIN_DESCRIPTION;

  const start = (replaceEdits: boolean) => {
    setIsConfirming(false);
    suggest.mutate(replaceEdits, { onError: (error) => notify.danger(errorText(error)) });
  };

  if (campaign.status !== 'draft' && setup.skills.length) return null;

  return (
    <Panel tone="mint" aria-labelledby="suggest-title">
      <h2 id="suggest-title">Suggestions</h2>
      <p>AI reads the job description and suggests skills, steps and questions. You check and approve them.</p>
      {!hasDescription && (
        <p>
          First write a job description of at least {MIN_DESCRIPTION_WORDS} words in &quot;1. Details and jobs&quot;.
        </p>
      )}
      {setup.suggestions_simulated && !isWorking && (
        <p>These came from a prepared template, not from AI. Check them closely.</p>
      )}
      <p role="status" className="empty:hidden">
        {isWorking && 'Working on it. This can take a minute.'}
        {failed && !isWorking && 'The suggestions could not be made. Try again.'}
        {work.error && errorText(work.error)}
      </p>
      <Button
        type="button"
        className="self-start max-sm:w-full"
        disabled={!hasDescription || isWorking || setup.is_locked}
        aria-busy={isWorking}
        onClick={() => (setup.skills.length ? setIsConfirming(true) : start(false))}
      >
        {isWorking ? (
          <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />
        ) : (
          <SparklesIcon aria-hidden />
        )}
        {latest ? 'Suggest again' : 'Suggest skills and questions'}
      </Button>
      <ConfirmDialog
        open={isConfirming}
        onOpenChange={setIsConfirming}
        title="Replace this job's skills?"
        description="New suggestions replace its skills, also the ones you changed. Questions for a removed skill are deleted."
        confirmLabel="Replace"
        onConfirm={() => start(true)}
      />
    </Panel>
  );
}
