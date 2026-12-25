# Authentication and security

Check `docs/contracts.md` first. If the mechanism, roles or ownership rules are undecided, say so and ask. Do not invent roles.

## Default: session cookie

FastAPI signs the user in and sets an opaque session cookie: `HttpOnly`, `Secure`, `SameSite=Lax`. The browser holds no token, so there is nothing to refresh or leak.

| Layer | Job |
|---|---|
| `proxy.ts` | Redirect when no session cookie exists. A convenience, not a check |
| Server Component | Load the user once per request; redirect if there is none |
| FastAPI | Check identity, role and object ownership on every endpoint |
| UI | Hide actions the user lacks. Presentation only |

```ts
// lib/auth/session.ts
import "server-only";
import { cache } from "react";
import { serverApi } from "@/lib/api/server";

export const getCurrentUser = cache(async () => {
  const { data, response } = await (await serverApi()).GET("/api/v1/auth/me");
  if (response.status === 401) return null;
  if (!data) throw new Error("Could not load the current user");
  return data;
});
```

Check access in the page or the data function, not only in a layout. Layouts do not re-render on navigation, and the page beneath one still runs.

## Signed out, forbidden, logout

- **401 in the browser:** clear the query cache and go to login with a return path.
- **403:** show "no access". Do not log the user out.
- **Logout:** end the session on the server, then `queryClient.clear()`, then a full navigation, so no cached data survives.
- **Return path:** accept only a path on this site, or the login page becomes an open redirect.

```ts
// lib/auth/safeReturnPath.ts
export function safeReturnPath(value: string | null, fallback = "/"): string {
  if (!value) return fallback;
  try {
    const url = new URL(value, "https://internal.invalid");
    const local = url.origin === "https://internal.invalid" && value.startsWith("/");
    return local ? url.pathname + url.search : fallback;
  } catch {
    return fallback;
  }
}
```

## Only if tokens are required

Keep access and refresh tokens in `HttpOnly` cookies and allow one refresh at a time:

```ts
// lib/api/refresh.ts
let inFlight: Promise<boolean> | null = null;

function refreshOnce(): Promise<boolean> {
  inFlight ??= fetch("/api/v1/auth/refresh", { method: "POST" })
    .then((r) => r.ok, () => false)
    .finally(() => { inFlight = null; });
  return inFlight;
}

export async function fetchWithRefresh(input: Request): Promise<Response> {
  const retry = input.clone(); // a request body can be read only once
  const res = await fetch(input);
  if (res.status !== 401) return res;
  return (await refreshOnce()) ? fetch(retry) : res; // one retry, never a loop
}
```

Pass it as `createClient({ baseUrl: "", fetch: fetchWithRefresh })`. If refresh fails, treat it as signed out. This covers one tab: with rotating refresh tokens, also use a Web Lock or a short server-side grace period. Server Components cannot set cookies, so do not refresh while rendering.

## Security checklist

- `SameSite` alone does not stop CSRF. The API also checks `Sec-Fetch-Site` or `Origin` on every write, and GET never changes data.
- No `dangerouslySetInnerHTML` with user, API or AI content unless it is sanitized first.
- Allow only `https:` or known schemes in links built from user or AI content.
- Treat AI output as untrusted: validate its shape, and ask the user before any consequential action.
- Only public values use the `NEXT_PUBLIC_` prefix. They are compiled into the browser bundle.
- Log request ID and error type. Not prompts, tokens or personal data.
