'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';

import { TextAreaField } from '@/components/form/textAreaField';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { useUpdateResumeQuestion } from '../api/hooks/useUpdateResumeQuestion';
import { resumeQuestionSchema, toPoints, type ResumeQuestionInput } from '../schema';
import type { ResumeQuestion } from '../types';
import { DialogForm } from './dialogForm';

type ResumeQuestionFormProps = { applicationId: string; question: ResumeQuestion; onDone: () => void };

export function ResumeQuestionForm({ applicationId, question, onDone }: ResumeQuestionFormProps) {
  const updateQuestion = useUpdateResumeQuestion(applicationId);
  const form = useForm<ResumeQuestionInput>({
    resolver: zodResolver(resumeQuestionSchema),
    mode: 'all',
    defaultValues: {
      body: question.body,
      follow_up: question.follow_up,
      expected_points: question.expected_points.join('\n'),
    },
  });

  const save = async ({ expected_points, ...values }: ResumeQuestionInput) => {
    try {
      const body = { ...values, expected_points: toPoints(expected_points) };
      await updateQuestion.mutateAsync({ questionId: question.id, body });
      onDone();
    } catch (error) {
      applyServerErrors(error, ['body', 'follow_up', 'expected_points'], form.setError);
    }
  };

  return (
    <DialogForm form={form} onSubmit={save} submitLabel="Save the question" pendingLabel="Saving…">
      <TextAreaField<ResumeQuestionInput> name="body" label="Question" maxLength={5000} />
      <TextAreaField<ResumeQuestionInput>
        name="follow_up"
        label="Follow-up question"
        description="Asked when the answer needs more detail."
        maxLength={1000}
      />
      <TextAreaField<ResumeQuestionInput>
        name="expected_points"
        label="What a good answer has"
        description="One point on each line, 10 at most. The candidate never sees them."
        isOptional
      />
    </DialogForm>
  );
}
