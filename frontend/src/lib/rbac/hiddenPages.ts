/**
 * Pages that are built but not offered yet: no menu entry, no links, and their address answers "not found".
 * Remove a path here to bring the page back.
 */
const HIDDEN_PAGES: readonly string[] = ['/admin/users', '/admin/interviewers', '/admin/topics'];

export const isHiddenPage = (path: string) => HIDDEN_PAGES.includes(path);
