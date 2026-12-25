/** The kinds of work that the product knows, in the order to show them. */
export const WORK_FIELDS = [
  'it',
  'management',
  'law',
  'commerce',
  'marketing_sales',
  'design',
  'engineering',
  'education',
  'healthcare',
] as const;
export type WorkField = (typeof WORK_FIELDS)[number];

export const WORK_FIELD_LABELS: Record<WorkField, string> = {
  it: 'IT',
  management: 'Management',
  law: 'Law',
  commerce: 'Commerce',
  marketing_sales: 'Marketing and sales',
  design: 'Design',
  engineering: 'Engineering',
  education: 'Education',
  healthcare: 'Healthcare',
};
