import { ROLE_LABELS } from '../format';
import type { RoomPhase, RoomViewProps } from '../types';

/** Read out once when the phase changes. Turns are not: a screen reader would talk over the interviewer. */
export const PHASE_NEWS: Record<RoomPhase, string> = {
  connecting: 'Connecting to your interview.',
  waiting: 'Your interviewers are joining.',
  live: 'You are in the interview.',
  reconnecting: 'Your connection dropped. We are connecting you again.',
  interviewer_lost: 'Your interviewers lost the connection. Please stay here.',
  paused: 'Your interview is paused.',
  ending: 'Finishing your interview.',
};

type RoomStatusProps = Pick<RoomViewProps, 'info' | 'phase' | 'leadName' | 'activity'> & {
  isMicrophoneOn: boolean;
  hasUnread: boolean;
};

function getLines({ info, phase, leadName, activity, isMicrophoneOn, hasUnread }: RoomStatusProps): [string, string] {
  if (phase === 'connecting') return ['Connecting…', 'We are getting your interview room ready'];
  if (phase === 'waiting') return ['Your interviewers are joining…', 'This takes a few seconds'];
  if (phase === 'reconnecting') return ['We are connecting you again…', 'Your connection dropped'];
  if (phase === 'interviewer_lost')
    return [
      'One moment, please stay here',
      'Your interviewers lost the connection. They come back within about a minute',
    ];
  if (phase === 'ending')
    return ['Finishing your interview…', 'Your interviewers say goodbye and your last answer is saved'];

  const lead = info.interviewers.find(({ name }) => name === leadName);
  const name = leadName ?? 'Your interviewer';
  if (activity === 'speaking') return [`${name} is speaking`, lead ? ROLE_LABELS[lead.role] : 'Interviewer'];
  if (activity === 'thinking') return ['One moment', `${name} is thinking`];
  if (hasUnread) return [`Your turn, ${info.first_name}`, 'You have a new message. Open the chat'];
  if (activity === 'idle') return ['One moment', `${name} is getting ready`];
  if (!isMicrophoneOn) return ['Your microphone is off', 'Turn it on so we can hear you'];
  return [`Your turn, ${info.first_name}`, 'Speak when you are ready'];
}

export function RoomStatus(props: RoomStatusProps) {
  const [title, detail] = getLines(props);
  return (
    <>
      <p className="font-bold">{detail}</p>
      <p className="text-[1.375rem] leading-[1.3] font-extrabold text-balance break-words @3xl:text-[1.75rem]">
        {title}
      </p>
    </>
  );
}
