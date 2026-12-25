import { memo, type ReactNode } from 'react';

/**
 * Stops rendering new content once `isOpen` is false, so a pop-up fades out as it was. Its caller usually clears
 * the data it showed in the same moment it closes, which would otherwise empty it halfway through the animation.
 */
export const KeepWhileClosing = memo(
  function KeepWhileClosing({ children }: { isOpen: boolean; children: ReactNode }) {
    return children;
  },
  (_, next) => !next.isOpen,
);
