'use client';

import { useState } from 'react';
import { useController, useFormContext } from 'react-hook-form';

import { SelectField } from '@/components/form/selectField';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Modal } from '@/components/modal';
import { OptionCard } from '@/components/optionCard';
import { Button } from '@/components/ui/button';
import { FieldLegend, FieldSet } from '@/components/ui/field';

import {
  AI_PEOPLE,
  MAX_DISCUSSION_BRIEF,
  MAX_DISCUSSION_TOPIC,
  type DiscussionFormInput,
  type RoundsInput,
} from '../../schema';
import type { DiscussionTopic } from '../../types';
import { DiscussionTopicPicker } from './discussionTopicPicker';

const MODERATOR_OPTIONS = [
  { value: 'yes', label: 'An AI moderator' },
  { value: 'no', label: 'No moderator' },
];

/** The form of all rounds, or of one discussion. */
type FormInput = RoundsInput & DiscussionFormInput;
type AiDiscussionFieldsProps = { base: `rounds.${number}.discussion` | 'discussion' };

/** One topic and the AI people at the table. There are no questions to prepare and no skills to choose. */
export function AiDiscussionFields({ base }: AiDiscussionFieldsProps) {
  return (
    <>
      <TopicFields base={base} />
      <PeopleField base={base} />
      <SelectField<FormInput>
        name={`${base}.has_moderator`}
        label="Who leads the discussion"
        options={MODERATOR_OPTIONS}
      />
    </>
  );
}

function TopicFields({ base }: AiDiscussionFieldsProps) {
  const { setValue } = useFormContext<FormInput>();
  const [isChoosing, setIsChoosing] = useState(false);

  const choose = ({ title, description }: DiscussionTopic) => {
    const options = { shouldDirty: true, shouldValidate: true };
    setValue(`${base}.topic`, title, options);
    // A topic of the list can have a longer background than the discussion takes. The API cuts it at the same place.
    setValue(`${base}.brief`, description.slice(0, MAX_DISCUSSION_BRIEF), options);
    setIsChoosing(false);
  };

  return (
    <>
      <div className="flex flex-col gap-3">
        <TextField<FormInput>
          name={`${base}.topic`}
          label="Topic"
          description="One topic, the same for every candidate."
          placeholder="Is a four-day work week practical?"
          autoComplete="off"
          maxLength={MAX_DISCUSSION_TOPIC}
          required
        />
        <Button type="button" variant="outline" className="self-start" onClick={() => setIsChoosing(true)}>
          Choose from the topic list
        </Button>
      </div>
      <TextAreaField<FormInput>
        name={`${base}.brief`}
        label="Background"
        isOptional
        description="Candidates read it before the call."
        rows={3}
        maxLength={MAX_DISCUSSION_BRIEF}
      />
      <Modal
        open={isChoosing}
        onOpenChange={setIsChoosing}
        size="lg"
        title="Choose a topic"
        description="It replaces the topic and the background that are written now. You can change both afterwards."
      >
        <DiscussionTopicPicker onChoose={choose} />
      </Modal>
    </>
  );
}

function PeopleField({ base }: AiDiscussionFieldsProps) {
  const { field } = useController<FormInput, `${typeof base}.people`>({
    name: `${base}.people`,
  });
  return (
    <FieldSet>
      <FieldLegend>AI people at the table</FieldLegend>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {AI_PEOPLE.map((people) => (
          <OptionCard
            key={people}
            type="radio"
            name={field.name}
            value={people}
            checked={field.value === people}
            onChange={() => field.onChange(people)}
            onBlur={field.onBlur}
          >
            {people} <span className="sr-only">AI people</span>
          </OptionCard>
        ))}
      </div>
    </FieldSet>
  );
}
