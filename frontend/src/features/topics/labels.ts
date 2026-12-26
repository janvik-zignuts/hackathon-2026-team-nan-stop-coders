import type { IllustrationName } from '@/components/illustration';
import type { PanelTone } from '@/components/panel';
import { WORK_FIELD_LABELS, WORK_FIELDS, type WorkField } from '@/lib/workFields';

import { TOPIC_LEVELS, type TopicLevel } from './types';

export const FIELD_DISPLAY: Record<WorkField, { label: string; picture: IllustrationName; tone: PanelTone }> = {
  it: { label: WORK_FIELD_LABELS.it, picture: 'field-it', tone: 'mint' },
  management: { label: WORK_FIELD_LABELS.management, picture: 'field-management', tone: 'coral' },
  law: { label: WORK_FIELD_LABELS.law, picture: 'field-law', tone: 'mint' },
  commerce: { label: WORK_FIELD_LABELS.commerce, picture: 'field-commerce', tone: 'sun' },
  marketing_sales: { label: WORK_FIELD_LABELS.marketing_sales, picture: 'field-marketing', tone: 'sun' },
  design: { label: WORK_FIELD_LABELS.design, picture: 'field-design', tone: 'coral' },
  engineering: { label: WORK_FIELD_LABELS.engineering, picture: 'field-engineering', tone: 'sun' },
  education: { label: WORK_FIELD_LABELS.education, picture: 'field-education', tone: 'mint' },
  healthcare: { label: WORK_FIELD_LABELS.healthcare, picture: 'field-healthcare', tone: 'coral' },
};

export const ANY_FIELD_LABEL = 'Any field';

export const LEVEL_LABELS: Record<TopicLevel, string> = { easy: 'Easy', medium: 'Medium', hard: 'Hard' };

export const FIELD_OPTIONS = WORK_FIELDS.map((value) => ({ value, label: FIELD_DISPLAY[value].label }));
export const LEVEL_OPTIONS = TOPIC_LEVELS.map((value) => ({ value, label: LEVEL_LABELS[value] }));
