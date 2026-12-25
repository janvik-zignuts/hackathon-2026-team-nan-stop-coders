'use client';

import { useEffect, useState } from 'react';

/** Moves the position through a recording, second by second. There is no sound until the API serves the recording. */
export function usePlayback(duration: number) {
  const [position, setPosition] = useState(0);
  const [isStarted, setIsStarted] = useState(false);
  const isPlaying = isStarted && position < duration;

  useEffect(() => {
    if (!isPlaying) return;
    const timer = setInterval(() => setPosition((value) => Math.min(value + 1, duration)), 1000);
    return () => clearInterval(timer);
  }, [isPlaying, duration]);

  return {
    position,
    isPlaying,
    toggle: () => {
      // At the end, play starts again.
      if (!isPlaying && position >= duration) setPosition(0);
      setIsStarted(!isPlaying);
    },
    playFrom: (seconds: number) => {
      setPosition(seconds);
      setIsStarted(true);
    },
  };
}
