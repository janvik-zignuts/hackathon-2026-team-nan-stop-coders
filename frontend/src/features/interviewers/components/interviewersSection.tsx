'use client';

import { BotIcon, PlusIcon } from 'lucide-react';
import { useQueryStates } from 'nuqs';
import { useCallback, useRef, useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { EmptyState } from '@/components/emptyState';
import { Modal } from '@/components/modal';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { notify } from '@/lib/notify';

import { useInterviewers } from '../api/hooks/useInterviewers';
import { usePublishInterviewer } from '../api/hooks/usePublishInterviewer';
import { useRemoveInterviewer } from '../api/hooks/useRemoveInterviewer';
import { interviewerSearchParams } from '../searchParams';
import type { Interviewer } from '../types';
import { CreateInterviewerForm } from './createInterviewerForm';
import { InterviewerEditor } from './interviewerEditor';
import { InterviewerPicker } from './interviewerPicker';
import { InterviewersHeader } from './interviewersHeader';
import { InterviewersSkeleton } from './interviewersSkeleton';

type Pending = { action: 'publish' | 'delete'; interviewer: Interviewer };

export function InterviewersSection() {
  const { data, error, refetch } = useInterviewers();
  const [{ interviewer: selectedId }, setParams] = useQueryStates(interviewerSearchParams, { history: 'push' });
  const [isAdding, setIsAdding] = useState(false);
  const [pending, setPending] = useState<Pending | null>(null);
  /** Where to go once the admin agrees to lose unsaved typing. */
  const [leavingFor, setLeavingFor] = useState<string | null>(null);
  const isDirty = useRef(false);
  const onDirtyChange = useCallback((next: boolean) => {
    isDirty.current = next;
  }, []);

  const publishInterviewer = usePublishInterviewer();
  const removeInterviewer = useRemoveInterviewer();

  const select = (id: string | null) => void setParams({ interviewer: id });

  // 404 and 409: it changed elsewhere, so asking again cannot work. Other failures can be retried.
  const fail = (failure: Error) => {
    notify.danger(failure.message);
    if (failure instanceof ApiError && (failure.status === 404 || failure.status === 409)) setPending(null);
  };

  const publish = (id: string) =>
    publishInterviewer.mutate(id, {
      onSuccess: () => {
        notify.success('Published.');
        setPending(null);
      },
      onError: fail,
    });

  const remove = (id: string) =>
    removeInterviewer.mutate(id, {
      onSuccess: () => {
        notify.success('Interviewer deleted.');
        setPending(null);
        select(null);
      },
      onError: fail,
    });

  const addButton = (
    <Button
      type="button"
      onClick={() => {
        // Keeps the open draft open when the new one sorts before it.
        const first = data?.items[0];
        if (!selectedId && first) void setParams({ interviewer: first.id }, { history: 'replace' });
        setIsAdding(true);
      }}
    >
      <PlusIcon aria-hidden />
      Add interviewer
    </Button>
  );

  return (
    <>
      <InterviewersHeader actions={!!data?.items.length && addButton} />

      <AsyncContent
        data={data}
        error={error}
        onRetry={() => void refetch()}
        loadingLabel="Loading interviewers…"
        skeleton={<InterviewersSkeleton />}
      >
        {({ items }) => {
          const selected = items.find(({ id }) => id === selectedId) ?? items[0];
          if (!selected) {
            return (
              <EmptyState
                icon={<BotIcon />}
                title="No interviewers yet"
                description="Add one. It starts as a draft."
                actions={addButton}
              />
            );
          }
          return (
            <>
              <InterviewerPicker
                interviewers={items}
                selectedId={selected.id}
                onSelect={(id) => {
                  if (id === selected.id) return;
                  if (isDirty.current) setLeavingFor(id);
                  else select(id);
                }}
              />
              <InterviewerEditor
                key={selected.id}
                interviewer={selected}
                onPublish={() => setPending({ action: 'publish', interviewer: selected })}
                onDelete={() => setPending({ action: 'delete', interviewer: selected })}
                onDirtyChange={onDirtyChange}
              />
            </>
          );
        }}
      </AsyncContent>

      <Modal
        open={isAdding}
        onOpenChange={(open) => !open && setIsAdding(false)}
        title="Add an interviewer"
        description="It starts as a draft. Publish it to put it in use."
        size="lg"
      >
        <CreateInterviewerForm
          onCreated={(created) => {
            notify.success('Draft created.');
            setIsAdding(false);
            // Unsaved typing in the open draft stays on screen.
            if (!isDirty.current) select(created.id);
          }}
        />
      </Modal>

      <ConfirmDialog
        open={pending?.action === 'publish'}
        onOpenChange={(open) => !open && setPending(null)}
        title="Publish changes"
        description={
          pending
            ? `The saved draft of ${pending.interviewer.draft.name} replaces the values in use. Interviews that already started do not change.`
            : undefined
        }
        confirmLabel="Publish"
        confirmVariant="default"
        isConfirming={publishInterviewer.isPending}
        onConfirm={() => pending && publish(pending.interviewer.id)}
      />

      <ConfirmDialog
        open={pending?.action === 'delete'}
        onOpenChange={(open) => !open && setPending(null)}
        title="Delete interviewer"
        description={
          pending
            ? `${pending.interviewer.draft.name} is deleted for every organisation. Nobody can choose it any more.`
            : undefined
        }
        confirmLabel="Delete"
        cancelLabel="Keep it"
        isConfirming={removeInterviewer.isPending}
        onConfirm={() => pending && remove(pending.interviewer.id)}
      />

      <ConfirmDialog
        open={!!leavingFor}
        onOpenChange={(open) => !open && setLeavingFor(null)}
        title="Discard unsaved changes?"
        description="What you typed in this draft is not saved."
        confirmLabel="Discard"
        cancelLabel="Keep editing"
        onConfirm={() => {
          select(leavingFor);
          setLeavingFor(null);
        }}
      />
    </>
  );
}
