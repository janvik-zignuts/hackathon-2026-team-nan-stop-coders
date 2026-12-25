import { useQuery } from '@tanstack/react-query';

import { auditLogQueries } from '../auditLogQueries';
import type { AuditListParams } from '../auditLogService';

export const useAuditEvents = (params: AuditListParams) => useQuery(auditLogQueries.list(params));
