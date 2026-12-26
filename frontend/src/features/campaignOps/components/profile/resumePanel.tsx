'use client';

import { FileTextIcon, RefreshCwIcon } from 'lucide-react';

import { AsyncContent } from '@/components/asyncContent';
import { Panel } from '@/components/panel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { formatDay } from '@/lib/formatDate';
import { notify } from '@/lib/notify';
import { Can } from '@/lib/rbac/can';

import { useMatchResume } from '../../api/hooks/useMatchResume';
import { useResume } from '../../api/hooks/useResume';
import { useResumeLink } from '../../api/hooks/useResumeLink';
import { errorText } from '../../display';
import type { Resume } from '../../types';

const MATCHES = {
  matched: { label: 'Found', variant: 'success' },
  unclear: { label: 'Unclear', variant: 'warning' },
  missing: { label: 'Not found', variant: 'secondary' },
} as const;

const onError = (error: unknown) => notify.danger(errorText(error));

export function ResumePanel({ applicationId }: { applicationId: string }) {
  const resume = useResume(applicationId);
  return (
    <Panel aria-labelledby="resume-title">
      <h2 id="resume-title">Resume</h2>
      <AsyncContent
        data={resume.data}
        error={resume.error}
        onRetry={() => void resume.refetch()}
        loadingLabel="Loading the resume…"
      >
        {(data) =>
          data ? (
            <ResumeDetails applicationId={applicationId} resume={data} />
          ) : (
            <p className="text-muted-foreground">No resume was sent.</p>
          )
        }
      </AsyncContent>
    </Panel>
  );
}

function ResumeDetails({ applicationId, resume }: { applicationId: string; resume: Resume }) {
  const match = useMatchResume(applicationId);
  const isWaiting = resume.match_status === 'waiting';

  return (
    <>
      <p className="wrap-break-word">
        <strong>{resume.filename}</strong>, added on {formatDay(resume.uploaded_at)}
      </p>
      <div className="flex flex-wrap gap-3">
        <OpenResume applicationId={applicationId} />
        <Can permissions={['candidates.update']}>
          {!isWaiting && (
            <Button
              type="button"
              variant="ghost"
              className="max-sm:w-full"
              disabled={match.isPending}
              onClick={() => match.mutate(undefined, { onError })}
            >
              <RefreshCwIcon aria-hidden />
              Compare with the skills again
            </Button>
          )}
        </Can>
      </div>
      {isWaiting && <p role="status">The resume is being compared with the skills…</p>}
      {resume.match_status === 'unreadable' && <p>This file has no text to read. Please open it yourself.</p>}
      {resume.match_status === 'failed' && <p>The comparison did not work. Open the file, or compare again.</p>}
      {resume.skills_changed && !isWaiting && <p>The skills changed after this comparison. Compare again.</p>}
      {resume.match_status === 'ready' && (
        <>
          {resume.match_score !== null && (
            <p>
              Fits the skills: <strong className="tabular-nums">{resume.match_score} of 100</strong>. This is not part
              of the score.
              {resume.is_simulated && ' Compared by words, without AI.'}
            </p>
          )}
          <ul className="flex flex-col gap-3">
            {resume.items.map((item) => (
              <li key={item.skill_id} className="flex flex-col gap-1 rounded-lg border p-3">
                <span className="flex flex-wrap items-center justify-between gap-2">
                  <strong className="wrap-break-word">{item.skill_name}</strong>
                  <Badge variant={MATCHES[item.result].variant}>{MATCHES[item.result].label}</Badge>
                </span>
                {item.quote && <q className="wrap-break-word text-muted-foreground">{item.quote}</q>}
              </li>
            ))}
          </ul>
          {resume.note && <p className="text-sm text-muted-foreground">{resume.note}</p>}
        </>
      )}
    </>
  );
}

function OpenResume({ applicationId }: { applicationId: string }) {
  // The link lasts a few minutes, so each press asks for a new one.
  const open = useResumeLink();
  const openResume = () => {
    // Opened at once: a tab opened after waiting is blocked as a pop-up.
    const tab = window.open('', '_blank');
    open.mutate(applicationId, {
      onSuccess: ({ url }) => {
        if (!tab) return void window.location.assign(url);
        tab.opener = null;
        tab.location.href = url;
      },
      onError: (error) => {
        tab?.close();
        onError(error);
      },
    });
  };

  return (
    <Button type="button" variant="outline" className="max-sm:w-full" disabled={open.isPending} onClick={openResume}>
      <FileTextIcon aria-hidden />
      Open resume
    </Button>
  );
}
