import type { ComponentProps } from 'react';

import { cn } from '@/lib/utils';

/** Also for a select in the bar of the editor. */
export const EDITOR_CONTROL =
  'min-h-10 rounded-full border border-code-line bg-code font-bold text-primary-foreground focus-visible:outline-sun';

/** A button on the dark bar of `CodeEditor`. */
export function EditorButton({ className, ...props }: ComponentProps<'button'>) {
  return (
    <button
      type="button"
      className={cn(
        EDITOR_CONTROL,
        'px-3.5 leading-tight transition-colors hover:bg-primary-hover focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-60',
        className,
      )}
      {...props}
    />
  );
}
