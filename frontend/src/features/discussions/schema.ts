import * as z from 'zod';

export const MIN_PEOPLE = 3;
export const MAX_PEOPLE = 6;

export const discussionSchema = z.object({
  topicId: z.string().min(1, 'Choose a topic.'),
  candidateIds: z
    .array(z.string())
    .min(MIN_PEOPLE, `Add at least ${MIN_PEOPLE} people.`)
    .max(MAX_PEOPLE, `Choose up to ${MAX_PEOPLE} people.`),
});

export type DiscussionInput = z.infer<typeof discussionSchema>;
export const discussionFields = discussionSchema.keyof().options;
