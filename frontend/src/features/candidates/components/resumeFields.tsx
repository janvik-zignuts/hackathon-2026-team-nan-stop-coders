'use client';

import { useState } from 'react';
import { useFormContext, useFormState, useWatch } from 'react-hook-form';

import { FileDrop } from '@/components/fileDrop';
import { SelectField } from '@/components/form/selectField';
import { TextField } from '@/components/form/textField';
import { toOptions } from '@/components/selectBox';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';

import { isSameSkill } from '../match';
import { hasResumeOrLink, type CandidateInput } from '../schema';
import type { ResumeDetails, ResumeResult } from '../types';

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const FILE_TYPES = /\.(pdf|docx)$/i;
const DETAILS = [
  'name',
  'email',
  'phone',
  'city',
  'experience',
  'role',
  'company',
] as const satisfies readonly (keyof ResumeDetails)[];

type ResumeFieldsProps = {
  jobTitles: string[];
  isReading: boolean;
  /** Reads the uploaded file and answers with what was found. */
  onReadResume: (file: File) => Promise<ResumeResult>;
};

/** The job, the resume that fills in the other fields, and the profile links. Use inside FormProvider. */
export function ResumeFields({ jobTitles, isReading, onReadResume }: ResumeFieldsProps) {
  const { getValues, setValue, clearErrors } = useFormContext<CandidateInput>();
  const { errors, isSubmitted } = useFormState<CandidateInput>();
  const values = useWatch<CandidateInput>();
  const [fileError, setFileError] = useState('');
  const [readingName, setReadingName] = useState('');

  const { resumeFile = null, resumeDetails, linkedin = '', site = '' } = values;
  const filledCount = DETAILS.filter((name) => values[name] && values[name] === resumeDetails?.[name]).length;
  const foundCount = values.skills?.filter((skill) => skill?.isFromResume).length ?? 0;

  const read = async (file: File) => {
    if (!FILE_TYPES.test(file.name) || file.size > MAX_FILE_BYTES) {
      setFileError('Choose a PDF or DOCX file of up to 10 MB.');
      return;
    }
    setFileError('');
    setReadingName(file.name);
    try {
      const { fileName, details, skills } = await onReadResume(file);
      const current = getValues();
      const options = { shouldDirty: true, shouldValidate: isSubmitted };
      for (const name of DETAILS) {
        // What a person typed stays. Only empty fields and earlier resume answers change.
        if (!current[name] || current[name] === current.resumeDetails?.[name]) setValue(name, details[name], options);
      }
      const own = current.skills.filter((skill) => !skill.isFromResume);
      const found = skills
        .filter((name) => !own.some((skill) => isSameSkill(skill.name, name)))
        .map((name) => ({ name, isFromResume: true }));
      setValue('skills', [...found, ...own], options);
      setValue('resumeDetails', details);
      setValue('resumeFile', fileName, { shouldDirty: true });
      clearErrors('resumeFile');
    } catch (error) {
      setFileError(error instanceof Error ? error.message : 'The resume could not be read.');
    }
  };

  let fileText = 'PDF or DOCX, up to 10 MB. No resume yet? Add a profile link and type the details.';
  if (isReading) fileText = 'AI is reading the resume…';
  else if (resumeFile && filledCount) {
    fileText = `AI filled ${filledCount} details and found ${foundCount} skills. Please check them.`;
  } else if (resumeFile) fileText = 'Resume attached. You have edited every detail.';

  // A link typed after a failed save also answers this error.
  const missingResume = hasResumeOrLink({ resumeFile, linkedin, site }) ? undefined : errors.resumeFile;

  return (
    <section aria-labelledby="resume-title" className="flex flex-col gap-4">
      <h2 id="resume-title">Position and resume</h2>
      <SelectField<CandidateInput> name="job" label="Position they are applying for" options={toOptions(jobTitles)} />
      <FileDrop
        title={isReading ? readingName : (resumeFile ?? 'Upload the resume')}
        description={fileText}
        accept=".pdf,.docx"
        buttonLabel={resumeFile ? 'Replace file' : 'Choose file'}
        isBusy={isReading}
        onFile={(file) => void read(file)}
        actions={
          resumeFile &&
          !isReading && (
            <Button
              type="button"
              variant="ghost-destructive"
              className="px-3"
              onClick={() => setValue('resumeFile', null, { shouldDirty: true, shouldValidate: isSubmitted })}
            >
              Remove file
            </Button>
          )
        }
      />
      <FieldError errors={[fileError ? { message: fileError } : missingResume]} />
      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(15rem,100%),1fr))] gap-4">
        <TextField<CandidateInput>
          name="linkedin"
          type="url"
          label="LinkedIn profile"
          isOptional
          autoComplete="off"
          placeholder="linkedin.com/in/name"
        />
        <TextField<CandidateInput>
          name="site"
          type="url"
          label="Portfolio or other link"
          isOptional
          autoComplete="off"
          placeholder="github.com/name"
        />
      </div>
      <p className="text-sm text-muted-foreground">
        Your team can open these links from the profile. AI fills in details from the resume only.
      </p>
    </section>
  );
}
