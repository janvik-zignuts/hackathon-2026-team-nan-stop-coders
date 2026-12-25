/** Accepts only a path on this site, so `?next=` cannot send a user to another one. */
export function safeReturnPath(value: string | null | undefined): string | null {
  if (!value?.startsWith('/')) return null;
  try {
    const url = new URL(value, 'https://internal.invalid');
    return url.origin === 'https://internal.invalid' ? url.pathname + url.search : null;
  } catch {
    return null;
  }
}
