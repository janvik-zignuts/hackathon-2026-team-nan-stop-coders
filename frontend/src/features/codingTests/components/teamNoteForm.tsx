'use client';

import { useId, useState } from 'react';

import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';

type TeamNoteFormProps = {
  savedNote: string;
  isSaving: boolean;
  /** Resolves when the note is saved. */
  onSave: (note: string) => Promise<unknown>;
  savedMessage: string;
};

export function TeamNoteForm({ savedNote, isSaving, onSave, savedMessage }: TeamNoteFormProps) {
  const id = useId();
  const [note, setNote] = useState(savedNote);
  const [message, setMessage] = useState('');

  const save = async () => {
    try {
      await onSave(note.trim());
      setMessage(savedMessage);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'The note could not be saved.');
    }
  };

  return (
    <form
      method="post"
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={id}>Only your team sees this</Label>
        <Textarea
          id={id}
          rows={3}
          maxLength={2000}
          placeholder="What you think of the code"
          value={note}
          onChange={(event) => {
            setNote(event.target.value);
            setMessage('');
          }}
        />
      </div>
      <Button type="submit" className="self-start" disabled={!note.trim() || isSaving} aria-busy={isSaving}>
        Save to the report
      </Button>
      <p role="status" className="empty:hidden">
        {message}
      </p>
    </form>
  );
}
