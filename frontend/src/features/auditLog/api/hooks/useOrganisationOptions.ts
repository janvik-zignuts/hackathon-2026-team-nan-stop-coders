'use client';

import { useQuery } from '@tanstack/react-query';

import { auditLogQueries } from '../auditLogQueries';

export const useOrganisationOptions = () => useQuery(auditLogQueries.organisationOptions());
