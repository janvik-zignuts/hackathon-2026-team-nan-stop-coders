# Forms

React Hook Form (RHF) with Zod. Checked against RHF 7.94 and its official docs.

Contents: choose · shared pieces · schema · one-step form · multi-step form · rules · tests

## Choose

| Form | Use |
|---|---|
| Search or filter | The feature's URL hook, not RHF. See `url-state.md` |
| One or two fields, never reused | `useForm` with `register`, in one component |
| Several fields, or shared field components | One `useForm` inside `FormProvider` |
| Two or more steps | One `useForm` inside `FormProvider`, around **all** steps |
| A long flow where each step is its own page | One form per route and a saved draft. Only when the ticket asks for it |

`FormProvider` puts the form in React context. Steps and fields read it with `useFormContext`, so nothing is passed down as props and no extra context or store is needed.

## Shared pieces

Create these once, then reuse them. Merge them with the shadcn field components when those exist.

```ts
// lib/forms/applyServerErrors.ts
import type { FieldValues, Path, UseFormSetError } from "react-hook-form";
import { ApiError } from "@/lib/api/errors";

// Puts API errors on their fields, or on the form when no field matches.
export function applyServerErrors<T extends FieldValues>(
  error: unknown,
  fields: readonly Path<T>[],
  setError: UseFormSetError<T>,
): Path<T>[] {
  const fieldErrors = error instanceof ApiError ? error.fieldErrors : {};
  const rejected = fields.filter((field) => fieldErrors[field]);
  for (const field of rejected) {
    setError(field, { type: "server", message: fieldErrors[field] });
  }
  if (rejected.length === 0) {
    const message = error instanceof ApiError ? error.message : "Something went wrong. Please try again.";
    setError("root.server", { type: "server", message });
  }
  return rejected;
}
```

```tsx
// components/form/textField.tsx
"use client";
import { useId } from "react";
import { useFormContext, useFormState, type FieldValues, type Path } from "react-hook-form";

type Props<T extends FieldValues> = { name: Path<T>; label: string; type?: "text" | "email" | "password" };

export function TextField<T extends FieldValues>({ name, label, type = "text" }: Props<T>) {
  const id = useId();
  const { register, getFieldState } = useFormContext<T>();
  const formState = useFormState<T>({ name }); // subscribes to this field only
  const message = getFieldState(name, formState).error?.message;

  return (
    <div>
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type={type}
        aria-invalid={!!message}
        aria-describedby={message ? `${id}-error` : undefined}
        {...register(name)}
      />
      {message && <p id={`${id}-error`} role="alert">{message}</p>}
    </div>
  );
}
```

```tsx
// components/form/formError.tsx
"use client";
import { useFormState } from "react-hook-form";

export function FormError() {
  const { errors } = useFormState();
  const message = errors.root?.server?.message;
  return message ? <p role="alert">{message}</p> : null;
}
```

```tsx
// components/form/submitButton.tsx
"use client";
import { useFormState } from "react-hook-form";

export function SubmitButton({ children }: { children: React.ReactNode }) {
  const { isSubmitting } = useFormState();
  return (
    <button
      type="submit"
      disabled={isSubmitting}
      // The second click of a double click must not submit the next step too.
      onClick={(e) => { if (e.detail > 1) e.preventDefault(); }}
    >
      {isSubmitting ? "Saving…" : children}
    </button>
  );
}
```

## Schema

One schema covers the whole form. Steps are built from its parts.

```ts
// features/items/schema.ts
import * as z from "zod";
import type { ItemCreate } from "./types";

const detailsSchema = z.object({
  title: z.string().trim().min(3, "Use at least 3 characters").max(80, "Use 80 characters or fewer"),
});
const statusSchema = z.object({
  status: z.enum(["open", "claimed", "closed"], "Choose a status"),
});

// One schema for the whole form. `satisfies` fails to compile if the API contract changes.
export const itemCreateSchema = z.object({
  ...detailsSchema.shape,
  ...statusSchema.shape,
}) satisfies z.ZodType<ItemCreate>;

export type ItemCreateInput = z.infer<typeof itemCreateSchema>;
export const itemCreateFields = itemCreateSchema.keyof().options;

// Each step takes its fields from its own schema, so a renamed field cannot be missed.
export const itemSteps = [
  { title: "Details", fields: detailsSchema.keyof().options },
  { title: "Status", fields: statusSchema.keyof().options },
] satisfies { title: string; fields: (keyof ItemCreateInput)[] }[];

export const firstStepWith = (names: string[]) =>
  itemSteps.findIndex((step) => step.fields.some((field) => names.includes(field)));
```

