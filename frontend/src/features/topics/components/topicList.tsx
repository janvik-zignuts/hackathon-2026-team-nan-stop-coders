import { MessageCircleIcon, SearchXIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { EmptyState } from '@/components/emptyState';
import { LinearProgress } from '@/components/linearProgress';

import type { Topic } from '../types';
import { TopicCard } from './topicCard';

type TopicListProps = {
  topics: readonly Topic[];
  isRefreshing: boolean;
  /** Changes the wording of an empty list. */
  isFiltered: boolean;
  emptyAction: ReactNode;
  onEdit: (topic: Topic) => void;
  onDelete: (topic: Topic) => void;
};

export function TopicList({ topics, isRefreshing, isFiltered, emptyAction, onEdit, onDelete }: TopicListProps) {
  return (
    <div className="@container relative overflow-hidden rounded-xl">
      {isRefreshing && <LinearProgress label="Updating topics…" />}
      {topics.length ? (
        <ul
          aria-label="Topics"
          aria-busy={isRefreshing}
          className="grid gap-4 transition-opacity aria-busy:opacity-60 @2xl:grid-cols-2 @5xl:grid-cols-3"
        >
          {topics.map((topic) => (
            <li key={topic.id} className="min-w-0">
              <TopicCard topic={topic} onEdit={onEdit} onDelete={onDelete} />
            </li>
          ))}
        </ul>
      ) : isFiltered ? (
        <EmptyState icon={<SearchXIcon />} title="No matches" description="Try another search, field or level." />
      ) : (
        <EmptyState
          icon={<MessageCircleIcon />}
          title="No topics yet"
          description="Add one for organisations to pick."
          actions={emptyAction}
        />
      )}
    </div>
  );
}
