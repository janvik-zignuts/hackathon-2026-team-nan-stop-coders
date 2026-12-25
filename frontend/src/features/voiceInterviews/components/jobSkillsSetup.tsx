'use client';

import { CheckIcon, PlusIcon } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import { Chip } from '@/components/chip';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { Note } from '@/components/note';
import { PillButton } from '@/components/pillButton';
import { TextInput } from '@/components/textInput';
import { Button } from '@/components/ui/button';
import { usePermissions } from '@/lib/rbac/usePermissions';

import { useAddJobSkills } from '../api/hooks/useAddJobSkills';
import type { InviteContext } from '../types';

const MAX_LENGTH = 120;
const MAX_SKILLS = 40;
const MAX_SUGGESTIONS = 12;

const has = (list: readonly string[], name: string) => list.some((item) => item.toLowerCase() === name.toLowerCase());

type JobSkillsSetupProps = {
  applicationId: string;
  job: NonNullable<InviteContext['job']>;
  suggestions: readonly string[];
};

/** The step before the invite form, for a job without skills: the API refuses an interview without one. */
export function JobSkillsSetup({ applicationId, job, suggestions }: JobSkillsSetupProps) {
  const save = useAddJobSkills(applicationId);
  const { can } = usePermissions();
  const [chosen, setChosen] = useState<string[]>([]);
  const [typed, setTyped] = useState('');
  const [error, setError] = useState('');

  if (!can('campaigns.update')) {
    return (
      <Note>
        The interviewers ask about the skills of the opening, and “{job.name}” has none yet. Ask someone who can edit
        openings to add at least one skill.
      </Note>
    );
  }

  const offered = suggestions.filter((name) => name.length <= MAX_LENGTH).slice(0, MAX_SUGGESTIONS);
  const written = chosen.filter((name) => !has(offered, name));
  const withTyped = () => {
    const name = typed.trim();
    return !name || has(chosen, name) ? chosen : [...chosen, offered.find((item) => has([item], name)) ?? name];
  };
  const change = (next: string[]) => {
    setChosen(next);
    setError('');
  };
  const add = () => {
    change(withTyped());
    setTyped('');
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (save.isPending) return;
    // Also what was written without pressing Add.
    const names = withTyped();
    setChosen(names);
    setTyped('');
    if (names.length === 0) return setError('Choose or write at least one skill.');
    if (names.length > MAX_SKILLS) return setError(`Use ${MAX_SKILLS} skills or fewer.`);
    save.mutate({ jobId: job.id, names }, { onError: ({ message }) => setError(message) });
  };

  return (
    <form method="post" noValidate onSubmit={submit}>
      <div className="flex flex-col gap-4 pb-4">
        <p>
          The interviewers ask about the skills of the opening, and <strong>{job.name}</strong> has none yet. Add at
          least one, then set the time.
        </p>
        {offered.length > 0 && (
          <div role="group" aria-label="Skills from this resume" className="flex flex-col gap-2">
            <p className="font-bold">From this resume</p>
            <p className="text-muted-foreground">Choose only what the job needs.</p>
            <div className="flex flex-wrap gap-2">
              {offered.map((name) => {
                const isChosen = has(chosen, name);
                return (
                  <PillButton
                    key={name}
                    pressed={isChosen}
                    className="wrap-anywhere"
                    onClick={() => change(isChosen ? chosen.filter((item) => !has([item], name)) : [...chosen, name])}
                  >
                    {isChosen ? <CheckIcon aria-hidden /> : <PlusIcon aria-hidden />}
                    {name}
                  </PillButton>
                );
              })}
            </div>
          </div>
        )}
        {written.length > 0 && (
          <ul aria-label="Skills you wrote" className="flex flex-wrap gap-2">
            {written.map((name) => (
              <li key={name} className="max-w-full">
                <Chip removeLabel={`Remove ${name}`} onRemove={() => change(chosen.filter((item) => item !== name))}>
                  <span className="min-w-0 wrap-anywhere">{name}</span>
                </Chip>
              </li>
            ))}
          </ul>
        )}
        <div className="flex items-end gap-2">
          <TextInput
            label={offered.length > 0 ? 'Another skill' : 'Skill'}
            value={typed}
            maxLength={MAX_LENGTH}
            autoComplete="off"
            containerClassName="min-w-0 flex-1"
            onChange={(event) => setTyped(event.target.value)}
            onKeyDown={(event) => {
              // Enter adds a written skill. With an empty field it saves, as in any form.
              if (event.key !== 'Enter' || !typed.trim() || event.nativeEvent.isComposing) return;
              event.preventDefault();
              add();
            }}
          />
          <Button type="button" variant="outline" className="min-h-12" onClick={add}>
            <PlusIcon aria-hidden />
            Add
          </Button>
        </div>
        {error && (
          <p role="alert" className="font-bold text-danger-foreground">
            {error}
          </p>
        )}
        <p className="text-muted-foreground">
          The skills are saved on the opening, so they count for everyone in it. You can change them there later.
        </p>
      </div>
      <ModalFooter isBusy={save.isPending}>
        <ModalCancel />
        <Button type="submit" disabled={save.isPending} aria-busy={save.isPending}>
          {save.isPending ? 'Saving…' : 'Save and continue'}
        </Button>
      </ModalFooter>
    </form>
  );
}
