import type { Metadata } from 'next';

import { LoginCard } from '@/features/auth/components/loginCard';
import { LOGIN_PATHS } from '@/lib/rbac/routes';
import { demoLogins } from '@/mocks/data/demoLogins';

export const metadata: Metadata = { title: 'Organisation login' };

export default function LoginPage() {
  return (
    <LoginCard
      accountType="organisation"
      title="Organisation login"
      description="For admins, recruiters, reviewers and team members. Candidates: open the link in your invitation instead."
      defaultValues={process.env.NEXT_PUBLIC_API_MOCKING === 'true' ? demoLogins.organisation : undefined}
      alternative={{ href: LOGIN_PATHS.super_admin, label: 'Super admin login' }}
    />
  );
}
