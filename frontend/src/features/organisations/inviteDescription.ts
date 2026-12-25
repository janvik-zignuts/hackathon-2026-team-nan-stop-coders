import { formatDay } from '@/lib/formatDate';

import type { OwnerInviteLink } from './types';

/** The heading of the pop-up after an invite is made. The link is only needed when the email failed. */
export const describeInvite = ({ email_sent, expires_at }: OwnerInviteLink, recipient: string) =>
  email_sent
    ? {
        title: 'Invite sent successfully',
        description: `We emailed the invite to ${recipient}. Its link expires on ${formatDay(expires_at)}.`,
      }
    : {
        title: 'Email not sent',
        description: `Copy this link and send it to ${recipient}. It is shown only once and expires on ${formatDay(expires_at)}.`,
      };
