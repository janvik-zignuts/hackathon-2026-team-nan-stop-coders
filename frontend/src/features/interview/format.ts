import type { InterviewerId } from '@/components/interviewer';

import type { DiscussionStance, InterviewerRole, InterviewInfo } from './types';

export const ROLE_LABELS: Record<InterviewerRole, string> = {
  hr: 'HR interviewer',
  domain: 'Field expert',
  manager: 'Management',
  technical: 'Technical interviewer',
  culture: 'Culture interviewer',
};

/** A group discussion is a call of its own, without interviewers. */
export const getCallWord = ({ interviewers }: Pick<InterviewInfo, 'interviewers'>) =>
  interviewers.length > 0 ? 'interview' : 'discussion';
export type CallWord = ReturnType<typeof getCallWord>;

/** The side that the candidate takes in a group discussion. */
export const STANCE_LABELS: Record<Exclude<DiscussionStance, 'free'>, string> = {
  assigned_for: 'You speak for this topic',
  assigned_against: 'You speak against this topic',
};

/** The drawing of each interviewer. There are three, so two roles share one. */
export const FACES: Record<InterviewerRole, InterviewerId> = {
  hr: 'anaya',
  domain: 'kabir',
  manager: 'ritu',
  technical: 'kabir',
  culture: 'anaya',
};

/** 65 seconds is "1:05"; more than an hour is "1:02:05". */
export function formatDuration(seconds: number): string {
  const left = Math.max(0, Math.round(seconds));
  const parts = [Math.floor(left / 60) % 60, left % 60].map((part) => String(part).padStart(2, '0'));
  const hours = Math.floor(left / 3600);
  return hours > 0 ? `${hours}:${parts.join(':')}` : parts.join(':').replace(/^0/, '');
}

export const formatMoment = (value: string, timeZone: string) =>
  new Intl.DateTimeFormat('en-GB', {
    weekday: 'short',
    day: 'numeric',
    month: 'long',
    hour: '2-digit',
    minute: '2-digit',
    timeZone,
    timeZoneName: 'short',
  }).format(new Date(value));

export const formatTime = (value: string) =>
  new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit' }).format(new Date(value));
