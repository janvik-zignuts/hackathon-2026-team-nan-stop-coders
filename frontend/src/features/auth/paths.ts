import { LOGIN_PATHS } from '@/lib/rbac/routes';

import type { LoginPortal } from './types';

/** Keeps which login page the person came from, so that "Back to log in" returns there. */
export const getForgotPasswordPath = (portal: LoginPortal) =>
  portal === 'platform' ? '/forgot-password?portal=platform' : '/forgot-password';

export const getLoginPath = (portal: string | null) =>
  portal === 'platform' ? LOGIN_PATHS.super_admin : LOGIN_PATHS.organisation;

/** The back button of the pages that are reached from the landing page. */
export const BACK_TO_HOME = { href: '/', label: 'Back to home' };
