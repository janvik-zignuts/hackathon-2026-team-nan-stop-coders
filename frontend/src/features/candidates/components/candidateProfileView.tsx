import { FileTextIcon } from 'lucide-react';
import Link from 'next/link';
import type { ReactNode } from 'react';

import { Chip } from '@/components/chip';
import { DataTable, type DataTableColumn } from '@/components/dataTable';
import { EmptyState } from '@/components/emptyState';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { ScoreRing } from '@/components/scoreRing';
import { SplitLayout } from '@/components/splitLayout';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';

import { formatAdded } from '../display';
import type { Candidate, SkillMatch } from '../types';
import { CandidateStatusBadge } from './candidateStatusBadge';

type CandidateProfileViewProps = {
  candidate: Candidate;
  canEdit: boolean;
  onOpenResume: () => void;
  /** The side column, such as the invite. */
  aside: ReactNode;
};

const COLUMNS: DataTableColumn<SkillMatch>[] = [
  { id: 'skill', header: 'Skill for the position', isRowHeader: true, cell: ({ skill }) => skill },
  {
    id: 'match',
    header: 'Match',
    cell: ({ isFound }) => <Badge variant={isFound ? 'success' : 'warning'}>{isFound ? 'Found' : 'Gap'}</Badge>,
  },
  {
    id: 'evidence',
    header: 'What the resume says',
    cell: ({ evidence }) => <span className="block min-w-64 whitespace-normal">{evidence}</span>,
  },
];

const NUMBER_WORDS = ['no', 'one', 'two', 'three', 'four', 'five'];

function getMatchTitle(foundCount: number, neededCount: number): string {
  const gaps = neededCount - foundCount;
  if (gaps === 0) return 'Strong match, with every skill covered';
  const strength = foundCount / neededCount >= 0.75 ? 'Strong' : foundCount / neededCount >= 0.5 ? 'Partial' : 'Low';
  return `${strength} match, with ${NUMBER_WORDS[gaps] ?? gaps} ${gaps === 1 ? 'gap' : 'gaps'} to test`;
}

/** Saved links may have no protocol. */
const toHref = (link: string) => (/^https?:\/\//i.test(link) ? link : `https://${link}`);

export function CandidateProfileView({ candidate, canEdit, onOpenResume, aside }: CandidateProfileViewProps) {
  const { matchPercent, skillMatches, role, company, linkedin, site, note } = candidate;
  const foundCount = skillMatches.filter(({ isFound }) => isFound).length;

  return (
    <>
      <PageHeader
        title={candidate.name}
        description={`${candidate.job}. ${formatAdded(candidate)}.`}
        actions={<CandidateStatusBadge status={candidate.status} />}
      />
      <SplitLayout>
        <div className="flex min-w-0 flex-col gap-6">
          <Panel tone="mint" className="flex-row flex-wrap items-center gap-6" aria-label="Match with the position">
            <ScoreRing
              percent={matchPercent}
              value={`${matchPercent}%`}
              caption="match"
              label={`${matchPercent}% match`}
            />
            <div className="flex min-w-0 flex-[1_1_15rem] flex-col gap-2">
              <h2>{getMatchTitle(foundCount, skillMatches.length)}</h2>
              <p>
                The resume shows {foundCount} of the {skillMatches.length} skills in the job description. The match
                helps you prepare. It does not affect the interview score.
              </p>
            </div>
          </Panel>

          <Panel aria-labelledby="details-title">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 id="details-title">Candidate details</h2>
              {canEdit && (
                <Button
                  variant="outline"
                  nativeButton={false}
                  render={<Link href={`/candidates/${candidate.id}/edit`} />}
                >
                  Edit details
                </Button>
              )}
            </div>
            <dl className="grid grid-cols-[repeat(auto-fit,minmax(min(12.5rem,100%),1fr))] gap-x-6 gap-y-4">
              <Detail label="Email">{candidate.email}</Detail>
              <Detail label="Phone">{candidate.phone}</Detail>
              <Detail label="City">{candidate.city}</Detail>
              <Detail label="Experience">{candidate.experience}</Detail>
              <Detail label="Current role">{role && company ? `${role} at ${company}` : role || company}</Detail>
              <Detail label="Can start in">{candidate.notice}</Detail>
              <Detail label="How they found you">{candidate.source}</Detail>
              {linkedin && (
                <Detail label="LinkedIn">
                  <ExternalLink href={toHref(linkedin)}>Open LinkedIn profile (new tab)</ExternalLink>
                </Detail>
              )}
              {site && (
                <Detail label="Portfolio or other link">
                  <ExternalLink href={toHref(site)}>Open link (new tab)</ExternalLink>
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
            {note && (
              <div className="flex flex-col gap-2">
                <h3>Note for your team</h3>
                <p className="wrap-anywhere whitespace-pre-line">{note}</p>
              </div>
            )}
          </Panel>

          <section aria-labelledby="why-title" className="flex flex-col gap-4">
            <h2 id="why-title">Why we say this</h2>
            <DataTable
              caption="Match with the position, skill by skill"
              columns={COLUMNS}
              data={skillMatches}
              getRowId={({ skill }) => skill}
              emptyState={<EmptyState title="No skills to compare" />}
            />
          </section>

          {candidate.resumeFile && (
            <Button type="button" variant="outline" className="self-start" onClick={onOpenResume}>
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
