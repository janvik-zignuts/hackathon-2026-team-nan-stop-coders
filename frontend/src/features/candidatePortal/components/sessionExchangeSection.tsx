'use client';

import { useRouter } from 'next/navigation';
import { useCallback, useEffect, useRef, useState } from 'react';

import { Panel } from '@/components/panel';
import { PublicPage } from '@/components/publicPage';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api/errors';
import { useHashParam } from '@/lib/hooks/useHashParam';

import { useSignIn } from '../api/hooks/useSignIn';
import { lastSlug } from '../lastSlug';
import { SendLinkForm } from './sendLinkForm';

/** Turns the secret in a personal link into a sign-in, then takes it out of the address. */
export function SessionExchangeSection() {
  const router = useRouter();
  const token = useHashParam('token');
  const { mutateAsync } = useSignIn();
  // Kept here: in development React mounts twice, which loses the state of a mutation started in an effect.
  const [error, setError] = useState<Error | null>(null);
  const tokenRef = useRef<string>(null);

  const exchange = useCallback(() => {
    mutateAsync(tokenRef.current ?? '').then(() => router.replace('/candidate'), setError);
  }, [mutateAsync, router]);

  useEffect(() => {
    // Not known yet, or already read.
    if (token === undefined || tokenRef.current !== null) return;
    if (!token) {
      // No link to use: maybe already signed in. Without a session, that page asks for a new link.
      router.replace('/candidate');
      return;
    }
    tokenRef.current = token;
    window.history.replaceState(window.history.state, '', window.location.pathname);
    exchange();
  }, [token, exchange, router]);

  // The server answered, so the link itself is the problem. Anything else can be tried again.
  const isBadLink = error instanceof ApiError && error.status >= 400 && error.status < 500 && error.status !== 429;
  const slug = typeof window === 'undefined' ? null : lastSlug();

  return (
    <PublicPage context="Your application">
      {error ? (
        <Panel tone="muted" role="alert">
          <h1>{isBadLink ? 'This link does not work' : 'We could not open your page'}</h1>
          <p>{error.message}</p>
          {!isBadLink && (
            <Button
              type="button"
              className="self-start"
              onClick={() => {
                setError(null);
                exchange();
              }}
            >
              Try again
            </Button>
          )}
          {isBadLink &&
            (slug ? (
              <SendLinkForm slug={slug} />
            ) : (
              <p>Open the campaign page you applied on and choose &quot;Send my link&quot;.</p>
            ))}
        </Panel>
      ) : (
        <p role="status">Opening your page…</p>
      )}
    </PublicPage>
  );
}
