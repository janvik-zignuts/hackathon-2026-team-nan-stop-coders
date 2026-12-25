'use client';

import { RefreshCwIcon } from 'lucide-react';
import type { ComponentProps } from 'react';

import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useMakeAgain } from '../api/hooks/useMakeAgain';

type MakeAgainButtonProps = Pick<ComponentProps<typeof Button>, 'variant' | 'children'> & { applicationId: string };

/** Show it only when the report's `can_make_again` is true. */
export function MakeAgainButton({ applicationId, children = 'Make again', variant }: MakeAgainButtonProps) {
  const makeAgain = useMakeAgain();
  return (
    <Button
      type="button"
      variant={variant}
      className="print:hidden"
      disabled={makeAgain.isPending}
      aria-busy={makeAgain.isPending}
      onClick={() => makeAgain.mutate(applicationId, { onError: (error) => notify.danger(error.message) })}
    >
      <RefreshCwIcon aria-hidden />
      {children}
    </Button>
  );
}
