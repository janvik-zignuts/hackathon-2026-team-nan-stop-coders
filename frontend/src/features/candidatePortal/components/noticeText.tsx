import type { Notice } from '../types';

export function NoticeText({ notice }: { notice: Notice }) {
  return (
    <div className="flex flex-col gap-3">
      <h3>{notice.title}</h3>
      {notice.sections.map((section) => (
        <div key={section.heading}>
          <strong>{section.heading}</strong>
          <ul className="list-disc pl-5">
            {section.items.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}
