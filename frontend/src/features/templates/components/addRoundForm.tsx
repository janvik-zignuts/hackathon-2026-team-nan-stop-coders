'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { FormProvider, useForm } from 'react-hook-form';

import { SelectField } from '@/components/form/selectField';
import { SubmitButton } from '@/components/form/submitButton';
import { TextField } from '@/components/form/textField';
import { ModalCancel, ModalFooter } from '@/components/modal';

import { roundSchema, type RoundInput } from '../schema';
import { toMinuteOptions } from '../minuteOptions';

const minuteOptions = toMinuteOptions([10, 15, 20, 30, 45]);

/** The content of a `Modal`. Adds to the unsaved template, so nothing is sent from here. */
export function AddRoundForm({ onAdd }: { onAdd: (input: RoundInput) => void }) {
  const form = useForm<RoundInput>({
    resolver: zodResolver(roundSchema),
    defaultValues: { name: '', description: '', minutes: '15' },
  });

  return (
    <FormProvider {...form}>
      <form method="post" noValidate className="flex flex-col gap-4" onSubmit={form.handleSubmit(onAdd)}>
        <TextField<RoundInput> name="name" label="Round name" autoComplete="off" />
        <TextField<RoundInput> name="description" label="What happens in it" autoComplete="off" />
        <SelectField<RoundInput> name="minutes" label="Time" options={minuteOptions} />
        <ModalFooter>
          <ModalCancel />
          <SubmitButton>Add round</SubmitButton>
        </ModalFooter>
      </form>
    </FormProvider>
  );
}
