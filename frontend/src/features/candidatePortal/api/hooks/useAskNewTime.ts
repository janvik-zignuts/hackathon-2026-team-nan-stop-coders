import { candidatePortalService } from '../candidatePortalService';
import { useCandidateAction } from './useCandidateAction';

export const useAskNewTime = () => useCandidateAction(candidatePortalService.askNewTime);
