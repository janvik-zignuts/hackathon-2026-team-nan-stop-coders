'use client';

import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';

import { ConfirmDialog } from '@/components/confirmDialog';

import type { SetupStep } from '../../searchParams';
import { SetupContext, type SetupNavigation, type SetupSlots } from './setupContext';
import { SetupMenu } from './setupMenu';

/** Without a position, the current one stays. */
export type SetupTarget<S extends SetupStep> = { step: S; position?: string | null; round?: string };

type SetupFrameProps<S extends SetupStep> = {
  slots: SetupSlots;
  steps: readonly S[];
  labels: Record<S, string>;
  current: S;
  /** What the step is about, such as a position. The step starts again when it changes. */
  subject?: string;
  done: Partial<Record<S, boolean>>;
  isStarting?: boolean;
  /** The step of this setup for any step that a shared part asks for. */
  toStep: (step: SetupStep) => S;
  onMove: (target: SetupTarget<S>) => void;
  /** After the last step. */
  onFinish?: () => void;
  children: ReactNode;
};

/** The menu, the current step, and the question before typed changes are lost. For a campaign and for an opening. */
export function SetupFrame<S extends SetupStep>({
  slots,
  steps,
  labels,
  current,
  subject = '',
  done,
  isStarting,
  toStep,
  onMove,
  onFinish,
  children,
}: SetupFrameProps<S>) {
  const hasUnsavedChanges = useRef(false);
  const hasMoved = useRef(false);
  const [blocked, setBlocked] = useState<SetupTarget<S> | null>(null);

  // Tells keyboard and screen reader users that the step changed.
  useEffect(() => {
    if (!hasMoved.current) return;
    hasMoved.current = false;
    const title = document.getElementById('setup-step-title');
    title?.focus({ preventScroll: true });
    title?.scrollIntoView({ block: 'center' });
  }, [current, subject]);

  const move = (target: SetupTarget<S>) => {
    hasUnsavedChanges.current = false;
    hasMoved.current = true;
    onMove(target);
  };

  const goTo: SetupNavigation['goTo'] = (step, position, round) => {
    const target = { step: toStep(step), position, round };
    if (hasUnsavedChanges.current) setBlocked(target);
    else move(target);
  };

  const navigation: SetupNavigation = {
    slots,
    goTo,
    goNext: (round) => {
      if (round) return move({ step: current, round });
      const following = steps.at(steps.indexOf(current) + 1);
      if (following) move({ step: following });
      else onFinish?.();
    },
    goBack: () => goTo(steps[Math.max(0, steps.indexOf(current) - 1)]),
    isFirst: current === steps[0],
    // Stable, because the forms use it in an effect.
    setHasUnsavedChanges: useMemo(() => (hasChanges: boolean) => void (hasUnsavedChanges.current = hasChanges), []),
  };

  return (
    <SetupContext value={navigation}>
      <div className="@container/setup">
        <div className="grid items-start gap-8 @4xl/setup:grid-cols-[16rem_minmax(0,1fr)]">
          {steps.length > 1 && (
            <SetupMenu
              steps={steps}
              labels={labels}
              current={current}
              done={done}
              isStarting={isStarting}
              onSelect={(step) => goTo(step)}
            />
          )}
          <div
            key={`${current}-${subject}`}
            className="flex min-w-0 animate-in flex-col gap-6 duration-200 fade-in motion-reduce:animate-none"
          >
            {children}
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={blocked !== null}
        onOpenChange={(open) => !open && setBlocked(null)}
        title="Leave without saving?"
        description="What you changed in this step is not saved yet."
        confirmLabel="Leave without saving"
        cancelLabel="Stay here"
        onConfirm={() => {
          if (blocked) move(blocked);
          setBlocked(null);
        }}
      />
    </SetupContext>
  );
}
