import { useMutation } from '@tanstack/react-query';

import { loadResumePdf } from '@/lib/resume/loadResumePdf';

/** A mutation, because each link works for only 5 minutes and must not be cached. */
export const useResumePdf = () => useMutation({ mutationFn: loadResumePdf });
