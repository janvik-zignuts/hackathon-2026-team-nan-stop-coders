import type { Paginated, PaymentCreate } from '@/lib/platform/types';

export const ORGANISATION_STATUSES = ['invited', 'active', 'inactive'] as const;

export type OrganisationStatus = (typeof ORGANISATION_STATUSES)[number];

/** One row of `GET /platform/organisations`. */
export type Organisation = {
  id: string;
  name: string;
  industry: string;
  status: OrganisationStatus;
  join_method: 'request' | 'platform_invite';
  /** Null while an invited owner has not joined yet. */
  owner: { name: string; email: string; phone: string | null } | null;
  created_at: string;
};

export type OrganisationPage = Paginated<Organisation>;

/** An owner's invite link. It is shown only once: the backend does not keep it. */
export type OwnerInviteLink = {
  invite_link: string;
  expires_at: string;
  email_sent: boolean;
};

/** Answer of `POST /platform/organisations/invite`. */
export type OrganisationInvite = OwnerInviteLink & { organisation_id: string };

export type OrganisationMember = {
  /** Membership ID, which the ownership transfer takes. */
  id: string;
  user_id: string;
  name: string;
  email: string;
  status: string;
  is_owner: boolean;
  roles: { id: string; code: string | null; name: string }[];
  disabled_modules: string[];
  joined_at: string;
};

export type OrganisationModule = { code: string; name: string; is_core: boolean; is_enabled: boolean };

export type StatusEvent = {
  from_status: string | null;
  to_status: string;
  reason: string;
  actor_name: string | null;
  created_at: string;
};

/** `GET /platform/organisations/{id}`. */
export type OrganisationDetail = Organisation & {
  website: string | null;
  phone: string | null;
  email: string | null;
  credits_left: number;
  /** The plan of the newest running credits. */
  plan: {
    code: string;
    name: string;
    description: string;
    price_minor: number;
    currency: string;
    included_credits: number;
    valid_days: number | null;
  } | null;
  invited_email: string | null;
  invited_name: string | null;
  invited_phone: string | null;
  /** The first 100 by name. */
  members: OrganisationMember[];
  modules: OrganisationModule[];
  status_history: StatusEvent[];
};

/** Body of `PATCH /platform/organisations/{id}`. `null` clears `website`, `phone` or `email`. */
export type OrganisationUpdate = {
  name: string;
  industry: string;
  website: string | null;
  phone: string | null;
  email: string | null;
};

export type OrderTerms = 'customer_pays' | 'already_paid' | 'pay_later' | 'complimentary';

/** A plan for an organisation and how it is paid. The Free plan ignores everything but its code. */
export type PlanGrant = {
  plan_code: string;
  terms?: OrderTerms;
  due_on?: string;
  payment?: PaymentCreate;
  reason?: string;
};

/** Answer of `POST /platform/organisations/{id}/plan`. */
export type PlanGiven = {
  /** Null for the Free plan. */
  order: {
    reference: string;
    plan_name: string;
    credits: number;
    total_minor: number;
    currency: string;
    status: 'awaiting_payment' | 'paid' | 'cancelled' | 'refunded' | 'overdue';
  } | null;
  /** Null when the owner has a login: nothing is sent then. */
  email_sent: boolean | null;
  organisation: OrganisationDetail;
};

export type CreditPack = {
  id: string;
  plan_name: string;
  credits_total: number;
  credits_left: number;
  status: 'active' | 'expired' | 'cancelled';
  /** Its payment is overdue, so its credits cannot be used. */
  is_blocked: boolean;
  starts_at: string;
  ends_at: string | null;
};

export type CreditSummary = { credits_left: number; packs: CreditPack[] };

export type CreditKind = 'added' | 'used' | 'adjusted' | 'expired' | 'refunded' | 'cancelled';

export type CreditTransaction = {
  id: string;
  kind: CreditKind;
  /** Above 0 adds credits, below 0 takes them. */
  amount: number;
  plan_name: string;
  candidate_name: string | null;
  reason: string;
  created_at: string;
};
