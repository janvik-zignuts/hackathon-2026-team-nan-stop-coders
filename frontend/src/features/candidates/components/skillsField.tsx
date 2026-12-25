'use client';

import { CheckIcon, PlusIcon } from 'lucide-react';
import { useId, useState } from 'react';
import { useFormContext, useFormState, useWatch } from 'react-hook-form';

import { Chip } from '@/components/chip';
import { Panel } from '@/components/panel';
import { PillButton } from '@/components/pillButton';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field';
import { Input } from '@/components/ui/input';

import { getMatch, isSameSkill, splitSkills } from '../match';
import type { CandidateInput } from '../schema';
import type { NeededSkill, SkillItem } from '../types';

// A longer group starts closed, so a long resume does not fill the page.
const MAX_SHOWN = 12;

/** The candidate's skills, with the ones the job needs offered to add. Use inside FormProvider. */
export function SkillsField({ neededSkills }: { neededSkills: readonly NeededSkill[] }) {
  const id = useId();
  const { setValue } = useFormContext<CandidateInput>();
  const { errors } = useFormState<CandidateInput>({ name: 'skills' });
  const skills = useWatch<CandidateInput, 'skills'>({ name: 'skills' });
  const [typed, setTyped] = useState('');
  const [message, setMessage] = useState('');

  const gaps = getMatch(neededSkills, skills).items.filter(({ skill }) => !skill);
  const isNeeded = ({ name }: SkillItem) => neededSkills.some((needed) => isSameSkill(needed.name, name));
  const matching = skills.filter(isNeeded);
  const others = skills.filter((skill) => !isNeeded(skill));
  const error = errors.skills?.root ?? errors.skills;

  const change = (next: CandidateInput['skills']) =>
    setValue('skills', next, { shouldDirty: true, shouldValidate: true });

  const remove = (skill: SkillItem) => {
    change(skills.filter((item) => item !== skill));
    setMessage(`${skill.name} removed.`);
  };

  const add = (text: string) => {
    const next = [...skills];
    const added: string[] = [];
    const repeated: string[] = [];
    for (const name of splitSkills(text)) {
      if (next.some((skill) => isSameSkill(skill.name, name))) repeated.push(name);
      else {
        next.push({ name, from_resume: false });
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
        <div className="flex flex-wrap items-center gap-3">
          <h2 id={`${id}-title`}>Skills</h2>
          {skills.length > 0 && (
            <Badge variant="secondary">{skills.length === 1 ? '1 skill' : `${skills.length} skills`}</Badge>
          )}
        </div>
        <p className="text-muted-foreground">
          Remove what is wrong and add what is missing. The match updates as you edit.
        </p>
      </div>
      <Panel as="div" className="gap-5">
        {skills.length > 0 ? (
          <>
            <SkillGroup title="Matches the position" skills={matching} isMatch onRemove={remove} />
            <SkillGroup
              title={matching.length ? 'Also in the resume' : 'From the resume'}
              skills={others.filter((skill) => skill.from_resume)}
              onRemove={remove}
            />
            <SkillGroup title="Added by you" skills={others.filter((skill) => !skill.from_resume)} onRemove={remove} />
          </>
        ) : (
          <p>No skills yet. Upload the resume, or add them here.</p>
        )}
        <Field data-invalid={!!error} className="border-t pt-5">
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
          <div
            role="group"
            aria-label="Skills this position needs that are not listed"
            className="flex flex-col gap-3 border-t pt-5"
          >
            <p>
              <strong>This position also needs.</strong> Add only if the candidate has it.
            </p>
            <div className="flex flex-wrap gap-2">
              {gaps.map(({ name }) => (
                <PillButton
                  key={name}
                  className="min-h-9 border-dashed px-3 text-sm [&_svg]:size-4"
                  onClick={() => add(name)}
                >
                  <PlusIcon aria-hidden />
                  {name}
                </PillButton>
              ))}
            </div>
          </div>
        )}
      </Panel>
    </section>
  );
}

type SkillGroupProps = {
  title: string;
  skills: readonly SkillItem[];
  isMatch?: boolean;
  onRemove: (skill: SkillItem) => void;
};

/** One titled set of skills. Shows nothing when it is empty. */
function SkillGroup({ title, skills, isMatch = false, onRemove }: SkillGroupProps) {
  const id = useId();
  const [isOpen, setIsOpen] = useState(false);
  if (!skills.length) return null;

  const isLong = skills.length > MAX_SHOWN;
  const shown = isLong && !isOpen ? skills.slice(0, MAX_SHOWN) : skills;

  return (
    <div className="flex flex-col items-start gap-2.5">
      <h3 id={`${id}-title`} className="text-base">
        {title} <span className="font-normal text-muted-foreground">({skills.length})</span>
      </h3>
      <ul id={`${id}-list`} aria-labelledby={`${id}-title`} className="flex flex-wrap gap-2">
        {shown.map((skill) => (
          <li key={skill.name} className="max-w-full">
            <Chip
              tone={!skill.from_resume ? 'sun' : isMatch ? 'success' : 'default'}
              note={isMatch && !skill.from_resume && 'Added by you'}
              removeLabel={`Remove ${skill.name}`}
              onRemove={() => onRemove(skill)}
              className="text-sm"
            >
              {isMatch && <CheckIcon aria-hidden className="size-4 shrink-0" />}
              <span className="min-w-0 wrap-anywhere">{skill.name}</span>
            </Chip>
          </li>
        ))}
      </ul>
      {isLong && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          aria-expanded={isOpen}
          aria-controls={`${id}-list`}
          onClick={() => setIsOpen(!isOpen)}
        >
          {isOpen ? 'Show fewer' : `Show all ${skills.length}`}
        </Button>
      )}
    </div>
  );
}
