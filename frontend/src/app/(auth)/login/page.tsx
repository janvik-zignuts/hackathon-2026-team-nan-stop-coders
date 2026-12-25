import type { Metadata } from 'next';

import { Note } from '@/components/note';
import { TextLink } from '@/components/textLink';
import { LoginView } from '@/features/auth/components/loginView';
import { LOGIN_PATHS } from '@/lib/rbac/routes';

export const metadata: Metadata = { title: 'Log in' };

export default function LoginPage() {
  return (
    <LoginView
      title="Log in"
      description="For the super admin, organisation admins and recruiters."
    >
      <Note>Coming for an interview? You do not need an account. Open the link in your invite.</Note>
      <div className="text-muted-foreground">
        <p>
          New here? <TextLink href="/register">Register your organisation</TextLink>
        </p>
        <p>
          Super admin? <TextLink href={LOGIN_PATHS.super_admin}>Go to the admin panel</TextLink>
        </p>
      </div>
    </LoginView>
  );
}
