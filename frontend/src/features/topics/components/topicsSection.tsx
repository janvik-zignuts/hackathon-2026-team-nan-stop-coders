'use client';

import { PlusIcon } from 'lucide-react';
import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { Modal } from '@/components/modal';
import { PageControls } from '@/components/pageControls';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { useClampPage } from '@/lib/hooks/useClampPage';
import { usePagination } from '@/lib/hooks/usePagination';
import { notify } from '@/lib/notify';
import { DEFAULT_ROWS, getPageCount } from '@/lib/pagination';

import { useRemoveTopic } from '../api/hooks/useRemoveTopic';
import { useTopics } from '../api/hooks/useTopics';
import { topicSearchParams } from '../searchParams';
import type { Topic } from '../types';
import { TopicFilters } from './topicFilters';
import { TopicForm } from './topicForm';
import { TopicList } from './topicList';
import { TopicsHeader } from './topicsHeader';
import { TopicsSkeleton } from './topicsSkeleton';

export function TopicsSection() {
  const { page, pageSize, setPage, setPageSize, resetPage } = usePagination(DEFAULT_ROWS);
  const [{ search, field, level }, setFilters] = useQueryStates(topicSearchParams);
  const { data, error, isPlaceholderData, refetch } = useTopics({
    page,
    page_size: pageSize,
    search: search.trim().slice(0, 200),
    field,
    level,
  });
  useClampPage(isPlaceholderData ? undefined : data?.total, DEFAULT_ROWS);

  /** `'new'` while a topic is being added. */
  const [editing, setEditing] = useState<Topic | 'new' | null>(null);
  const [deleting, setDeleting] = useState<Topic | null>(null);
  const removeTopic = useRemoveTopic();

  const remove = (id: string) =>
    removeTopic.mutate(id, {
      onSuccess: () => {
        notify.success('Topic deleted.');
        setDeleting(null);
      },
      onError: (failure) => {
        notify.danger(failure.message);
        // Already gone: asking again cannot work.
        if (failure instanceof ApiError && failure.status === 404) setDeleting(null);
      },
    });

  const addButton = (
    <Button type="button" onClick={() => setEditing('new')}>
      <PlusIcon aria-hidden />
      Add a topic
    </Button>
  );

  return (
    <>
      <TopicsHeader actions={addButton} />

      <div className="flex flex-col gap-4">
        <TopicFilters
          search={search}
          field={field}
          level={level}
          onChange={(patch) => {
            void setFilters(patch);
            resetPage();
          }}
        />

        <AsyncContent
          data={data}
          error={error}
          onRetry={() => void refetch()}
          loadingLabel="Loading topics…"
          skeleton={<TopicsSkeleton />}
        >
          {({ items }) => (
            <TopicList
              topics={items}
              isRefreshing={isPlaceholderData}
              isFiltered={!!search || !!field || !!level}
              emptyAction={addButton}
              onEdit={setEditing}
              onDelete={setDeleting}
            />
          )}
        </AsyncContent>

        <PageControls
          page={page}
          pageCount={data ? getPageCount(data.total, pageSize) : 1}
          onPageChange={setPage}
          total={data?.total}
          pageSize={pageSize}
          onPageSizeChange={setPageSize}
        />
      </div>

      <Modal
        open={!!editing}
        onOpenChange={(open) => !open && setEditing(null)}
        title={editing === 'new' ? 'Add a topic' : 'Edit topic'}
        size="lg"
      >
        {editing && (
          <TopicForm
            topic={editing === 'new' ? null : editing}
            onSaved={() => {
              notify.success(editing === 'new' ? 'Topic added.' : 'Topic saved.');
              setEditing(null);
            }}
          />
        )}
      </Modal>

      <ConfirmDialog
        open={!!deleting}
        onOpenChange={(open) => !open && setDeleting(null)}
        title="Delete topic"
        description={
          deleting
            ? `“${deleting.title}” is deleted for every organisation. Old discussions can still show it.`
            : undefined
        }
        confirmLabel="Delete"
        cancelLabel="Keep it"
        isConfirming={removeTopic.isPending}
        onConfirm={() => deleting && remove(deleting.id)}
      />
    </>
  );
}
