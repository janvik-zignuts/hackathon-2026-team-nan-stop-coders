'use client';

import { PlusIcon } from 'lucide-react';
import { useId } from 'react';
import { useFormContext, useFormState, useWatch } from 'react-hook-form';

import { Chip } from '@/components/chip';
import { Button } from '@/components/ui/button';
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';

import type { JobInput } from '../schema';

/** The skills with the typed one added, unless it is empty or already there. */
export function addSkill(skills: JobInput['skills'], typed: string): JobInput['skills'] {
  const name = typed.trim();
  const isKnown = skills.some((skill) => skill.name.trim().toLowerCase() === name.toLowerCase());
  return !name || isKnown ? skills : [...skills, { name, need: 'required' }];
}

/** `typed` is kept by the form, so that saving can add a skill that nobody pressed Add for. */
type JobSkillsFieldProps = { typed: string; onTyped: (text: string) => void };

/** The opening's skills, each required or preferred. Use inside FormProvider. */
export function JobSkillsField({ typed, onTyped }: JobSkillsFieldProps) {
  const id = useId();
  const { setValue } = useFormContext<JobInput>();
  const { errors, isSubmitted } = useFormState<JobInput>({ name: 'skills' });
  const skills = useWatch<JobInput, 'skills'>({ name: 'skills' });

  const error = errors.skills?.root ?? errors.skills;

  const change = (next: JobInput['skills']) =>
    setValue('skills', next, { shouldDirty: true, shouldValidate: isSubmitted });

  const add = () => {
    const next = addSkill(skills, typed);
    if (next !== skills) change(next);
    onTyped('');
  };

  const toggleNeed = (index: number) =>
    change(
      skills.map((skill, i) =>
        i === index ? { ...skill, need: (skill.need ?? 'required') === 'required' ? 'preferred' : 'required' } : skill,
      ),
    );

  return (
    <div className="flex flex-col gap-4">
      {skills.length > 0 && (
        <ul aria-label="Skills to assess" className="flex flex-wrap gap-2">
          {skills.map((skill, index) => {
            const need = skill.need ?? 'required';
            return (
              <li key={`${skill.name}-${index}`} className="max-w-full">
                <Chip
                  removeLabel={`Remove ${skill.name}`}
                  onRemove={() => change(skills.filter((_, i) => i !== index))}
                  note={
                    <button
                      type="button"
                      className="underline decoration-dotted underline-offset-2"
                      onClick={() => toggleNeed(index)}
                    >
                      {need === 'required' ? 'Required' : 'Preferred'}
                      <span className="sr-only">. Change to {need === 'required' ? 'preferred' : 'required'}</span>
                    </button>
                  }
                >
                  <span className="min-w-0 wrap-anywhere">{skill.name}</span>
                </Chip>
              </li>
            );
          })}
        </ul>
      )}
      <Field data-invalid={!!error}>
        <FieldLabel htmlFor={id}>Add a skill (optional)</FieldLabel>
        <div className="flex gap-2">
          <Input
            id={id}
            autoComplete="off"
            value={typed}
            aria-invalid={!!error}
            aria-describedby={`${id}-help ${id}-error`}
            onChange={(event) => onTyped(event.target.value)}
            onKeyDown={(event) => {
              if (event.key !== 'Enter') return;
              event.preventDefault();
              add();
            }}
          />
          <Button type="button" variant="outline" className="min-h-12" onClick={add}>
            <PlusIcon aria-hidden />
            Add
          </Button>
        </div>
        <FieldDescription id={`${id}-help`}>
          An AI interview needs at least one skill, because it asks about them. Press Enter, or Add, after each skill.
          Click a skill&apos;s tag to switch it between Required and Preferred.
        </FieldDescription>
        <FieldError id={`${id}-error`} errors={[error]} />
      </Field>
    </div>
  );
}
