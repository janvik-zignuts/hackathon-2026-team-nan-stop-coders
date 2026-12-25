import * as z from 'zod';

import { TOPIC_LEVELS, WORK_FIELDS, type Topic, type TopicBody } from './types';

/** The form's value for a topic that fits every field of work. The API's is null. */
export const ANY_FIELD = 'any';

export const topicSchema = z.object({
  title: z.string().trim().min(5, 'Use at least 5 characters.').max(200, 'Use 200 characters or fewer.'),
  description: z.string().trim().max(3000, 'Use 3000 characters or fewer.'),
  field: z.enum([ANY_FIELD, ...WORK_FIELDS], 'Choose a field.'),
  level: z.enum(TOPIC_LEVELS, 'Choose a level.'),
  minutes: z
    .string()
    .trim()
    .refine((value) => /^\d+$/.test(value) && Number(value) >= 5 && Number(value) <= 60, {
      message: 'Enter a whole number from 5 to 60.',
    }),
});

export type TopicInput = z.infer<typeof topicSchema>;
export const topicFields = topicSchema.keyof().options;

export const toTopicInput = (topic: Topic | null): TopicInput => ({
  title: topic?.title ?? '',
  description: topic?.description ?? '',
  field: topic?.field ?? ANY_FIELD,
  level: topic?.level ?? 'medium',
  minutes: String(topic?.minutes ?? 15),
});

export const toTopicBody = ({ field, minutes, ...rest }: TopicInput): TopicBody => ({
  ...rest,
  field: field === ANY_FIELD ? null : field,
  minutes: Number(minutes),
});
