import type { WorkField } from '@/lib/workFields';

export { WORK_FIELDS, type WorkField } from '@/lib/workFields';

export const TOPIC_LEVELS = ['easy', 'medium', 'hard'] as const;

export type TopicLevel = (typeof TOPIC_LEVELS)[number];

export type Topic = {
  id: string;
  title: string;
  description: string;
  /** Null: fits every field of work. */
  field: WorkField | null;
  level: TopicLevel;
  minutes: number;
  created_at: string;
};

export type TopicBody = Pick<Topic, 'title' | 'description' | 'field' | 'level' | 'minutes'>;
