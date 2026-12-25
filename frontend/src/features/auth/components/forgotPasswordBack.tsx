'use client';

import { useSearchParams } from 'next/navigation';

import { BackButton } from '@/components/layout/backButton';

import { getLoginPath } from '../paths';

/** Returns to the login page the person came from. */
export function ForgotPasswordBack() {
  return <BackButton href={getLoginPath(useSearchParams().get('portal'))} label="Back to log in" />;
}
