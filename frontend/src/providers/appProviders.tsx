'use client';

import { QueryClientProvider } from '@tanstack/react-query';
import { NuqsAdapter } from 'nuqs/adapters/next/app';
import type { ReactNode } from 'react';

import { Toaster } from '@/components/ui/sonner';
import { TooltipProvider } from '@/components/ui/tooltip';
import { getQueryClient } from '@/lib/queryClient';

import { SmoothScroll } from './smoothScroll';

export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <NuqsAdapter>
      <SmoothScroll />
      <QueryClientProvider client={getQueryClient()}>
        <SmoothScroll />
        <TooltipProvider>{children}</TooltipProvider>
        <Toaster />
      </QueryClientProvider>
    </NuqsAdapter>
  );
}
