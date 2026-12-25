'use client';

import { LayersIcon, PlusIcon } from 'lucide-react';
import { useQueryStates } from 'nuqs';
import { useState } from 'react';

import { AsyncContent } from '@/components/asyncContent';
import { ConfirmDialog } from '@/components/confirmDialog';
import { EmptyState } from '@/components/emptyState';
import { Modal } from '@/components/modal';
import { FilterPills } from '@/components/filterPills';
import { Button } from '@/components/ui/button';
import type { AdminPlan } from '@/lib/platform/plans';
import { notify } from '@/lib/notify';

import { usePlans } from '../api/hooks/usePlans';
import { useUpdatePlan } from '../api/hooks/useUpdatePlan';
import { planSearchParams } from '../searchParams';
import { PLAN_GRID, PlanCard, PlansSkeleton } from './planCard';
import { PlanForm } from './planForm';
import { PlansHeader } from './plansHeader';

const TONES = ['mint', 'sun', 'coral'] as const;

/** `plan` is missing while a new one is made. */
type Editor = { plan?: AdminPlan };

export function PlansSection() {
  const { data, error, refetch } = usePlans();
  const [{ show }, setParams] = useQueryStates(planSearchParams);
  const updatePlan = useUpdatePlan();
  const [editor, setEditor] = useState<Editor | null>(null);
  const [toggling, setToggling] = useState<AdminPlan | null>(null);

  const toggleActive = (plan: AdminPlan) =>
    updatePlan.mutate([plan.id, { is_active: !plan.is_active }], {
      onSuccess: () => {
        notify.success(plan.is_active ? 'Plan retired.' : 'Plan restored.');
        setToggling(null);
      },
      onError: (failure) => notify.danger(failure.message),
    });

  return (
    <>
      <PlansHeader
        actions={
          <Button type="button" onClick={() => setEditor({})}>
            <PlusIcon aria-hidden />
            Create a plan
          </Button>
        }
      />

      <AsyncContent
        data={data}
        error={error}
        onRetry={() => void refetch()}
        loadingLabel="Loading plans…"
        skeleton={<PlansSkeleton />}
      >
        {({ items }) => {
          const sorted = items.toSorted((a, b) => a.position - b.position || a.name.localeCompare(b.name));
          const active = sorted.filter((plan) => plan.is_active);
          const retired = sorted.filter((plan) => !plan.is_active);
          const shown = show === 'active' ? active : retired;
          return (
            <div className="@container flex flex-col gap-6">
              <FilterPills
                label="Show plans"
                options={[
                  { value: 'active', label: `Active (${active.length})` },
                  { value: 'retired', label: `Retired (${retired.length})` },
                ]}
                value={show}
                onValueChange={(value) => void setParams({ show: value })}
              />
              {shown.length === 0 ? (
                <EmptyState
                  icon={<LayersIcon />}
                  title={show === 'active' ? 'No active plans' : 'No retired plans'}
                  description={show === 'active' ? 'Create one to get started.' : 'Plans you retire show here.'}
                />
              ) : (
                <ul aria-label="Plans" className={PLAN_GRID}>
                  {shown.map((plan, index) => (
                    <PlanCard
                      key={plan.id}
                      plan={plan}
                      tone={plan.is_active ? TONES[index % TONES.length] : 'muted'}
                      onEdit={() => setEditor({ plan })}
                      onToggleActive={() => setToggling(plan)}
                    />
                  ))}
                </ul>
              )}
            </div>
          );
        }}
      </AsyncContent>

      <Modal
        open={!!editor}
        onOpenChange={(open) => !open && setEditor(null)}
        title={editor?.plan ? `Edit the ${editor.plan.name} plan` : 'Create a plan'}
        description={editor?.plan ? undefined : 'Set a price and how many interviews it covers.'}
        size="lg"
      >
        {editor && (
          <PlanForm
            plan={editor.plan}
            onSaved={(message) => {
              notify.success(message);
              setEditor(null);
            }}
          />
        )}
      </Modal>

      <ConfirmDialog
        open={!!toggling}
        onOpenChange={(open) => !open && setToggling(null)}
        title={toggling?.is_active ? `Retire ${toggling.name}?` : `Restore ${toggling?.name}?`}
        description={
          toggling?.is_active
            ? 'Nobody new can get this plan. Credits and orders that exist stay the same.'
            : 'The plan can be given to organisations again.'
        }
        confirmLabel={toggling?.is_active ? 'Retire plan' : 'Restore plan'}
        confirmVariant={toggling?.is_active ? 'destructive' : 'default'}
        isConfirming={updatePlan.isPending}
        onConfirm={() => toggling && toggleActive(toggling)}
      />
    </>
  );
}
