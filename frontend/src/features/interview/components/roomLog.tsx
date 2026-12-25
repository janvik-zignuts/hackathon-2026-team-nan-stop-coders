'use client';

import { useEffect, useRef, type ComponentProps } from 'react';

/** How far from the end still counts as reading the newest lines. */
const NEAR_END_PX = 40;

type RoomLogProps = Omit<ComponentProps<'ol'>, 'ref' | 'onScroll'> & {
  /** Changes with every new line. */
  tail: string;
  /** Goes to the end even when the reader has scrolled up. */
  mustFollow?: boolean;
};

/** A list that scrolls by itself and stays at the newest line, unless the reader has scrolled up. */
export function RoomLog({ tail, mustFollow = false, ...props }: RoomLogProps) {
  const ref = useRef<HTMLOListElement>(null);
  const isAtEnd = useRef(true);

  useEffect(() => {
    const list = ref.current;
    if (list && (isAtEnd.current || mustFollow)) list.scrollTop = list.scrollHeight;
  }, [tail, mustFollow]);

  // The keyboard of a phone makes the list shorter.
  useEffect(() => {
    const list = ref.current;
    if (!list) return;
    const observer = new ResizeObserver(() => {
      if (isAtEnd.current) list.scrollTop = list.scrollHeight;
    });
    observer.observe(list);
    return () => observer.disconnect();
  }, []);

  return (
    <ol
      ref={ref}
      tabIndex={0}
      data-lenis-prevent
      onScroll={({ currentTarget: list }) => {
        isAtEnd.current = list.scrollHeight - list.scrollTop - list.clientHeight < NEAR_END_PX;
      }}
      {...props}
    />
  );
}
