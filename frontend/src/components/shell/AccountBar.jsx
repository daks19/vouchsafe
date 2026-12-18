import { FolderUp, LogOut, Plus, Users } from 'lucide-react';

// The client picker and account menu in the top bar of every real-mode screen (the cases workspace and the setup screens).
export const pill = 'inline-flex whitespace-nowrap items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50';

// the client on screen: in the side menu, over the client's own pages (in the header on a narrower screen)
export function ClientPick({ account, id = 'client-pick', className = 'w-auto max-w-[16rem]' }) {
  return (
    <>
      <label htmlFor={id} className="sr-only">Client</label>
      <select id={id} className={`form-input-base py-1.5 font-semibold text-gray-900 ${className}`} value={account.clientId}
              onChange={(e) => account.onSwitch(Number(e.target.value))}>
        {account.clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
    </>
  );
}

// the client's own actions (the picker itself is in the app's header)
export function ClientSwitcher({ account }) {
  if ((account.sample && !account.own) || !account.clients.length) return null;  // own: a local demo that takes the visitor's client
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm text-gray-600">
      <>  {/* the sample practice is fixed: no people to link, no files, no new clients */}
        {account.client?.ready && !account.sample && <button type="button" className={pill} onClick={account.onPeople}><Users className="w-4 h-4" />People</button>}
        {account.client?.kind === 'client' && <button type="button" className={pill} onClick={account.onFiles}><FolderUp className="w-4 h-4" />Files</button>}
        <button type="button" className={pill} onClick={account.onAddClient}><Plus className="w-4 h-4" />Add client</button>
        {!account.sample && <button type="button" className={pill} onClick={account.onAddSample}><Plus className="w-4 h-4" />Sample client</button>}
      </>
    </div>
  );
}

export function AccountMenu({ account }) {
  if (account.sample) return null;  // the banner already says the practice is fictional
  return (
    <span className="flex items-center gap-2 text-sm text-gray-600">
      <span className="hidden sm:inline">{account.me.name}</span>
      <button type="button" className={pill} onClick={account.onSignOut}><LogOut className="w-4 h-4" />Sign out</button>
    </span>
  );
}
