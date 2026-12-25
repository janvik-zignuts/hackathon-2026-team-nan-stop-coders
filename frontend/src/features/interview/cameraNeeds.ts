import type { InterviewInfo } from './types';

/** For the recording or for camera checks. A server without camera checks does not send `needs_camera`. */
export const usesCamera = ({ needs_camera, recording_mode }: InterviewInfo) =>
  needs_camera ?? recording_mode === 'video';

/** The hiring team chose that nobody starts without a camera, and nothing excuses this person. */
export const requiresCamera = ({ proctoring }: InterviewInfo) =>
  proctoring?.is_mandatory === true && proctoring.can_skip_reason === null;
