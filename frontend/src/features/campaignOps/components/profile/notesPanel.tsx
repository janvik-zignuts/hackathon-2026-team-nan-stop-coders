'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { Trash2Icon } from 'lucide-react';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { PageControls } from '@/components/pageControls';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/lib/auth/useAuth';
import { formatRecent } from '@/lib/formatDate';
import { useLocalPagination } from '@/lib/hooks/useLocalPagination';
import { notify } from '@/lib/notify';

import { useAddNote } from '../../api/hooks/useAddNote';
import { useDeleteNote } from '../../api/hooks/useDeleteNote';
import { useNotes } from '../../api/hooks/useNotes';
import { errorText } from '../../display';
import { applyApiErrors } from '../../formErrors';
import { noteSchema, type NoteInput } from '../../schema';

export function NotesPanel({ applicationId }: { applicationId: string }) {
  const { session } = useAuth();
  const { page, pageSize, setPage, setPageSize } = useLocalPagination();
  const [removing, setRemoving] = useState<string | null>(null);
  const notes = useNotes(applicationId, { page, page_size: pageSize });
  const remove = useDeleteNote();

  return (
    <Panel aria-labelledby="notes-title">
      <h2 id="notes-title">Notes</h2>
      <NoteForm applicationId={applicationId} onAdded={() => setPage(1)} />
      <AsyncContent
        data={notes.data}
        error={notes.error}
        onRetry={() => void notes.refetch()}
        loadingLabel="Loading the notes…"
      >
        {({ items, total }) => (
          <>
            {items.length ? (
              <ul className="flex flex-col gap-3">
                {items.map((note) => (
                  <li key={note.id} className="flex min-w-0 items-start justify-between gap-3 rounded-lg border p-3">
                    <div className="min-w-0">
                      <p className="wrap-break-word whitespace-pre-wrap">{note.body}</p>
                      <p className="text-sm text-muted-foreground">
                        {note.author ?? 'A former teammate'}, {formatRecent(note.created_at)}
                      </p>
                    </div>
                    {note.author_id === session?.user.id && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        aria-label="Delete this note"
                        onClick={() => setRemoving(note.id)}
                      >
                        <Trash2Icon aria-hidden />
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground">
                {page > 1 ? 'Nothing on this page.' : 'No notes yet. Only your team sees them.'}
              </p>
            )}
            <PageControls
              page={page}
              pageSize={pageSize}
              total={total}
              onPageChange={setPage}
              onPageSizeChange={setPageSize}
            />
          </>
        )}
      </AsyncContent>
      <ConfirmDialog
        open={!!removing}
        onOpenChange={(open) => !open && setRemoving(null)}
        title="Delete this note?"
        confirmLabel="Delete"
        isConfirming={remove.isPending}
        onConfirm={() =>
          removing &&
          remove.mutate(removing, {
            onError: (error) => notify.danger(errorText(error)),
            onSettled: () => setRemoving(null),
          })
        }
      />
    </Panel>
  );
}

function NoteForm({ applicationId, onAdded }: { applicationId: string; onAdded: () => void }) {
  const add = useAddNote(applicationId);
  const form = useForm<NoteInput>({ resolver: zodResolver(noteSchema), mode: 'onSubmit', defaultValues: { body: '' } });

  const submit = async ({ body }: NoteInput) => {
    try {
      await add.mutateAsync(body);
      form.reset();
      onAdded();
    } catch (error) {
      applyApiErrors(error, { body: 'body' }, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(submit)}>
        <FormFields>
          <div className="flex flex-col gap-3">
            <TextAreaField<NoteInput>
              name="body"
              label="Add a note"
              description="Only your team sees it. Do not write health or other private details."
              rows={2}
            />
            <FormError />
            <SubmitButton pendingLabel="Saving…" variant="outline" className="self-start max-sm:w-full">
              Add note
            </SubmitButton>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}
