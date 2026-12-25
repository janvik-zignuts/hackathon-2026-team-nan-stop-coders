/** `MemberRead` in the backend. `id` is the membership ID, which the member calls take. */
export type Member = {
  id: string;
  user_id: string;
  name: string;
  email: string;
  status: 'active' | 'inactive';
  is_owner: boolean;
  roles: { id: string; name: string }[];
};

export type MemberPage = { items: Member[]; total: number; page: number; page_size: number };

export type Role = { id: string; name: string };

/** Answer of `POST /team/invites`. The link is shown only here: the backend does not keep it. */
export type InviteLink = { invite_id: string; invite_link: string; expires_at: string };
