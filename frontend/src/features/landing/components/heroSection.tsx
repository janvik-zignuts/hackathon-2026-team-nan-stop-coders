import Link from 'next/link';
import type { CSSProperties } from 'react';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import styles from './hero.module.css';
import { InterviewPanelArt } from './interviewPanelArt';
import { Container } from './landingSection';

const TITLE = 'Three AI interviewers ask. You decide who to hire.';
const PATH = ['Apply', 'Test', 'Interview', 'You decide'];

const vars = (values: Record<`--${string}`, string | number>) => values as CSSProperties;

export function HeroSection() {
  return (
    <section
      aria-labelledby="hero-title"
      className="relative isolate overflow-hidden bg-primary text-primary-foreground"
    >
      <span
        aria-hidden
        data-parallax
        className="absolute -top-60 -right-35 -z-10 size-130 rounded-full bg-primary-hover"
      />
      <Container className="grid items-end gap-9 pt-11 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)] lg:gap-12 lg:pt-20">
        <div className="flex flex-col items-start gap-6 lg:pb-18">
          <h1 id="hero-title" className="text-hero-sm md:text-hero">
            {TITLE.split(' ').map((word, index) => (
              <span key={`${index}-${word}`}>
                <span className={styles.word}>
                  <span style={vars({ '--order': index })}>{word}</span>
                </span>{' '}
              </span>
            ))}
          </h1>
          <p className={cn('text-lg/normal md:text-xl/normal', styles.rise)} style={vars({ '--delay': '0.35s' })}>
            Verviq runs the first interviews for hiring teams in any field. Share one link: candidates apply, take a
            test and speak with AI interviewers. You get a score with a reason for every mark.
          </p>
          <div className={cn('flex flex-wrap gap-3', styles.rise)} style={vars({ '--delay': '0.5s' })}>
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
            <Button
              variant="outline"
              nativeButton={false}
              // A plain link: Lenis scrolls to it.
              render={<a href="#how" />}
              className="text-foreground focus-visible:outline-primary-foreground"
            >
              See how it works
            </Button>
          </div>
          <HiringPath />
        </div>
        <InterviewPanelArt className="mx-auto h-auto w-full max-w-160" />
      </Container>
    </section>
  );
}

/** The whole product in four words. The line runs from the first to the last one when the page opens. */
function HiringPath() {
  return (
    <div className="relative mt-2 w-full max-w-120">
      {/* From the middle of the first column to the middle of the last one. */}
      <span aria-hidden className="absolute inset-x-[12.5%] top-3 h-1 rounded-full bg-primary-hover">
        <span className={cn('block h-full origin-left rounded-full bg-secondary', styles.line)} />
      </span>
      <ol aria-label="The way of a candidate" className="relative grid grid-cols-4">
        {PATH.map((label, index) => (
          <li key={label} className="flex flex-col items-center gap-2 text-center text-sm font-bold">
            <span
              aria-hidden
              className={cn(
                'flex size-7 items-center justify-center rounded-full font-extrabold',
                index === PATH.length - 1 ? 'bg-sun text-sun-foreground' : 'bg-secondary text-secondary-foreground',
                styles.stop,
              )}
              style={vars({ '--order': index })}
            >
              {index + 1}
            </span>
            {label}
          </li>
        ))}
      </ol>
    </div>
  );
}
