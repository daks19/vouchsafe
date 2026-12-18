import React from 'react';

// A page's own header: what this page is, one line of context, and its actions on the right.
export default function PageHeader({ title, sub, children }) {
  return (
    <div className="flex flex-wrap items-end gap-x-5 gap-y-3 border-b border-gray-200 pb-4">
      <div className="min-w-0">
        <h1 className="font-display text-[1.75rem] font-bold leading-tight tracking-tight text-gray-900 sm:text-4xl">{title}</h1>
        {sub && <p className="mt-1 max-w-3xl text-sm leading-relaxed text-gray-700 sm:text-base">{sub}</p>}
      </div>
      {children && <div className="ml-auto flex flex-wrap gap-2">{children}</div>}
    </div>
  );
}
