import { useQuery } from '@tanstack/react-query';

import { campaignQueries } from '../campaignsQueries';

/** Only people who can change the setup may ask for the kits. */
export const useProjectKits = (enabled: boolean) => useQuery({ ...campaignQueries.projectKits(), enabled });
