import type { MediaKind, RoomNotice } from '../types';
import type { PublishedDevice } from './usePublishedDevice';

const NAMES: Record<MediaKind, string> = { microphone: 'microphone', camera: 'camera' };

/** What is wrong with a microphone or a camera, or null when it works or the candidate turned it off. */
export function getDeviceNotice(kind: MediaKind, device: PublishedDevice): RoomNotice | null {
  const { status, issue, hasFailed, retry } = device;
  const tone = kind === 'microphone' ? 'danger' : 'warning';
  const isAsking = status === 'asking';
  if (hasFailed) {
    return {
      id: kind,
      tone,
      text: `Your ${NAMES[kind]} could not be connected to the interview.`,
      action: { label: 'Try again', onClick: retry },
    };
  }
  if (issue) {
    // The steps can name the button.
    const isNamed = issue.steps.some((step) => step.includes('Check again'));
    const label = isNamed ? 'Check again' : `Turn the ${NAMES[kind]} on`;
    return {
      id: kind,
      tone,
      text: `${issue.title}. ${issue.text}`,
      steps: issue.steps,
      action: { label, onClick: retry, isBusy: isAsking },
    };
  }
  if (status === 'on') return null;
  return {
    id: kind,
    tone: isAsking ? 'warning' : tone,
    text: isAsking ? `Your browser asks for your ${NAMES[kind]}. Press Allow.` : `Your ${NAMES[kind]} is not on yet.`,
    action: { label: `Turn the ${NAMES[kind]} on`, onClick: retry, isBusy: isAsking },
  };
}
