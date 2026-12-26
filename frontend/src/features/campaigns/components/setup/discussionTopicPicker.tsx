'use client';

import { SearchIcon } from 'lucide-react';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { OptionCard } from '@/components/optionCard';
import { PageControls } from '@/components/pageControls';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { DEFAULT_ROWS } from '@/lib/pagination';
import { WORK_FIELD_LABELS } from '@/lib/workFields';

import { useDiscussionTopics } from '../../api/hooks/useDiscussionTopics';
import type { DiscussionTopic } from '../../types';

/** Inside a `Modal`. The search and page belong to the pop-up, so they are not in the address. */
export function DiscussionTopicPicker({ onChoose }: { onChoose: (topic: DiscussionTopic) => void }) {
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState<number>(DEFAULT_ROWS);
  const [chosen, setChosen] = useState<DiscussionTopic | null>(null);
  const topics = useDiscussionTopics({ search: search.trim(), page, page_size: pageSize });

  return (
    <>
      <div className="flex flex-col gap-4 pb-5">
        <TextInput
          type="search"
          label="Search topics"
          placeholder="Remote work"
          startIcon={<SearchIcon />}
          maxLength={200}
          value={search}
          debounceMs={300}
          onValueChange={(value) => {
            setSearch(value);
            setPage(1);
          }}
        />
        <AsyncContent
          data={topics.data}
          error={topics.error}
          onRetry={() => void topics.refetch()}
          loadingLabel="Loading topics…"
          skeleton={Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} className="h-16 rounded-lg" />
          ))}
        >
          {({ items, total }) =>
            items.length ? (
              <>
                <fieldset aria-busy={topics.isPlaceholderData} className="flex min-w-0 flex-col gap-2">
                  <legend className="sr-only">Topics</legend>
                  {items.map((topic) => (
                    <OptionCard
                      key={topic.id}
                      type="radio"
                      name="discussion-topic"
                      checked={chosen?.id === topic.id}
                      onChange={() => setChosen(topic)}
                      description={`${topic.field ? WORK_FIELD_LABELS[topic.field] : 'Any field'} · ${topic.minutes} min`}
                    >
                      <span className="wrap-anywhere">{topic.title}</span>
                    </OptionCard>
                  ))}
                </fieldset>
                <PageControls
                  page={page}
                  pageSize={pageSize}
                  total={total}
                  onPageChange={setPage}
                  onPageSizeChange={(size) => {
                    setPageSize(size);
                    setPage(1);
                  }}
                />
              </>
            ) : (
              <p role="status">{search ? 'No topic matches your search.' : 'There are no topics yet.'}</p>
            )
          }
        </AsyncContent>
      </div>
      <ModalFooter>
        <ModalCancel />
        <Button type="button" disabled={!chosen} onClick={() => chosen && onChoose(chosen)}>
          Use this topic
        </Button>
      </ModalFooter>
    </>
  );
}
