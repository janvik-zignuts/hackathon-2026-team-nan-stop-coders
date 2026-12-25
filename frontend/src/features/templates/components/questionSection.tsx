'use client';

import { AsyncContent } from '@/components/asyncContent';
import { PageHeader } from '@/components/pageHeader';

import { useQuestion } from '../api/hooks/useQuestion';
import { useSuggestQuestion } from '../api/hooks/useSuggestQuestion';
import { useTemplate } from '../api/hooks/useTemplate';
import { useUpdateQuestion } from '../api/hooks/useUpdateQuestion';
import { QuestionForm } from './questionForm';

export function QuestionSection({ questionId }: { questionId: string }) {
  const { data, error, refetch } = useQuestion(questionId);
  const { data: template } = useTemplate();
  const updateQuestion = useUpdateQuestion();
  const suggestQuestion = useSuggestQuestion();

  return (
    <>
      <PageHeader
        backLink={{ href: '/templates', label: 'Back to the template' }}
        title="Edit a question"
        description={template && `${template.jobTitle} template, interview round.`}
      />
      <AsyncContent data={data} error={error} onRetry={() => void refetch()} loadingLabel="Loading the question…">
        {({ text, interviewer, skill, minutes, goodAnswer, hint }) => (
          <QuestionForm
            defaultValues={{ text, interviewer, skill, minutes: String(minutes), goodAnswer, hint }}
            onSubmit={(input) => updateQuestion.mutateAsync({ id: questionId, input })}
            onSuggest={(current) =>
              suggestQuestion.mutateAsync({ current: current.text, interviewer: current.interviewer })
            }
            isSuggesting={suggestQuestion.isPending}
          />
        )}
      </AsyncContent>
    </>
  );
}
