'use client';

import type { ReactNode } from 'react';

import { PageHeader } from '@/components/pageHeader';
import { Card, CardContent, CardHeader } from '@/components/ui/card';
import { useAuth } from '@/lib/auth/useAuth';
import { getAccountType } from '@/lib/rbac/roles';

import { ChangePasswordForm } from './changePasswordForm';
import { LogoutAllButton } from './logoutAllButton';
import { ProfileForm } from './profileForm';

/** A person's own name, password and logins. The same for every account type. Use inside RouteGuard. */
export function AccountSettings() {
  const { session } = useAuth();
  if (!session) return null;
  const { id, name, email } = session.user;

  return (
    <>
      <PageHeader title="My account" description={`You log in with ${email}.`} />
      <div className="flex w-full max-w-150 flex-col gap-6">
        <Section title="Your name">
          <ProfileForm key={id} name={name} />
        </Section>
        <Section title="Password" description="Changing it logs out your other devices. This one stays logged in.">
          <ChangePasswordForm email={email} />
        </Section>
        <Section title="Devices" description="Use this if you lost a device or left yourself logged in somewhere.">
          <LogoutAllButton accountType={getAccountType(session)} />
        </Section>
      </div>
    </>
  );
}

function Section({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <Card className="text-base [--card-spacing:--spacing(6)]">
      <CardHeader>
        <h2>{title}</h2>
        {description && <p className="text-muted-foreground">{description}</p>}
      </CardHeader>
      <CardContent className="flex flex-col">{children}</CardContent>
    </Card>
  );
}
