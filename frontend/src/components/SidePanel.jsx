import React, { useEffect, useRef } from 'react';
import { X } from 'lucide-react';

// A row's detail beside the list. The native dialog traps focus, closes on Escape and gives focus back.
export default function SidePanel({ title, onClose, children }) {
  const ref = useRef(null);
  useEffect(() => { if (!ref.current.open) ref.current.showModal(); }, []);
  return (
    <dialog ref={ref} onClose={onClose} aria-label={title} className="m-0 ml-auto h-dvh max-h-dvh w-[min(28rem,100vw)] overflow-y-auto p-4 shadow-xl backdrop:bg-black/30">
      <div className="mb-3 flex items-start justify-between gap-3">
        <h2 className="text-lg font-bold text-gray-900">{title}</h2>
        <button type="button" aria-label="Close" className="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-gray-400" onClick={() => ref.current.close()}><X aria-hidden="true" className="h-4 w-4" /></button>
      </div>
      {children}
    </dialog>
  );
}
