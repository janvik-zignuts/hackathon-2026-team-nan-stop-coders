import { KeyValueList } from '@/components/keyValueList';

import { describeExperience, EMPLOYMENT_LABELS } from '../../display';
import type { SavedPositionDetail } from '../../types';

type OpeningDetailsProps = {
  opening: Pick<
    SavedPositionDetail,
    | 'description'
    | 'industry'
    | 'requirements'
    | 'department'
    | 'employment_type'
    | 'experience_min'
    | 'experience_max'
    | 'openings'
  >;
};

/** The details of an opening, read only: they change on the Openings page. */
export function OpeningDetails({ opening }: OpeningDetailsProps) {
  const { description, industry, requirements, department, employment_type, experience_min, experience_max } = opening;
  return (
    <div className="flex flex-col gap-4">
      <KeyValueList
        items={[
          { label: 'Openings', value: opening.openings },
          { label: 'Domain', value: industry || 'Not set' },
          { label: 'Department', value: department || 'Not set' },
          { label: 'Employment type', value: employment_type ? EMPLOYMENT_LABELS[employment_type] : 'Not set' },
          { label: 'Experience', value: describeExperience(experience_min, experience_max) || 'Not set' },
        ]}
      />
      {/* A backend from before this field does not send it. */}
      {requirements?.length > 0 && (
        <div className="flex flex-col gap-1">
          <p className="font-bold">Must have</p>
          <ul className="list-disc pl-5">
            {requirements.map((text) => (
              <li key={text} className="wrap-anywhere">
                {text}
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="flex flex-col gap-1">
        <p className="font-bold">Job description</p>
        <p className="wrap-anywhere whitespace-pre-line">{description.trim() || 'Not written yet'}</p>
      </div>
    </div>
  );
}
