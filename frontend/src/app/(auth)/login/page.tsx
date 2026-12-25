import type { Metadata } from 'next';
import { LoginForm } from '@/features/auth/components/loginForm';

export const metadata: Metadata = { title: 'Organisation login' };

export default function LoginPage() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-6 p-4">
      <h1 className="text-2xl font-semibold">Login</h1>
      <LoginForm accountType="organisation" />
    </main>
  );
}
