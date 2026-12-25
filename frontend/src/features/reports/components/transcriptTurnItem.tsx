import { InfoIcon, PlayIcon } from 'lucide-react';
import type { ComponentProps } from 'react';

import { Illustration, type IllustrationName } from '@/components/illustration';
import { Initials } from '@/components/initials';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { formatTime } from '../formatTime';
import type { TranscriptTurn } from '../types';

const AVATARS: Partial<Record<TranscriptTurn['speaker']['role'], IllustrationName>> = {
  hr: 'avatar-anaya',
  expert: 'avatar-kabir',
  management: 'avatar-ritu',
};

const TAG_VARIANTS: Record<NonNullable<TranscriptTurn['tag']>['kind'], ComponentProps<typeof Badge>['variant']> = {
  score: 'success',
  hint: 'sun',
  review: 'warning',
  info: 'secondary',
};

function SpeakerPicture({ speaker: { role, name } }: Pick<TranscriptTurn, 'speaker'>) {
  const avatar = AVATARS[role];
  if (avatar) return <Illustration name={avatar} size={44} />;
  if (role === 'system') {
    return (
      <Initials className="bg-muted text-foreground">
        <InfoIcon className="size-5" />
      </Initials>
    );
  }
  return (
    <Initials>
      {name
        .split(' ')
        .map((part) => part[0])
        .join('')}
    </Initials>
  );
}

type TranscriptTurnItemProps = { turn: TranscriptTurn; isCurrent: boolean; onPlay: () => void };

export function TranscriptTurnItem({ turn, isCurrent, onPlay }: TranscriptTurnItemProps) {
  const time = formatTime(turn.at);
  return (
    <li aria-current={isCurrent || undefined} className="animate-in duration-300 fade-in motion-reduce:animate-none">
      <div
        className={cn(
          'grid grid-cols-[2.75rem_minmax(0,1fr)] items-start gap-x-3 gap-y-1.5 rounded-lg p-2 transition-colors panel:grid-cols-[2.75rem_minmax(0,1fr)_13.125rem] panel:gap-x-5',
          isCurrent && 'bg-sun-soft',
        )}
      >
        <SpeakerPicture speaker={turn.speaker} />
        <div className="flex min-w-0 flex-col gap-1">
          <p>
            <strong>{turn.speaker.name}</strong>{' '}
            <span className={cn('tabular-nums', !isCurrent && 'text-muted-foreground')}>{time}</span>
          </p>
          <p className="text-lg break-words">{turn.text}</p>
        </div>
        <div className="flex flex-col items-start gap-1 max-panel:col-start-2">
          {turn.tag && (
            <Badge variant={TAG_VARIANTS[turn.tag.kind]} className="whitespace-normal">
              {turn.tag.label}
            </Badge>
          )}
          <Button type="button" variant="ghost" className="-ml-3 px-3 tabular-nums" onClick={onPlay}>
            <PlayIcon aria-hidden className="size-4" />
            Play from {time}
          </Button>
        </div>
      </div>
    </li>
  );
}
