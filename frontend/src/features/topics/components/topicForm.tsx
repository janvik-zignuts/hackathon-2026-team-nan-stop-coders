'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { FieldGroup } from '@/components/ui/field';
import { ApiError } from '@/lib/api/errors';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useCreateTopic } from '../api/hooks/useCreateTopic';
import { useUpdateTopic } from '../api/hooks/useUpdateTopic';
import { ANY_FIELD_LABEL, FIELD_OPTIONS, LEVEL_OPTIONS } from '../labels';
import { ANY_FIELD, topicFields, topicSchema, toTopicBody, toTopicInput, type TopicInput } from '../schema';
import type { Topic, TopicBody } from '../types';

const FIELD_CHOICES = [{ value: ANY_FIELD, label: ANY_FIELD_LABEL }, ...FIELD_OPTIONS];

/** Adds a topic, or edits the one it is given. */
export function TopicForm({ topic, onSaved }: { topic: Topic | null; onSaved: () => void }) {
  const createTopic = useCreateTopic();
  const updateTopic = useUpdateTopic();
  const form = useForm<TopicInput>({
    resolver: zodResolver(topicSchema),
    mode: 'all',
    defaultValues: toTopicInput(topic),
  });

  const save = (body: TopicBody) => {
    if (!topic) return createTopic.mutateAsync(body);
    // Only what changed is sent.
    const saved = toTopicBody(toTopicInput(topic));
    const changes: Partial<TopicBody> = Object.fromEntries(
      Object.entries(body).filter(([key, value]) => value !== saved[key as keyof TopicBody]),
    );
    return Object.keys(changes).length ? updateTopic.mutateAsync([topic.id, changes]) : Promise.resolve(topic);
  };

  const onSubmit = async (values: TopicInput) => {
    try {
      await save(toTopicBody(values));
      onSaved();
    } catch (error) {
      // The only 409 here is a title that another topic has.
      if (error instanceof ApiError && error.status === 409) {
        form.setError('title', { type: 'server', message: error.message }, { shouldFocus: true });
      } else {
        applyServerErrors(error, topicFields, form.setError);
      }
    }
  };

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FormFields>
          <FieldGroup className="gap-4">
            <TextField<TopicInput>
              name="title"
              label="Topic, written as a question"
              autoComplete="off"
              maxLength={200}
              required
            />
            <TextAreaField<TopicInput>
              name="description"
              label="Background for the group"
              isOptional
              rows={4}
              maxLength={3000}
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField<TopicInput> name="field" label="Field" options={FIELD_CHOICES} />
              <SelectField<TopicInput> name="level" label="Level" options={LEVEL_OPTIONS} />
            </div>
            <TextField<TopicInput>
              name="minutes"
              label="Length in minutes"
              description="From 5 to 60."
              type="number"
              inputMode="numeric"
              min={5}
              max={60}
              required
            />
            <FormError />
            <ModalFooter isBusy={form.formState.isSubmitting}>
              <ModalCancel />
              <SubmitButton pendingLabel="Saving…">{topic ? 'Save changes' : 'Add topic'}</SubmitButton>
            </ModalFooter>
          </FieldGroup>
        </FormFields>
      </form>
    </FormProvider>
  );
}
