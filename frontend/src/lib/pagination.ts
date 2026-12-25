import { createParser } from 'nuqs/server'; // this entry works on the server and the client

/** One page of a list, as the API answers it. */
export type Paged<T> = { items: T[]; total: number; page: number; page_size: number };

export const DEFAULT_PAGE_SIZE = 20;
/** The choices for "Rows per page". */
export const PAGE_SIZES = [10, 20, 30, 40] as const;
/** The backend refuses a larger page with a 422. */
export const MAX_PAGE_SIZE = 100;
const MAX_PAGE = 999_999;

/** The rows per page an admin list starts with. */
export const DEFAULT_ROWS = PAGE_SIZES[0];

/** Whole numbers from 1 to `max`. Anything else in the URL ("-1", "abc", "1.5") gives the default. */
const parseAsIntegerUpTo = (max: number) =>
  createParser({
    parse: (value) => (/^[1-9]\d{0,5}$/.test(value) && Number(value) <= max ? Number(value) : null),
    serialize: String,
  });

/** Keys match the API's query parameters. Page changes are pushed so that Back returns to the previous page. */
export const getPaginationSearchParams = (defaultPageSize = DEFAULT_PAGE_SIZE) => ({
  page: parseAsIntegerUpTo(MAX_PAGE).withDefault(1).withOptions({ history: 'push' }),
  page_size: parseAsIntegerUpTo(MAX_PAGE_SIZE).withDefault(defaultPageSize),
});

/** The same keys with the default page size, for lists that keep all their filters in one place. */
export const paginationSearchParams = getPaginationSearchParams();

const clampInteger = (value: number, max: number, fallback: number) =>
  Number.isNaN(value) ? fallback : Math.min(Math.max(Math.trunc(value), 1), max);

export const clampPage = (page: number) => clampInteger(page, MAX_PAGE, 1);
export const clampPageSize = (pageSize: number) => clampInteger(pageSize, MAX_PAGE_SIZE, DEFAULT_PAGE_SIZE);

/** At least 1, so an empty list is still "page 1 of 1". */
export const getPageCount = (total: number, pageSize: number) => clampPage(Math.ceil(total / pageSize));

/** 'start' and 'end' are the gaps before and after the pages around the current one. */
export type PageItem = number | 'start' | 'end';

const MAX_PAGE_ITEMS = 7;

/**
 * The page buttons to show, such as 1 … 4 5 6 … 20. The first, last and current pages are always there, and a
 * long list always gives seven items, so the buttons do not move as the page changes.
 */
export function getPageItems(page: number, pageCount: number): PageItem[] {
  if (pageCount <= MAX_PAGE_ITEMS) return Array.from({ length: pageCount }, (_, index) => index + 1);
  if (page <= 4) return [1, 2, 3, 4, 5, 'end', pageCount];
  if (page >= pageCount - 3) {
    return [1, 'start', pageCount - 4, pageCount - 3, pageCount - 2, pageCount - 1, pageCount];
  }
  return [1, 'start', page - 1, page, page + 1, 'end', pageCount];
}
