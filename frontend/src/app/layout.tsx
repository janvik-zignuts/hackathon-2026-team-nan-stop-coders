import '@/styles/globals.css';

import type { Metadata } from 'next';

import { AppProviders } from '@/providers/appProviders';

export const metadata: Metadata = {
  title: 'Next.js Starter',
  description: 'Next.js starter',
};

export default function RootLayout({ children }: LayoutProps<'/'>) {
  return (
    <html lang="en">
      <body className="antialiased">
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
