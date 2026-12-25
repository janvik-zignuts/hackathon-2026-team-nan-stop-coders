import type { Metadata } from 'next';

import { TextLink } from '@/components/textLink';
import { LoginView } from '@/features/auth/components/loginView';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

export const metadata: Metadata = {
  title: 'Admin log in',
  // The admin pages are not advertised: the super admin types the address.
  robots: { index: false, follow: false },
};

export default function AdminLoginPage() {
  return (
    <LoginView portal="platform" title="Admin log in" description="For the Verviq AI platform administrator.">
      <p className="text-muted-foreground">
        Not the platform administrator?{' '}
        <TextLink href={LOGIN_PATHS.organisation}>Go to the organisation log in</TextLink>
      </p>
    </LoginView>
  );
}
