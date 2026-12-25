'use client';

import { RocketIcon } from 'lucide-react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { KeyValueList } from '@/components/keyValueList';
import { Panel } from '@/components/panel';
import { StatusArt } from '@/components/statusArt';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useMissing } from '../../api/hooks/useMissing';
import { usePublishCampaign } from '../../api/hooks/usePublishCampaign';
import { count, describeSteps, formatDate, getErrorText, getName, getTitle, joinWords } from '../../display';
import { getMissing, readMissing } from '../../missing';
import { getActivePositions } from '../../schema';
import type { EditableCampaign } from '../../types';
import { MissingList, ProblemNotice, StepFooter, StepIntro } from './setupParts';

const getCampaignPath = ({ id }: EditableCampaign) => `/campaigns/${encodeURIComponent(id)}`;

export function PublishStep({ campaign }: { campaign: EditableCampaign }) {
  return campaign.status === 'draft' ? <PublishDraft campaign={campaign} /> : <PublishedReview campaign={campaign} />;
}

function PublishedReview({ campaign }: { campaign: EditableCampaign }) {
  const router = useRouter();
  const waiting = campaign.jobs.filter(({ status }) => status === 'inactive');
  return (
    <>
      <StepIntro title="Review">This campaign is already published. Your changes count at once.</StepIntro>
      {waiting.length > 0 && (
        <Panel as="div" tone="sun">
          <h3>Not taking new people</h3>
          <p>
            {joinWords(waiting.map(getTitle))}. When a position is prepared, open &ldquo;Details and positions&rdquo;
            and choose &ldquo;Take new people&rdquo; in its menu.
          </p>
        </Panel>
      )}
      <Summary campaign={campaign} />
      <StepFooter
        label="Open the campaign"
        onContinue={() => router.push(getCampaignPath(campaign))}
        hasSaveState={false}
      />
    </>
  );
}

function PublishDraft({ campaign }: { campaign: EditableCampaign }) {
  const router = useRouter();
  const missing = useMissing(campaign.id, true);
  const publish = usePublishCampaign(campaign.id);
  const [isAsking, setIsAsking] = useState(false);

  const start = () =>
    publish.mutate(undefined, {
      onSuccess: () => {
        notify.success('Campaign published. Now share the link.');
        router.push(getCampaignPath(campaign));
      },
      onError: () => setIsAsking(false),
    });

  return (
    <>
      <StepIntro title="Review and publish">Publishing creates the link where people apply.</StepIntro>
      <AsyncContent
        data={missing.data}
        error={missing.error}
        onRetry={() => void missing.refetch()}
        loadingLabel="Checking the campaign…"
      >
        {(data) => {
          const lines = data.missing.map((item) => readMissing(item, campaign.jobs));
          return lines.length ? (
            <Panel as="div" tone="sun">
              <h3>{count(lines.length, 'thing')} left to do</h3>
              <MissingList items={lines} />
            </Panel>
          ) : (
            <Panel as="div" tone="mint" className="items-center text-center">
              <StatusArt icon={<RocketIcon />} />
              <h3>Everything is ready</h3>
              <p>Look at the summary once more, then publish.</p>
              <Button type="button" onClick={() => setIsAsking(true)}>
                Publish campaign
              </Button>
            </Panel>
          );
        }}
      </AsyncContent>
      {/* The list above is loaded again after a refusal, so it already shows what is missing. */}
      {publish.error && !getMissing(publish.error).length && (
        <ProblemNotice>{getErrorText(publish.error)}</ProblemNotice>
      )}
      <Summary campaign={campaign} />
      <Button variant="outline" className="self-start" nativeButton={false} render={<Link href="/campaigns" />}>
        Finish later
      </Button>
      <ConfirmDialog
        open={isAsking}
        onOpenChange={setIsAsking}
        title={`Publish ${getName(campaign)}?`}
        description={`People can apply from ${campaign.opens_on ? formatDate(campaign.opens_on) : 'today'}. A published campaign cannot become a draft again, but you can pause or close it.`}
        confirmLabel="Publish campaign"
        cancelLabel="Not yet"
        confirmVariant="default"
        isConfirming={publish.isPending}
        onConfirm={start}
      />
    </>
  );
}

function Summary({ campaign }: { campaign: EditableCampaign }) {
  const { opens_on, closes_on, rules_in_words: rules, setup } = campaign;
  const dates = opens_on && closes_on ? `${formatDate(opens_on)} to ${formatDate(closes_on)}` : 'Not set';
  const checks = { screen: 'Screen only', screen_camera: 'Screen and camera' };
  return (
    <Panel as="div">
      <h3>Summary</h3>
      <KeyValueList
        items={[
          { label: 'Name', value: getName(campaign) },
          { label: 'Dates', value: dates },
          { label: 'Public link', value: campaign.registration_enabled ? 'On' : 'Off' },
          { label: 'Who can apply', value: rules.length ? rules.join('. ') : 'Everyone' },
          { label: 'Fair-play checks', value: setup.monitoring ? checks[setup.monitoring] : 'Not set' },
          {
            label: 'Reviewers',
            value: setup.reviewers.length ? joinWords(setup.reviewers.map(({ name }) => name)) : 'Nobody chosen',
          },
        ]}
      />
      <ul className="flex flex-col gap-2 border-t pt-4 empty:hidden">
        {getActivePositions(campaign).map((position) => (
          <li key={position.job_id}>
            <strong className="wrap-anywhere">{getTitle(position)}</strong>
            <p className="text-muted-foreground">
              {count(position.openings, 'opening')} · {describeSteps(position.steps)}
            </p>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
