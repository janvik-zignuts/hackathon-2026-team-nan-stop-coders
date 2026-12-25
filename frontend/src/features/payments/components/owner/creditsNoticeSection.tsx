'use client';

import Link from 'next/link';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/lib/auth/useAuth';
import { cn } from '@/lib/utils';

import { useOwnBilling } from '../../api/hooks/useOwnBilling';
import { getCreditMessage } from '../../display';
import { OpenOrderNotice } from './openOrderNotice';

/**
 * The owner's credits on the dashboard, from the first login on: the free ones, then what to do without any.
 * Shows nothing while it loads or fails, because the dashboard works without it.
 */
function CreditsNotice() {
  const { data } = useOwnBilling();
  if (!data) return null;
  if (data.open_order) return <OpenOrderNotice order={data.open_order} />;

  const message = getCreditMessage(data);
  if (!message) return null;

  const { stage, title, description } = message;
  const isOut = stage === 'freeUsed' || stage === 'empty';
  return (
    <Panel
      tone={isOut ? 'sun' : 'mint'}
      aria-labelledby="credits-notice-title"
      className={cn('flex-row flex-wrap items-center justify-between', isOut && 'text-sun-foreground')}
    >
      <div className="min-w-0 flex-1 basis-80 space-y-1">
        <h2 id="credits-notice-title" className="text-xl">
          {title}
        </h2>
        <p>{description}</p>
      </div>
      <Button
        variant={isOut ? 'default' : 'outline'}
        className={cn(!isOut && 'text-foreground')}
        nativeButton={false}
        render={<Link href={isOut ? '/billing/buy' : '/billing'} />}
      >
        {isOut ? 'Buy credits' : 'Go to payments'}
      </Button>
    </Panel>
  );
}

/** Only the owner can read the billing: the API refuses everyone else. */
export function CreditsNoticeSection() {
  const { session } = useAuth();
  return session?.is_owner ? <CreditsNotice /> : null;
}
