import Image from 'next/image';
import Link from 'next/link';
import type { ReactNode } from 'react';

import type { AccountType } from '@/lib/rbac/roles';

import type { LoginInput } from '../schema';
import { LoginForm } from './loginForm';

type LoginCardProps = {
  accountType: AccountType;
  title: string;
  description: ReactNode;
  /** Test account to start with. Leave out for empty fields. */
  defaultValues?: LoginInput;
  /** Link to the other login page. */
  alternative: { href: string; label: string };
};

export function LoginCard({ accountType, title, description, defaultValues, alternative }: LoginCardProps) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-6 p-4">
      <Image src="/brand/logo.svg" alt="Verviq AI" width={220} height={58} loading="eager" />
      <div className="space-y-1">
        <h1 className="font-heading text-4xl leading-tight font-medium">{title}</h1>
        <p className="text-muted-foreground">{description}</p>
      </div>
      <div className="rounded-xl border bg-card p-6">
        <LoginForm accountType={accountType} defaultValues={defaultValues} />
      </div>
      <Link href={alternative.href} className="self-start text-primary underline">
        {alternative.label}
      </Link>
    </main>
  );
}
