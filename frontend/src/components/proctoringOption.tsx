import type { ComponentProps } from 'react';

import { OptionCard } from '@/components/optionCard';

type ProctoringOptionProps = Omit<ComponentProps<typeof OptionCard>, 'children' | 'description' | 'disabled'> & {
  /** Undefined until the server has said it. */
  canProctor: boolean | undefined;
  hasError: boolean;
};

/** The box "Enable proctoring" of an interview. Off until the server says that it can check a camera. */
export function ProctoringOption({ canProctor, hasError, ...props }: ProctoringOptionProps) {
  let description =
    'We ask the candidate to agree. Then software looks at their camera and notes things such as a second person or a phone, for you to review. They can say no and still take the interview.';
  if (hasError) description = 'We could not load this option. Close this form and open it again to try once more.';
  else if (canProctor === false) description = 'This server is not set up for camera checks.';
  return (
    <OptionCard {...props} disabled={!canProctor} description={description}>
      Enable proctoring
    </OptionCard>
  );
}