A one-step form needs only the schema, its type and the field list.

## One-step form

```tsx
// features/items/components/newItemForm.tsx
"use client";
import { zodResolver } from "@hookform/resolvers/zod";
import { FormProvider, useForm } from "react-hook-form";
import { FormError } from "@/components/form/formError";
import { SubmitButton } from "@/components/form/submitButton";
import { TextField } from "@/components/form/textField";
import { applyServerErrors } from "@/lib/forms/applyServerErrors";
import { useCreateItem } from "../api/hooks/useCreateItem";
import { itemCreateFields, itemCreateSchema, type ItemCreateInput } from "../schema";

export function NewItemForm() {
  const createItem = useCreateItem();
  const form = useForm<ItemCreateInput>({
    resolver: zodResolver(itemCreateSchema),
    defaultValues: { title: "", status: "open" },
  });

  const onSubmit = async (values: ItemCreateInput) => {
    try {
      await createItem.mutateAsync(values); // awaited, so isSubmitting covers the request
      form.reset();
    } catch (error) {
      applyServerErrors(error, itemCreateFields, form.setError);
    }
  };

  return (
    <FormProvider {...form}>
      <form noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <TextField<ItemCreateInput> name="title" label="Title" />
        <FormError />
        <SubmitButton>Create item</SubmitButton>
      </form>
    </FormProvider>
  );
}
```

## Multi-step form

```text
features/items/components/newItemWizard/
├── newItemWizard.tsx    # useForm, FormProvider, navigation, submit
├── detailsStep.tsx      # fields only
└── statusStep.tsx
```

Each step only renders fields:

```tsx
// detailsStep.tsx
import { TextField } from "@/components/form/textField";
import type { ItemCreateInput } from "../../schema";

export const DetailsStep = () => <TextField<ItemCreateInput> name="title" label="Title" />;
```

```tsx
// statusStep.tsx
import { useFormContext } from "react-hook-form";
import type { ItemCreateInput } from "../../schema";
import { STATUSES } from "../../searchParams";

export function StatusStep() {
  const { register } = useFormContext<ItemCreateInput>();
  return (
    <fieldset>
      <legend>Status</legend>
      {STATUSES.map((status) => (
        <label key={status}>
          <input type="radio" value={status} {...register("status")} /> {status}
        </label>
      ))}
    </fieldset>
  );
}
```

The step number is in the URL. The answers stay in the form's memory:

```ts
// lib/hooks/useFormStep.ts
"use client";
import { parseAsIndex, useQueryState } from "nuqs";
import { useState } from "react";

const stepParser = parseAsIndex.withDefault(0).withOptions({ history: "push" }); // ?step=2 is index 1

// The URL holds the step, so browser Back works. `furthest` stops a link or a
// refresh from opening a step whose earlier answers are no longer in memory.
export function useFormStep(count: number) {
  const [urlStep, setUrlStep] = useQueryState("step", stepParser);
  const [furthest, setFurthest] = useState(0);
  const step = Math.min(Math.max(urlStep, 0), furthest, count - 1);

  return {
    step,
    isLast: step === count - 1,
    goTo: (index: number) => {
      setFurthest((current) => Math.max(current, index));
      return setUrlStep(index);
    },
    restart: () => {
      setFurthest(0);
      return setUrlStep(null, { history: "replace" });
    },
  };
}
```

