'use client';

import { PlusIcon } from 'lucide-react';
import { useId, useState } from 'react';
import { useFormContext, useFormState, useWatch } from 'react-hook-form';

import { Chip } from '@/components/chip';
import { Button } from '@/components/ui/button';
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';

import type { JobInput } from '../schema';

/** The opening's skills, each required or preferred. Use inside FormProvider. */
export function JobSkillsField() {
  const id = useId();
  const { setValue } = useFormContext<JobInput>();
  const { errors, isSubmitted } = useFormState<JobInput>({ name: 'skills' });
  const skills = useWatch<JobInput, 'skills'>({ name: 'skills' });
  const [typed, setTyped] = useState('');

  const error = errors.skills?.root ?? errors.skills;

  const change = (next: JobInput['skills']) =>
    setValue('skills', next, { shouldDirty: true, shouldValidate: isSubmitted });

  const add = () => {
    const name = typed.trim();
    if (!name) return;
    if (skills.some((skill) => skill.name.trim().toLowerCase() === name.toLowerCase())) {
      setTyped('');
      return;
    }
    change([...skills, { name, need: 'required' }]);
    setTyped('');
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
            onChange={(event) => setTyped(event.target.value)}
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
          Press Enter, or Add, after each skill. Click a skill&apos;s tag to switch it between Required and Preferred.
        </FieldDescription>
        <FieldError id={`${id}-error`} errors={[error]} />
      </Field>
    </div>
  );
}
