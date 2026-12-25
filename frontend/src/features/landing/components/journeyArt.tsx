import { Interviewer } from '@/components/interviewer';
import {
  CheckIcon,
  CodeIcon,
  FileTextIcon,
  LinkIcon,
  ListChecksIcon,
  MicIcon,
  PenLineIcon,
  QrCodeIcon,
  TypeIcon,
  UploadIcon,
} from 'lucide-react';
import type { ReactNode } from 'react';

import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

import { ScoreRing } from './scoreRing';

// Small examples of what each step looks like. Decoration: the text beside them says the same.

function Frame({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <div
      aria-hidden
      className={cn('flex w-full max-w-100 flex-col gap-4 rounded-xl bg-background p-5 text-foreground', className)}
    >
      {children}
    </div>
  );
}

const SKILLS = [
  { name: 'API design', share: 40, width: 'w-full' },
  { name: 'Databases', share: 35, width: 'w-[87%]' },
  { name: 'Teamwork', share: 25, width: 'w-[62%]' },
];

export function SetupArt() {
  return (
    <Frame>
      <strong>Backend developer</strong>
      {SKILLS.map(({ name, share, width }) => (
        <div key={name} className="flex flex-col gap-1.5">
          <span className="flex justify-between gap-3 text-sm font-bold">
            {name}
            <span className="tabular-nums">{share}%</span>
          </span>
          <span className="h-3 rounded-full bg-muted">
            <span data-motion="grow" className={cn('block h-full rounded-full bg-primary', width)} />
          </span>
        </div>
      ))}
      <Badge variant="success">
        <CheckIcon /> Approved by you
      </Badge>
    </Frame>
  );
}

export function LinkArt() {
  return (
    <Frame className="items-center">
      <span data-motion="pop" className="flex size-28 items-center justify-center rounded-xl bg-sun">
        <QrCodeIcon className="size-18 text-sun-foreground" />
      </span>
      <span className="flex max-w-full items-center gap-2 rounded-full bg-muted px-4 py-2 font-bold">
        <LinkIcon className="size-5 shrink-0 text-primary" /> Your apply link
      </span>
      <span className="flex items-center gap-2 text-sm text-muted-foreground">
        <UploadIcon className="size-4 shrink-0" /> or add resumes and lists yourself
      </span>
    </Frame>
  );
}

const MATCHES = [
  { name: 'API design', label: 'Matched', variant: 'success' },
  { name: 'Databases', label: 'Matched', variant: 'success' },
  { name: 'Teamwork', label: 'Unclear', variant: 'warning' },
] as const;

export function MatchArt() {
  return (
    <Frame>
      <span className="flex items-center gap-3">
        <span className="flex size-12 shrink-0 items-center justify-center rounded-lg bg-coral-soft">
          <FileTextIcon className="size-6" />
        </span>
        <strong>Resume</strong>
      </span>
      {MATCHES.map(({ name, label, variant }) => (
        <span
          key={name}
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-muted px-3.5 py-2.5"
        >
          <span className="font-bold">{name}</span>
          <Badge data-motion="pop" variant={variant}>
            {label}
          </Badge>
        </span>
      ))}
    </Frame>
  );
}

const QUESTION_KINDS = [
  { label: 'Choice', Icon: ListChecksIcon, tile: 'bg-secondary' },
  { label: 'Written', Icon: PenLineIcon, tile: 'bg-sun-soft' },
  { label: 'Case', Icon: FileTextIcon, tile: 'bg-coral-soft' },
  { label: 'Code', Icon: CodeIcon, tile: 'bg-muted' },
];

export function TestArt() {
  return (
    <Frame className="grid grid-cols-2 gap-3">
      {QUESTION_KINDS.map(({ label, Icon, tile }) => (
        <span
          key={label}
          data-motion="pop"
          className={cn('flex flex-col items-start gap-3 rounded-lg p-4 font-bold', tile)}
        >
          <Icon className="size-7" />
          {label}
        </span>
      ))}
    </Frame>
  );
}

const FACES = [
  { id: 'anaya', circle: 'fill-coral-soft', turnDelay: -3 },
  { id: 'kabir', circle: 'fill-secondary', turnDelay: 0 },
  { id: 'ritu', circle: 'fill-sun-soft', turnDelay: -6 },
] as const;

export function TalkArt() {
  return (
    <Frame>
      <span className="grid grid-cols-3 gap-2">
        {FACES.map(({ id, circle, turnDelay }) => (
          <svg key={id} data-motion="pop" viewBox="0 0 120 120" className="w-full rounded-full">
            <rect width={120} height={120} className={circle} />
            <Interviewer id={id} turnDelay={turnDelay} />
          </svg>
        ))}
      </span>
      <span className="rounded-lg bg-muted px-3.5 py-2.5 font-bold">Can you give us one example?</span>
      <span className="flex flex-wrap gap-2">
        <Badge>
          <MicIcon /> Speak
        </Badge>
        <Badge variant="outline">
          <TypeIcon /> Type
        </Badge>
      </span>
    </Frame>
  );
}

export function DecideArt() {
  return (
    <Frame className="items-center">
      <ScoreRing score={83} className="size-32" />
      <span className="text-center text-sm text-muted-foreground">Score, reasons and team ratings</span>
      <span className="flex flex-wrap justify-center gap-2">
        <Badge variant="success">Select</Badge>
        <Badge variant="warning">Hold</Badge>
        <Badge variant="destructive">Reject</Badge>
      </span>
    </Frame>
  );
}
