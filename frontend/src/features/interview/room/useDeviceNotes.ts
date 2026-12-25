import { useEffect } from 'react';

import type { MediaIssue, MediaKind } from '../types';
import type { Note } from '../useBrowserEvents';

/** Notes for the hiring team why a device does not work. */
export function useDeviceNotes(kind: MediaKind, issue: MediaIssue | null, note: Note) {
  const code = issue?.code;
  useEffect(() => {
    if (code === 'blocked' || code === 'blocked_by_system') note(`${kind}_blocked`);
    if (code === 'not_found') note('device_removed');
  }, [kind, code, note]);
}
