'use client';

import { ArrowLeftIcon, ArrowRightIcon, CircleAlertIcon, CircleCheckIcon, LoaderCircleIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { Alert, AlertDescription } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';

import type { MissingLine } from '../../missing';
import type { Approval } from '../../types';
import { useSetupNavigation } from './setupContext';

/** The title of a step and one sentence that says what to do. */
export function StepIntro({ title, children, badge }: { title: string; children: ReactNode; badge?: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="setup-step-title" tabIndex={-1} className="outline-none">
          {title}
        </h2>
        {badge}
      </div>
      <p className="text-muted-foreground">{children}</p>
    </div>
  );
}

export function ReadyBadge({ approval }: { approval: Approval | null | undefined }) {
  if (!approval) return <Badge variant="warning">Not marked as ready</Badge>;
  return (
    <Badge variant="success" className="whitespace-normal">
      <CircleCheckIcon aria-hidden />
      Ready, checked by {approval.approved_by.name} on {formatDay(approval.approved_at)}
    </Badge>
  );
}

/** Someone else saved while this person was typing. */
export function OutdatedNotice({ onLoadLatest }: { onLoadLatest: () => void }) {
  return (
    <div role="status" className="flex flex-col items-start gap-3 rounded-lg bg-warning p-4 text-warning-foreground">
      <p>
        <strong>Someone else changed this part.</strong> What you entered is still here. Save to keep yours, or load
        their version.
      </p>
      <Button type="button" variant="outline" className="text-foreground" onClick={onLoadLatest}>
        Use their version
      </Button>
    </div>
  );
}

export function ProblemNotice({ children }: { children: ReactNode }) {
  return (
    <Alert variant="destructive">
      <CircleAlertIcon aria-hidden />
      <AlertDescription>{children}</AlertDescription>
    </Alert>
  );
}

/** What is still missing. Each line opens the step that fixes it. */
export function MissingList({ items }: { items: readonly MissingLine[] }) {
  const { goTo } = useSetupNavigation();
  return (
    <ul className="flex flex-col gap-2">
      {items.map(({ text, step, positionId }) => (
        <li key={`${step}-${positionId}-${text}`}>
          <button
            type="button"
            onClick={() => goTo(step, positionId)}
            className="group flex min-h-12 w-full cursor-pointer items-center justify-between gap-3 rounded-lg border bg-background px-4 py-2.5 text-left font-bold text-foreground transition-colors hover:bg-muted"
          >
            <span className="min-w-0 wrap-anywhere">{text}</span>
            <span className="flex shrink-0 items-center gap-1.5 text-primary">
              Fix
              <ArrowRightIcon
                aria-hidden
                className="size-5 transition-transform group-hover:translate-x-0.5 motion-reduce:transition-none"
              />
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}

type StepFooterProps = {
  /** The one main action of the step. */
  label: string;
  onContinue: () => void;
  /** Keeps the changes and stays here. */
  onSave?: () => void;
  isBusy?: boolean;
  isDirty?: boolean;
  /** False for a step that saves nothing by itself. */
  hasSaveState?: boolean;
};

/** Stays at the bottom of the screen: back, whether everything is saved, and the main action. */
export function StepFooter({ label, onContinue, onSave, isBusy, isDirty, hasSaveState = true }: StepFooterProps) {
  const { goBack, isFirst } = useSetupNavigation();
  return (
    <div className="sticky bottom-0 z-10 flex flex-wrap items-center justify-between gap-3 border-t bg-background py-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        {!isFirst && (
          <Button type="button" variant="outline" disabled={isBusy} onClick={goBack}>
            <ArrowLeftIcon aria-hidden />
            Back
          </Button>
        )}
        <p role="status" className="flex items-center gap-2 text-muted-foreground">
          {hasSaveState &&
            (isBusy ? (
              'Saving…'
            ) : isDirty ? (
              'Not saved yet'
            ) : (
              <>
                <CircleCheckIcon aria-hidden className="size-5 text-success-foreground" />
                Saved
              </>
            ))}
        </p>
      </div>
      <div className="flex flex-wrap gap-3">
        {onSave && isDirty && (
          <Button type="button" variant="outline" disabled={isBusy} onClick={onSave}>
            Save for now
          </Button>
        )}
        <Button type="button" disabled={isBusy} aria-busy={isBusy} onClick={() => onContinue()}>
          {isBusy && <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />}
          {label}
        </Button>
      </div>
    </div>
  );
}
