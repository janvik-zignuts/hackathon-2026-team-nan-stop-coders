import { PencilIcon, Trash2Icon } from 'lucide-react';

import { Illustration } from '@/components/illustration';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';

import { ANY_FIELD_LABEL, FIELD_DISPLAY, LEVEL_LABELS } from '../labels';
import type { Topic } from '../types';

type TopicCardProps = { topic: Topic; onEdit: (topic: Topic) => void; onDelete: (topic: Topic) => void };

export function TopicCard({ topic, onEdit, onDelete }: TopicCardProps) {
  const { title, description, field, level, minutes, created_at } = topic;
  const display = field && FIELD_DISPLAY[field];

  return (
    <Panel as="article" tone={display ? display.tone : 'muted'} className="h-full">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-2">
          <p className="flex flex-wrap items-center gap-2">
            {display ? display.label : ANY_FIELD_LABEL}
            <Badge variant="plain">{LEVEL_LABELS[level]}</Badge>
          </p>
          <h2 className="text-xl wrap-anywhere">{title}</h2>
        </div>
        {display && <Illustration name={display.picture} size={72} className="max-sm:w-14" />}
      </div>
      {description && <p className="line-clamp-3 wrap-anywhere">{description}</p>}
      <p className="tabular-nums">
        {minutes} min, added {formatDay(created_at)}
      </p>
      <div className="mt-auto flex flex-wrap justify-end gap-2">
        <Button type="button" variant="outline" onClick={() => onEdit(topic)}>
          <PencilIcon aria-hidden />
          Edit<span className="sr-only"> {title}</span>
        </Button>
        <Button type="button" variant="outline-destructive" onClick={() => onDelete(topic)}>
          <Trash2Icon aria-hidden />
          Delete<span className="sr-only"> {title}</span>
        </Button>
      </div>
    </Panel>
  );
}
