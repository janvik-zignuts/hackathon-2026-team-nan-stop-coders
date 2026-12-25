import type { Metadata } from 'next';
import { TextLink } from '@/components/textLink';
import { LoginView } from '@/features/auth/components/loginView';

export const metadata: Metadata = { title: 'Log in' };

export default function LoginPage() {
  return (
    <LoginView portal="organisation" title="Log in" description="For organisation admins and recruiters.">
      {/* <Note>Coming for an interview? You do not need an account. Open the link in your invite.</Note> */}
      <p className="text-muted-foreground">
        New here? <TextLink href="/register">Register your organisation</TextLink>
      </p>
    </LoginView>
  );
}
