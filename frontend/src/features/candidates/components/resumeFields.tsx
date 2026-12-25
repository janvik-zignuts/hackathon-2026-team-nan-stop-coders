'use client';

import { useEffect, useRef, useState } from 'react';
import { useFormContext, useWatch } from 'react-hook-form';

import { FileDrop } from '@/components/fileDrop';
import { SelectField } from '@/components/form/selectField';
import { Modal } from '@/components/modal';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';

import { isSameSkill } from '../match';
import { isResumeFile, READING_LABELS, RESUME_FILE_ERROR } from '../resumeFile';
import { RESUME_DETAILS, type CandidateInput } from '../schema';
import type { JobOption, Reading, ReadingFields, ReadResumeInput } from '../types';
import { ProfileLinkFields } from './candidateDetailFields';
import { ResumePreview } from './resumePreview';

type ResumeFieldsProps = {
  jobs: JobOption[];
  canChangeJob: boolean;
  isReading: boolean;
  /** Reads the uploaded file. Omit when the resume cannot change, and only the links are shown. */
  onReadResume?: (input: ReadResumeInput) => Promise<Reading>;
};

/** The job, the resume that fills in the other fields, and the profile links. Use inside FormProvider. */
export function ResumeFields({ jobs, canChangeJob, isReading, onReadResume }: ResumeFieldsProps) {
  return (
    <section aria-labelledby="resume-title" className="flex flex-col gap-4">
      <h2 id="resume-title">{onReadResume ? 'Position and resume' : 'Position and links'}</h2>
      <SelectField<CandidateInput>
        name="job_id"
        label="Position they are applying for"
        options={jobs.map(({ id, title }) => ({ value: id, label: title }))}
        disabled={!canChangeJob}
        description={
          canChangeJob
            ? !jobs.length && 'No position is open yet. Create one first.'
            : 'The position cannot change after a test or interview has started.'
        }
      />
      {onReadResume && <ResumeUpload isReading={isReading} onReadResume={onReadResume} />}
      <fieldset disabled={isReading} className="min-w-0">
        <ProfileLinkFields />
      </fieldset>
      <p className="text-sm text-muted-foreground">
        Your team can open these links from the profile. AI fills in details from the resume only.
      </p>
    </section>
  );
}

function ResumeUpload({
  isReading,
  onReadResume,
}: {
  isReading: boolean;
  onReadResume: (input: ReadResumeInput) => Promise<Reading>;
}) {
  const { getValues, setValue } = useFormContext<CandidateInput>();
  const values = useWatch<CandidateInput>() as CandidateInput;
  const [fileError, setFileError] = useState('');
  const [readingName, setReadingName] = useState('');
  const [isSlow, setIsSlow] = useState(false);
  const [isPreviewOpen, setIsPreviewOpen] = useState(false);
  const reader = useRef<AbortController>(undefined);
  // Leaving the page stops the reading.
  useEffect(() => () => reader.current?.abort(), []);
  // Kept after "Remove file", so the next file replaces what this one filled in.
  const lastFields = useRef<ReadingFields | null>(null);

  const { resume } = values;
  const filledCount = RESUME_DETAILS.filter((name) => values[name] && values[name] === resume?.fields?.[name]).length;
  const foundCount = values.skills.filter((skill) => skill.from_resume).length;

  const read = async (file: File) => {
    if (!isResumeFile(file)) {
      setFileError(RESUME_FILE_ERROR);
      return;
    }
    setFileError('');
    setReadingName(file.name);
    setIsSlow(false);
    const controller = new AbortController();
    reader.current = controller;
    try {
      const reading = await onReadResume({ file, signal: controller.signal, onSlow: () => setIsSlow(true) });
      const current = getValues();
      const options = { shouldDirty: true, shouldValidate: true };
      for (const name of RESUME_DETAILS) {
        const isUntouched = !current[name] || current[name] === lastFields.current?.[name];
        const next = reading.fields?.[name] ?? '';
        // What a person typed stays. Only empty fields and earlier resume answers change.
        if (isUntouched && next !== current[name]) setValue(name, next, options);
      }
      const own = current.skills.filter((skill) => !skill.from_resume);
      const found = (reading.fields?.skills ?? [])
        .filter((name) => !own.some((skill) => isSameSkill(skill.name, name)))
        .map((name) => ({ name, from_resume: true }));
      if (found.length || own.length !== current.skills.length) setValue('skills', [...found, ...own], options);
      lastFields.current = reading.fields;
      setValue('resume', reading, { shouldDirty: true });
    } catch (error) {
      if (controller.signal.aborted) return;
      setFileError(error instanceof Error ? error.message : 'The resume could not be read.');
    }
  };

  let fileText = 'PDF or DOCX, up to 10 MB. No resume yet? Add a profile link and type the details.';
  if (isReading) {
    fileText = isSlow
      ? 'AI is still reading the resume. It takes longer than usual. To type the details yourself, stop reading.'
      : 'AI is reading the resume. The details show below when it is done.';
  } else if (resume?.status === 'unreadable') {
    fileText = 'This file has no text that AI can read. It is attached, so please type the details.';
  } else if (resume?.status === 'failed') {
    fileText = 'AI could not read the resume this time. It is attached, so please type the details.';
  } else if (resume && filledCount) {
    fileText = `AI filled ${filledCount} ${filledCount === 1 ? 'detail' : 'details'} and found ${foundCount} ${foundCount === 1 ? 'skill' : 'skills'}. Please check them.`;
  } else if (resume) fileText = 'Resume attached. Please check the details below.';
  if (!isReading && resume?.is_simulated) fileText += ' This is a sample result, not the real resume.';

  return (
    <>
      <FileDrop
        title={isReading ? readingName : (resume?.filename ?? 'Upload the resume')}
        description={fileText}
        accept=".pdf,.docx"
        buttonLabel={resume ? 'Replace file' : 'Choose file'}
        isBusy={isReading}
        isReading={isReading}
        lookingFor={READING_LABELS}
        onFile={(file) => void read(file)}
        actions={
          isReading ? (
            <Button type="button" variant="outline" onClick={() => reader.current?.abort()}>
              Stop reading
            </Button>
          ) : (
            resume && (
              <>
                <Button type="button" variant="outline" aria-haspopup="dialog" onClick={() => setIsPreviewOpen(true)}>
                  View resume
                </Button>
                <Button
                  type="button"
                  variant="outline-destructive"
                  onClick={() => setValue('resume', null, { shouldDirty: true })}
                >
                  Remove file
                </Button>
              </>
            )
          )
        }
      />
      {resume && (
        <Modal open={isPreviewOpen} onOpenChange={setIsPreviewOpen} title={resume.filename} size="xl">
          <ResumePreview
            readingId={resume.reading_id}
            filename={resume.filename}
            isWaiting={false}
            className="h-[calc(100dvh-11rem)]"
          />
        </Modal>
      )}
      <FieldError errors={[fileError ? { message: fileError } : undefined]} />
    </>
  );
}
