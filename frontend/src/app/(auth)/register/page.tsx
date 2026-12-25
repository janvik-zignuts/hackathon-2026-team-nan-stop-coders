import type { Metadata } from 'next';

import { RegisterSection } from '@/features/auth/components/registerSection';

export const metadata: Metadata = { title: 'Register your organisation' };

export default function RegisterPage() {
  return <RegisterSection />;
}
