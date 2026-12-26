'use client';

import { createContext, useContext, type ReactNode } from 'react';

import type { SetupStep } from '../../searchParams';

/** Parts that belong to other features. The page passes them in. */
export type SetupSlots = {
  renderQuestions: (props: {
    campaignId: string;
    jobId: string;
    /** Only this round. Without it, every round with questions. */
    stepId?: string;
    isLocked: boolean;
    canEdit: boolean;
  }) => ReactNode;
};

export type SetupNavigation = {
  /** Opens a step, or the closest one that this setup has. Asks first when something was typed and not saved. */
  goTo: (step: SetupStep, positionId?: string | null, roundId?: string) => void;
  /** The given round of this step, or the next step. After the last one it leaves the setup. Only call it when nothing is left to save. */
  goNext: (roundId?: string) => void;
  goBack: () => void;
  isFirst: boolean;
  setHasUnsavedChanges: (hasChanges: boolean) => void;
  slots: SetupSlots;
};

export const SetupContext = createContext<SetupNavigation | null>(null);

export function useSetupNavigation(): SetupNavigation {
  const navigation = useContext(SetupContext);
  if (!navigation) throw new Error('useSetupNavigation needs a SetupFrame around it.');
  return navigation;
}
