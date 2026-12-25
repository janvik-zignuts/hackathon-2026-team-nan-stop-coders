'use client';

import { DownloadIcon, PauseIcon, PlayIcon } from 'lucide-react';
import { useId } from 'react';

import { EmptyState } from '@/components/emptyState';
import { FilterPills } from '@/components/filterPills';
import { LineList } from '@/components/lineList';
import { OptionCard } from '@/components/optionCard';
import { PageHeader } from '@/components/pageHeader';
import { Panel } from '@/components/panel';
import { ProgressBar } from '@/components/progressBar';
import { Button } from '@/components/ui/button';
import { Field, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';
import { formatDay } from '@/lib/formatDate';

import { formatTime } from '../formatTime';
import { REPORT_ROUNDS, roundNames, type Transcript } from '../types';
import { usePlayback } from '../usePlayback';
import type { TranscriptFilters } from '../useTranscriptFilters';
import { TranscriptTurnItem } from './transcriptTurnItem';

type TranscriptViewProps = {
  transcript: Transcript;
  filters: TranscriptFilters;
  onFiltersChange: (patch: Partial<TranscriptFilters>) => void;
  onResetFilters: () => void;
  onDownload: () => void;
};

const roundOptions = [
  { value: 'all' as const, label: 'All rounds' },
  ...REPORT_ROUNDS.map((round) => ({ value: round, label: roundNames[round] })),
];

export function TranscriptView({
  transcript: { candidateId, name, jobTitle, finishedAt, duration, turns },
  filters: { q, round, scored },
  onFiltersChange,
  onResetFilters,
  onDownload,
}: TranscriptViewProps) {
  const searchId = useId();
  const { position, isPlaying, toggle, playFrom } = usePlayback(duration);

  const visible = turns.filter(
    (turn) =>
      (round === 'all' || turn.round === round) &&
      (!scored || turn.tag?.kind === 'score') &&
      turn.text.toLowerCase().includes(q.trim().toLowerCase()),
  );
  const current = isPlaying ? turns.findLast(({ at }) => at <= position) : undefined;

  return (
    <>
      <PageHeader
        title={`${name}, full transcript`}
        description={`${jobTitle}. ${formatDay(finishedAt)}, ${Math.round(duration / 60)} minutes.`}
        backLink={{ href: `/reports/${encodeURIComponent(candidateId)}`, label: 'Back to the report' }}
        actions={
          <Button type="button" variant="outline" onClick={onDownload}>
            <DownloadIcon aria-hidden />
            Download
          </Button>
        }
      />

      <Panel tone="mint" aria-label="Recording" className="flex-row items-center">
        <Button
          type="button"
          size="icon"
          aria-label={isPlaying ? 'Pause recording' : 'Play recording'}
          onClick={toggle}
        >
          {isPlaying ? <PauseIcon aria-hidden /> : <PlayIcon aria-hidden />}
        </Button>
        <div className="flex min-w-0 flex-1 flex-col gap-2">
          <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
            <strong role="status">{isPlaying ? 'Playing the recording' : 'Recording'}</strong>
            <span className="tabular-nums">
              {formatTime(position)} of {formatTime(duration)}
            </span>
          </div>
          <ProgressBar value={(position / duration) * 100} label="Position in the recording" />
        </div>
      </Panel>

      <section aria-label="Find in the transcript" className="flex flex-col gap-4">
        <div className="flex flex-wrap items-end gap-4">
          <Field className="max-w-105 flex-[1_1_15rem]">
            <FieldLabel htmlFor={searchId}>Search the words</FieldLabel>
            <Input
              id={searchId}
              type="search"
              value={q}
              onChange={(event) => onFiltersChange({ q: event.target.value })}
            />
          </Field>
          <OptionCard checked={scored} onChange={(event) => onFiltersChange({ scored: event.target.checked })}>
            Only answers used for scores
          </OptionCard>
        </div>
        <FilterPills
          label="Choose a round"
          options={roundOptions}
          value={round}
          onValueChange={(value) => onFiltersChange({ round: value })}
        />
        <p role="status" className="text-muted-foreground">
          Showing {visible.length} of {turns.length} entries
        </p>
      </section>

      {visible.length ? (
        <LineList as="ol" aria-label="Transcript" className="[&>li]:py-1.5">
          {visible.map((turn) => (
            <TranscriptTurnItem
              key={turn.id}
              turn={turn}
              isCurrent={turn.id === current?.id}
              onPlay={() => playFrom(turn.at)}
            />
          ))}
        </LineList>
      ) : (
        <EmptyState
          title="No matches"
          description="Try another word, or choose All rounds."
          actions={
            <Button type="button" variant="outline" onClick={onResetFilters}>
              Show everything
            </Button>
          }
        />
      )}
    </>
  );
}
