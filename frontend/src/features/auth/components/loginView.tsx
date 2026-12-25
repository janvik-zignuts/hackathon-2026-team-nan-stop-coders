import type { ReactNode } from 'react';

import type { LoginPortal } from '../types';
import { AuthHeader } from './authHeader';
import { AuthLayout } from './authLayout';
import { LoginForm } from './loginForm';

type LoginViewProps = {
  portal: LoginPortal;
  title: string;
  description: string;
  /** Notes and links under the form. */
  children: ReactNode;
};

export function LoginView({ portal, title, description, children }: LoginViewProps) {
  return (
    <AuthLayout
      headline="Fair interviews, with a reason for every score"
      text="Three AI interviewers ask. You read the evidence and decide."
    >
      <AuthHeader title={title} description={description} />
      <LoginForm portal={portal} />
      {children}
    </AuthLayout>
  );
}
