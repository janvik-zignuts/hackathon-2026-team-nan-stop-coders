import type { Metadata } from 'next';

import { TextLink } from '@/components/textLink';
import { LoginView } from '@/features/auth/components/loginView';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

export const metadata: Metadata = { title: 'Super admin log in' };

export default function AdminLoginPage() {
  return (
    <LoginView portal="platform" title="Log in to the admin panel" description="For the Verviq AI super admin only.">
      <p className="text-muted-foreground">
        Not the super admin? <TextLink href={LOGIN_PATHS.organisation}>Go to the organisation log in</TextLink>
      </p>
    </LoginView>
  );
}
