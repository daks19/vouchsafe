import React, { useEffect, useState } from 'react';
import { call, clientOnScreen } from '../api';
import { useHash } from '../pages/Today';

// Which client's books, which month and which language messages go out in; one click to Settings to change.
export default function SessionLine() {
  const hash = useHash();
  const [b, setB] = useState(null);
  const client = clientOnScreen();  // a case opened from Today switches client after the address changes
  useEffect(() => { call('/api/settings').then((d) => setB(d.business)).catch(() => setB(null)); }, [hash, client]);
  if (!b) return null;
  const period = b.period.replace(/^(\d\d)(\d{4})$/, '$1-$2');
  return (
    <a href="#settings" aria-label={`Open settings: ${b.trade_name}, period ${period}, messages in ${b.language}`}
       className="no-print block border-b border-gray-200 bg-white px-6 py-1.5 text-sm text-gray-700 hover:underline">
      <span className="font-semibold text-gray-900">{b.trade_name}</span> · {period} · {b.language}
    </a>
  );
}
