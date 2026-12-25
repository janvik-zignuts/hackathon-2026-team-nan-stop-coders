import { candidatePortalService } from '../candidatePortalService';
import { useCandidateAction } from './useCandidateAction';

export const useApply = (slug: string) =>
  useCandidateAction((form: FormData) => candidatePortalService.apply(slug, form));
