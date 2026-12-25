'use client';

import { CopyIcon, DownloadIcon, ExternalLinkIcon } from 'lucide-react';

import { Panel } from '@/components/panel';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { copyLink } from '@/lib/copyLink';
import { notify } from '@/lib/notify';

import { useCampaignQr } from '../../api/hooks/useCampaignQr';
import type { Campaign } from '../../types';
import { downloadQr, toQrImage } from '../../qrImage';

type ApplyLinkPanelProps = { campaign: Campaign; slug: string; url: string };

export function ApplyLinkPanel({ campaign, slug, url }: ApplyLinkPanelProps) {
  const qr = useCampaignQr(campaign.id);
  const image = qr.data && toQrImage(qr.data.svg);
  const save = (source: string) =>
    downloadQr(source, `${slug}-qr.png`).catch(() => notify.danger('Could not save the QR code. Please try again.'));

  const problem =
    campaign.status === 'closed'
      ? 'This campaign is closed. The page says that hiring has ended.'
      : campaign.status === 'paused'
        ? 'This campaign is paused. Nobody can apply until you resume it.'
        : !campaign.registration_enabled && 'The link is switched off. Only your team can add people.';

  return (
    <Panel tone="mint" aria-labelledby="apply-link">
      <div className="space-y-1">
        <h2 id="apply-link">Link to apply</h2>
        <p>One link for all positions. Share it with colleges, on job sites or on a poster.</p>
      </div>
      {problem && <p className="rounded-lg bg-warning px-3.5 py-2.5 text-warning-foreground">{problem}</p>}
      <div className="flex flex-wrap items-center gap-5">
        {/* eslint-disable-next-line @next/next/no-img-element -- a data address, nothing to optimise */}
        {image && <img src={image} alt="QR code of the link to apply" className="size-32 rounded-lg bg-white p-2" />}
        {qr.isPending && <Skeleton className="size-32 rounded-lg" />}
        <div className="flex min-w-0 flex-1 basis-56 flex-col gap-3">
          <TextInput label="Campaign link" value={url} readOnly onFocus={(event) => event.currentTarget.select()} />
          <Button type="button" className="self-start" onClick={() => void copyLink(url)}>
            <CopyIcon aria-hidden />
            Copy link
          </Button>
        </div>
      </div>
      <div className="flex flex-wrap gap-3">
        {qr.error ? (
          <Button type="button" variant="outline" onClick={() => void qr.refetch()} disabled={qr.isFetching}>
            Load the QR code again
          </Button>
        ) : (
          <Button type="button" variant="outline" disabled={!image} onClick={() => image && void save(image)}>
            <DownloadIcon aria-hidden />
            Download QR code
          </Button>
        )}
        <Button
          variant="outline"
          nativeButton={false}
          render={<a href={`/j/${encodeURIComponent(slug)}`} target="_blank" rel="noreferrer" />}
        >
          <ExternalLinkIcon aria-hidden />
          View the apply page
          <span className="sr-only"> in a new tab</span>
        </Button>
      </div>
    </Panel>
  );
}
