import '@/styles/globals.css';

import type { Metadata } from 'next';
import { Newsreader, Source_Sans_3 } from 'next/font/google';

import { AppProviders } from '@/providers/appProviders';

const sourceSans = Source_Sans_3({ subsets: ['latin'], variable: '--font-ui' });
const newsreader = Newsreader({ subsets: ['latin'], variable: '--font-editorial' });

export const metadata: Metadata = {
  title: { default: 'Verviq AI', template: '%s | Verviq AI' },
  description: 'AI interviews and candidate assessment for organisations.',
};

export default function RootLayout({ children }: LayoutProps<'/'>) {
  return (
    <html lang="en" className={`${sourceSans.variable} ${newsreader.variable}`}>
      <body className="antialiased">
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
