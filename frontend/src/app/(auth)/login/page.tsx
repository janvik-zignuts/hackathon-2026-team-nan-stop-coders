import type { Metadata } from 'next';
import Image from 'next/image';

import { LoginForm } from '@/features/auth/components/loginForm';

export const metadata: Metadata = { title: 'Login' };

export default function LoginPage() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-6 p-4">
      <Image src="/brand/logo.svg" alt="Verviq AI" width={220} height={58} loading="eager" />
      <h1 className="text-2xl font-semibold">Login</h1>
      <LoginForm />
    </main>
  );
}
