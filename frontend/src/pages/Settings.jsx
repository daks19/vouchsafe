import React, { useEffect, useState } from 'react';
import { clientOnScreen, getMode } from '../api';
import People from '../components/clients/People';
import Team from '../components/clients/Team';
import { Page, money, useData } from './shared';

const SCHEME = { regular_monthly: 'Monthly GSTR-3B', regular_qrmp: 'Quarterly (QRMP)' };
const PROVIDER = { gemini: 'Google Gemini (free tier)', groq: 'Groq (free tier)', claude: 'Anthropic Claude (paid)', lyzr: 'Lyzr Agent Studio' };

function Facts({ rows }) {
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
      {rows.map(([k, v]) => <React.Fragment key={k}><dt className="text-gray-600">{k}</dt><dd className="break-words text-gray-900">{v ?? '–'}</dd></React.Fragment>)}
    </dl>
  );
}

// The client's settings: business details, who is asked in which language, invites, and the AI in use.
export function Settings({ demo }) {
  const { data, error, failed, load } = useData('/api/settings');
  const [mode, setMode] = useState(null);
  useEffect(() => { if (!demo) getMode().then(setMode).catch(() => setMode(null)); }, [demo]);
  const b = data?.business;
  const ai = data?.ai;
  return (
    <Page title="Settings" sub={`This client's details, who Vouchsafe asks and in which language, and the AI in use.${demo ? ' Fictional client.' : ''}`} error={error} failed={failed} retry={load}>
      {data && (
        <div className="grid items-start gap-4 lg:grid-cols-2">
          <section className="card p-4" aria-labelledby="set-biz">
            <h2 id="set-biz" className="mb-2 font-bold text-gray-900">Business</h2>
            <Facts rows={[['Trade name', b.trade_name], ['Legal name', b.legal_name], ['GSTIN', <span className="font-mono">{b.gstin}</span>],
              ['State code', b.state_code], ['Return', SCHEME[b.scheme] ?? b.scheme], ['Month checked', `${b.period.slice(0, 2)}-${b.period.slice(2)}`],
              ['Last year turnover', money(b.turnover)], ['Owner\'s language', b.language]]} />
            <p className="mt-2 text-xs text-gray-600">From the client's profile, set when the client was added.</p>
          </section>
          <section className="card p-4" aria-labelledby="set-ai">
            <h2 id="set-ai" className="mb-2 font-bold text-gray-900">AI in use</h2>
            <Facts rows={[['Reads bills and replies with', ai.live ? (PROVIDER[ai.provider] ?? ai.provider ?? 'Not set') : 'No AI service: this server runs offline, on recorded replies'],
              ...(ai.model ? [['Model', ai.model]] : []), ['Paid key for real data', ai.paid ? 'Yes' : 'No']]} />
            <p className={`mt-2 rounded-lg p-2 text-xs ${ai.paid ? 'bg-emerald-50 text-emerald-800' : 'bg-amber-50 text-amber-900'}`}>
              A real client's bills and replies only go to an AI service on a paid key (PAID_LLM=yes): free tiers may use the data for training.
              {ai.paid ? ' This server has one.' : ' This server has none, so it uses fictional data only.'} The AI reads and translates; every figure comes from Vouchsafe's own rules.
            </p>
          </section>
          <section className="card p-4" aria-labelledby="set-people">
            <h2 id="set-people" className="mb-2 font-bold text-gray-900">People asked, and their language</h2>
            {data.people.length === 0 ? <p className="text-sm text-gray-700">Nobody yet: people are asked when a case opens.</p>
              : <Facts rows={data.people.map((p) => [p.who, p.language])} />}
          </section>
          {!demo && (
            <section className="card p-4" aria-labelledby="set-invite">
              <h2 id="set-invite" className="mb-2 font-bold text-gray-900">Invites</h2>
              <p className="text-sm text-gray-800">{mode?.signup_code
                ? 'Sign-up is invite-only: a new CA needs one of the invite codes set on the server (SIGNUP_CODES). Ask whoever runs the server for one.'
                : 'Sign-up is open on this server: no invite code is set. Set SIGNUP_CODES before it runs on a public address.'}</p>
            </section>
          )}
        </div>
      )}
      {data && (data.role === 'ca' || demo) && <Team sample={demo} />}
      {data && !demo && <People as="section" client={{ id: clientOnScreen(), name: b.trade_name }} />}
    </Page>
  );
}
