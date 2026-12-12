import React, { useEffect, useState } from 'react';
import { call, clientOnScreen } from '../../api';
import { useHash } from '../../pages/work/Today';

// The team member's role, when it is not the CA's own workspace (see Settings → Team).
const ROLE_NOTE = { assistant: 'Working as an assistant: the CA approves what goes out', owner: 'Owner view: read-only' };

// Which client's books, which month and which language messages go out in; one click to Settings to change.
export default function SessionLine({ inline = false, header = false }) {
  const hash = useHash();
  const [b, setB] = useState(null);
  const [role, setRole] = useState(null);
  const client = clientOnScreen();  // a case opened from Today switches client after the address changes
  useEffect(() => { call('/api/settings').then((d) => { setB(d.business); setRole(d.role); }).catch(() => setB(null)); }, [hash, client]);
  if (!b) return null;
  const period = b.period.replace(/^(\d\d)(\d{4})$/, '$1-$2');
  return (
    <a href="#settings" aria-label={`Open settings: ${b.trade_name}, period ${period}, messages in ${b.language}`}
       className={`no-print text-sm hover:underline ${header ? 'inline-flex min-h-10 shrink-0 flex-col justify-center whitespace-nowrap leading-tight text-[var(--paper)]' : inline ? 'inline-flex min-h-10 flex-wrap items-center gap-x-1 text-gray-700' : 'block border-b border-gray-200 bg-white px-6 py-1.5 text-gray-700'}`}>
      {header ? <><span className="text-xs opacity-80">{inline ? 'Period and language' : 'Books of'}</span><span className="font-semibold">{inline ? '' : `${b.trade_name} · `}{period} · {b.language}</span></>
        : <>{!inline && <><span className="font-semibold text-gray-900">{b.trade_name}</span> · </>}{period} · {b.language}</>}
      {ROLE_NOTE[role] && <span className="ml-2 rounded bg-amber-100 px-1.5 text-xs font-semibold text-amber-900">{ROLE_NOTE[role]}</span>}
    </a>
  );
}
