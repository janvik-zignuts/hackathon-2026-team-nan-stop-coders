import { Logo } from '@/components/logo';

/** The full-page wait, such as while the session is checked. The logo's bars speak until the page is ready. */
export function BrandLoader({ message = 'Loading…' }: { message?: string }) {
  return (
    <main
      aria-busy
      className="flex min-h-dvh animate-in flex-col items-center justify-center gap-8 p-6 text-center duration-500 fade-in motion-reduce:animate-none"
    >
      <Logo isSpeaking className="text-[2.25rem] sm:text-[2.75rem]" />
      <div className="flex flex-col gap-2">
        <p className="text-xl font-extrabold text-balance sm:text-2xl sm:whitespace-nowrap">
          Fair interviews, with a reason for every score
        </p>
        <p className="text-balance text-muted-foreground">
          Three AI interviewers ask. You read the evidence and decide.
        </p>
      </div>
      {/* Not shown: the moving logo already says "wait". Screen readers still hear what for. */}
      <p role="status" className="sr-only">
        {message}
      </p>
    </main>
  );
}
