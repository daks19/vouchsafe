import React from 'react';

// A page's own header: what this page is, one line of context, and its actions on the right.
export default function PageHeader({ title, sub, children }) {
  return (
    <div className="flex flex-wrap items-end gap-3 border-b border-line pb-4">
      <div className="min-w-0">
        <h2 className="font-book text-2xl font-semibold text-ink">{title}</h2>
        {sub && <p className="mt-0.5 text-sm text-ink-muted">{sub}</p>}
      </div>
      {children && <div className="ml-auto flex flex-wrap gap-2">{children}</div>}
    </div>
  );
}
