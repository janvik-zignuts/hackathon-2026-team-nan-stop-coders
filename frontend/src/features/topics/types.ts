export const WORK_FIELDS = [
  'it',
  'management',
  'law',
  'commerce',
  'marketing_sales',
  'design',
  'engineering',
  'education',
  'healthcare',
] as const;
export const TOPIC_LEVELS = ['easy', 'medium', 'hard'] as const;

export type WorkField = (typeof WORK_FIELDS)[number];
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
