'use client';

import Link from 'next/link';

import { Button } from '@/components/ui/button';
import { useAuth } from '@/lib/auth/useAuth';

import { AuthHeader } from './authHeader';
import { AuthLayout } from './authLayout';
import { LogoutButton } from './logoutButton';

/** Takes the place of the organisation login form while the browser is signed in as the super admin. */
export function SuperAdminNotice() {
  const { session } = useAuth();
  if (!session) return null;

  return (
    <AuthLayout
      headline="Fair interviews, with a reason for every score"
      text="Three AI interviewers ask. You read the evidence and decide."
    >
      <AuthHeader
        hasFocus
        title="You are logged in as super admin"
        description={`${session.user.name} (${session.user.email}) is using this browser. Log out to use an organisation account.`}
      />
      <div className="flex flex-wrap gap-3">
        {/* "organisation" brings the person back to this page, now with the form. */}
        <LogoutButton accountType="organisation" />
        <Button variant="outline" nativeButton={false} render={<Link href="/admin" />}>
          Go to the admin panel
        </Button>
      </div>
    </AuthLayout>
  );
}
