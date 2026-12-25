import { ApiError } from './errors';

/**
 * Stands in a service for an endpoint the backend does not have yet. It never invents an answer.
 * The pages of such a feature show `ComingSoon`, so nobody should meet this error.
 */
export const notConnected = (): Promise<never> => Promise.reject(new ApiError(501, 'This is coming soon.'));
