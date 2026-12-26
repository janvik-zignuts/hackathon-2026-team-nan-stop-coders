'use client';

import type { ReactNode } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { BarList } from '@/components/barList';
import { Note } from '@/components/note';

import { useDiscussionScore } from '../api/hooks/useDiscussionScore';
import type { DiscussionScore } from '../types';

const NO_SCORE: Record<DiscussionScore['state'], string> = {
  waiting: 'The score follows when the discussion has ended.',
  processing: 'AI is scoring the discussion. This page shows the result by itself.',
  ready: 'This discussion has no score.',
  insufficient_evidence: 'The candidate said too little for a score.',
  failed: 'The scoring did not work. What was said is safe.',
  no_consent: 'The candidate did not agree to a score.',
};

/** The score of a group discussion, which has no answers to assess. Any other call shows `children`. */
export function DiscussionScoreView({ interviewId, children }: { interviewId: string; children: ReactNode }) {
  const discussion = useDiscussionScore(interviewId);
  return (
    <AsyncContent
      data={discussion.data}
      error={discussion.error}
      onRetry={() => void discussion.refetch()}
      loadingLabel="Loading the assessment…"
    >
      {(data) => {
        if (!data) return children;
        const { topic, state, marks_hidden, score } = data;
        if (marks_hidden) {
          return (
            <Note>Rate this person first, then you see the score. This way it does not change what you think.</Note>
          );
        }
        return (
          <>
            {topic && <p className="wrap-anywhere text-muted-foreground">Topic: {topic}</p>}
            {score?.competencies.length ? (
              <>
                {score.overall !== null && <p className="font-bold">Overall: {score.overall} of 5</p>}
                <BarList
                  items={score.competencies.map(({ code, name, score: points }) => ({
                    key: code,
                    label: name,
                    percent: (points / 5) * 100,
                    value: `${points} of 5`,
                    barLabel: `${name} score`,
                  }))}
                />
                <p className="text-sm text-muted-foreground">Scored by AI. A person makes the decision.</p>
              </>
            ) : (
              <p role="status">{NO_SCORE[state]}</p>
            )}
          </>
        );
      }}
    </AsyncContent>
  );
}
