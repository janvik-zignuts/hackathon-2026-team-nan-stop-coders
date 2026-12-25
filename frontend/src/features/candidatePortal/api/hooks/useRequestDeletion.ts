import { candidatePortalService } from '../candidatePortalService';
import { useCandidateAction } from './useCandidateAction';

export const useRequestDeletion = () => useCandidateAction(candidatePortalService.requestDeletion);
