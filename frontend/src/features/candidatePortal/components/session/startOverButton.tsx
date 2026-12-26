'use client';

import { useState } from 'react';

import { EditorButton } from '@/components/editorButton';

type StartOverButtonProps = {
  value: string;
  /** What the person started with. */
  original: string;
  disabled?: boolean;
  onChange: (value: string) => void;
};

/** Goes back to the first code, and takes that back with a second click. Give it a `key` for each file or language. */
export function StartOverButton({ value, original, disabled, onChange }: StartOverButtonProps) {
  const [before, setBefore] = useState<string | null>(null);
  const canUndo = before !== null && value === original;

  return (
    <EditorButton
      disabled={disabled || (!canUndo && value === original)}
      onClick={() => {
        setBefore(canUndo ? null : value);
        onChange(canUndo ? before : original);
      }}
    >
      {canUndo ? 'Undo start over' : 'Start over'}
    </EditorButton>
  );
}
