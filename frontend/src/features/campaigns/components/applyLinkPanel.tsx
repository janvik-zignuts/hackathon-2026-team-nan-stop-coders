'use client';

import { CopyIcon, QrCodeIcon } from 'lucide-react';
import { useId, useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Modal } from '@/components/modal';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { copyLink } from '@/lib/copyLink';

import { useQrCode } from '../api/hooks/useQrCode';
import type { Campaign } from '../types';

export function ApplyLinkPanel({ campaign, link }: { campaign: Campaign; link: string }) {
  const id = useId();
  const [isQrOpen, setIsQrOpen] = useState(false);

  return (
    <Panel tone="mint" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>Link to apply</h2>
      <p>One link for all jobs. Share it with colleges, on job sites or on a poster.</p>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-link`}>Campaign link</Label>
        <Input
          id={`${id}-link`}
          readOnly
          value={link}
          className="bg-background"
          onFocus={(event) => event.target.select()}
        />
      </div>
      <div className="flex flex-wrap gap-3">
        <Button type="button" onClick={() => void copyLink(link)}>
          <CopyIcon aria-hidden />
          Copy link
        </Button>
        <Button type="button" variant="outline" onClick={() => setIsQrOpen(true)}>
          <QrCodeIcon aria-hidden />
          QR code
        </Button>
        <Button variant="ghost" nativeButton={false} render={<a href={link} target="_blank" rel="noreferrer" />}>
          View the apply page
        </Button>
      </div>
      <Modal open={isQrOpen} onOpenChange={setIsQrOpen} title="QR code" description="It opens the apply page.">
        <QrCode campaign={campaign} />
      </Modal>
    </Panel>
  );
}

function QrCode({ campaign }: { campaign: Campaign }) {
  const qr = useQrCode(campaign.id);
  return (
    <AsyncContent data={qr.data} error={qr.error} onRetry={() => void qr.refetch()} loadingLabel="Making the code…">
      {({ svg }) => {
        // As an image, so nothing inside the file can run.
        const source = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
        return (
          <div className="flex flex-col items-center gap-4">
            {/* eslint-disable-next-line @next/next/no-img-element -- next/image does not optimise SVG. */}
            <img src={source} alt="QR code for the apply link" className="size-64 max-w-full bg-white p-2" />
            <Button
              variant="outline"
              nativeButton={false}
              render={<a href={source} download={`${campaign.name || 'campaign'}-qr.svg`} />}
            >
              Download
            </Button>
          </div>
        );
      }}
    </AsyncContent>
  );
}
