'use client';

import { ShieldCheckIcon } from 'lucide-react';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { EmptyState } from '@/components/emptyState';
import { Modal } from '@/components/modal';
import { Panel } from '@/components/panel';
import { PanelSkeleton } from '@/components/skeletons';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatRecent } from '@/lib/formatDate';
import { notify } from '@/lib/notify';

import { useWarnings } from '../api/hooks/useWarnings';
import { countOf, REVIEW_DISPLAY, STEP_NAMES, WARNING_TITLES } from '../labels';
import type { Report, SessionWarning } from '../types';
import { WarningReviewForm } from './warningReviewForm';

export function ChecksTab({ report }: { report: Report }) {
  const { data, error, refetch } = useWarnings(report.id);
  const [reviewing, setReviewing] = useState<SessionWarning | null>(null);

  return (
    <AsyncContent
      data={data}
      error={error}
      onRetry={() => void refetch()}
      loadingLabel="Loading the warnings…"
      skeleton={
        <>
          <PanelSkeleton rows={2} />
          <PanelSkeleton rows={2} />
        </>
      }
    >
      {({ items, to_check }) =>
        items.length ? (
          <div className="flex flex-col gap-4">
            <div>
              <h2>{to_check ? `${countOf(to_check, 'warning')} to check` : 'Every warning is checked'}</h2>
              <p className="text-muted-foreground">
                What we noted while they answered. A warning never changes a mark. You say what it means.
              </p>
            </div>
            <ul className="flex flex-col gap-4">
              {/* The open ones first. Both groups stay in the order in which they happened. */}
              {[...items.filter(({ review }) => !review), ...items.filter(({ review }) => review)].map((warning) => (
                <WarningCard
                  key={warning.id}
                  warning={warning}
                  onReview={report.withdrawn_at ? undefined : () => setReviewing(warning)}
                />
              ))}
            </ul>
            <Modal
              open={!!reviewing}
              onOpenChange={(open) => !open && setReviewing(null)}
              title={reviewing ? WARNING_TITLES[reviewing.type] : 'Warning'}
              description="What do you think about it? You can change it later."
            >
              {reviewing && (
                <WarningReviewForm
                  applicationId={report.id}
                  warning={reviewing}
                  onDone={() => {
                    notify.success('Warning checked.');
                    setReviewing(null);
                  }}
                />
              )}
            </Modal>
          </div>
        ) : (
          <EmptyState
            icon={<ShieldCheckIcon />}
            title="No warnings"
            description="Nothing unusual was noted while they answered."
          />
        )
      }
    </AsyncContent>
  );
}

function WarningCard({ warning, onReview }: { warning: SessionWarning; onReview?: () => void }) {
  const { type, step_kind, attempt_number, place, happened_at, seconds, characters } = warning;
  const { explanation, review, review_note, reviewed_by } = warning;
  const facts = [
    `${STEP_NAMES[step_kind]}${attempt_number > 1 ? `, try ${attempt_number}` : ''}`,
    place,
    formatRecent(happened_at),
    seconds !== null && `for ${countOf(seconds, 'second')}`,
    characters !== null && countOf(characters, 'character'),
  ];
  return (
    <li>
      <Panel as="article" tone={review ? 'default' : 'sun'}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 flex-[1_1_14rem]">
            <h3>{WARNING_TITLES[type]}</h3>
            <p className="wrap-anywhere">{facts.filter(Boolean).join(' · ')}</p>
          </div>
          <Badge variant={review ? REVIEW_DISPLAY[review].variant : 'plain'}>
            {review ? REVIEW_DISPLAY[review].label : 'To check'}
          </Badge>
        </div>
        {explanation && (
          <p className="wrap-anywhere">
            <strong>They say: </strong>“{explanation}”
          </p>
        )}
        {review && (reviewed_by || review_note) && (
          <p className="wrap-anywhere">
            {reviewed_by && <strong>{reviewed_by}: </strong>}
            {review_note || 'Checked, without a note.'}
          </p>
        )}
        {onReview && (
          <Button type="button" variant="outline" className="self-start" onClick={onReview}>
            {review ? 'Change' : 'Check it'}
            <span className="sr-only">
              , {WARNING_TITLES[type]}, {place}
            </span>
          </Button>
        )}
      </Panel>
    </li>
  );
}
