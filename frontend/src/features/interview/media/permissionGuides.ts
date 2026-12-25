import type { MediaKind } from '../types';
import type { Platform } from './platform';

const LABELS = { microphone: 'Microphone', camera: 'Camera' } as const;
const BROWSERS = {
  chrome: 'Chrome',
  edge: 'Edge',
  firefox: 'Firefox',
  safari: 'Safari',
  other: 'your browser',
} as const;

const CHECK_AGAIN = 'Come back here and press Check again.';

/** The browser itself may not use the device. */
export function getSystemSteps(kind: MediaKind, { browser, system }: Platform): string[] {
  const label = LABELS[kind];
  const name = BROWSERS[browser];
  switch (system) {
    case 'macos':
      return [
        `Open System Settings, then Privacy & Security, then ${label}.`,
        `Turn on ${name}. If your Mac asks to quit the browser, do it and open this page again.`,
        CHECK_AGAIN,
      ];
    case 'windows':
      return [
        `Open Settings, then Privacy & security, then ${label}.`,
        `Turn on ${label} access, and access for desktop apps.`,
        CHECK_AGAIN,
      ];
    case 'ios':
      return [`Open the Settings app, then Apps, then ${name}.`, `Turn on ${label}.`, CHECK_AGAIN];
    case 'android':
      return [
        `Open the Settings app, then Apps, then ${name}, then Permissions.`,
        `Set ${label} to Allow.`,
        CHECK_AGAIN,
      ];
    default:
      return [`Open the privacy settings of your computer.`, `Allow ${name} to use the ${kind}.`, CHECK_AGAIN];
  }
}

/** The candidate, or the browser, blocked the device for this page. */
export function getBlockedSteps(kind: MediaKind, platform: Platform): string[] {
  const { browser, system } = platform;
  const label = LABELS[kind];

  if (system === 'ios') {
    if (browser !== 'safari') return getSystemSteps(kind, platform);
    return [
      'Press the page menu button in the address bar, then Website Settings.',
      `Set ${label} to Allow.`,
      `If you do not see it, open the Settings app, then Apps, then Safari, then ${label}, and choose Allow.`,
      `${CHECK_AGAIN} If nothing changes, reload the page.`,
    ];
  }
  if (system === 'android' && browser !== 'firefox') {
    return ['Press the icon beside the web address, then Permissions.', `Set ${label} to Allow.`, CHECK_AGAIN];
  }
  if (browser === 'safari') {
    return [
      `Open the Safari menu, then Settings, then Websites, then ${label}.`,
      'Find this website in the list and choose Allow.',
      `${CHECK_AGAIN} If nothing changes, reload the page.`,
    ];
  }
  if (browser === 'firefox') {
    return [
      `Press the ${kind} icon beside the web address.`,
      `Remove the block for the ${kind}.`,
      `${CHECK_AGAIN} Then choose Allow.`,
    ];
  }
  const steps = [
    'Press the icon beside the web address.',
    `Set ${label} to Allow. You do not need to reload the page.`,
    CHECK_AGAIN,
  ];
  // Edge gives the same error when the Mac itself blocks it.
  if (system === 'macos' && browser !== 'chrome') {
    steps.push(`Still blocked? Open System Settings, then Privacy & Security, then ${label}, and turn on the browser.`);
  }
  return steps;
}

/** Where to choose the speaker. A page cannot do it in every browser, so the system decides where the sound goes. */
export function getSoundHelp({ system }: Platform): string {
  switch (system) {
    case 'macos':
      return 'Turn the volume up. Then open System Settings, then Sound, then Output, and choose your speaker or headset.';
    case 'windows':
      return 'Turn the volume up. Then open Settings, then System, then Sound, and choose your speaker or headset.';
    case 'ios':
    case 'android':
      return 'Turn the volume up with the buttons on the side. If you use a headset, check that it is connected.';
    default:
      return 'Turn the volume up, and choose your speaker or headset in the sound settings.';
  }
}
