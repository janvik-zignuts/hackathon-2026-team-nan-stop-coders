import { parseAsArrayOf, parseAsString, parseAsStringLiteral } from 'nuqs/server';

export const REPORT_TABS = ['overview', 'answers', 'checks', 'team', 'history'] as const;
export type ReportTab = (typeof REPORT_TABS)[number];

export const HISTORY_VIEWS = ['decisions', 'activity', 'emails'] as const;
export type HistoryView = (typeof HISTORY_VIEWS)[number];

/** The open section of a report. Back returns to the previous one. */
export const reportSearchParams = {
  tab: parseAsStringLiteral(REPORT_TABS).withDefault('overview').withOptions({ history: 'push' }),
  /** Which try is open on the Answers tab. */
  try: parseAsString,
  /** The question to go to on the Answers tab. */
  answer: parseAsString,
  /** Which list is open on the History tab. */
  view: parseAsStringLiteral(HISTORY_VIEWS).withDefault('decisions').withOptions({ history: 'push' }),
};

/** `/compare?campaign=…&job_id=…&ids=a,b` */
export const compareSearchParams = {
  campaign: parseAsString.withDefault(''),
  job_id: parseAsString.withDefault(''),
  ids: parseAsArrayOf(parseAsString).withDefault([]),
};
