import { useMutation } from '@tanstack/react-query';

import { readImportFile } from '../../importFile';

export const useReadImportFile = () => useMutation({ mutationFn: readImportFile });
