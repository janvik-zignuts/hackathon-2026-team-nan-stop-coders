'use client';

import { useState } from 'react';
import { useController, useFormContext } from 'react-hook-form';

import { SelectField } from '@/components/form/selectField';
import { TextAreaField } from '@/components/form/textAreaField';
import { TextField } from '@/components/form/textField';
import { Modal } from '@/components/modal';
import { Note } from '@/components/note';
import { OptionCard } from '@/components/optionCard';
import { Button } from '@/components/ui/button';
import { FieldLegend, FieldSet } from '@/components/ui/field';

import { joinWords } from '../../display';
import { AI_PEOPLE, MAX_AI_BACKGROUND, MAX_AI_TOPIC, type RoundsInput } from '../../schema';
import type { DiscussionTopic } from '../../types';
import { DiscussionTopicPicker } from './discussionTopicPicker';

const MODERATOR_OPTIONS = [
  { value: 'yes', label: 'An AI moderator' },
  { value: 'no', label: 'No moderator' },
];

type AiDiscussionFieldsProps = {
  index: number;
  hasShare: boolean;
  interviewMinutes: number;
  /** What the interview after the discussion asks about. */
  skillNames: string[];
};

/** One topic, the AI people at the table and the time. There are no skills to choose. */
export function AiDiscussionFields({ index, hasShare, interviewMinutes, skillNames }: AiDiscussionFieldsProps) {
  return (
    <>
      <TopicFields index={index} />
      <PeopleField index={index} />
      <SelectField<RoundsInput>
        name={`rounds.${index}.discussion.has_moderator`}
        label="Who leads the discussion"
        options={MODERATOR_OPTIONS}
      />
      <div className="grid items-start gap-4 sm:grid-cols-2">
        <TextField<RoundsInput>
          name={`rounds.${index}.discussion.minutes`}
          label="Time for the discussion, in minutes"
          description="From 5 to 20."
          inputMode="numeric"
          autoComplete="off"
          required
        />
        <TextField<RoundsInput>
          name={`rounds.${index}.discussion.share`}
          label="Share of the discussion in this round, %"
          description="From 0 to 50. The interview after it gives the rest."
          inputMode="numeric"
          autoComplete="off"
          required
        />
        {hasShare && (
          <TextField<RoundsInput>
            name={`rounds.${index}.weight`}
            label="Share of the score, %"
            description="All rounds together make 100%."
            inputMode="numeric"
            autoComplete="off"
            required
          />
        )}
      </div>
      <Note>
        An AI interview of {interviewMinutes} minutes follows in the same call.
        {skillNames.length > 0 && ` It asks about ${joinWords(skillNames)}.`} You prepare its questions in the next
        step.
      </Note>
    </>
  );
}

function TopicFields({ index }: { index: number }) {
  const { setValue } = useFormContext<RoundsInput>();
  const [isChoosing, setIsChoosing] = useState(false);

  const choose = ({ title, description }: DiscussionTopic) => {
    const options = { shouldDirty: true, shouldValidate: true };
    setValue(`rounds.${index}.discussion.topic`, title, options);
    // A topic of the list can have a longer background than the discussion takes. The API cuts it at the same place.
    setValue(`rounds.${index}.discussion.brief`, description.slice(0, MAX_AI_BACKGROUND), options);
    setIsChoosing(false);
  };

  return (
    <>
      <div className="flex flex-col gap-3">
        <TextField<RoundsInput>
          name={`rounds.${index}.discussion.topic`}
          label="Topic"
          description="One topic, the same for every candidate."
          placeholder="Is a four-day work week practical?"
          autoComplete="off"
          maxLength={MAX_AI_TOPIC}
          required
        />
        <Button type="button" variant="outline" className="self-start" onClick={() => setIsChoosing(true)}>
          Choose from the topic list
        </Button>
      </div>
      <TextAreaField<RoundsInput>
        name={`rounds.${index}.discussion.brief`}
        label="Background"
        isOptional
        description="Candidates read it before the call."
        rows={3}
        maxLength={MAX_AI_BACKGROUND}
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

function PeopleField({ index }: { index: number }) {
  const { field } = useController<RoundsInput, `rounds.${number}.discussion.people`>({
    name: `rounds.${index}.discussion.people`,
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
