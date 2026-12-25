export type ParentPage = { href: string; label: string };

// The page above each nested one, for the header's back button. `$1` is the path's ID.
// A new nested page needs a line here. Menu pages, such as /admin/users, have none.
const PARENTS: readonly [pattern: RegExp, href: string, label: string][] = [
  [/^\/admin\/organisations\/[^/]+$/, '/admin/organisations', 'Back to organisations'],
  [/^\/openings\/new$/, '/openings', 'Back to openings'],
  [/^\/campaigns\/[^/]+$/, '/campaigns', 'Back to campaigns'],
  [/^\/campaigns\/([^/]+)\/(?:setup|upload|candidates\/[^/]+)$/, '/campaigns/$1', 'Back to the campaign'],
  [/^\/candidates\/new$/, '/candidates', 'Back to candidates'],
  [/^\/candidates\/new\/resumes$/, '/candidates/new', 'Back to one candidate'],
  [/^\/candidates\/([^/]+)$/, '/candidates', 'Back to candidates'],
  [/^\/candidates\/([^/]+)\/(?:edit|computers)$/, '/candidates/$1', 'Back to the profile'],
  [/^\/reports\/([^/]+)$/, '/candidates', 'Back to candidates'],
  [/^\/reports\/([^/]+)\/(?:transcript|code)$/, '/reports/$1', 'Back to the report'],
  [/^\/templates\/coding$/, '/templates', 'Back to the template'],
  [/^\/templates\/questions\/[^/]+$/, '/templates', 'Back to the template'],
  [/^\/templates\/coding\/(?:test|problems\/[^/]+)$/, '/templates/coding', 'Back to coding problems'],
  [/^\/billing\/(?:buy|pay|paid)$/, '/billing', 'Back to payments'],
];

/**
 * Where "back" leads from a path, or undefined on a top-level page. It follows the page tree, not the browser's
 * history, so it also works for someone who opened the page from a link.
 */
export function getParentPage(pathname: string): ParentPage | undefined {
  const match = PARENTS.find(([pattern]) => pattern.test(pathname));
  if (!match) return undefined;
  const [pattern, href, label] = match;
  return { href: pathname.replace(pattern, href), label };
}
