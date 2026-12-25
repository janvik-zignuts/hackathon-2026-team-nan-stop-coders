import { FIELD_EXAMPLES, FIELDS } from '../content';
import { FieldArt } from './fieldArt';
import { LandingSection, Lead, SectionTitle } from './landingSection';

export function FieldsSection() {
  return (
    <LandingSection id="fields" labelledBy="fields-title">
      <div className="flex flex-col gap-8 md:gap-12">
        <div className="mx-auto flex max-w-180 flex-col gap-3 text-center">
          <SectionTitle id="fields-title">One platform for every field you hire in</SectionTitle>
          <Lead>
            The questions come from your job description, so Verviq works far beyond IT. Here are nine examples.
          </Lead>
        </div>
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 lg:gap-5">
          {FIELDS.map(({ id, name }) => {
            const { jobs, test } = FIELD_EXAMPLES[id];
            return (
              // Two elements: GSAP moves the outer one, and the pointer the inner one.
              <li key={id} data-reveal className="flex">
                <div className="flex w-full items-center gap-4 rounded-xl border bg-background p-4 transition-[translate,border-color] duration-300 hover:-translate-y-1 hover:border-primary motion-reduce:transition-none md:gap-5 md:p-5">
                  <span className="flex size-22 shrink-0 items-center justify-center rounded-lg bg-muted">
                    <FieldArt field={id} className="size-16" />
                  </span>
                  <div className="flex min-w-0 flex-col gap-1">
                    <h3 className="text-lg leading-tight">{name}</h3>
                    <p className="text-sm">{jobs}</p>
                    <p className="text-sm text-muted-foreground">
                      <strong>Test idea:</strong> {test}
                    </p>
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      </div>
    </LandingSection>
  );
}
