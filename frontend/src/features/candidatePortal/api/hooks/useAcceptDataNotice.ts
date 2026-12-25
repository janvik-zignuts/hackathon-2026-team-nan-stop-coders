import { candidatePortalService } from '../candidatePortalService';
import { useCandidateAction } from './useCandidateAction';

export const useAcceptDataNotice = () => useCandidateAction(candidatePortalService.acceptDataNotice);
