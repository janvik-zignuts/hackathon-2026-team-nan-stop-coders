'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { PlayIcon } from 'lucide-react';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { Note } from '@/components/note';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { cameraEventLabel, whyNotChecked } from '@/lib/cameraChecks';
import { formatDateTime } from '@/lib/formatDate';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { notify } from '@/lib/notify';

import { useIntegrity } from '../api/hooks/useIntegrity';
import { useIntegrityTimeline } from '../api/hooks/useIntegrityTimeline';
import { useRecordingLink } from '../api/hooks/useRecordingLink';
import { useReviewIntegrity } from '../api/hooks/useReviewIntegrity';
import { describeIntegrityItem, formatLength, INTEGRITY_REVIEWS, PICTURE_PROBLEMS } from '../display';
import { integrityReviewSchema, type IntegrityReviewFormInput } from '../schema';
import type { Integrity, IntegrityItem, RecordingLink } from '../types';
import { Player } from './recordingList';

/** Links to pictures work for 5 minutes. */
const LINK_MS = 5 * 60_000;
/** The recording starts a little earlier, so the moment itself is not missed. */
const LEAD_MS = 5000;

const REVIEWS = (['dismissed', 'confirmed'] as const).map((value) => ({
  value,
  label: INTEGRITY_REVIEWS[value].label,
}));

type CameraChecksViewProps = { applicationId: string; interviewId: string };

/** What software noticed in the camera picture. Notes to look at, never proof, and they change no mark. */
export function CameraChecksView({ applicationId, interviewId }: CameraChecksViewProps) {
  const integrity = useIntegrity(interviewId);
  return (
    <AsyncContent
      data={integrity.data}
      error={integrity.error}
      onRetry={() => void integrity.refetch()}
      loadingLabel="Loading the camera checks…"
    >
      {(summary) => {
        const reason = whyNotChecked(summary.status);
        if (reason) return <p>{reason}</p>;
        return <Timeline applicationId={applicationId} interviewId={interviewId} summary={summary} />;
      }}
    </AsyncContent>
  );
}

