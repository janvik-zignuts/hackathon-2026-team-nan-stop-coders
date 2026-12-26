'use client';

import { SelectField } from '@/components/form/selectField';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { INTERVIEWER_ROLES } from '@/lib/interviewerRole';

import { LANGUAGE_LABELS, ROLE_DISPLAY, VOICE_LABELS } from '../labels';
import type { InterviewerInput } from '../schema';
import { LANGUAGES, VOICES } from '../types';

const ROLE_OPTIONS = INTERVIEWER_ROLES.map((value) => ({ value, label: ROLE_DISPLAY[value].label }));
const VOICE_OPTIONS = VOICES.map((value) => ({ value, label: VOICE_LABELS[value] }));
const LANGUAGE_OPTIONS = LANGUAGES.map((value) => ({ value, label: LANGUAGE_LABELS[value] }));

/** The fields of one interviewer. Use inside FormProvider. */
export function InterviewerFields() {
  return (
    <>
      <div className="@container">
        <div className="grid gap-4 @md:grid-cols-2">
          <TextField<InterviewerInput>
            name="name"
            label="Name"
            description="Candidates see this name."
            autoComplete="off"
            maxLength={120}
            required
          />
          <SelectField<InterviewerInput> name="role" label="Role" options={ROLE_OPTIONS} />
          <SelectField<InterviewerInput> name="voice" label="Voice" options={VOICE_OPTIONS} />
          <SelectField<InterviewerInput> name="language" label="Language" options={LANGUAGE_OPTIONS} />
        </div>
      </div>
      <TextAreaField<InterviewerInput>
        name="instructions"
        label="Instructions"
        description="How to run the interview, in 10 to 5000 characters. Candidates never see it."
        rows={6}
        maxLength={5000}
        required
      />
    </>
  );
}
