export const USER_STATUSES = ['active', 'inactive'] as const;

export type UserStatus = (typeof USER_STATUSES)[number];

/** One row of `GET /platform/users`. */
export type PlatformUser = {
  id: string;
  name: string;
  email: string;
  phone: string | null;
  /** False: cannot log in anywhere. */
  is_active: boolean;
  is_platform_admin: boolean;
  /** Null for platform admins and people whose organisation is gone. */
  organisation: {
    id: string;
    name: string;
    is_owner: boolean;
    /** `inactive`: their own organisation switched them off. */
    member_status: string;
  } | null;
  last_login_at: string | null;
  created_at: string;
};

/** Answer of `GET /platform/users/{id}`, and of activate and deactivate. */
export type PlatformUserDetail = PlatformUser & {
  roles: string[];
  /** Login is blocked until then after too many wrong passwords. */
  locked_until: string | null;
};

export type UserAction = 'activate' | 'deactivate' | 'reset';
