import type { HelpType } from '../../types';
import { candidatePortalService } from '../candidatePortalService';
import { useCandidateAction } from './useCandidateAction';

export const useAskForHelp = () =>
  useCandidateAction(({ type, note }: { type: HelpType; note: string }) =>
    candidatePortalService.askForHelp(type, note),
  );
