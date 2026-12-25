'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { FormProvider, useForm } from 'react-hook-form';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { LineList } from '@/components/lineList';
import { PageControls } from '@/components/pageControls';
import { Panel } from '@/components/panel';
import { DetailsSkeleton } from '@/components/skeletons';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/lib/auth/useAuth';
import { formatRecent } from '@/lib/formatDate';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';

import { useAddNote } from '../api/hooks/useAddNote';
import { useDeleteNote } from '../api/hooks/useDeleteNote';
import { useNotes } from '../api/hooks/useNotes';
import { getFirstName } from '../labels';
import { noteSchema, type NoteInput } from '../schema';
import type { Report } from '../types';

export function NotesPanel({ report }: { report: Report }) {
  const { session } = useAuth();
  const { page, pageSize, setPage, setPageSize, resetPage } = usePagination();
  const { data, error, refetch, isPlaceholderData } = useNotes(report.id, { page, page_size: pageSize });
  useClampPage(isPlaceholderData ? undefined : data?.total);
  const deleteNote = useDeleteNote(report.id);
  const [toDelete, setToDelete] = useState<string | null>(null);

  return (
    <Panel aria-labelledby="notes-title">
      <div>
        <h2 id="notes-title">Team notes</h2>
        <p className="text-muted-foreground">{getFirstName(report.name)} never sees them.</p>
      </div>
      {!report.withdrawn_at && <NoteForm applicationId={report.id} onAdded={resetPage} />}
      <AsyncContent
        data={data}
        error={error}
        onRetry={() => void refetch()}
        loadingLabel="Loading the notes…"
        skeleton={<DetailsSkeleton rows={3} />}
      >
        {({ items, total }) =>
          items.length ? (
            <>
              <LineList aria-busy={isPlaceholderData}>
                {items.map(({ id, author, author_id, body, created_at }) => (
                  <li key={id} className="flex flex-col gap-2">
                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <strong>{author ?? 'Former teammate'}</strong>
                      <span className="text-muted-foreground">{formatRecent(created_at)}</span>
                      {author_id === session?.user.id && !report.withdrawn_at && (
                        <Button
                          type="button"
                          variant="outline-destructive"
                          size="sm"
                          className="ml-auto"
                          onClick={() => setToDelete(id)}
                        >
                          Delete
                          <span className="sr-only"> your note from {formatRecent(created_at)}</span>
                        </Button>
                      )}
                    </div>
                    <p className="wrap-anywhere whitespace-pre-line">{body}</p>
                  </li>
                ))}
              </LineList>
              <PageControls
                page={page}
                pageSize={pageSize}
                total={total}
                onPageChange={setPage}
                onPageSizeChange={setPageSize}
              />
            </>
          ) : (
            <p>No notes yet.</p>
          )
        }
      </AsyncContent>
      <ConfirmDialog
        open={!!toDelete}
        onOpenChange={(open) => !open && setToDelete(null)}
        title="Delete your note?"
        description="Your team can no longer read it. This cannot be undone."
        confirmLabel="Delete note"
        isConfirming={deleteNote.isPending}
        onConfirm={() =>
          toDelete &&
          deleteNote.mutate(toDelete, {
            onSuccess: () => notify.success('Note deleted.'),
            onError: ({ message }) => notify.danger(message),
            onSettled: () => setToDelete(null),
          })
        }
      />
    </Panel>
  );
}

function NoteForm({ applicationId, onAdded }: { applicationId: string; onAdded: () => void }) {
  const addNote = useAddNote(applicationId);
  // Not `all`: after a note is added the empty field would show an error at once.
  const form = useForm<NoteInput>({
    resolver: zodResolver(noteSchema),
    mode: 'all',
    defaultValues: { body: '' },
  });

  const save = async ({ body }: NoteInput) => {
    try {
      await addNote.mutateAsync(body);
      notify.success('Note added.');
      form.reset();
      onAdded();
    } catch (error) {
      applyServerErrors(error, ['body'], form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(save)}>
        <FormFields>
          <div className="flex flex-col gap-3">
            <TextAreaField<NoteInput> name="body" label="Add a note" rows={3} maxLength={5000} />
            <FormError />
            <SubmitButton variant="outline" className="self-start" pendingLabel="Adding…">
              Add note
            </SubmitButton>
          </div>
        </FormFields>
      </form>
    </FormProvider>
  );
}
