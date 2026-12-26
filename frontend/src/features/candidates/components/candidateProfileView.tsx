import { FileTextIcon } from 'lucide-react';
import Link from 'next/link';
import type { ReactNode } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { Chip } from '@/components/chip';
import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { ScoreRing } from '@/components/scoreRing';
import { SplitLayout } from '@/components/splitLayout';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { sourceLabels } from '@/lib/candidateStage';
import { labelOf } from '@/lib/labelOf';

import {
  candidateStageDisplay,
  EXPERIENCE_BAND_LABELS,
  formatAdded,
  FOUND_VIA_LABELS,
  NOTICE_PERIOD_LABELS,
} from '../display';
import type { BackgroundJobStatus, CandidateProfile, ResumeMatch, ResumeMatchItem, ResumeMatchResult } from '../types';
import { MatchProgress } from './matchProgress';

type CandidateProfileViewProps = {
  candidate: CandidateProfile;
  /** undefined while loading, or without a resume. */
  match: ResumeMatch | undefined;
  matchError: { message: string } | null;
  onRetryMatch: () => void;
  /** Omit when the user may not start it. */
  onMatchAgain?: () => void;
  /** Set while the resume is compared again. */
  matchJobStatus?: BackgroundJobStatus;
  canEdit: boolean;
  isOpeningResume: boolean;
  onOpenResume: () => void;
  /** Under the details: the rounds, or an interview without rounds. */
  progress?: ReactNode;
  /** The side column, such as the invite. */
  aside: ReactNode;
};

const RESULT_BADGES: Record<ResumeMatchResult, { label: string; variant: 'success' | 'secondary' | 'warning' }> = {
  matched: { label: 'Found', variant: 'success' },
  unclear: { label: 'Unclear', variant: 'secondary' },
  missing: { label: 'Gap', variant: 'warning' },
};

const COLUMNS: DataTableColumn<ResumeMatchItem>[] = [
  { id: 'skill', header: 'Skill for the position', isRowHeader: true, cell: ({ skill_name }) => skill_name },
  {
    id: 'match',
    header: 'Match',
    cell: ({ result }) => <Badge variant={RESULT_BADGES[result].variant}>{RESULT_BADGES[result].label}</Badge>,
  },
  {
    id: 'evidence',
    header: 'What the resume says',
    cell: ({ quote }) => <span className="block min-w-64 whitespace-normal">{quote || 'Not mentioned'}</span>,
  },
];

const NUMBER_WORDS = ['no', 'one', 'two', 'three', 'four', 'five'];

function getMatchTitle(foundCount: number, neededCount: number): string {
  const gaps = neededCount - foundCount;
  if (gaps === 0) return 'Strong match, with every skill covered';
  const strength = foundCount / neededCount >= 0.75 ? 'Strong' : foundCount / neededCount >= 0.5 ? 'Partial' : 'Low';
  return `${strength} match, with ${NUMBER_WORDS[gaps] ?? gaps} ${gaps === 1 ? 'gap' : 'gaps'} to test`;
}

