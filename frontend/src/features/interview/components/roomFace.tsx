import { Initials } from '@/components/initials';
import { Interviewer, type InterviewerId } from '@/components/interviewer';

import { FACES } from '../format';
import type { InterviewInfo } from '../types';

const FACE_BACKGROUND: Record<InterviewerId, string> = {
  anaya: 'fill-coral-soft',
  kabir: 'fill-secondary',
  ritu: 'fill-sun-soft',
};

type RoomFaceProps = { name: string; interviewers: InterviewInfo['interviewers'] };

/** The small round picture beside a caption or a message. A name that is not an interviewer gets its first letter. */
export function RoomFace({ name, interviewers }: RoomFaceProps) {
  const role = interviewers.find((person) => person.name === name)?.role;
  if (!role) return <Initials className="size-9 text-sm">{name.slice(0, 1)}</Initials>;
  const id = FACES[role];
  return (
    <svg aria-hidden viewBox="0 0 120 120" className="size-9 shrink-0 rounded-full">
      <rect width={120} height={120} className={FACE_BACKGROUND[id]} />
      <Interviewer id={id} />
    </svg>
  );
}
