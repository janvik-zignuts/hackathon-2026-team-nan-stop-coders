'use client';

import Link from 'next/link';
import type { ReactNode } from 'react';

import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';

type SessionMessageProps = { title: string; children: ReactNode; linkLabel?: string };

/** A full screen with one message and the way back to the candidate's page. */
export function SessionMessage({ title, children, linkLabel = 'Go to my application' }: SessionMessageProps) {
  return (
    <Panel tone="muted">
      <h1>{title}</h1>
      {children}
      <Button className="self-start max-sm:w-full" nativeButton={false} render={<Link href="/candidate" />}>
        {linkLabel}
      </Button>
    </Panel>
  );
}

/** Errors that trying again does not solve. null for the others, which keep their "Try again" button. */
export function sessionProblem(error: unknown): ReactNode | null {
  if (!(error instanceof ApiError)) return null;
  if (error.status === 401) {
    return (
      <SessionMessage title="Open your personal link">
        <p>You are signed out on this device. Your page explains how to get back in.</p>
      </SessionMessage>
    );
  }
  if (error.status === 404 || error.status === 409) {
    return (
      <SessionMessage title="This step is not open">
        <p>{error.message}</p>
      </SessionMessage>
    );
  }
  return null;
}
