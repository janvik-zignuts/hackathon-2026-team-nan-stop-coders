import { KeyValueList } from '@/components/keyValueList';
import { ModalCancel, ModalFooter } from '@/components/modal';
import { Button } from '@/components/ui/button';

import { actorLabel, entityLabel, formatEventTime } from '../labels';
import type { AuditEvent } from '../types';
import { AuditChanges } from './auditChanges';

type AuditEventDetailsProps = {
  event: AuditEvent;
  onShowRecord: () => void;
  onShowOrganisation: (id: string) => void;
};

/** The content of the pop-up of one event. */
export function AuditEventDetails({ event, onShowRecord, onShowOrganisation }: AuditEventDetailsProps) {
  const { organisation_id: organisationId } = event;
  return (
    <div className="flex flex-col gap-4">
      <KeyValueList
        items={[
          { label: 'When', value: formatEventTime(event.created_at) },
          { label: 'By', value: actorLabel(event.actor_name) },
          { label: 'Organisation', value: event.organisation_name ?? 'None' },
          { label: 'Record', value: entityLabel(event.entity_type) },
          { label: 'Record ID', value: <span className="wrap-anywhere">{event.entity_id}</span> },
        ]}
      />

      <h3>Changes</h3>
      <AuditChanges before={event.before} after={event.after} />

      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="secondary" onClick={onShowRecord}>
          History of this record
        </Button>
        {organisationId && (
          <Button type="button" variant="outline" onClick={() => onShowOrganisation(organisationId)}>
            Only this organisation
          </Button>
        )}
      </div>

      <ModalFooter>
        <ModalCancel>Close</ModalCancel>
      </ModalFooter>
    </div>
  );
}
