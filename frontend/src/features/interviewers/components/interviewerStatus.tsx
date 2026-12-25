import { Badge } from '@/components/ui/badge';

import type { Interviewer } from '../types';

/** Whether what the admin sees is in use. */
export function InterviewerStatus({ published, has_changes }: Interviewer) {
  if (!published) return <Badge variant="secondary">Draft</Badge>;
  if (has_changes) return <Badge variant="warning">Unpublished changes</Badge>;
  return <Badge variant="success">Published</Badge>;
}
