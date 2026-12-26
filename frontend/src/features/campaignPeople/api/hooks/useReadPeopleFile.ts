import { useMutation } from '@tanstack/react-query';

import { readPeopleFile } from '../../readPeopleFile';

export const useReadPeopleFile = () => useMutation({ mutationFn: readPeopleFile });
