'use client';

import { useState } from 'react';

import { FAQS } from '../content';
import { FaqItem } from './faqItem';

const FIRST = FAQS[0].question;

/** The questions, with one open at a time. Not the native `name` attribute: that closes the last one without easing. */
export function FaqList() {
  const [openQuestion, setOpenQuestion] = useState<string | null>(FIRST);

  const handleOpenChange = (question: string, isOpen: boolean) =>
    setOpenQuestion((current) => {
      if (isOpen) return question;
      // An item reports that it has closed after another one opened. That must not close the new one.
      return current === question ? null : current;
    });

  return (
    <div className="flex flex-col gap-3">
      {FAQS.map(({ question, answer }) => (
        <FaqItem
          key={question}
          question={question}
          answer={answer}
          defaultOpen={question === FIRST}
          isOpen={question === openQuestion}
          onOpenChange={(isOpen) => handleOpenChange(question, isOpen)}
        />
      ))}
    </div>
  );
}
