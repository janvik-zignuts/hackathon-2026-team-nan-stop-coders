'use client';

import { PlusIcon, Trash2Icon } from 'lucide-react';
import { useFieldArray, useFormContext, useWatch } from 'react-hook-form';

import { SelectField } from '@/components/form/selectField';
import { TextField } from '@/components/form/textField';
import { OptionCard } from '@/components/optionCard';
import { Button } from '@/components/ui/button';

import { FULL_SHARE, MAX_CRITERIA, type CriteriaInput } from '../../schema';
import type { Skill } from '../../types';
import { ShareTotal } from './shareTotal';

type ScoringGuideProps = {
  /** The skills of the round. */
  skills: readonly Skill[];
  /** Hidden tests can give the marks of a line. */
  hasTests?: boolean;
  isReadOnly: boolean;
};

/** The lines that a round without questions is scored on. Inside the form of its content. */
export function ScoringGuide({ skills, hasTests = false, isReadOnly }: ScoringGuideProps) {
  const { control, register } = useFormContext<CriteriaInput>();
  const { fields, append, remove } = useFieldArray({ control, name: 'criteria' });
  const lines = useWatch<CriteriaInput, 'criteria'>({ name: 'criteria' });
  const options = skills.map(({ id, name }) => ({ value: id, label: name }));

  return (
    <section aria-label="Scoring guide" className="flex flex-col gap-3">
      <div>
        <h4 className="font-bold">Scoring guide</h4>
        <p className="text-muted-foreground">
          What to look for, and how many marks it gives. All marks together make {FULL_SHARE}.
        </p>
      </div>
      {fields.length > 0 && <ShareTotal noun="marks" shares={lines.map(({ marks }) => marks)} />}
      <ul className="flex flex-col gap-3 empty:hidden">
        {fields.map((field, index) => (
          <li key={field.id} className="flex flex-col gap-4 rounded-lg border p-4">
            <TextField<CriteriaInput>
              name={`criteria.${index}.text`}
              label="What to look for"
              autoComplete="off"
              maxLength={500}
              required
            />
            <div className="grid items-start gap-4 sm:grid-cols-[minmax(0,1fr)_6.5rem]">
              <SelectField<CriteriaInput>
                name={`criteria.${index}.skill_id`}
                label="Skill"
                options={options}
                disabled={isReadOnly}
                required
              />
              <TextField<CriteriaInput>
                name={`criteria.${index}.marks`}
                label="Marks"
                inputMode="numeric"
                autoComplete="off"
                required
              />
            </div>
            <div className="flex flex-wrap items-center justify-between gap-3">
              {hasTests ? (
                <OptionCard
                  description={
                    lines[index]?.by_tests && lines[index].problem ? `Only problem ${lines[index].problem}` : undefined
                  }
                  {...register(`criteria.${index}.by_tests`)}
                >
                  Hidden tests give this mark
                </OptionCard>
              ) : (
                <span />
              )}
              {!isReadOnly && (
                <Button
                  type="button"
                  variant="ghost"
                  className="text-destructive hover:text-destructive"
                  onClick={() => remove(index)}
                >
                  <Trash2Icon aria-hidden />
                  Remove<span className="sr-only"> line {index + 1}</span>
                </Button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {!isReadOnly && fields.length < MAX_CRITERIA && (
        <Button
          type="button"
          variant="outline"
          className="self-start"
          onClick={() =>
            append({
              skill_id: skills.length === 1 ? skills[0].id : '',
              text: '',
              marks: fields.length ? '' : String(FULL_SHARE),
              by_tests: false,
              problem: null,
            })
          }
        >
          <PlusIcon aria-hidden />
          Add a line
        </Button>
      )}
    </section>
  );
}
