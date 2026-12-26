'use client';

import type { FieldError as FormFieldError } from 'react-hook-form';

import { Note } from '@/components/note';
import { OptionCard } from '@/components/optionCard';
import { FieldError, FieldLegend, FieldSet } from '@/components/ui/field';

import { useProjectKits } from '../../api/hooks/useProjectKits';
import { FILE_TYPE_LABELS, SUBMIT_DISPLAY } from '../../display';
import { FILE_TYPES, SUBMIT_WAYS, type FileType, type SubmitWay, type WorkTaskContent } from '../../types';

type HandInFieldsProps = {
  ways: readonly SubmitWay[];
  onWaysChange: (ways: SubmitWay[]) => void;
  fileTypes: readonly FileType[];
  onFileTypesChange: (types: FileType[]) => void;
  /** What saving would remove when a way is taken away. */
  saved: WorkTaskContent | null;
  description?: string;
  error?: FormFieldError;
  isReadOnly: boolean;
};

/** Adds or removes one value. The order of `all` stays, so that an unchanged choice compares as equal. */
const toggle = <V extends string>(all: readonly V[], chosen: readonly V[], value: V): V[] =>
  all.filter((item) => (item === value ? !chosen.includes(item) : chosen.includes(item)));

/** How people hand in a work task: a text, a file, a link, code or a project. */
export function HandInFields({
  ways,
  onWaysChange,
  fileTypes,
  onFileTypesChange,
  saved,
  description = 'Choose one or more. Any one of them is enough.',
  error,
  isReadOnly,
}: HandInFieldsProps) {
  const kits = useProjectKits(!isReadOnly);
  // The server says when projects cannot run. One that is chosen already can still be taken away.
  const isProjectOff = !ways.includes('project') && kits.data?.can_run === false;
  const losesCode = !!saved?.code_tasks.length && !ways.includes('code');
  const losesProject = !!saved?.project && !ways.includes('project');

  return (
    <>
      <FieldSet>
        <FieldLegend>How people hand it in</FieldLegend>
        <p className="text-muted-foreground">{description}</p>
        <div className="grid gap-3 sm:grid-cols-2">
          {SUBMIT_WAYS.map((way) => {
            const isOff = way === 'project' && isProjectOff;
            return (
              <OptionCard
                key={way}
                checked={ways.includes(way)}
                onChange={() => onWaysChange(toggle(SUBMIT_WAYS, ways, way))}
                description={isOff ? 'Projects cannot run right now.' : SUBMIT_DISPLAY[way].about}
                disabled={isOff}
              >
                {SUBMIT_DISPLAY[way].label}
              </OptionCard>
            );
          })}
        </div>
        <FieldError errors={[error?.root ?? error]} />
      </FieldSet>
      {losesCode && <Note>When you save, the coding problems and their tests are removed.</Note>}
      {losesProject && <Note>When you save, the project files and their tests are removed.</Note>}
      {ways.includes('file') && (
        <FieldSet>
          <FieldLegend>Files that people can hand in</FieldLegend>
          <div className="grid gap-3 sm:grid-cols-2">
            {FILE_TYPES.map((type) => (
              <OptionCard
                key={type}
                checked={fileTypes.includes(type)}
                onChange={() => onFileTypesChange(toggle(FILE_TYPES, fileTypes, type))}
              >
                {FILE_TYPE_LABELS[type]}
              </OptionCard>
            ))}
          </div>
        </FieldSet>
      )}
    </>
  );
}