export function CandidateProfileView({
  candidate,
  match,
  matchError,
  onRetryMatch,
  onMatchAgain,
  matchJobStatus,
  canEdit,
  isOpeningResume,
  onOpenResume,
  progress,
  aside,
}: CandidateProfileViewProps) {
  const { current_role, current_company, linkedin_url, portfolio_url, team_note } = candidate;
  const { experience_band, notice_period, found_via } = candidate;
  const status = candidateStageDisplay(candidate);
  const isMatching = !!matchJobStatus || match?.match_status === 'waiting';

  return (
    <>
      <PageHeader
        title={candidate.name}
        description={`${candidate.job?.name ?? 'No position'}. ${formatAdded(candidate)}.`}
        actions={<Badge variant={status.variant}>{status.label}</Badge>}
      />
      <SplitLayout>
        <div className="flex min-w-0 flex-col gap-6">
          {isMatching ? (
            <MatchProgress jobStatus={matchJobStatus} />
          ) : candidate.has_resume ? (
            <AsyncContent data={match} error={matchError} onRetry={onRetryMatch} loadingLabel="Loading the match…">
              {(resumeMatch) => <MatchSummary match={resumeMatch} onMatchAgain={onMatchAgain} />}
            </AsyncContent>
          ) : (
            <Panel tone="mint" aria-label="Match with the position">
              <h2>No resume to compare</h2>
              <p>The match compares a resume with the position. This candidate was added without one.</p>
            </Panel>
          )}

          <Panel aria-labelledby="details-title">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 id="details-title">Candidate details</h2>
              {canEdit && (
                <Button
                  variant="outline"
                  nativeButton={false}
                  render={<Link href={`/candidates/${candidate.application_id}/edit`} />}
                >
                  Edit details
                </Button>
              )}
            </div>
            <dl className="grid grid-cols-[repeat(auto-fit,minmax(min(12.5rem,100%),1fr))] gap-x-6 gap-y-4">
              <Detail label="Email">{candidate.email}</Detail>
              <Detail label="Phone">{candidate.phone}</Detail>
              <Detail label="City">{candidate.city}</Detail>
              <Detail label="Experience">{experience_band && EXPERIENCE_BAND_LABELS[experience_band]}</Detail>
              <Detail label="Current role">
                {current_role && current_company
                  ? `${current_role} at ${current_company}`
                  : current_role || current_company}
              </Detail>
              <Detail label="Can start in">{notice_period && NOTICE_PERIOD_LABELS[notice_period]}</Detail>
              <Detail label="Source">
                {candidate.campaign ? `Campaign: ${candidate.campaign.name}` : labelOf(sourceLabels, candidate.source)}
              </Detail>
              <Detail label="How they found you">{found_via && FOUND_VIA_LABELS[found_via]}</Detail>
              {linkedin_url && (
                <Detail label="LinkedIn">
                  <ExternalLink href={linkedin_url}>Open LinkedIn profile (new tab)</ExternalLink>
                </Detail>
              )}
              {portfolio_url && (
                <Detail label="Portfolio or other link">
                  <ExternalLink href={portfolio_url}>Open link (new tab)</ExternalLink>
                </Detail>
              )}
            </dl>
            {candidate.skills.length > 0 && (
              <div className="flex flex-col gap-2">
                <h3>Skills</h3>
                <ul className="flex flex-wrap gap-2">
                  {candidate.skills.map(({ name }) => (
                    <li key={name} className="max-w-full">
                      <Chip className="wrap-anywhere">{name}</Chip>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {team_note && (
              <div className="flex flex-col gap-2">
                <h3>Note for your team</h3>
                <p className="wrap-anywhere whitespace-pre-line">{team_note}</p>
              </div>
            )}
          </Panel>

          {progress}

          {match?.match_status === 'ready' && !isMatching && (
            <section aria-labelledby="why-title" className="flex flex-col gap-4">
              <h2 id="why-title">Why we say this</h2>
              <DataTable
                caption="Match with the position, skill by skill"
                columns={COLUMNS}
                data={match.items}
                getRowId={({ skill_id }) => skill_id}
                emptyState={<EmptyState title="No skills to compare" />}
              />
              <p className="text-sm text-muted-foreground">A missing word does not mean a missing skill.</p>
            </section>
          )}

          {candidate.has_resume && (
            <Button
              type="button"
              variant="outline"
              className="self-start"
              disabled={isOpeningResume}
              aria-busy={isOpeningResume}
              onClick={onOpenResume}
            >
              <FileTextIcon aria-hidden />
              Open resume
            </Button>
          )}
        </div>
        {aside}
      </SplitLayout>
    </>
  );
}

const UNREAD_MATCH = {
  unreadable: {
    title: 'The resume has no text to read',
    text: 'It may be a scan or a picture. Open the resume to read it yourself.',
  },
  failed: {
    title: 'AI could not read the resume',
    text: 'There is no match to show. Open the resume to read it yourself.',
  },
};

function MatchSummary({ match, onMatchAgain }: { match: ResumeMatch; onMatchAgain?: () => void }) {
  const { match_status, items } = match;
  const matchAgain = onMatchAgain && (
    <Button type="button" variant="outline" className="self-start" onClick={onMatchAgain}>
      Match again
    </Button>
  );
  // `MatchProgress` shows instead.
  if (match_status === 'waiting') return null;
  if (match_status !== 'ready') {
    return (
      <Panel tone="mint" role="status" aria-label="Match with the position">
        <h2>{UNREAD_MATCH[match_status].title}</h2>
        <p>{UNREAD_MATCH[match_status].text}</p>
        {match_status === 'failed' && matchAgain}
      </Panel>
    );
  }

  const percent = match.match_score;
  const foundCount = items.filter(({ result }) => result === 'matched').length;
  return (
    <Panel tone="mint" className="flex-row flex-wrap items-center gap-6" aria-label="Match with the position">
      {percent !== null && (
        <ScoreRing percent={percent} value={`${percent}%`} caption="match" label={`${percent}% match`} />
      )}
      <div className="flex min-w-0 flex-[1_1_15rem] flex-col gap-2">
        <h2>{items.length ? getMatchTitle(foundCount, items.length) : 'No skills to compare'}</h2>
        <p>
          {items.length > 0 && `The resume shows ${foundCount} of the ${items.length} skills in the job description. `}
          The match helps you prepare. It does not affect the interview score.
        </p>
        {match.skills_changed && (
          <>
            <p>The skills of the position changed after the resume was compared.</p>
            {matchAgain}
          </>
        )}
        {match.is_simulated && (
          <Badge variant="secondary" className="self-start">
            Sample result
          </Badge>
        )}
      </div>
    </Panel>
  );
}

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-bold wrap-anywhere">{children || 'Not given'}</dd>
    </div>
  );
}

function ExternalLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-block py-1 text-primary underline underline-offset-4 hover:text-primary-hover"
    >
      {children}
    </a>
  );
}
