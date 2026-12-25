'use client';

import { PlusIcon } from 'lucide-react';
import { useId, useState } from 'react';
import { useController, useFormContext } from 'react-hook-form';

import { Initials } from '@/components/initials';
import { LineList } from '@/components/lineList';
import { Modal, ModalFooter } from '@/components/modal';
import { ProgressBar } from '@/components/progressBar';
import { Button } from '@/components/ui/button';
import { FieldError } from '@/components/ui/field';

import { MAX_PEOPLE, type DiscussionInput } from '../schema';
import type { DiscussionPerson } from '../types';

const getInitials = (name: string) =>
  name
    .split(' ')
    .map((part) => part[0])
    .join('');

/** Use inside FormProvider. */
export function PeoplePicker({ people }: { people: DiscussionPerson[] }) {
  const id = useId();
  const [isAdding, setIsAdding] = useState(false);
  const { control } = useFormContext<DiscussionInput>();
  const {
    field: { value: chosenIds, onChange },
    fieldState: { error },
  } = useController({ control, name: 'candidateIds' });

  const chosen = chosenIds.flatMap((chosenId) => people.find(({ candidateId }) => candidateId === chosenId) ?? []);
  const available = people.filter(({ candidateId }) => !chosenIds.includes(candidateId));
  const isFull = chosenIds.length >= MAX_PEOPLE;

  return (
    <section aria-labelledby={id} className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id={id}>People</h2>
        <strong role="status" className="tabular-nums">
          {chosenIds.length} of {MAX_PEOPLE} places filled
        </strong>
      </div>
      <ProgressBar value={(chosenIds.length / MAX_PEOPLE) * 100} label="Places filled" />
      {chosen.length > 0 && (
        <LineList>
          {chosen.map(({ candidateId, name }) => (
            <li key={candidateId} className="flex items-center justify-between gap-3">
              <span className="flex min-w-0 items-center gap-3">
                <Initials>{getInitials(name)}</Initials>
                <strong className="min-w-0 break-words">{name}</strong>
              </span>
              <Button
                type="button"
                variant="ghost"
                className="px-3"
                onClick={() => onChange(chosenIds.filter((chosenId) => chosenId !== candidateId))}
              >
                Remove<span className="sr-only"> {name}</span>
              </Button>
            </li>
          ))}
        </LineList>
      )}
      <FieldError errors={[error]} />
      <Button
        type="button"
        variant="outline"
        className="self-start"
        disabled={isFull || !available.length}
        onClick={() => setIsAdding(true)}
      >
        <PlusIcon aria-hidden />
        Add a person
      </Button>

      <Modal
        open={isAdding}
        onOpenChange={setIsAdding}
        title="Add a person"
        description={`${chosenIds.length} of ${MAX_PEOPLE} places are filled.`}
      >
        <div className="flex flex-col gap-4">
          {available.length ? (
            <LineList>
              {available.map(({ candidateId, name, jobTitle }) => (
                <li key={candidateId} className="flex items-center justify-between gap-3">
                  <span className="flex min-w-0 flex-col">
                    <strong className="break-words">{name}</strong>
                    <span className="text-sm text-muted-foreground">{jobTitle}</span>
                  </span>
                  <Button
                    type="button"
                    variant="secondary"
                    disabled={isFull}
                    onClick={() => onChange([...chosenIds, candidateId])}
                  >
                    Add<span className="sr-only"> {name}</span>
                  </Button>
                </li>
              ))}
            </LineList>
          ) : (
            <p>Everyone is already in this discussion.</p>
          )}
          <ModalFooter>
            <Button type="button" onClick={() => setIsAdding(false)}>
              Done
            </Button>
          </ModalFooter>
        </div>
      </Modal>
    </section>
  );
}
