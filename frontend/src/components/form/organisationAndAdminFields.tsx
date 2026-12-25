'use client';

import { TextField } from '@/components/form/textField';
import { FieldLegend, FieldSet } from '@/components/ui/field';
import type { OrganisationAndAdminInput as Input } from '@/lib/forms/organisationFields';

/**
 * The company and admin inputs of the registration and invite forms. Use inside FormProvider.
 * `isSelf`: the person typing is the admin, so the browser may fill in their own details.
 */
export function OrganisationAndAdminFields({ isSelf = false }: { isSelf?: boolean }) {
  return (
    <>
      <FieldSet className="gap-3">
        <FieldLegend>Company</FieldLegend>
        <div className="grid items-start gap-4 @sm/field-group:grid-cols-2">
          <TextField<Input>
            name="organisation.name"
            label="Organisation name"
            placeholder="Acme Inc."
            autoComplete={isSelf ? 'organization' : 'off'}
            required
          />
          <TextField<Input>
            name="organisation.email"
            type="email"
            label="Company email"
            placeholder="contact@company.com"
            autoComplete="off"
            required
          />
          <TextField<Input>
            name="organisation.phone"
            type="tel"
            label="Company phone"
            placeholder="+91 98765 43210"
            autoComplete="off"
            required
          />
          <TextField<Input>
            name="organisation.industry"
            label="Industry (optional)"
            placeholder="e.g. Software"
            autoComplete="off"
          />
          <div className="@sm/field-group:col-span-2">
            <TextField<Input>
              name="organisation.website"
              type="url"
              label="Website (optional)"
              placeholder="example.com"
              autoComplete={isSelf ? 'url' : 'off'}
            />
          </div>
        </div>
      </FieldSet>
      <FieldSet className="gap-3">
        <FieldLegend>Admin</FieldLegend>
        <div className="grid items-start gap-4 @sm/field-group:grid-cols-2">
          <TextField<Input>
            name="admin.name"
            label={isSelf ? 'Your full name' : "Admin's full name"}
            placeholder="Jane Doe"
            autoComplete={isSelf ? 'name' : 'off'}
            required
          />
          <TextField<Input>
            name="admin.phone"
            type="tel"
            label={isSelf ? 'Your phone' : "Admin's phone"}
            placeholder="+91 98765 43211"
            autoComplete={isSelf ? 'tel' : 'off'}
            required
          />
          <div className="@sm/field-group:col-span-2">
            <TextField<Input>
              name="admin.email"
              type="email"
              label={isSelf ? 'Your work email' : "Admin's work email"}
              placeholder="you@company.com"
              autoComplete={isSelf ? 'email' : 'off'}
              required
            />
          </div>
        </div>
      </FieldSet>
    </>
  );
}
