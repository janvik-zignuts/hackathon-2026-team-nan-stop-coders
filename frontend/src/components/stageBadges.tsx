import { Badge } from '@/components/ui/badge';
import { getStageDisplay, type Stage } from '@/lib/candidateStage';

/** The stage of a person, and whether they are on hold. */
export function StageBadges({ stage, onHold }: { stage: Stage; onHold: boolean }) {
  const { label, variant } = getStageDisplay(stage);
  return (
    <span className="inline-flex flex-wrap gap-1.5">
      <Badge variant={variant}>{label}</Badge>
      {onHold && <Badge variant="warning">On hold</Badge>}
    </span>
  );
}
