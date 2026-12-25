'use client';

import { useState } from 'react';

import { KeyValueList } from '@/components/keyValueList';
import { Panel } from '@/components/panel';
import { Button } from '@/components/ui/button';

import type { BillingDetails, StateOption } from '../../types';
import { BillingDetailsForm } from './billingDetailsForm';

type BillingDetailsPanelProps = {
  /** null until the owner has added them. */
  details: BillingDetails | null;
  states: StateOption[];
};

/** Who the invoices are for, with the form to change it in the same place. */
export function BillingDetailsPanel({ details, states }: BillingDetailsPanelProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [isSaved, setIsSaved] = useState(false);
  const stateName = states.find(({ code }) => code === details?.state_code)?.name;

  return (
    <Panel aria-labelledby="billing-details-title">
      <div className="flex min-h-11 flex-wrap items-center justify-between gap-3">
        <h2 id="billing-details-title">Invoice for</h2>
        {!isEditing && (
          <Button
            type="button"
            variant="ghost"
            onClick={() => {
              setIsSaved(false);
              setIsEditing(true);
            }}
          >
            {details ? 'Change' : 'Add'}
            <span className="sr-only"> billing details</span>
          </Button>
        )}
      </div>
      {isEditing ? (
        <BillingDetailsForm
          details={details}
          states={states}
          onSaved={() => {
            setIsSaved(true);
            setIsEditing(false);
          }}
          onCancel={() => setIsEditing(false)}
        />
      ) : (
        <>
          {details ? (
            <>
              <address className="space-y-1 wrap-break-word not-italic">
                <strong className="block">{details.name}</strong>
                <span className="block whitespace-pre-line">{details.address}</span>
                <span className="block">{stateName ? `${stateName} (${details.state_code})` : details.state_code}</span>
              </address>
              <KeyValueList items={[{ label: 'GST number', value: details.gst_number ?? 'Not added' }]} />
            </>
          ) : (
            <p>Not added yet. Add them before you pay, so that they are on your invoice.</p>
          )}
          <p role="status" className="text-sm text-muted-foreground">
            {isSaved
              ? 'Saved. New invoices use these details.'
              : details && 'Used for new invoices. Older ones do not change.'}
          </p>
        </>
      )}
    </Panel>
  );
}
