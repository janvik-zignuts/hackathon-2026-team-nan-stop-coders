// Which apply page this browser used last, so a person whose session ended can ask for a new link.
const KEY = 'verviq.lastApplySlug';

export function rememberSlug(slug: string) {
  try {
    localStorage.setItem(KEY, slug);
  } catch {
    // Storage can be blocked. Only the shortcut is lost.
  }
}

export function lastSlug(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}
