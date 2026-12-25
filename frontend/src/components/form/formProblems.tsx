'use client';

import { CircleAlertIcon } from 'lucide-react';
import { useFormState } from 'react-hook-form';

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';

type Problem = { path: string; message: string };

/** Every message in the form's errors. A rule about a whole list is under `root`. */
function listProblems(errors: object, parent = ''): Problem[] {
  return Object.entries(errors).flatMap(([key, value]): Problem[] => {
    // The API's error for the whole form belongs to FormError.
    if (!value || typeof value !== 'object' || (!parent && key === 'root')) return [];
    const path = key === 'root' ? parent : [parent, key].filter(Boolean).join('.');
    if (typeof value.type === 'string') return value.message ? [{ path, message: value.message }] : [];
    return listProblems(value, path);
  });
}

type FormProblemsProps = {
  /** The name people see for a field, from its path such as `jobs.0.title`. */
  getLabel: (path: string) => string;
};

/** Beside the save button of a long form: everything that stops it, once someone has tried. */
export function FormProblems({ getLabel }: FormProblemsProps) {
  const { errors, submitCount } = useFormState();
  const problems = submitCount ? listProblems(errors) : [];
  if (!problems.length) return null;
  return (
    <Alert variant="destructive">
      <CircleAlertIcon aria-hidden />
      <AlertTitle>Fix this before you continue</AlertTitle>
      <AlertDescription>
        <ul className="list-disc pl-4">
          {problems.map(({ path, message }) => (
            <li key={path}>
              <strong>{getLabel(path)}:</strong> {message}
            </li>
          ))}
        </ul>
      </AlertDescription>
    </Alert>
  );
}
