import React, { useEffect, useRef, useState } from 'react';
import { ArrowRight, BadgeCheck, Mic, ScanLine } from 'lucide-react';
import { getMode, signIn, signUp } from '../../api';
import { splitHash } from '../../route';

// the sample demo (offline, fictional data): on your own machine, the local one at the demo's default port, so you
// try this code, not the public demo's (main); run the product (--real) on another port then
const LOCAL = ['localhost', '127.0.0.1'].includes(window.location.hostname);
const DEMO_URL = LOCAL ? `http://${window.location.hostname}:8000/#demo` : 'https://vouchsafe-demo.onrender.com';
const POINTS = [
  [ScanLine, 'Bills checked against GSTR-2B', 'Bill photos and your purchase register are matched to the portal by tested rules. The AI reads; it never works out a number.'],
  [Mic, 'Asks the right person, in their language', 'Shop staff and suppliers get a voice note in their own language and simply answer out loud.'],
  [BadgeCheck, 'You decide, it never files', 'Every message waits for approval, every case comes to you with the evidence, and nothing is filed or paid.'],
];

// The landing page for visitors who aren't signed in, with sign-in and sign-up (real mode only).
export default function SignIn({ onDone, demo = false }) {
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({ email: '', name: '', password: '', code: '' });
  const [needCode, setNeedCode] = useState(false);
  const [demoLogin, setDemoLogin] = useState(null);  // the public demo: its shared login, shown on purpose
  const [signupOpen, setSignupOpen] = useState(!demo);
  const [ready, setReady] = useState(false);  // the account exists; the team switches the practice on
  useEffect(() => {
    getMode().then((m) => {
      setNeedCode(Boolean(m.signup_code));
      setDemoLogin(m.demo_login ?? null);
      setSignupOpen(!m.sample || Boolean(m.signup_open));
    }).catch(() => {});
  }, []);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const auto = useRef(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const go = async (email, password, create = creating) => {
    setBusy(true);
    setError(null);
    try {
      const r = await (create ? signUp(email, form.name, password, form.code) : signIn(email, password));
      if (r?.ready) { setReady(true); return; }
      onDone();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  const submit = (e) => { e.preventDefault(); go(form.email, form.password); };
  // the shared demo login in one click; an offline server takes any password
  const useDemo = () => { setCreating(false); setForm({ ...form, email: demoLogin.email, password: demoLogin.password || 'demo' }); go(demoLogin.email, demoLogin.password || 'demo', false); };

  useEffect(() => {  // links that explicitly enter the sample workspace use the shared demo login
    if (demo && demoLogin && !auto.current && ['demo', 'quick'].includes(splitHash(window.location.hash).path)) {
      auto.current = true;
      useDemo();
    }
  }, [demoLogin]);  // eslint-disable-line react-hooks/exhaustive-deps

  const field = (k, label, type, autoComplete) => (
    <label className="block text-sm font-semibold text-gray-700">
      {label}
      <input className="form-input-base mt-1 w-full" type={type} required value={form[k]} onChange={set(k)}
             autoComplete={autoComplete} minLength={k === 'password' && creating ? 8 : undefined} />
    </label>
  );

  return (
    <main className="min-h-screen grid place-items-center px-4 py-10">
      <div className="grid w-full max-w-5xl gap-10 min-[900px]:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] items-center">
        <section className="space-y-6 animate-fade-in-up">
          <p className="text-xs font-bold uppercase tracking-[0.15em] text-accent-700">GST input credit, checked before it is lost</p>
          <p className="text-3xl font-display font-bold text-gray-900 leading-tight">
            When a client's bills and the GST portal disagree, Vouchsafe asks the right person and brings you the answer.
          </p>
          <ul className="space-y-4">
            {POINTS.map(([Icon, title, text], i) => (
              <li key={title} className="flex gap-3 opacity-0 animate-fade-in-up motion-reduce:opacity-100" style={{ animationDelay: `${120 + i * 90}ms` }}>
                <span aria-hidden="true" className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-accent-100 text-accent-700"><Icon className="w-5 h-5" /></span>
                <span><span className="block font-semibold text-gray-900">{title}</span><span className="text-sm text-gray-600">{text}</span></span>
              </li>
            ))}
          </ul>
          {!demo && <a href={DEMO_URL} className="inline-flex items-center gap-1.5 text-sm font-semibold text-accent-700 underline">
            Try the demo with sample data, no account needed<ArrowRight className="w-4 h-4" />
          </a>}
        </section>
        <div className="card w-full max-w-sm p-6 space-y-5 justify-self-center opacity-0 animate-fade-in-up motion-reduce:opacity-100" style={{ animationDelay: '80ms' }}>
          <div className="flex items-center gap-2.5">
            <span aria-hidden="true" className="grid h-9 w-9 place-items-center rounded-lg bg-accent-600 font-display text-lg font-bold text-white">V</span>
            <span className="font-display text-lg font-bold text-gray-900">Vouchsafe <span className="font-medium text-gray-600">for CAs</span></span>
          </div>
          {ready ? (
            <>
              <h1 className="text-xl font-display font-bold text-gray-900">Your account is ready</h1>
              <p className="text-sm text-gray-700">Your account is ready. We'll set up your practice and send you the link.</p>
              <button type="button" className="min-h-8 text-sm font-semibold text-accent-700 underline"
                      onClick={() => { setReady(false); setCreating(false); }}>Back to sign in</button>
            </>
          ) : (<>
          {demoLogin && (
            <div className="space-y-2 rounded-lg border border-accent-900 bg-accent-50 p-3">
              <p className="text-sm font-semibold text-gray-900">Demo login</p>
              <p className="select-all text-sm text-gray-700">{demoLogin.email}</p>
              {demoLogin.password && <p className="select-all text-sm text-gray-700">{demoLogin.password}</p>}
              <button type="button" className="w-full rounded-lg border border-accent-900 px-3 py-2 text-sm font-semibold text-accent-900 hover:bg-accent-100"
                      disabled={busy} onClick={useDemo}>
                Use the demo login
              </button>
            </div>
          )}
          <h1 className="text-xl font-display font-bold text-gray-900">{creating ? 'Create your account' : 'Sign in to Vouchsafe'}</h1>
          <p className="text-sm text-gray-600">
            {creating ? 'Create your account. Your clients and their cases are visible only to you.'
              : 'Sign in to see your clients and what each case is waiting for.'}
          </p>
          <form className="space-y-4" onSubmit={submit}>
            {field('email', 'Email', 'email', 'email')}
            {creating && field('name', 'Your name', 'text', 'name')}
            {creating && needCode && field('code', 'Invite code', 'text', 'off')}
            {field('password', creating ? 'Password (at least 8 characters)' : 'Password', 'password',
                   creating ? 'new-password' : 'current-password')}
            {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
            <button type="submit" disabled={busy}
                    className="w-full rounded-lg bg-accent-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-accent-700 disabled:opacity-50">
              {busy ? 'Working…' : creating ? 'Create account' : 'Sign in'}
            </button>
          </form>
          {(signupOpen || creating) && (
            <p className="text-sm text-gray-600">
              {creating ? 'Already have an account? ' : 'New to Vouchsafe? '}
              <button type="button" className="min-h-8 font-semibold text-accent-700 underline" onClick={() => { setCreating(!creating); setError(null); }}>
                {creating ? 'Sign in' : 'Create an account'}
              </button>
            </p>
          )}
          </>)}
        </div>
      </div>
    </main>
  );
}
