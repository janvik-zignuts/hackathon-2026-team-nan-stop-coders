import type { Metadata } from 'next';

import { AccountSettings } from '@/features/auth/components/accountSettings';

export const metadata: Metadata = { title: 'My account' };

export default function AccountPage() {
  return <AccountSettings />;
}
