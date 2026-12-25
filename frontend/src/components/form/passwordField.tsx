'use client';

import { EyeIcon, EyeOffIcon } from 'lucide-react';
import { useState } from 'react';
import type { FieldValues } from 'react-hook-form';

import { Button } from '@/components/ui/button';

import { TextField, type TextFieldProps } from './textField';

/** A password with an eye button that shows it. Set `autoComplete` so password managers can help. */
export function PasswordField<T extends FieldValues>(
  props: Omit<TextFieldProps<T>, 'type' | 'autoComplete' | 'inputAction'> & {
    autoComplete: 'current-password' | 'new-password';
  },
) {
  const [isVisible, setIsVisible] = useState(false);
  const Icon = isVisible ? EyeOffIcon : EyeIcon;
  return (
    <TextField<T>
      {...props}
      type={isVisible ? 'text' : 'password'}
      autoCapitalize="none"
      spellCheck={false}
      inputAction={
        // The name stays the same: aria-pressed tells screen readers whether the password is shown.
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label="Show password"
          aria-pressed={isVisible}
          onClick={() => setIsVisible((visible) => !visible)}
        >
          <Icon aria-hidden />
        </Button>
      }
    />
  );
}
