'use client';

import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { FilterPills } from '@/components/filterPills';
import { LineList } from '@/components/lineList';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

import { useEvaluation } from '../api/hooks/useEvaluation';
import { useTranscript } from '../api/hooks/useTranscript';
import { LEVELS } from '../display';
import type { Evaluation, Transcript, TranscriptLine, TranscriptMessage, TranscriptQuestion } from '../types';

const formatTime = (iso: string) =>
  new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit' }).format(new Date(iso));

type Part = 'questions' | 'lines' | 'chat';

export function TranscriptView({ interviewId }: { interviewId: string }) {
  const transcript = useTranscript(interviewId);
  return (
    <AsyncContent
      data={transcript.data}
      error={transcript.error}
      onRetry={() => void transcript.refetch()}
      loadingLabel="Loading what was said…"
    >
      {(data) => <Parts interviewId={interviewId} transcript={data} />}
    </AsyncContent>
  );
}

function Parts({
  interviewId,
  transcript: { questions, lines, chat },
}: {
  interviewId: string;
  transcript: Transcript;
}) {
  // The marks beside each question. The transcript is complete without them.
  const { data } = useEvaluation(interviewId);
  const [part, setPart] = useState<Part>('questions');
  const parts: { value: Part; label: string }[] = [
    { value: 'questions', label: `Questions (${questions.length})` },
    { value: 'lines', label: 'Word for word' },
    ...(chat.length ? [{ value: 'chat' as const, label: `Chat (${chat.length})` }] : []),
  ];
  return (
    <>
      <FilterPills label="Part of the transcript" options={parts} value={part} onValueChange={setPart} />
      {part === 'questions' && <Questions questions={questions} marks={data?.evaluation?.questions ?? []} />}
      {part === 'lines' && <Lines lines={lines} />}
      {part === 'chat' && <Chat messages={chat} />}
    </>
  );
}

const NOTHING = <p className="text-muted-foreground">Nothing was said.</p>;

function Questions({ questions, marks }: { questions: TranscriptQuestion[]; marks: Evaluation['questions'] }) {
  if (questions.length === 0) return NOTHING;
  return (
    <LineList as="ol">
      {questions.map(({ id, parent_id, asked_by, skill, text, answer }) => {
        const mark = marks.find(({ turn_id }) => turn_id === id);
        return (
          <li key={id} className={cn('flex flex-col gap-1.5', parent_id && 'pl-5')}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-sm text-muted-foreground">
                {[asked_by, parent_id && 'follow-up', skill].filter(Boolean).join(', ')}
              </span>
              {mark && <Badge variant={LEVELS[mark.level].variant}>{LEVELS[mark.level].label}</Badge>}
            </div>
            <strong className="wrap-anywhere whitespace-pre-wrap">{text}</strong>
            <p className={cn('wrap-anywhere whitespace-pre-wrap', !answer && 'text-muted-foreground')}>
              {answer || 'No answer.'}
            </p>
            {mark && (mark.reason || mark.missing) && (
              <p className="text-sm wrap-anywhere text-muted-foreground">
                {mark.reason}
                {mark.missing && ` Not shown: ${mark.missing}`}
              </p>
            )}
          </li>
        );
      })}
    </LineList>
  );
}

function Lines({ lines }: { lines: TranscriptLine[] }) {
  if (lines.length === 0) return NOTHING;
  return (
    <LineList as="ol">
      {lines.map(({ id, speaker, name, text, was_interrupted, started_at }) => (
        <li key={id}>
          <Speaker name={speaker === 'candidate' ? 'Candidate' : name || 'Interviewer'} at={started_at} />
          <p className="wrap-anywhere whitespace-pre-wrap">
            {text}
            {was_interrupted && <span className="text-muted-foreground"> (interrupted)</span>}
          </p>
        </li>
      ))}
    </LineList>
  );
}

function Chat({ messages }: { messages: TranscriptMessage[] }) {
  return (
    <LineList as="ol">
      {messages.map(({ id, sender, name, text, is_code, sent_at }) => (
        <li key={id}>
          <Speaker name={sender === 'candidate' ? 'Candidate' : name || 'Interviewer'} at={sent_at} />
          {is_code ? (
            <pre
              tabIndex={0}
              className="mt-1 overflow-x-auto rounded-lg bg-code px-3.5 py-2.5 text-sm text-primary-foreground"
            >
              <code>{text}</code>
            </pre>
          ) : (
            <p className="wrap-anywhere whitespace-pre-wrap">{text}</p>
          )}
        </li>
      ))}
    </LineList>
  );
}

function Speaker({ name, at }: { name: string; at: string }) {
  return (
    <p className="text-sm text-muted-foreground">
      <strong className="text-foreground">{name}</strong> <time dateTime={at}>{formatTime(at)}</time>
    </p>
  );
}
