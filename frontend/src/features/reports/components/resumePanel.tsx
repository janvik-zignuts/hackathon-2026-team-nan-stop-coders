'use client';

import { AsyncContent } from '@/components/asyncContent';
import { LineList } from '@/components/lineList';
import { Panel } from '@/components/panel';
import { PanelSkeleton } from '@/components/skeletons';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { useMatchResume } from '../api/hooks/useMatchResume';
import { useResume } from '../api/hooks/useResume';
import type { Report, Resume } from '../types';
import { OpenResumeButton } from './openResumeButton';

const RESULTS = {
  matched: { label: 'Found', variant: 'success' },
  unclear: { label: 'Unclear', variant: 'secondary' },
  missing: { label: 'Not found', variant: 'warning' },
} as const;

const STATUS_TEXT: Record<Exclude<Resume['match_status'], 'ready'>, string> = {
  waiting: 'AI is reading the resume. The match shows here when it is ready.',
  unreadable: 'The resume has no text to read. It may be a scan. Open it to read it yourself.',
  failed: 'AI could not read the resume. Open it to read it yourself, or compare it again.',
};

/** The resume compared with the skills of the position. It is not part of the score. */
export function ResumePanel({ report }: { report: Report }) {
  const { id, name, allowed } = report;
  const { data, error, refetch } = useResume(id);
  const matchResume = useMatchResume(id);

  const matchAgain = () =>
    matchResume.mutate(undefined, {
      onSuccess: (result) => {
        if (result === 'failed') notify.warning('AI could not read the resume.');
        if (result === 'running') notify.info('This takes longer than usual. Come back later to see the match.');
      },
      onError: ({ message }) => notify.danger(message),
    });

  return (
    <AsyncContent
      data={data}
      error={error}
      onRetry={() => void refetch()}
      loadingLabel="Loading the resume…"
      skeleton={<PanelSkeleton rows={4} />}
    >
      {(resume) => (
        <Panel aria-labelledby="resume-title">
          <div className="flex flex-wrap items-center gap-3">
            <h2 id="resume-title">Resume</h2>
            {resume?.match_status === 'ready' && resume.match_score !== null && (
              <Badge variant="secondary">{resume.match_score}% match</Badge>
            )}
            {resume?.is_simulated && <Badge variant="outline">Compared without AI</Badge>}
          </div>
          {resume ? (
            <>
              {resume.match_status === 'ready' ? (
                <>
                  <LineList>
                    {resume.items.map(({ skill_id, skill_name, result, quote }) => (
                      <li key={skill_id} className="flex flex-col gap-1">
                        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
                          <h3 className="min-w-0 wrap-anywhere">{skill_name}</h3>
                          <Badge variant={RESULTS[result].variant}>{RESULTS[result].label}</Badge>
                        </div>
                        {quote && <blockquote className="wrap-anywhere">“{quote}”</blockquote>}
                      </li>
                    ))}
                  </LineList>
                  <p className="text-muted-foreground">{resume.note} The match is not part of the score.</p>
                </>
              ) : (
                <p role="status">{STATUS_TEXT[resume.match_status]}</p>
              )}
              {resume.skills_changed && <p>The skills of the position changed after this was compared.</p>}
              <div className="flex flex-wrap gap-3">
                <OpenResumeButton applicationId={id} name={name} filename={resume.filename} />
                {allowed.can_update && (resume.skills_changed || resume.match_status === 'failed') && (
                  <Button
                    type="button"
                    variant="outline"
                    disabled={matchResume.isPending}
                    aria-busy={matchResume.isPending}
                    onClick={matchAgain}
                  >
                    {matchResume.isPending ? 'Comparing…' : 'Compare again'}
                  </Button>
                )}
              </div>
            </>
          ) : (
            <p>This candidate has not given a resume.</p>
          )}
        </Panel>
      )}
    </AsyncContent>
  );
}
