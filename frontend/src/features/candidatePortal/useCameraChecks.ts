import { useEffect, useEffectEvent, useRef, useState } from 'react';

import type { WarningInput } from './types';

const CHECK_MS = 2000;
/** Looking down or a slow picture is not a warning: it has to last. */
const MIN_PROBLEM_MS = 6000;

type FaceDetectorLike = { detect: (source: HTMLVideoElement) => Promise<unknown[]> };
type FaceDetectorClass = new (options?: { maxDetectedFaces?: number; fastMode?: boolean }) => FaceDetectorLike;

const faceDetector = () => (window as { FaceDetector?: FaceDetectorClass }).FaceDetector;

/** `unsupported`: this browser cannot count faces, so the camera stays off instead of running for nothing. */
export type CameraState = 'off' | 'starting' | 'on' | 'blocked' | 'unsupported';

type CameraChecksOptions = {
  isEnabled: boolean;
  place: string;
  offsetMs: number;
  onWarning: (warning: Omit<WarningInput, 'client_id'>) => void;
};

/**
 * Counts faces in the camera picture on this computer. No picture is saved or sent, only "no face" or "more than
 * one face" with how long it lasted. Give `videoRef` to a `<video>` so that people see what the camera sees.
 */
export function useCameraChecks({ isEnabled, place, offsetMs, onWarning }: CameraChecksOptions) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [state, setState] = useState<CameraState>(isEnabled ? 'starting' : 'off');

  const report = useEffectEvent((type: 'no_face' | 'many_faces', since: number) =>
    onWarning({
      type,
      place,
      happened_at: new Date(since + offsetMs).toISOString(),
      seconds: Math.round((Date.now() - since) / 1000),
    }),
  );

  useEffect(() => {
    if (!isEnabled) return;
    let isStopped = false;
    let stream: MediaStream | undefined;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let problem: { type: 'no_face' | 'many_faces'; since: number } | null = null;

    const endProblem = () => {
      if (problem && Date.now() - problem.since >= MIN_PROBLEM_MS) report(problem.type, problem.since);
      problem = null;
    };

    const start = async () => {
      const Detector = faceDetector();
      if (!Detector || !navigator.mediaDevices) return setState('unsupported');
      try {
        const detector = new Detector({ maxDetectedFaces: 3, fastMode: true });
        stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } });
        const video = videoRef.current;
        if (isStopped || !video) return stream.getTracks().forEach((track) => track.stop());
        video.srcObject = stream;
        await video.play();
        // Also tells whether the browser really can: some have the class and no working service behind it.
        await detector.detect(video);
        setState('on');

        const check = async () => {
          if (isStopped) return;
          const faces = await detector.detect(video).catch(() => null);
          if (faces) {
            const type = faces.length === 0 ? 'no_face' : faces.length > 1 ? 'many_faces' : null;
            if (type !== problem?.type) {
              endProblem();
              if (type) problem = { type, since: Date.now() };
            }
          }
          timer = setTimeout(() => void check(), CHECK_MS);
        };
        void check();
      } catch (error) {
        stream?.getTracks().forEach((track) => track.stop());
        if (isStopped) return;
        const isBlocked = error instanceof DOMException && ['NotAllowedError', 'NotFoundError'].includes(error.name);
        setState(isBlocked ? 'blocked' : 'unsupported');
      }
    };
    void start();

    return () => {
      isStopped = true;
      clearTimeout(timer);
      endProblem();
      stream?.getTracks().forEach((track) => track.stop());
    };
  }, [isEnabled]);

  return { videoRef, state };
}
