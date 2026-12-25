import type { ReactNode } from 'react';

import { StatusArt } from '@/components/statusArt';

import { AuthHeader } from './authHeader';

type AuthStatusProps = {
  icon: ReactNode;
  title: string;
  description: string;
  /** Actions under the message. */
  children: ReactNode;
};

/** A result that takes the place of a form, in the middle of its column. Screen readers hear its title. */
export function AuthStatus({ icon, title, description, children }: AuthStatusProps) {
  return (
    <div className="flex flex-col items-center gap-6 py-6 text-center">
      <StatusArt icon={icon} />
      <AuthHeader hasFocus isCentred title={title} description={description} />
      {children}
    </div>
  );
}
