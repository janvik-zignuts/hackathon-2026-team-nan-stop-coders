import { format } from 'date-fns';

const sentence = (code: string) => {
  const text = code.replace(/[._]+/g, ' ').trim().replace(/^ai /, 'AI ');
  return text.charAt(0).toUpperCase() + text.slice(1);
};

/** "user.password_reset_sent" as "User password reset sent". New actions read well without a change here. */
export const actionLabel = sentence;

export const entityLabel = (type: string) => sentence(type === 'app_user' ? 'user' : type);

export const actorLabel = (name: string) => (name === 'system' || name === 'customer' ? sentence(name) : name);

export const formatEventTime = (iso: string) => format(new Date(iso), 'd MMM yyyy, HH:mm');

/** The starts of the actions that can be filtered by. */
export const ACTION_AREAS = [
  'organisation.',
  'user.',
  'auth.',
  'member.',
  'role.',
  'invite.',
  'order.',
  'payment.',
  'refund.',
  'credits.',
  'plan.',
  'billing_details.',
  'ai_interviewer.',
  'discussion_topic.',
  'job.',
  'campaign.',
  'application.',
  'direct_candidate.',
  'message.',
  'file.',
] as const;
