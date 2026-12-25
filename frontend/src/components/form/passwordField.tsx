'use client';

import { useState } from 'react';
import type { FieldValues } from 'react-hook-form';

import { Checkbox } from '@/components/ui/checkbox';

import { TextField, type TextFieldProps } from './textField';

/** A password with a "Show password" checkbox. Set `autoComplete` so password managers can help. */
export function PasswordField<T extends FieldValues>(
  props: Omit<TextFieldProps<T>, 'type' | 'autoComplete'> & {
    autoComplete: 'current-password' | 'new-password';
  },
) {
  const [isVisible, setIsVisible] = useState(false);
  return (
    <div className="flex flex-col gap-1">
      <TextField<T> {...props} type={isVisible ? 'text' : 'password'} autoCapitalize="none" spellCheck={false} />
      <label className="flex min-h-11 w-fit cursor-pointer items-center gap-3 font-bold">
        <Checkbox checked={isVisible} onCheckedChange={setIsVisible} />
        Show password
      </label>
    </div>
  );
}
