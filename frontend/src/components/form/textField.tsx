'use client';

import { useFormContext, useFormState, type FieldValues, type Path } from 'react-hook-form';

import { TextInput, type TextInputProps } from '@/components/textInput';

export type TextFieldProps<T extends FieldValues> = Omit<
  TextInputProps,
  'name' | 'id' | 'error' | 'value' | 'onValueChange' | 'debounceMs'
> & {
  name: Path<T>;
};

/** `TextInput` bound to a react-hook-form field. Use inside FormProvider. */
export function TextField<T extends FieldValues>({ name, ...props }: TextFieldProps<T>) {
  const { register, getFieldState } = useFormContext<T>();
  const formState = useFormState<T>({ name });
  const { error } = getFieldState(name, formState);

  return <TextInput {...props} {...register(name)} error={error} />;
}
