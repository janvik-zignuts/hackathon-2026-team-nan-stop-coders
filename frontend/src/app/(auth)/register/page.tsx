import type { Metadata } from 'next';

import { AuthLayout } from '@/features/auth/components/authLayout';
import { RegisterSection } from '@/features/auth/components/registerSection';

export const metadata: Metadata = { title: 'Register your organisation' };

export default function RegisterPage() {
  return (
    <AuthLayout
      headline="Fair interviews, with a reason for every score"
      text="Three AI interviewers ask. You read the evidence and decide."
      wide
    >
      <RegisterSection />
    </AuthLayout>
  );
}
