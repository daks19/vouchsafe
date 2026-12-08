import React from 'react';

// A page's own header: what this page is, one line of context, and its actions on the right.
export default function PageHeader({ title, sub, children }) {
  return (
    <div className="flex flex-wrap items-end gap-3 border-b border-gray-200 pb-3">
      <div className="min-w-0">
        <h2 className="font-display text-2xl font-bold text-gray-900">{title}</h2>
        {sub && <p className="mt-0.5 text-sm text-gray-600">{sub}</p>}
      </div>
      {children && <div className="ml-auto flex flex-wrap gap-2">{children}</div>}
    </div>
  );
}
