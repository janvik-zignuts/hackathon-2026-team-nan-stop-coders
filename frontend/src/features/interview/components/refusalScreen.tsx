'use client';

import { CalendarXIcon, FileTextIcon } from 'lucide-react';

import { Button } from '@/components/ui/button';
import type { ApiError } from '@/lib/api/errors';

import type { CallWord } from '../format';
import { useFocusOnMount } from '../useFocusOnMount';
import { MessageScreen } from './messageScreen';

type RefusalScreenProps = { refusal: ApiError; call: CallWord; company: string; onRetry: () => void };

/** The call cannot start, and trying again at once would not help. */
export function RefusalScreen({ refusal, call, company, onRetry }: RefusalScreenProps) {
  const titleRef = useFocusOnMount<HTMLHeadingElement>();

  // These two go on somewhere else, so there is nothing to check again.
  if (refusal.reason === 'text_only' || refusal.reason === 'started_in_writing') {
    return (
      <MessageScreen
        titleRef={titleRef}
        icon={<FileTextIcon />}
        title={refusal.reason === 'text_only' ? `This ${call} is in writing` : 'You already started in writing'}
        text={refusal.message}
      />
    );
  }

  const isClosed = refusal.reason === 'not_open';
  return (
    <MessageScreen
      titleRef={titleRef}
      icon={<CalendarXIcon />}
      title={isClosed ? `This ${call} is not open` : `Your ${call} cannot start yet`}
      text={
        isClosed
          ? `Please contact ${company}. They can tell you what to do next.`
          : `You did nothing wrong. Please contact ${company}. When they have solved it, check again here.`
      }
    >
      <Button type="button" variant="outline" onClick={onRetry}>
        Check again
      </Button>
    </MessageScreen>
  );
}
