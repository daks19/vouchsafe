import React from 'react';

// A page's own header: what this page is, one line of context, and its actions on the right.
export default function PageHeader({ title, sub, children }) {
  return (
    <div className="flex flex-wrap items-end gap-3 pb-1">
      <div className="min-w-0">
        <h1 className="text-4xl font-bold leading-tight tracking-tight text-gray-900">{title}</h1>
        {sub && <p className="mt-1 text-base text-gray-600">{sub}</p>}
      </div>
      {children && <div className="ml-auto flex flex-wrap gap-2">{children}</div>}
    </div>
  );
}
