'use client';

import { PlusIcon } from 'lucide-react';
import { useId, useState } from 'react';
import { useFormContext, useFormState, useWatch } from 'react-hook-form';

import { Chip } from '@/components/chip';
import { PillButton } from '@/components/pillButton';
import { Button } from '@/components/ui/button';
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';

import { getMatch, isSameSkill, splitSkills } from '../match';
import type { CandidateInput } from '../schema';
import type { OpenJob } from '../types';

/** The candidate's skills, with the ones the job needs offered to add. Use inside FormProvider. */
export function SkillsField({ jobs }: { jobs: OpenJob[] }) {
  const id = useId();
  const { setValue } = useFormContext<CandidateInput>();
  const { errors, isSubmitted } = useFormState<CandidateInput>({ name: 'skills' });
  const [job, skills] = useWatch<CandidateInput, ['job', 'skills']>({ name: ['job', 'skills'] });
  const [typed, setTyped] = useState('');
  const [message, setMessage] = useState('');

  const needed = jobs.find(({ title }) => title === job)?.skills ?? [];
  const gaps = getMatch(needed, skills).items.filter(({ skill }) => !skill);
  const error = errors.skills?.root ?? errors.skills;

  const change = (next: CandidateInput['skills']) =>
    setValue('skills', next, { shouldDirty: true, shouldValidate: isSubmitted });

  const add = (text: string) => {
    const next = [...skills];
    const added: string[] = [];
    const repeated: string[] = [];
    for (const name of splitSkills(text)) {
      if (next.some((skill) => isSameSkill(skill.name, name))) repeated.push(name);
      else {
        next.push({ name, isFromResume: false });
        added.push(name);
      }
    }
    if (!added.length && !repeated.length) return;
    change(next);
    setTyped('');
    setMessage(
      [
        added.length && `Added ${added.join(', ')}.`,
        repeated.length && `${repeated.join(', ')} ${repeated.length > 1 ? 'are' : 'is'} already in the list.`,
      ]
        .filter(Boolean)
        .join(' '),
    );
  };

  return (
    <section aria-labelledby={`${id}-title`} className="flex flex-col gap-4">
      <div className="space-y-1">
        <h2 id={`${id}-title`}>Skills</h2>
        <p className="text-muted-foreground">
          Remove what is wrong and add what is missing. The match updates as you edit.
        </p>
      </div>
      {skills.length > 0 && (
        <ul aria-label="Skills of this candidate" className="flex flex-wrap gap-2">
          {skills.map((skill) => (
            <li key={skill.name} className="max-w-full">
              <Chip
                tone={skill.isFromResume ? 'default' : 'sun'}
                note={!skill.isFromResume && 'Added by you'}
                removeLabel={`Remove ${skill.name}`}
                onRemove={() => {
                  change(skills.filter((item) => item !== skill));
                  setMessage(`${skill.name} removed.`);
                }}
              >
                <span className="min-w-0 wrap-anywhere">{skill.name}</span>
              </Chip>
            </li>
          ))}
        </ul>
      )}
      <Field data-invalid={!!error}>
        <FieldLabel htmlFor={id}>Add skills</FieldLabel>
        <div className="flex gap-2">
          <Input
            id={id}
            autoComplete="off"
            value={typed}
            aria-invalid={!!error}
            aria-describedby={`${id}-help ${id}-error`}
            onChange={(event) => {
              setTyped(event.target.value);
              setMessage('');
            }}
            onKeyDown={(event) => {
              // Enter adds the skill instead of saving the form.
              if (event.key !== 'Enter' && event.key !== ',') return;
              event.preventDefault();
              add(typed);
            }}
          />
          <Button type="button" variant="outline" className="min-h-12" onClick={() => add(typed)}>
            <PlusIcon aria-hidden />
            Add
          </Button>
        </div>
        <FieldDescription id={`${id}-help`}>
          Press Enter after each skill, or paste several with commas between them.
        </FieldDescription>
        <FieldError id={`${id}-error`} errors={[error]} />
        <p role="status" className="text-sm text-foreground empty:hidden">
          {message}
        </p>
      </Field>
      {gaps.length > 0 && (
        <div role="group" aria-label="Skills this position needs that are not listed" className="flex flex-col gap-2">
          <p>
            <strong>This position also needs.</strong> Add only if the candidate has it.
          </p>
          <div className="flex flex-wrap gap-2">
            {gaps.map(({ name }) => (
              <PillButton key={name} onClick={() => add(name)}>
                <PlusIcon aria-hidden />
                {name}
              </PillButton>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
