import { Container } from './landingSection';

/** Facts about the product, not results. */
const FACTS = [
  { value: 3, title: 'AI interviewers', text: 'HR, a field expert and a manager' },
  { value: 4, title: 'kinds of question', text: 'Choice, written, case and code' },
  { value: 2, title: 'ways to answer', text: 'Speak with them, or type' },
  { value: 0, title: 'decisions by AI', text: 'A person on your team decides' },
];

export function FactsStrip() {
  return (
    <section aria-label="Verviq in numbers" className="border-b">
      <Container>
        <ul className="grid gap-x-6 gap-y-7 py-8 min-[24rem]:grid-cols-2 md:py-10 lg:grid-cols-4">
          {FACTS.map(({ value, title, text }) => (
            <li key={title} data-reveal className="flex items-center gap-3.5">
              <span className="text-[3.25rem] leading-none font-extrabold text-primary tabular-nums">
                <span className="sr-only">{value}</span>
                <span aria-hidden data-motion={value > 0 ? 'count' : undefined}>
                  {value}
                </span>
              </span>
              <span className="min-w-0 text-sm leading-snug text-muted-foreground">
                <strong className="block text-base leading-tight font-extrabold text-foreground">{title}</strong>
                {text}
              </span>
            </li>
          ))}
        </ul>
      </Container>
    </section>
  );
}
