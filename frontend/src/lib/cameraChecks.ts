import { labelOf } from './labelOf';

/** How the camera checks of one interview went. These are the API's own values. */
export type CameraCheckStatus =
  'waiting' | 'scanning' | 'live' | 'finished' | 'not_agreed' | 'excused' | 'unavailable' | 'off';

const EVENT_LABELS: Partial<Record<string, string>> = {
  multiple_people_detected: 'More than one person',
  prohibited_device_detected: 'Phone or other computer',
  no_face_detected: 'Nobody in the picture',
  face_not_visible: 'Face not visible',
  head_turned_pattern: 'Head turned away',
  head_turn_long: 'Head turned away for a long time',
  gaze_off_screen_pattern: 'Looked away',
  gaze_long: 'Looked away for a long time',
  environment_too_dark: 'Room too dark',
  camera_off: 'Camera off',
  scan_multiple_people: 'Another person during the room check',
  scan_device_detected: 'Phone or other computer during the room check',
  reference_photo: 'Start of the interview',
  periodic_snapshot: 'During the interview',
  scan_snapshot: 'Room check',
  scan_completed: 'Room check finished',
};
/** The server can add new kinds, so an unknown one shows its own words. */
export const cameraEventLabel = (type: string) => labelOf(EVENT_LABELS, type);

const NOT_CHECKED: Partial<Record<CameraCheckStatus, string>> = {
  off: 'Camera checks were not turned on for this interview.',
  not_agreed: 'The candidate did not agree to camera checks. They may say no, and it is not counted against them.',
  excused: 'There were no camera checks, because of approved help.',
  unavailable: 'Camera checks were not available during this interview. This is not the fault of the candidate.',
};
/** Why nothing was checked, or null when the camera was looked at. It never says anything against the candidate. */
export const whyNotChecked = (status: CameraCheckStatus) => NOT_CHECKED[status] ?? null;
