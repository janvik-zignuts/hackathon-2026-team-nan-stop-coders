import Link from 'next/link';

import { Button } from '@/components/ui/button';

import { Container, Lead, SectionTitle } from './landingSection';

export function ClosingSection() {
  return (
    <section aria-labelledby="closing-title" className="bg-primary text-primary-foreground">
      <Container className="flex flex-col items-start gap-6 py-14 md:py-20">
        <SectionTitle id="closing-title" className="max-w-180">
          Set up your first interview
        </SectionTitle>
        <Lead>It takes about a minute to send your request. We review it before your first log in.</Lead>
        <Button
          variant="sun"
          nativeButton={false}
          render={<Link href="/register" />}
          className="focus-visible:outline-primary-foreground"
        >
          Register your organisation
        </Button>
      </Container>
    </section>
  );
}
