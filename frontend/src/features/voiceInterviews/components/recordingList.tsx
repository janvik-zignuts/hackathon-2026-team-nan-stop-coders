'use client';

import { PlayIcon } from 'lucide-react';
import { useRef, useState } from 'react';

import { Button } from '@/components/ui/button';
import { formatDateTime } from '@/lib/formatDate';
import { notify } from '@/lib/notify';

import { useRecordingLink } from '../api/hooks/useRecordingLink';
import { useRecordings } from '../api/hooks/useRecordings';
import { formatLength, recordingState } from '../display';
import type { Recording, RecordingLink } from '../types';

/** All recordings of this person. The API does not say which try each one belongs to, so each shows its time. */
export function RecordingList({ applicationId }: { applicationId: string }) {
  const { data, error, refetch } = useRecordings(applicationId);
  if (error && !data) {
    return (
      <div role="alert" className="flex flex-wrap items-center gap-3">
        <p>The recordings could not be loaded. {error.message}</p>
        <Button type="button" variant="outline" size="sm" onClick={() => void refetch()}>
          Try again
        </Button>
      </div>
    );
  }
  if (!data?.length) return null;
  return (
    <section className="flex flex-col gap-3">
      <h3>{data.length === 1 ? 'Recording' : 'Recordings'}</h3>
      <ul className="flex flex-col gap-3">
        {data.map((recording) => (
          <RecordingItem key={recording.id} applicationId={applicationId} recording={recording} />
        ))}
      </ul>
    </section>
  );
}

function RecordingItem({ applicationId, recording }: { applicationId: string; recording: Recording }) {
  const askLink = useRecordingLink(applicationId);
  const [link, setLink] = useState<RecordingLink | null>(null);
  const problem = recordingState(recording);
  const { started_at, duration_ms, mode, part } = recording;
  const name = [
    started_at ? formatDateTime(started_at) : `Part ${part}`,
    duration_ms !== null && formatLength(duration_ms),
    mode === 'video' ? 'video' : 'sound',
  ]
    .filter(Boolean)
    .join(', ');

  const load = () => askLink.mutateAsync(recording.id).then(setLink);

  return (
    <li className="flex min-w-0 flex-col gap-3 rounded-lg bg-muted p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="font-bold">{name}</p>
        {!problem && !link && (
          <Button
            type="button"
            size="sm"
            disabled={askLink.isPending}
            aria-busy={askLink.isPending}
            onClick={() => load().catch((error: Error) => notify.danger(error.message))}
          >
            <PlayIcon aria-hidden />
            Play
            <span className="sr-only"> the recording of {name}</span>
          </Button>
        )}
      </div>
      {problem && <p>{problem}</p>}
      {link && <Player link={link} isVideo={mode === 'video'} name={name} onExpired={load} />}
    </li>
  );
}

type PlayerProps = {
  link: RecordingLink;
  isVideo: boolean;
  name: string;
  /** Where to start, for one moment of it. */
  startMs?: number;
  /** Asks for a new link, which arrives as `link`. */
  onExpired: () => Promise<unknown>;
};

/** The link ends after a few minutes, so a long recording asks for a new one and goes on at the same second. */
export function Player({ link, isVideo, name, startMs = 0, onExpired }: PlayerProps) {
  const [hasFailed, setHasFailed] = useState(false);
  const position = useRef(startMs / 1000);
  const isRenewing = useRef(false);

  const onError = () => {
    // The link was still good, so the browser cannot play this file, or a second link failed too.
    const isExpired = new Date(link.expires_at).getTime() <= Date.now();
    if (!isExpired || isRenewing.current) {
      setHasFailed(true);
      return;
    }
    isRenewing.current = true;
    onExpired().catch(() => setHasFailed(true));
  };

  const tryAgain = () => {
    onExpired().then(
      () => setHasFailed(false),
      (error: Error) => notify.danger(error.message),
    );
  };

  if (hasFailed) {
    return (
      <div role="alert" className="flex flex-wrap items-center gap-3">
        <p>
          The recording did not play. Check your connection, or open this page in
          {isVideo ? ' another browser' : ' Chrome, Edge or Firefox'}.
        </p>
        <Button type="button" variant="outline" size="sm" onClick={tryAgain}>
          Try again
        </Button>
      </div>
    );
  }
  const props = {
    src: link.url,
    controls: true,
    autoPlay: true,
    'aria-label': `Recording of ${name}`,
    onError,
    onTimeUpdate: (event: { currentTarget: HTMLMediaElement }) => {
      position.current = event.currentTarget.currentTime;
    },
    onLoadedMetadata: (event: { currentTarget: HTMLMediaElement }) => {
      isRenewing.current = false;
      if (position.current > 0) event.currentTarget.currentTime = position.current;
    },
  };
  return isVideo ? (
    <video {...props} playsInline className="aspect-video w-full rounded-lg bg-foreground" />
  ) : (
    <audio {...props} className="w-full" />
  );
}
