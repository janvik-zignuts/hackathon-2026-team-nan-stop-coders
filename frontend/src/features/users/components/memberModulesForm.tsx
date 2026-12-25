'use client';

import { LoaderCircleIcon } from 'lucide-react';
import { useState } from 'react';

import { ModalCancel, ModalFooter } from '@/components/modal';
import { Button } from '@/components/ui/button';
import { notify } from '@/lib/notify';

import { getRoleModules } from '../access';
import { useSetMemberModules } from '../api/hooks/useSetMemberModules';
import type { Member, ModuleOption, Role } from '../types';
import { CheckRow } from './checkRow';

type MemberModulesFormProps = {
  member: Member;
  roles: readonly Role[];
  modules: readonly ModuleOption[];
  onSaved: () => void;
};

/** Switches off, or back on, modules that the member's roles allow. */
export function MemberModulesForm({ member, roles, modules, onSaved }: MemberModulesFormProps) {
  const setModules = useSetMemberModules();
  const [disabled, setDisabled] = useState(member.disabled_modules);
  const memberRoles = roles.filter((role) => member.roles.some(({ id }) => id === role.id));
  const roleModules = getRoleModules(memberRoles, modules);

  const save = () =>
    setModules.mutate(
      { id: member.id, disabled },
      {
        onSuccess: () => {
          notify.success('Module access saved.');
          onSaved();
        },
      },
    );

  return (
    <div className="flex flex-col gap-4">
      {roleModules.length === 0 && <p>Their roles do not open any module.</p>}
      <div className="grid gap-2 sm:grid-cols-2">
        {roleModules.map((module) => (
          <CheckRow
            key={module.code}
            control="switch"
            label={module.name}
            checked={!disabled.includes(module.code)}
            disabled={setModules.isPending}
            onCheckedChange={(isOn) =>
              setDisabled((current) =>
                isOn ? current.filter((code) => code !== module.code) : [...current, module.code],
              )
            }
          />
        ))}
      </div>
      {setModules.error && (
        <p role="alert" className="text-destructive">
          {setModules.error.message}
        </p>
      )}
      <ModalFooter isBusy={setModules.isPending}>
        <ModalCancel />
        <Button type="button" disabled={setModules.isPending} aria-busy={setModules.isPending} onClick={save}>
          {setModules.isPending && <LoaderCircleIcon aria-hidden className="animate-spin motion-reduce:animate-none" />}
          Save access
        </Button>
      </ModalFooter>
    </div>
  );
}
