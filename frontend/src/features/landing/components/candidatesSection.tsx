import { LandingSection, SectionTitle } from './landingSection';

const PROMISES = [
  { title: 'Told that it is AI', text: 'They see a clear notice and agree before anything starts.' },
  { title: 'Speak or type', text: 'If the microphone fails, they type and carry on.' },
  { title: 'Read along', text: 'Captions show every question on screen.' },
  { title: 'Reconnect', text: 'If the page closes, they can return to the same interview.' },
  { title: 'Practise first', text: 'Developers can try the code editor before the real test.' },
  { title: 'No account', text: 'The invite link is all they need.' },
];

export function CandidatesSection() {
  return (
    <LandingSection labelledBy="candidates-title">
      <div className="flex flex-col gap-8 rounded-xl bg-sun-soft px-5 py-7 md:p-14">
        <SectionTitle id="candidates-title" className="max-w-160">
          Candidates know what to expect
        </SectionTitle>
        <dl className="grid grid-cols-[repeat(auto-fit,minmax(min(280px,100%),1fr))] gap-x-12 gap-y-7">
          {PROMISES.map(({ title, text }) => (
            <div key={title} data-reveal>
              <dt className="text-xl font-extrabold">{title}</dt>
              <dd>{text}</dd>
            </div>
          ))}
        </dl>
      </div>
    </LandingSection>
  );
}
