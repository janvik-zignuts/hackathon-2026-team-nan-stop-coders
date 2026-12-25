/** The steps of preparing an opening, in order. */
export const OPENING_STEPS = ['details', 'skills', 'rounds', 'questions', 'review'] as const;
export type OpeningStep = (typeof OPENING_STEPS)[number];

/** Where an opening is created, prepared and changed. Several features link to it. */
export const getOpeningPath = (id: string, step?: OpeningStep): string =>
  `/openings/new?${new URLSearchParams({ id, ...(step && { step }) })}`;
