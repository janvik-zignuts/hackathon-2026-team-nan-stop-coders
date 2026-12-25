'use client';

import type { Ref } from 'react';

import { Panel } from '@/components/panel';

import { warningLabels } from '../../display';
import type { WarningType } from '../../types';
import type { CameraState } from '../../useCameraChecks';

const CAMERA_TEXT: Record<CameraState, string> = {
  off: '',
  starting: 'Your browser asks for the camera. The picture stays on this computer.',
  on: 'The camera is on. The picture stays on this computer.',
  blocked: 'The camera is blocked. You can carry on without it.',
  unsupported: 'This browser cannot do the camera check, so the camera stays off. You can carry on.',
};

type ChecksPanelProps = { latest: WarningType | null; camera: CameraState; videoRef: Ref<HTMLVideoElement> };

/** What was noticed last, and the person's own camera picture. */
export function ChecksPanel({ latest, camera, videoRef }: ChecksPanelProps) {
  if (!latest && camera === 'off') return null;

  return (
    <Panel tone={latest ? 'sun' : 'muted'} aria-label="Checks">
      <p role="status">
        {latest
          ? `${warningLabels[latest]}. We made a note, and you can explain it at the end. Your answers are saved.`
          : 'Nothing was noted.'}
      </p>
      {camera !== 'off' && (
        <>
          <p>{CAMERA_TEXT[camera]}</p>
          {(camera === 'on' || camera === 'starting') && (
            <video
              ref={videoRef}
              muted
              playsInline
              aria-label="Your own camera picture"
              className="aspect-4/3 w-full max-w-60 rounded-lg bg-muted object-cover"
            />
          )}
        </>
      )}
    </Panel>
  );
}
