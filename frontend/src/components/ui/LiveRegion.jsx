import React from 'react';

// A polite announcer. Keep it mounted from the start: screen readers ignore a region that appears with text already in it.
export default function LiveRegion({ text }) {
  return <p role="status" aria-live="polite" className="sr-only">{text}</p>;
}
