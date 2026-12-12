import React, { useEffect, useRef } from 'react';

// The one big statement. Each word turns from muted to full colour as its line reaches the middle of the screen: colour only,
// nothing moves. Less motion: full colour at once.
const LINES = ['Vouchsafe prepares. A person approves and files.', 'It never files, and it never moves money.'];

export default function Tagline() {
  const root = useRef(null);
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) { root.current.dataset.still = ''; return undefined; }
    const io = new IntersectionObserver((entries) => entries.forEach((e) => { if (e.isIntersecting) { e.target.dataset.lit = ''; io.unobserve(e.target); } }),
                                        { rootMargin: '0px 0px -40% 0px' });
    root.current.querySelectorAll('[data-line]').forEach((l) => io.observe(l));
    return () => io.disconnect();
  }, []);
  return (
    <section ref={root} aria-label="In short" className="tagline">
      {LINES.map((text) => (
        <p key={text} data-line className="tagline-line serif">
          {text.split(' ').map((w, i) => <span key={i} style={{ transitionDelay: `${i * 40}ms` }}>{w} </span>)}
        </p>
      ))}
    </section>
  );
}
