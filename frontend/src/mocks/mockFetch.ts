import { SESSION_COOKIE } from '@/lib/auth/constants';
import type { Session } from '@/lib/auth/types';
import type { Permission } from '@/lib/rbac/permissions';

import { MOCK_PASSWORD, organisationAccounts, organisations, superAdmin, type MockAccount } from './data/accounts';
import { invites } from './data/invites';
import { ROLE_PERMISSIONS } from './data/roles';

/**
 * Answers API calls in the browser until the backend exists. It has the same signature as `fetch` and
 * returns the backend's `{ status_code, message, data }` envelope, so services and hooks do not change
 * when it is switched off. Loaded only when NEXT_PUBLIC_API_MOCKING is "true".
 * Changes to data last until the page is reloaded.
 */
const DELAY_MS = 300;

let accounts: MockAccount[] = [superAdmin, ...organisationAccounts];

class MockHttpError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly data: unknown = {},
  ) {
    super(message);
  }
}

const respond = (status: number, message: string, data: unknown) =>
  Response.json({ status_code: status, message, data }, { status });

const wait = (signal?: AbortSignal | null) =>
  new Promise<void>((resolve, reject) => {
    signal?.throwIfAborted();
    const timer = setTimeout(resolve, DELAY_MS);
    signal?.addEventListener('abort', () => {
      clearTimeout(timer);
      reject(signal.reason);
    });
  });

// The backend will set an HttpOnly cookie with an opaque ID. A browser mock can only store the user ID.
const setSessionCookie = (userId: string) => {
  document.cookie = `${SESSION_COOKIE}=${userId}; path=/; SameSite=Lax`;
};
const clearSessionCookie = () => {
  document.cookie = `${SESSION_COOKIE}=; path=/; Max-Age=0; SameSite=Lax`;
};
const readSessionCookie = () =>
  document.cookie
    .split('; ')
    .find((cookie) => cookie.startsWith(`${SESSION_COOKIE}=`))
    ?.slice(SESSION_COOKIE.length + 1);

const toSession = ({ id, name, email, role, organisation_id }: MockAccount): Session => ({
  user: { id, name, email },
  account_type: role === 'super_admin' ? 'super_admin' : 'organisation',
  role,
  organisation: organisations.find((organisation) => organisation.id === organisation_id) ?? null,
  permissions: ROLE_PERMISSIONS[role],
});

const toUser = ({ id, name, email }: MockAccount) => ({ id, name, email });

function requireAccount(): MockAccount {
  const id = readSessionCookie();
  const account = accounts.find((item) => item.id === id);
  if (account) return account;
  // Without this a stale cookie would keep passing the check in proxy.ts.
  clearSessionCookie();
  throw new MockHttpError(401, 'Authentication is required.');
}

function requirePermission(permission: Permission): MockAccount {
  const account = requireAccount();
  if (!ROLE_PERMISSIONS[account.role].includes(permission)) {
    throw new MockHttpError(403, 'You do not have permission to perform this action.');
  }
  return account;
}

/** Another organisation's record gives the same 404 as a missing one. */
function findInOrganisation(id: string, organisationId: string | null): MockAccount {
  const account = accounts.find((item) => item.id === id && item.organisation_id === organisationId);
  if (!account) throw new MockHttpError(404, 'The requested resource was not found.');
  return account;
}

function assertEmailIsFree(email: string, exceptId?: string) {
  if (accounts.some((item) => item.email === email && item.id !== exceptId)) {
    throw new MockHttpError(422, 'Validation failed.', {
      errors: [{ field: 'body.email', error: 'This email is already in use.' }],
    });
  }
}

type Handler = (context: { id: string; body: Record<string, string> }) => unknown;

// `:id` matches one path segment.
const handlers: Record<string, Handler> = {
  'POST /auth/login': ({ body }) => {
    const account = accounts.find((item) => item.email === body.email.toLowerCase());
    // The wrong login page gives the same answer as a wrong password, so it reveals nothing about the account.
    if (!account || body.password !== MOCK_PASSWORD || toSession(account).account_type !== body.account_type) {
      throw new MockHttpError(401, 'Incorrect email or password.');
    }
    setSessionCookie(account.id);
    return toSession(account);
  },
  'POST /auth/logout': () => {
    clearSessionCookie();
    return {};
  },
  'GET /auth/me': () => toSession(requireAccount()),

  // Public: the token is the candidate's only credential.
  'GET /invites/:id': ({ id }) => {
    const invite = invites.find((item) => item.token === id);
    if (!invite) throw new MockHttpError(404, 'This invite link is not valid.');
    if (Date.parse(invite.expires_at) <= Date.now()) throw new MockHttpError(410, 'This invite link has expired.');
    const { candidate_name, job_title, organisation_name, expires_at } = invite;
    return { candidate_name, job_title, organisation_name, expires_at };
  },

  'GET /users': () => {
    const { organisation_id } = requirePermission('users:read');
    return accounts.filter((item) => item.organisation_id === organisation_id).map(toUser);
  },
  'POST /users': ({ body }) => {
    const { organisation_id } = requirePermission('users:create');
    const email = body.email.toLowerCase();
    assertEmailIsFree(email);
    const account: MockAccount = {
      id: crypto.randomUUID(),
      name: body.name,
      email,
      role: 'team_member',
      organisation_id,
    };
    accounts = [...accounts, account];
    return toUser(account);
  },
  'GET /users/:id': ({ id }) => toUser(findInOrganisation(id, requirePermission('users:read').organisation_id)),
  'PATCH /users/:id': ({ id, body }) => {
    const current = findInOrganisation(id, requirePermission('users:update').organisation_id);
    const email = body.email?.toLowerCase() ?? current.email;
    assertEmailIsFree(email, id);
    const updated = { ...current, name: body.name ?? current.name, email };
    accounts = accounts.map((item) => (item.id === id ? updated : item));
    return toUser(updated);
  },
  'DELETE /users/:id': ({ id }) => {
    const actor = requirePermission('users:delete');
    findInOrganisation(id, actor.organisation_id);
    if (id === actor.id) throw new MockHttpError(400, 'You cannot delete your own account.');
    accounts = accounts.filter((item) => item.id !== id);
    return {};
  },
};

function findHandler(method: string, path: string) {
  const segments = path.split('/');
  for (const [route, handler] of Object.entries(handlers)) {
    const [routeMethod, routePath] = route.split(' ');
    const routeSegments = routePath.split('/');
    if (routeMethod !== method || routeSegments.length !== segments.length) continue;
    if (routeSegments.every((segment, index) => segment === ':id' || segment === segments[index])) {
      const idIndex = routeSegments.indexOf(':id');
      return { handler, id: idIndex === -1 ? '' : segments[idIndex] };
    }
  }
}

export async function mockFetch(url: string, init: RequestInit): Promise<Response> {
  await wait(init.signal);
  const { pathname } = new URL(url, window.location.origin);
  const match = findHandler(init.method ?? 'GET', pathname.replace(/^\/api\/v1/, ''));
  if (!match) return respond(404, `No mock for ${init.method} ${pathname}. Add one in src/mocks/mockFetch.ts.`, {});
  try {
    const body = typeof init.body === 'string' ? JSON.parse(init.body) : {};
    return respond(200, 'OK', match.handler({ id: match.id, body }));
  } catch (error) {
    if (error instanceof MockHttpError) return respond(error.status, error.message, error.data);
    throw error;
  }
}
