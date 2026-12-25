'use client';

import { useId, type ReactNode } from 'react';

import { SelectField } from '@/components/form/selectField';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';

import { EXPERIENCE_BAND_LABELS, FOUND_VIA_LABELS, labelOptions, NOTICE_PERIOD_LABELS } from '../display';
import type { CandidateInput } from '../schema';
import type { NeededSkill } from '../types';
import { SkillsField } from './skillsField';

const pairClass = 'grid grid-cols-[repeat(auto-fit,minmax(min(15rem,100%),1fr))] gap-4';

/** Contact, skills and work details of a candidate. Use inside FormProvider. */
export function CandidateDetailFields({ neededSkills }: { neededSkills: readonly NeededSkill[] }) {
  return (
    <>
      <FormSection title="Contact details">
        <TextField<CandidateInput> name="name" label="Full name" autoComplete="off" required />
        <div className={pairClass}>
          <TextField<CandidateInput>
            name="email"
            type="email"
            label="Email"
            autoComplete="off"
            placeholder="name@example.com"
            required
          />
          <TextField<CandidateInput>
            name="phone"
            type="tel"
            label="Phone (optional)"
            autoComplete="off"
            placeholder="+91"
          />
        </div>
        <TextField<CandidateInput> name="city" label="City (optional)" autoComplete="off" />
      </FormSection>
      <SkillsField neededSkills={neededSkills} />
      <FormSection title="Work details">
        <div className={pairClass}>
          <SelectField<CandidateInput>
            name="experience_band"
            label="Experience"
            options={labelOptions(EXPERIENCE_BAND_LABELS)}
          />
          <SelectField<CandidateInput>
            name="notice_period"
            label="Can start in"
            isOptional
            options={labelOptions(NOTICE_PERIOD_LABELS)}
          />
        </div>
        <div className={pairClass}>
          <TextField<CandidateInput> name="current_role" label="Current role (optional)" autoComplete="off" />
          <TextField<CandidateInput> name="current_company" label="Current company (optional)" autoComplete="off" />
        </div>
        <SelectField<CandidateInput>
          name="found_via"
          label="How they found you"
          isOptional
          options={labelOptions(FOUND_VIA_LABELS)}
        />
        <TextAreaField<CandidateInput>
          name="team_note"
          label="Note for your team"
          isOptional
          rows={3}
          description="The candidate and the AI interviewers do not see this."
        />
      </FormSection>
    </>
  );
}

/** LinkedIn and portfolio. Use inside FormProvider. */
export function ProfileLinkFields() {
  return (
    <div className={pairClass}>
      <TextField<CandidateInput>
        name="linkedin_url"
        type="url"
        label="LinkedIn profile (optional)"
        autoComplete="off"
        placeholder="linkedin.com/in/name"
      />
      <TextField<CandidateInput>
        name="portfolio_url"
        type="url"
        label="Portfolio or other link (optional)"
        autoComplete="off"
        placeholder="github.com/name"
      />
    </div>
  );
}

function FormSection({ title, children }: { title: string; children: ReactNode }) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="flex flex-col gap-4">
      <h2 id={id}>{title}</h2>
      {children}
    </section>
  );
}
