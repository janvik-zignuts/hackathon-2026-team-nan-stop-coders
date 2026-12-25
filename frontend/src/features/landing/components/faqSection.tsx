import { FaqList } from './faqList';
import { LandingSection, Lead, SectionTitle } from './landingSection';

export function FaqSection() {
  return (
    <LandingSection id="faq" labelledBy="faq-title">
      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)] lg:gap-18">
        {/* Follows the scroll beside the questions and stops at the last one. */}
        <div className="flex flex-col gap-4 lg:sticky lg:top-24">
          <SectionTitle id="faq-title">Questions before you start</SectionTitle>
          <Lead>Short answers about hiring decisions, candidates and credits.</Lead>
          <QuestionsArt />
        </div>
        <FaqList />
      </div>
    </LandingSection>
  );
}

/** A question and its answer, floating. Decoration. */
function QuestionsArt() {
  return (
    <svg aria-hidden viewBox="0 0 320 220" className="hidden w-full max-w-90 lg:block">
      <circle className="fill-muted" cx={160} cy={112} r={104} />
      <g className="motion-safe:animate-float">
        <path
          className="fill-primary"
          d="M44 30h116a20 20 0 0 1 20 20v54a20 20 0 0 1-20 20H92l-32 26v-26H44a20 20 0 0 1-20-20V50a20 20 0 0 1 20-20z"
        />
        <text className="fill-primary-foreground font-extrabold" x={102} y={101} textAnchor="middle" fontSize={68}>
          ?
        </text>
      </g>
      <g className="motion-safe:animate-float" style={{ animationDelay: '-1.5s' }}>
        <path
          className="fill-sun"
          d="M176 100h96a20 20 0 0 1 20 20v36a20 20 0 0 1-20 20h-12v24l-30-24h-54a20 20 0 0 1-20-20v-36a20 20 0 0 1 20-20z"
        />
        {[198, 224, 250].map((x, index) => (
          <circle
            key={x}
            className="fill-sun-foreground [transform-box:fill-box] motion-safe:animate-dot"
            style={{ animationDelay: `${index * -0.2}s` }}
            cx={x}
            cy={138}
            r={8}
          />
        ))}
      </g>
      <circle
        className="fill-coral motion-safe:animate-float"
        style={{ animationDelay: '-0.8s' }}
        cx={258}
        cy={46}
        r={16}
      />
    </svg>
  );
}
