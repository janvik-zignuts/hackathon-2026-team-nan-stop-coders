'use client'; // Error boundaries must be Client Components

// global-error replaces the root layout when active, so it needs its own styles.
import '@/styles/globals.css';

import { Button } from '@/components/ui/button';

export default function GlobalError({ error, retry }: { error: unknown; retry: () => void }) {
  return (
    <html lang="en">
      <body className="antialiased">
        <div className="flex min-h-dvh flex-col items-center justify-center gap-4 p-8 text-center">
          <h1 className="text-lg font-medium">Something went wrong</h1>
          <p className="text-sm text-muted-foreground">
            {error instanceof Error ? error.message : 'An unexpected error occurred.'}
          </p>
          <Button onClick={() => retry()}>Try again</Button>
        </div>
      </body>
    </html>
  );
}