function Timeline({ applicationId, interviewId, summary }: CameraChecksViewProps & { summary: Integrity }) {
  const timeline = useIntegrityTimeline(interviewId);
  const { camera_off_seconds: offSeconds, is_review_suggested: isSuggested } = summary;
  return (
    <AsyncContent
      data={timeline.data}
      error={timeline.error}
      onRetry={() => void timeline.refetch()}
      loadingLabel="Loading the pictures…"
    >
      {({ items }) => {
        // What the page noticed is in "Notes about the call".
        const ofCamera = items.filter(({ source }) => source === 'camera');
        const noticed = ofCamera.filter(({ is_snapshot }) => !is_snapshot);
        const snapshots = ofCamera.filter(
          ({ is_snapshot, evidence_status }) => is_snapshot && evidence_status !== 'none',
        );
        // Many pictures can fail at the same time, and they share one request.
        const reload = () => void timeline.refetch({ cancelRefetch: false });
        const picture = { loadedAt: timeline.dataUpdatedAt, onExpired: reload };
        return (
          <>
            <Note>
              Software noticed these moments, and it can be wrong. They are not proof and change no mark.
              {isSuggested && ' Please look at them before you decide.'}
            </Note>
            {offSeconds > 0 && <p>The camera was off for {formatLength(offSeconds * 1000)} minutes.</p>}
            <section className="flex flex-col gap-3">
              <h3>What was noticed</h3>
              {noticed.length === 0 ? (
                <p className="text-muted-foreground">
                  {summary.status === 'finished' ? 'Nothing was noticed.' : 'Nothing was noticed so far.'}
                </p>
              ) : (
                <ul className="flex flex-col gap-3">
                  {noticed.map((item) => (
                    <NoticedItem
                      key={item.id}
                      applicationId={applicationId}
                      interviewId={interviewId}
                      item={item}
                      picture={picture}
                    />
                  ))}
                </ul>
              )}
            </section>
            {snapshots.length > 0 && (
              <details>
                <summary className="min-h-11 cursor-pointer py-2.5 font-bold text-primary">
                  Other pictures of the interview ({snapshots.length})
                </summary>
                <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,12rem),1fr))] gap-3 pt-2">
                  {snapshots.map((item) => (
                    <li key={item.id} className="flex min-w-0 flex-col gap-1.5">
                      <Picture item={item} {...picture} />
                      <p className="text-sm text-muted-foreground">
                        {cameraEventLabel(item.type)}, {formatDateTime(item.occurred_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </>
        );
      }}
    </AsyncContent>
  );
}

type PictureSource = {
  /** When the links were made. */
  loadedAt: number;
  /** Asks for new links, which arrive in the item. */
  onExpired: () => void;
};

function Picture({ item, loadedAt, onExpired }: PictureSource & { item: IntegrityItem }) {
  const { snapshot_url: url, evidence_status: status } = item;
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  if (status === 'none') return null;
  const hasFailed = url !== null && url === failedUrl;
  if (!url || hasFailed) {
    return (
      <div className="flex aspect-video w-full flex-col items-center justify-center gap-2 rounded-lg bg-muted p-3 text-center text-sm">
        <p>{(!hasFailed && PICTURE_PROBLEMS[status]) || 'The picture could not be loaded.'}</p>
        {(hasFailed || status === 'pending') && (
          <Button type="button" variant="outline" size="sm" onClick={onExpired}>
            Load again
          </Button>
        )}
      </div>
    );
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element -- a private link that ends soon must not go through the image cache
    <img
      src={url}
      alt={`Camera picture: ${cameraEventLabel(item.type)}`}
      loading="lazy"
      className="aspect-video w-full rounded-lg bg-muted object-contain"
      onError={() => {
        setFailedUrl(url);
        // A picture further down can load after its link has ended. A newer link that fails has another problem.
        if (Date.now() - loadedAt >= LINK_MS) onExpired();
      }}
    />
  );
}

type NoticedItemProps = CameraChecksViewProps & { item: IntegrityItem; picture: PictureSource };

function NoticedItem({ applicationId, interviewId, item, picture }: NoticedItemProps) {
  const [isOpen, setIsOpen] = useState(false);
  const { type, occurred_at, recording, review_status, review_note, reviewed_at, evidence_status } = item;
  const label = cameraEventLabel(type);
  const badge = INTEGRITY_REVIEWS[review_status];
  return (
    <li className="flex min-w-0 flex-wrap gap-4 rounded-lg border p-4">
      {evidence_status !== 'none' && (
        <div className="min-w-0 flex-[1_1_12rem] sm:max-w-72">
          <Picture item={item} {...picture} />
        </div>
      )}
      <div className="flex min-w-0 flex-[2_1_16rem] flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <strong>{label}</strong>
          <Badge variant={badge.variant}>{badge.label}</Badge>
        </div>
        <p className="wrap-anywhere text-muted-foreground">
          {[formatDateTime(occurred_at), ...describeIntegrityItem(item)].join('. ')}.
        </p>
        {review_status !== 'unreviewed' && (review_note || reviewed_at) && (
          <p className="wrap-anywhere text-muted-foreground">
            {reviewed_at && `Checked ${formatDateTime(reviewed_at)}`}
            {review_note && `: ${review_note}`}
          </p>
        )}
        {recording && <Moment applicationId={applicationId} recording={recording} label={label} />}
        {item.can_review &&
          (isOpen ? (
            <ReviewForm interviewId={interviewId} item={item} onDone={() => setIsOpen(false)} />
          ) : (
            <Button type="button" variant="outline" size="sm" className="self-start" onClick={() => setIsOpen(true)}>
              {review_status === 'unreviewed' ? 'Check' : 'Change'}
              <span className="sr-only">
                : {label}, {formatDateTime(occurred_at)}
              </span>
            </Button>
          ))}
      </div>
    </li>
  );
}

type MomentProps = { applicationId: string; recording: NonNullable<IntegrityItem['recording']>; label: string };

/** Plays the recording from just before this moment. */
function Moment({ applicationId, recording: { recording_id, offset_ms }, label }: MomentProps) {
  const askLink = useRecordingLink(applicationId);
  const [link, setLink] = useState<RecordingLink | null>(null);
  const load = () => askLink.mutateAsync(recording_id).then(setLink);
  if (link) {
    return (
      <Player
        link={link}
        isVideo={link.mime_type.startsWith('video/')}
        name={label}
        startMs={Math.max(0, offset_ms - LEAD_MS)}
        onExpired={load}
      />
    );
  }
  return (
    <Button
      type="button"
      size="sm"
      variant="outline"
      className="self-start"
      disabled={askLink.isPending}
      aria-busy={askLink.isPending}
      onClick={() => load().catch((error: Error) => notify.danger(error.message))}
    >
      <PlayIcon aria-hidden />
      Play this moment ({formatLength(offset_ms)})<span className="sr-only">: {label}</span>
    </Button>
  );
}

type ReviewFormProps = { interviewId: string; item: IntegrityItem; onDone: () => void };

function ReviewForm({ interviewId, item, onDone }: ReviewFormProps) {
  const save = useReviewIntegrity(interviewId);
  const form = useForm<IntegrityReviewFormInput>({
    resolver: zodResolver(integrityReviewSchema),
    mode: 'all',
    defaultValues: {
      status: item.review_status === 'unreviewed' ? '' : item.review_status,
      note: item.review_note ?? '',
    },
  });

  const submit = async ({ status, note }: IntegrityReviewFormInput) => {
    if (!status) return;
    try {
      await save.mutateAsync({ eventId: item.id, status, note });
      notify.success('Saved.');
      onDone();
    } catch (error) {
      applyServerErrors(error, ['status', 'note'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-3">
            <SelectField<IntegrityReviewFormInput>
              name="status"
              label="What do you think?"
              options={REVIEWS}
              required
            />
            <TextAreaField<IntegrityReviewFormInput>
              name="note"
              label="Note"
              description="Only your team sees it."
              isOptional
              rows={2}
            />
            <FormError />
            <div className="flex flex-wrap gap-3">
              <SubmitButton pendingLabel="Saving…">Save</SubmitButton>
              <Button type="button" variant="outline" onClick={onDone}>
                Cancel
              </Button>
            </div>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}
