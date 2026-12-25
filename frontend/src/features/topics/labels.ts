import type { IllustrationName } from '@/components/illustration';
import type { PanelTone } from '@/components/panel';

import { TOPIC_LEVELS, WORK_FIELDS, type TopicLevel, type WorkField } from './types';

export const FIELD_DISPLAY: Record<WorkField, { label: string; picture: IllustrationName; tone: PanelTone }> = {
  it: { label: 'IT', picture: 'field-it', tone: 'mint' },
  management: { label: 'Management', picture: 'field-management', tone: 'coral' },
  law: { label: 'Law', picture: 'field-law', tone: 'mint' },
  commerce: { label: 'Commerce', picture: 'field-commerce', tone: 'sun' },
  marketing_sales: { label: 'Marketing and sales', picture: 'field-marketing', tone: 'sun' },
  design: { label: 'Design', picture: 'field-design', tone: 'coral' },
  engineering: { label: 'Engineering', picture: 'field-engineering', tone: 'sun' },
  education: { label: 'Education', picture: 'field-education', tone: 'mint' },
  healthcare: { label: 'Healthcare', picture: 'field-healthcare', tone: 'coral' },
};

export const ANY_FIELD_LABEL = 'Any field';

export const LEVEL_LABELS: Record<TopicLevel, string> = { easy: 'Easy', medium: 'Medium', hard: 'Hard' };

export const FIELD_OPTIONS = WORK_FIELDS.map((value) => ({ value, label: FIELD_DISPLAY[value].label }));
export const LEVEL_OPTIONS = TOPIC_LEVELS.map((value) => ({ value, label: LEVEL_LABELS[value] }));
