'use client';

import { KeyRoundIcon, MonitorSmartphoneIcon, UserRoundIcon } from 'lucide-react';
import { useId, type ReactNode } from 'react';

import { getInitials, Initials } from '@/components/initials';
import { PageHeader } from '@/components/pageHeader';
import { Badge } from '@/components/ui/badge';
import { useAuth } from '@/lib/auth/useAuth';
import { getAccountType, getRoleLabel } from '@/lib/rbac/roles';

import { ChangePasswordForm } from './changePasswordForm';
import { LogoutAllButton } from './logoutAllButton';
import { ProfileForm } from './profileForm';

/** A person's own name, password and logins. The same for every account type. Use inside RouteGuard. */
export function AccountSettings() {
  const { session } = useAuth();
  if (!session) return null;
  const { id, name, email } = session.user;

  return (
    <div className="@container flex w-full max-w-5xl flex-col gap-6">
      <PageHeader title="My account" description="Your name, password and logged in devices." />

      {/* Who is signed in. */}
      <div className="flex flex-wrap items-center gap-4 rounded-xl border bg-muted p-5 md:p-6">
        <Initials className="size-16 text-xl">{getInitials(name)}</Initials>
        <div className="min-w-0 flex-1 basis-48 space-y-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <h2 className="wrap-anywhere">{name}</h2>
            <Badge variant="secondary" className="bg-card">
              {getRoleLabel(session)}
            </Badge>
          </div>
          <p className="wrap-anywhere text-muted-foreground">You log in with {email}</p>
        </div>
      </div>

      <Section icon={<UserRoundIcon />} title="Your name" description="Shown to the people you work with.">
        <ProfileForm key={id} name={name} />
      </Section>
      <Section
        icon={<KeyRoundIcon />}
        title="Password"
        description="Changing it logs out your other devices. This one stays logged in."
      >
        <ChangePasswordForm email={email} />
      </Section>
      <Section
        icon={<MonitorSmartphoneIcon />}
        title="Devices"
        description="Use this if you lost a device or left yourself logged in somewhere."
      >
        <LogoutAllButton accountType={getAccountType(session)} />
      </Section>
    </div>
  );
}

type SectionProps = { icon: ReactNode; title: string; description: string; children: ReactNode };

/** What the setting is on the left and its form on the right; stacked where there is no room for both. */
function Section({ icon, title, description, children }: SectionProps) {
  const titleId = useId();
  return (
    <section
      aria-labelledby={titleId}
      className="grid gap-5 rounded-xl border bg-card p-5 md:p-6 @3xl:grid-cols-[17rem_minmax(0,1fr)] @3xl:gap-10"
    >
      <div className="flex items-start gap-3">
        <span
          aria-hidden
          className="flex size-10 shrink-0 items-center justify-center rounded-full bg-muted text-primary [&_svg]:size-5"
        >
          {icon}
        </span>
        <div className="min-w-0 space-y-1">
          <h2 id={titleId} className="text-lg">
            {title}
          </h2>
          <p className="text-sm text-muted-foreground">{description}</p>
        </div>
      </div>
      <div className="flex w-full max-w-md flex-col">{children}</div>
    </section>
  );
}
