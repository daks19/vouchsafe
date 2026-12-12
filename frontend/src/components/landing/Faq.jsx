import React from 'react';
import { ChevronDown } from 'lucide-react';

const FAQ = [
  ['Does Vouchsafe file returns or move money?', 'No. It prepares the case, the message and the GSTR-3B figures. A person approves every message and files the return.'],
  ['Who does it message, and in which language?', 'The person who can answer: the shop staff who received the goods, or the supplier. Each gets the message in the language they chose, in text or voice, in any of 11 Indian languages.'],
  ['What does the CA approve?', 'The exact words that will be sent. The approval is tied to those words, so if one letter changes, it no longer counts.'],
  ['What happens to a bill nobody ordered?', 'The case goes to the CA with the evidence. Nothing is rejected on its own.'],
  ['Is this real data?', 'No. Every bill and business here is fictional, and the GST portal is simulated.'],
];

export default function Faq() {
  return (
    <section aria-labelledby="faq-h">
      <h2 id="faq-h" className="serif text-3xl font-bold">Questions</h2>
      <div className="mt-4 grid gap-3">
        {FAQ.map(([q, a]) => (
          <details key={q} className="faq">
            <summary className="flex min-h-11 cursor-pointer items-center justify-between gap-3 text-lg font-medium">{q}<ChevronDown className="faq-chev h-5 w-5 shrink-0" aria-hidden="true" /></summary>
            <p className="max-w-3xl pb-2 text-base leading-relaxed text-gray-700">{a}</p>
          </details>
        ))}
      </div>
    </section>
  );
}
