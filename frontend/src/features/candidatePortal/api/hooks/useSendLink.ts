import { candidatePortalService } from '../candidatePortalService';
import { useCandidateAction } from './useCandidateAction';

export const useSendLink = (slug: string) =>
  useCandidateAction((email: string) => candidatePortalService.sendLink(slug, email));
