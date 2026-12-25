import { Badge } from '@/components/ui/badge';
import { stageDisplay, type Stage } from '@/lib/candidateStage';

/** The stage of a person, and whether they are on hold. */
export function StageBadges({ stage, onHold }: { stage: Stage; onHold: boolean }) {
  return (
    <span className="inline-flex flex-wrap gap-1.5">
      <Badge variant={stageDisplay[stage].variant}>{stageDisplay[stage].label}</Badge>
      {onHold && <Badge variant="warning">On hold</Badge>}
    </span>
  );
}
