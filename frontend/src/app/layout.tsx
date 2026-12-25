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
    // Browser extensions add attributes to html and body before React hydrates. This ignores these two elements only.
    <html lang="en" className={nunito.variable} suppressHydrationWarning>
      <body className="antialiased" suppressHydrationWarning>
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
