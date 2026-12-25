import Link from 'next/link';

import { Button } from '@/components/ui/button';

import { InterviewPanelArt } from './interviewPanelArt';
import { Container, Lead, SectionTitle } from './landingSection';

export function ClosingSection() {
  return (
    <section aria-labelledby="closing-title" className="pb-14 md:pb-23">
      <Container>
        <div className="grid items-end gap-6 overflow-hidden rounded-xl bg-primary px-5 pt-10 text-primary-foreground md:px-14 md:pt-14 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:gap-12">
          <div className="flex flex-col items-start gap-5 lg:pb-14">
            <SectionTitle id="closing-title">Set up your first interview</SectionTitle>
            <Lead>
              Register your organisation and set a password from the link we email you. Nobody has to approve it.
            </Lead>
            <span data-magnetic className="inline-block">
              <Button
                variant="sun"
                nativeButton={false}
                render={<Link href="/register" />}
                className="focus-visible:outline-primary-foreground"
              >
                Register your organisation
              </Button>
            </span>
          </div>
          {/* The same picture as at the top of the page, so it is not described twice. */}
          <div aria-hidden>
            <InterviewPanelArt className="mx-auto block h-auto w-full max-w-110" />
          </div>
        </div>
      </Container>
    </section>
  );
}
