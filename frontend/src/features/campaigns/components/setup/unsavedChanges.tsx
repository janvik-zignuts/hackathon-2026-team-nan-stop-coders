'use client';

import { createContext, useContext, useEffect, useId } from 'react';

type Editor = {
  /** Something was typed that would be lost. False when it only was never saved, such as untouched default steps. */
  isDirty: boolean;
  /** What to save, as the person sees it, such as "campaign name". Asked at the moment of the warning. */
  names: () => string[];
};

/** Which editors on the screen still need a save. */
export const UnsavedContext = createContext<Map<string, Editor>>(new Map());

function useEditor(isOpen: boolean, isDirty: boolean, names: () => string[]) {
  const editors = useContext(UnsavedContext);
  const id = useId();

  useEffect(() => {
    if (!isOpen) return;
    return () => void editors.delete(id);
  }, [isOpen, editors, id]);

  // Apart from the clean-up above, so a new `names` does not change the order of the editors.
  useEffect(() => {
    if (isOpen) editors.set(id, { isDirty, names });
  }, [isOpen, isDirty, names, editors, id]);
}

/** Typed but not saved. It stops the next step, and asks before anything else throws it away. */
export function useUnsavedChanges(isDirty: boolean, names: () => string[]) {
  useEditor(isDirty, true, names);

  useEffect(() => {
    if (!isDirty) return;
    // Closing or reloading the tab asks first.
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [isDirty]);
}

/** Never saved or not complete, though nothing was typed. It only stops the next step. */
export function useNeverSaved(isMissing: boolean, ...names: string[]) {
  useEditor(isMissing, false, () => names);
}

/** The fields of a form that differ from what is saved. */
export const changedKeys = <T extends object>(values: T, saved: T) =>
  (Object.keys(saved) as (keyof T)[]).filter((key) => JSON.stringify(values[key]) !== JSON.stringify(saved[key]));

const list = new Intl.ListFormat('en-GB', { type: 'conjunction' });

/** Such as "Save campaign name and job 1 (openings) before moving further." */
export const saveFirstText = (editors: Iterable<Editor>) =>
  `Save ${list.format([...editors].flatMap((editor) => editor.names()))} before moving further.`;
