import { LineList } from '@/components/lineList';
import { Note } from '@/components/note';
import { Panel } from '@/components/panel';
import { TextLink } from '@/components/textLink';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { toQuery } from '@/lib/api/toQuery';
import { notify } from '@/lib/notify';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useAskAi } from '../api/hooks/useAskAi';
import { CONFIDENCE, RECOMMENDATION_VARIANTS } from '../labels';
import { canAskAi, isWorking } from '../rules';
import type { Report } from '../types';

/** What AI recommends, with the answers behind it. It never decides anything. */
export function RecommendationPanel({ report }: { report: Report }) {
  const { id, recommendation, recommendation_job, marks_hidden } = report;
  const { can } = usePermissions();
  const askAi = useAskAi(id);

  // The score panel already says to rate first.
  if (marks_hidden) return null;
  const mayAsk = can('reports.create') && canAskAi(report);
  if (!recommendation && !recommendation_job && !mayAsk) return null;

  const isBusy = askAi.isPending || isWorking(recommendation_job);
  const hasFailed = !isBusy && recommendation_job?.status === 'failed';
  const ask = () => askAi.mutate(undefined, { onError: ({ message }) => notify.danger(message) });

  return (
    <Panel aria-labelledby="recommendation-title">
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="recommendation-title">What AI recommends</h2>
        {recommendation && (
          <Badge variant={RECOMMENDATION_VARIANTS[recommendation.label]}>{recommendation.label_text}</Badge>
        )}
        {recommendation?.is_simulated && <Badge variant="outline">Made from the scores, without AI</Badge>}
      </div>
      {recommendation && (
        <>
          <p>
            <strong>{recommendation.note}</strong> {CONFIDENCE[recommendation.confidence]} about this one.
          </p>
          {recommendation.summary && <p className="wrap-anywhere">{recommendation.summary}</p>}
          {recommendation.reasons.length > 0 && (
            <LineList aria-label="Reasons">
              {recommendation.reasons.map(({ text, attempt_id, question_id, turn_id }, index) => (
                <li key={index} className="flex flex-wrap items-center justify-between gap-x-4">
                  <span className="min-w-0 flex-[1_1_15rem] wrap-anywhere">{text}</span>
                  <TextLink
                    href={`/reports/${encodeURIComponent(id)}${toQuery({ tab: 'answers', try: attempt_id, answer: question_id ?? turn_id })}`}
                  >
                    See the answer<span className="sr-only"> behind reason {index + 1}</span>
                  </TextLink>
                </li>
              ))}
            </LineList>
          )}
          {recommendation.skills_not_covered.length > 0 && (
            <p className="wrap-anywhere">
              <strong>AI knows nothing about: </strong>
              {recommendation.skills_not_covered.map(({ name }) => name).join(', ')}. No answer covers it.
            </p>
          )}
        </>
      )}
      <div role="status" className="empty:hidden">
        {isBusy ? (
          <p>AI is reading the answers. This can take a few minutes, and the result shows here.</p>
        ) : hasFailed ? (
          <p>AI could not finish its latest recommendation.</p>
        ) : recommendation?.is_outdated ? (
          <Note>A mark or a step changed after this, so it may no longer fit.</Note>
        ) : !recommendation ? (
          <p>There is no recommendation yet. AI makes one by itself after the last step.</p>
        ) : null}
      </div>
      {mayAsk && !isBusy && (hasFailed || !recommendation || recommendation.is_outdated) && (
        <Button type="button" variant="outline" className="self-start" onClick={ask}>
          {recommendation || hasFailed ? 'Ask again' : 'Ask AI now'}
        </Button>
      )}
    </Panel>
  );
}
