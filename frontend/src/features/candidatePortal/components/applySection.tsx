'use client';

import { MailCheckIcon } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { HeroBand } from '@/components/heroBand';
import { Initials } from '@/components/initials';
import { Panel } from '@/components/panel';
import { PublicPage } from '@/components/publicPage';
import { SplitLayout } from '@/components/splitLayout';
import { ApiError } from '@/lib/api/errors';
import { formatDay } from '@/lib/formatDate';
import { notify } from '@/lib/notify';

import { useApply } from '../api/hooks/useApply';
import { usePublicCampaign } from '../api/hooks/usePublicCampaign';
import { rememberSlug } from '../lastSlug';
import type { PublicCampaign } from '../types';
import { ApplyForm } from './applyForm';
import { SendLinkForm } from './sendLinkForm';

export function ApplySection({ slug }: { slug: string }) {
  const campaign = usePublicCampaign(slug);
  const { data } = campaign;
  return (
    <PublicPage context={data?.organisation_name}>
      <AsyncContent
        data={data}
        error={campaign.error}
        onRetry={() => void campaign.refetch()}
        loadingLabel="Loading the jobs…"
      >
        {(loaded) => <Apply slug={slug} campaign={loaded} onClosed={() => void campaign.refetch()} />}
      </AsyncContent>
    </PublicPage>
  );
}

function closedText({ state, opens_on: opensOn, closes_on: closesOn }: PublicCampaign) {
  if (state === 'not_open') return opensOn ? `It opens on ${formatDay(opensOn)}.` : 'It is not open yet.';
  if (state === 'paused') return 'It is paused for now. Please come back later.';
  return closesOn ? `It closed on ${formatDay(closesOn)}.` : 'It is closed.';
}

function Apply({ slug, campaign, onClosed }: { slug: string; campaign: PublicCampaign; onClosed: () => void }) {
  const router = useRouter();
  const apply = useApply(slug);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const { details } = campaign;

  useEffect(() => rememberSlug(slug), [slug]);

  if (sentTo) {
    return (
      <Panel tone="mint" role="status" className="items-start">
        <MailCheckIcon aria-hidden className="size-12 text-primary" />
        <h1>Check your email</h1>
        <p className="text-lg wrap-break-word">We sent a personal link to {sentTo}. Open it to see your application.</p>
      </Panel>
    );
  }

  const submit = async (form: FormData, email: string) => {
    try {
      const result = await apply.mutateAsync(form);
      if (result.status === 'check_email') {
        setSentTo(email);
        window.scrollTo({ top: 0 });
        return;
      }
      if (result.resume_saved === false) notify.warning('You applied, but your resume could not be saved.');
      router.push('/candidate');
    } catch (error) {
      // The campaign closed or was paused while the form was open.
      if (error instanceof ApiError && error.status === 409) onClosed();
      throw error;
    }
  };

  return (
    <>
      <HeroBand
        title={campaign.name}
        description={`Jobs at ${campaign.organisation_name}${
          campaign.closes_on && campaign.state === 'open' ? `. Apply until ${formatDay(campaign.closes_on)}.` : '.'
        }`}
        picture={
          // eslint-disable-next-line @next/next/no-img-element -- next/image does not optimise SVG.
          <img src="/brand/interviewers.svg" alt="" className="mx-auto h-auto w-full max-w-80" />
        }
      />
      {details?.description && <p className="wrap-break-word whitespace-pre-line">{details.description}</p>}
      {campaign.state !== 'open' || !details ? (
        <Panel tone="muted">
          <h2>You cannot apply now</h2>
          <p>{closedText(campaign)}</p>
          <h3>Already applied?</h3>
          <SendLinkForm slug={slug} />
        </Panel>
      ) : (
        <SplitLayout>
          <ApplyForm details={details} onSubmit={submit} />
          <Panel as="aside" tone="muted">
            <h2>What happens next</h2>
            <ol className="flex flex-col gap-4">
              {[
                ['You get your own page', 'It shows what to do next. We also email you a link to it.'],
                ['You do the steps', 'Each job lists its steps and how long they take.'],
                ['A person decides', `The hiring team at ${campaign.organisation_name} decides, not the AI.`],
              ].map(([title, text], index) => (
                <li key={title} className="flex items-start gap-3">
                  <Initials className="size-9">{index + 1}</Initials>
                  <div className="min-w-0">
                    <strong>{title}</strong>
                    <p>{text}</p>
                  </div>
                </li>
              ))}
            </ol>
            <h3>Already applied?</h3>
            <SendLinkForm slug={slug} />
          </Panel>
        </SplitLayout>
      )}
    </>
  );
}