```tsx
// newItemWizard.tsx
"use client";
import { zodResolver } from "@hookform/resolvers/zod";
import { useRef } from "react";
import { FormProvider, useForm } from "react-hook-form";
import { FormError } from "@/components/form/formError";
import { SubmitButton } from "@/components/form/submitButton";
import { applyServerErrors } from "@/lib/forms/applyServerErrors";
import { useFormStep } from "@/lib/hooks/useFormStep";
import { useCreateItem } from "../../api/hooks/useCreateItem";
import {
  firstStepWith, itemCreateFields, itemCreateSchema, itemSteps, type ItemCreateInput,
} from "../../schema";
import { DetailsStep } from "./detailsStep";
import { StatusStep } from "./statusStep";

const stepComponents = [DetailsStep, StatusStep]; // same order as itemSteps

export function NewItemWizard() {
  const createItem = useCreateItem();
  const { step, isLast, goTo, restart } = useFormStep(itemSteps.length);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const form = useForm<ItemCreateInput>({
    resolver: zodResolver(itemCreateSchema), // the whole form, not one step
    defaultValues: { title: "", status: "open" },
    mode: "onTouched",
  });

  const showStep = (index: number) => {
    goTo(index);
    headingRef.current?.focus(); // tells keyboard and screen reader users the step changed
  };

  const showFirstError = (names: string[]) => {
    const index = firstStepWith(names);
    if (index !== -1 && index !== step) showStep(index);
  };

  const next = async () => {
    const valid = await form.trigger(itemSteps[step].fields, { shouldFocus: true, shouldTouch: true });
    if (valid) showStep(step + 1);
  };

  const save = async (values: ItemCreateInput) => {
    try {
      await createItem.mutateAsync(values);
      form.reset();
      restart();
    } catch (error) {
      showFirstError(applyServerErrors(error, itemCreateFields, form.setError));
    }
  };

  const StepFields = stepComponents[step];

  return (
    <FormProvider {...form}>
      <form
        noValidate
        onSubmit={(event) => {
          if (isLast) {
            return form.handleSubmit(save, (errors) => showFirstError(Object.keys(errors)))(event);
          }
          event.preventDefault(); // Enter or Next moves on; only the last step submits
          return next();
        }}
      >
        <h2 ref={headingRef} tabIndex={-1}>
          Step {step + 1} of {itemSteps.length}: {itemSteps[step].title}
        </h2>
        <StepFields />
        <FormError />
        {step > 0 && <button type="button" onClick={() => showStep(step - 1)}>Back</button>}
        <SubmitButton>{isLast ? "Create item" : "Next"}</SubmitButton>
      </form>
    </FormProvider>
  );
}
```

Render it inside Suspense, because it reads the URL.

Why it is built this way:

- **Next validates one step.** `trigger(fields)` shows errors only for the fields named. It returns a promise, so await it. `shouldTouch` with `mode: "onTouched"` clears an error while the user types.
- **Submit validates everything.** `handleSubmit` checks the full schema. An error on an earlier step, from Zod or the API, takes the user back to that step.
- **Earlier answers survive.** Values stay when a step unmounts because `shouldUnregister` is `false` by default. Never set it to `true` here.
- **Every step's main button is `type="submit"`.** Enter then works on each step, and only the last one sends data.
- **A refresh restarts at step 1.** Answers live in memory. If the ticket needs a saved draft, store named fields in `sessionStorage`, version the format, and never store passwords, tokens or payment data.

## Rules

**Context**

- One `FormProvider` per form, with every method: `<FormProvider {...form}>`. Never nest one inside another: inner fields go missing from the outer form. Place two forms side by side.
- `useFormContext` returns `null` outside a provider. Do not call it in a component that is also used without a form.
- Always pass the form type: `useFormContext<ItemCreateInput>()`.

**Rendering**

- Do not read `formState` in the component that calls `useForm`. Each change would re-render every step and field. Read it in small components with `useFormState`.
- Show a live value with `useWatch`. Read a value in an event with `getValues`. Do not use `watch()`: React Compiler skips any component that calls it, and lint warns.
- When the submit handler uses a ref, call `handleSubmit` inside the event, as shown. Lint rejects it during render.

**Values**

- Give every field a default, using `""` and not `undefined`.
- Use `register` for native inputs. Use `useController` for components without a native input, such as a Base UI select or date picker.
- Use `useFieldArray` for repeating rows, with `field.id` as the key, never the index.
- Never copy form values into `useState`, Context or a store.
- Edit form: render it once the record has loaded, pass the record as `defaultValues`, and set `key={record.id}`. Use the `values` option only when the form must follow new server data, with `resetOptions: { keepDirtyValues: true }` so a refetch does not erase typing.
- When the schema converts types, use `useForm<z.input<typeof schema>, unknown, z.output<typeof schema>>`.

**Validation and submit**

- The API validates again. Client validation is for quick feedback.
- A rule across fields goes on the full schema with `.refine(..., { path: ["to"] })`. Zod skips it while any field, even on a later step, has the wrong type or an unchosen enum value. If a step must enforce it before Next, give later fields valid defaults or check it in that step too.
- In forms, `await mutateAsync` inside `try/catch`, so `isSubmitting` lasts for the whole request. Outside forms, use `mutate`.
- Put API errors on their fields, and everything else on `root.server`. Keep what the user typed.
- A disabled button does not guarantee one submission. For payments and other one-time actions, send an idempotency key created once per attempt.
- Run async checks such as "name taken" on blur. The answer at submit is final.
- Messages say how to fix the problem: "Use at least 3 characters", not "Invalid".

## Tests

Cover these for a multi-step form: Next with invalid input stays and shows the error; Back keeps answers; an API field error returns to the right step; a double click sends one request; opening `?step=2` directly shows step 1.

Test a field or step alone by rendering it inside a small `FormProvider` wrapper with `defaultValues`.
