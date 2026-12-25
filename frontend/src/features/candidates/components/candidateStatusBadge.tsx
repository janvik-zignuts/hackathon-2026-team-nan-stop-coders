import { Badge } from '@/components/ui/badge';
import { candidateStatusDisplay, type CandidateStatus } from '@/lib/candidateStatus';

export function CandidateStatusBadge({ status }: { status: CandidateStatus }) {
  const { label, variant } = candidateStatusDisplay[status];
  return <Badge variant={variant}>{label}</Badge>;
}
