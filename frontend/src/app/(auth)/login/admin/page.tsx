import type { Metadata } from 'next';

import { LoginCard } from '@/features/auth/components/loginCard';
import { LOGIN_PATHS } from '@/lib/rbac/routes';
import { demoLogins } from '@/mocks/data/demoLogins';

export const metadata: Metadata = { title: 'Super admin login' };

export default function AdminLoginPage() {
  return (
    <LoginCard
      accountType="super_admin"
      title="Super admin login"
      description="For the Verviq AI platform administrator only."
      defaultValues={process.env.NEXT_PUBLIC_API_MOCKING === 'true' ? demoLogins.super_admin : undefined}
      alternative={{ href: LOGIN_PATHS.organisation, label: 'Organisation login' }}
    />
  );
}
