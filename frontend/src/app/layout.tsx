import '@/styles/globals.css';

import type { Metadata } from 'next';
import { Nunito } from 'next/font/google';

import { AppProviders } from '@/providers/appProviders';

const nunito = Nunito({ subsets: ['latin'], variable: '--font-ui' });

export const metadata: Metadata = {
  title: { default: 'Verviq AI', template: '%s | Verviq AI' },
  description: 'AI interviews and candidate assessment for organisations.',
};

export default function RootLayout({ children }: LayoutProps<'/'>) {
  return (
    <html lang="en" className={nunito.variable}>
      <body className="antialiased">
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
