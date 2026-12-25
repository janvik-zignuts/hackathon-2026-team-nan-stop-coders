'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { CheckIcon } from 'lucide-react';
import { FormProvider, useForm, useWatch } from 'react-hook-form';

import { Chip } from '@/components/chip';
import { FileDrop } from '@/components/fileDrop';
import { FilterPills } from '@/components/filterPills';
import { FormError } from '@/components/form/formError';
import { FormFields } from '@/components/form/formFields';
import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Illustration } from '@/components/illustration';
import { Panel } from '@/components/panel';
import { toOptions } from '@/components/selectBox';
import { SplitLayout } from '@/components/splitLayout';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';
import { applyServerErrors } from '@/lib/forms/applyServerErrors';

import { fieldDisplay } from '../fieldDisplay';
import { EXPERIENCE_LEVELS, jobDraftSchema, jobInputFields, jobSchema, type JobInput } from '../schema';
import type { DescriptionFile, JobField, JobStatus } from '../types';

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const FILE_TYPES = /\.(pdf|docx)$/i;
const experienceOptions = toOptions(EXPERIENCE_LEVELS);

type JobFormProps = {
  defaultValues: JobInput;
  fields: JobField[];
  /** Reads the uploaded file and answers with what was found. */
  onReadFile: (file: File) => Promise<DescriptionFile>;
  file: { isReading: boolean; pages?: number };
  onSubmit: (values: JobInput, status: JobStatus) => Promise<unknown>;
};

export function JobForm({ defaultValues, fields, onReadFile, file, onSubmit }: JobFormProps) {
  const form = useForm<JobInput>({ resolver: zodResolver(jobSchema), defaultValues });
  const [fieldCode, skills, descriptionFile] = useWatch({
    control: form.control,
    name: ['field', 'skills', 'descriptionFile'],
  });
  const field = fields.find(({ code }) => code === fieldCode);
  const { errors } = form.formState;

  const save = async (values: JobInput, status: JobStatus) => {
    try {
      await onSubmit(values, status);
    } catch (error) {
      applyServerErrors(error, jobInputFields, form.setError);
    }
  };

  // A draft skips the rules that only a finished job must pass.
  const saveDraft = () => {
    const draft = jobDraftSchema.safeParse(form.getValues());
    form.clearErrors();
    if (draft.success) return save(draft.data, 'draft');
    const issue = draft.error.issues[0];
    form.setError(issue.path[0] as keyof JobInput, { message: issue.message }, { shouldFocus: true });
  };

  const readFile = async (picked: File) => {
    if (!FILE_TYPES.test(picked.name) || picked.size > MAX_FILE_BYTES) {
      form.setError('descriptionFile', { message: 'Choose a PDF or DOCX file of up to 10 MB.' });
      return;
    }
    form.clearErrors(['descriptionFile', 'descriptionText']);
    try {
      const { name } = await onReadFile(picked);
      form.setValue('descriptionFile', name, { shouldDirty: true });
    } catch (error) {
      form.setError('descriptionFile', {
        message: error instanceof Error ? error.message : 'The file could not be read.',
      });
    }
  };

  let fileText = 'PDF or DOCX, up to 10 MB.';
  if (file.isReading) fileText = 'Reading the file…';
  else if (descriptionFile) fileText = file.pages ? `Read in full. ${file.pages} pages.` : 'Read in full.';

  return (
    <FormProvider {...form}>
      <form method="post" noValidate onSubmit={form.handleSubmit((values) => save(values, 'active'))}>
        <FormFields>
          <SplitLayout>
            <div className="flex flex-col gap-6">
              <div className="flex flex-col gap-4">
                <TextField<JobInput> name="title" label="Position title" autoComplete="off" required />
                <div className="flex flex-col gap-2">
                  <span className="font-bold">Field</span>
                  <FilterPills
                    label="Field"
                    value={fieldCode}
                    options={fields.map(({ code, name }) => ({ value: code, label: name }))}
                    onValueChange={(code) => {
                      form.setValue('field', code, { shouldDirty: true });
                      // Skills belong to the field, so a new field brings its own suggestions.
                      form.setValue('skills', fields.find((item) => item.code === code)?.skills ?? []);
                      form.clearErrors('skills');
                    }}
                  />
                </div>
                <SelectField<JobInput> name="experience" label="Experience level" options={experienceOptions} />
              </div>
              <section aria-labelledby="description-title" className="flex flex-col gap-4">
                <h2 id="description-title">Job description</h2>
                <FileDrop
                  title={descriptionFile ?? 'Upload the job description'}
                  description={fileText}
                  accept=".pdf,.docx"
                  buttonLabel={descriptionFile ? 'Replace file' : 'Choose file'}
                  isBusy={file.isReading}
                  onFile={(picked) => void readFile(picked)}
                />
                <FieldError errors={[errors.descriptionFile]} />
                <TextAreaField<JobInput>
                  name="descriptionText"
                  label="Or paste the text"
                  rows={3}
                  placeholder="Paste the job description here"
                />
              </section>
            </div>

            <aside aria-label="What we found" className="flex min-w-0 flex-col gap-4">
              {field && (
                <>
                  <Panel as="div" tone="mint" aria-live="polite" className="items-start">
                    <Illustration
                      key={field.code}
                      name={fieldDisplay[field.code].illustration}
                      size={156}
                      className="animate-in duration-300 zoom-in-90 fade-in motion-reduce:animate-none"
                    />
                    <div className="space-y-1">
                      <h2>{field.name}</h2>
                      <p>
                        {descriptionFile
                          ? 'Suggested by AI from your document. Check it before you save.'
                          : 'Usual for this field. Add the job description, then check them before you save.'}
                      </p>
                    </div>
                  </Panel>
                  <Panel as="div">
                    <h3>Skills to assess</h3>
                    <ul className="flex flex-wrap gap-2">
                      {skills.map((skill) => (
                        <li key={skill} className="max-w-full">
                          <Chip
                            removeLabel={`Remove ${skill}`}
                            onRemove={() =>
                              form.setValue(
                                'skills',
                                skills.filter((item) => item !== skill),
                                { shouldDirty: true },
                              )
                            }
                          >
                            {skill}
                          </Chip>
                        </li>
                      ))}
                    </ul>
                    <FieldError errors={[errors.skills]} />
                    <h3>Topics for questions</h3>
                    <ul className="flex flex-col gap-2">
                      {field.topics.map((topic) => (
                        <li key={topic} className="flex items-center gap-3">
                          <CheckIcon aria-hidden className="size-5 shrink-0 text-primary" />
                          {topic}
                        </li>
                      ))}
                    </ul>
                  </Panel>
                </>
              )}
              <FormError />
              <div className="flex flex-wrap gap-3">
                <SubmitButton pendingLabel="Saving…">Save position</SubmitButton>
                <Button type="button" variant="outline" onClick={() => void saveDraft()}>
                  Save as draft
                </Button>
              </div>
            </aside>
          </SplitLayout>
        </FormFields>
      </form>
    </FormProvider>
  );
}
