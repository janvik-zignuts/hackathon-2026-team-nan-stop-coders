/** Who asks in an interview. These are the API's own values. */
export const INTERVIEWER_ROLES = ['hr', 'domain', 'manager', 'technical', 'culture'] as const;
export type InterviewerRole = (typeof INTERVIEWER_ROLES)[number];

export const interviewerRoleLabels: Record<InterviewerRole, string> = {
  hr: 'HR interviewer',
  domain: 'Field expert',
  manager: 'Management',
  technical: 'Technical interviewer',
  culture: 'Culture interviewer',
};
