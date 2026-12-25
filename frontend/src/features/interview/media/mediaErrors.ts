import type { MediaIssue, MediaKind } from '../types';
import { getBlockedSteps, getSystemSteps } from './permissionGuides';
import type { Platform } from './platform';

type Failure = { error: unknown; kind: MediaKind; platform: Platform; devices: MediaDeviceInfo[] };

const INPUTS = { microphone: 'audioinput', camera: 'videoinput' } as const;
const TITLES = { microphone: 'Microphone', camera: 'Camera' } as const;

export const hasDevice = (devices: MediaDeviceInfo[], kind: MediaKind) =>
  devices.some((device) => device.kind === INPUTS[kind]);

const unsupported = (kind: MediaKind, { system }: Platform): MediaIssue => {
  const browser = system === 'ios' || system === 'macos' ? 'Safari' : 'Chrome';
  return {
    code: 'unsupported',
    title: `Open this page in ${browser}`,
    text: `This browser cannot use your ${kind}.`,
    steps: [
      'Copy the web address of this page.',
      `Open ${browser} and paste the address.`,
      'If it asks for your code, take it from your invitation.',
    ],
  };
};

const blockedBySystem = (kind: MediaKind, platform: Platform): MediaIssue => ({
  code: 'blocked_by_system',
  title: `Your ${kind} is blocked`,
  text: `The settings of your device do not let the browser use your ${kind}.`,
  steps: getSystemSteps(kind, platform),
});

export const notFound = (kind: MediaKind): MediaIssue => ({
  code: 'not_found',
  title: `${TITLES[kind]} not found`,
  text: `We cannot find a ${kind} on your device.`,
  steps: [`Plug in a ${kind}, or turn on your headset.`, 'Press Check again.'],
});

export const stoppedWorking = (kind: MediaKind): MediaIssue => ({
  code: 'unknown',
  title: `Your ${kind} stopped`,
  text: `The browser does not get anything from your ${kind} any more.`,
  steps: ['Check that it is plugged in and turned on.', 'Press Check again.'],
});

export const notAnswered = (kind: MediaKind): MediaIssue => ({
  code: 'timed_out',
  title: 'Your browser is waiting for you',
  text: `It asks if this page may use your ${kind}.`,
  steps: [
    'Look for a small window near the web address, and press Allow.',
    'If you do not see it, press the icon beside the web address.',
    'Still nothing? Reload the page and start again.',
  ],
});

/** What went wrong, in words the candidate can use. Browsers give the same problem different names. */
export function toMediaIssue({ error, kind, platform, devices }: Failure): MediaIssue {
  const name = error instanceof Error ? error.name : '';
  const message = error instanceof Error ? error.message : '';
  const { browser, system, isInApp } = platform;

  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) return unsupported(kind, platform);

  switch (name) {
    case 'NotAllowedError':
    case 'SecurityError':
      if (isInApp) return unsupported(kind, platform);
      if (/system/i.test(message)) return blockedBySystem(kind, platform);
      return {
        code: 'blocked',
        title: `Your ${kind} is blocked`,
        text: `Your browser does not let this page use your ${kind}. It takes a minute to fix.`,
        steps: getBlockedSteps(kind, platform),
      };
    case 'NotFoundError':
      // Firefox says this when the Mac blocks it, although it lists the device.
      if (browser === 'firefox' && system === 'macos' && hasDevice(devices, kind)) {
        return blockedBySystem(kind, platform);
      }
      return notFound(kind);
    case 'NotReadableError':
    case 'AbortError':
      return {
        code: 'in_use',
        title: `Your ${kind} is busy`,
        text: `Another app may use your ${kind}, such as Zoom or Teams.`,
        steps: [
          `Close other apps and tabs that use the ${kind}.`,
          'Come back here and press Check again.',
          // Windows reports its privacy setting in the same way.
          ...(system === 'windows'
            ? [`Still not working? Open Settings, then Privacy & security, then ${TITLES[kind]}, and turn access on.`]
            : []),
        ],
      };
    default:
      return {
        code: 'unknown',
        title: `Your ${kind} did not start`,
        text: 'We do not know why. These steps often help.',
        steps: ['Check your internet connection.', 'Press Check again.', 'Still not working? Reload the page.'],
      };
  }
}
