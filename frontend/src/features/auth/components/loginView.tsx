import type { ReactNode } from 'react';

import { BackButton } from '@/components/layout/backButton';

import { BACK_TO_HOME } from '../paths';
import type { LoginPortal } from '../types';
import { AuthHeader } from './authHeader';
import { AuthLayout } from './authLayout';
import { LoginForm } from './loginForm';

// The brand panel speaks to whoever the page is for.
const PANEL_COPY: Record<LoginPortal, { headline: string; text: string }> = {
  organisation: {
    headline: 'Fair interviews, with a reason for every score',
    text: 'Three AI interviewers ask. You read the evidence and decide.',
  },
  platform: {
    headline: 'Run Verviq AI from one place',
    text: 'Invite organisations and manage their access to the platform.',
  },
};

type LoginViewProps = {
  portal: LoginPortal;
  title: string;
  description: string;
  /** Notes and links under the form. */
  children: ReactNode;
};

export function LoginView({ portal, title, description, children }: LoginViewProps) {
  return (
    <AuthLayout {...PANEL_COPY[portal]} back={<BackButton {...BACK_TO_HOME} />}>
      <AuthHeader title={title} description={description} />
      <LoginForm portal={portal} />
      {children}
    </AuthLayout>
  );
}
