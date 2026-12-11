import { FolderUp, LogOut, Plus, Users } from 'lucide-react';

// The client picker and account menu in the top bar of every real-mode screen (the cases workspace and the setup screens).
export const pill = 'inline-flex whitespace-nowrap items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50';

export function ClientSwitcher({ account }) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm text-gray-600 sm:border-l sm:border-gray-200 sm:pl-4">
      <label htmlFor="client-pick" className="sr-only">Client</label>
      <select id="client-pick" className="form-input-base w-auto max-w-full py-1.5 font-semibold text-gray-900" value={account.clientId}
              onChange={(e) => account.onSwitch(Number(e.target.value))}>
        {account.clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
      {!account.sample && <>  {/* the sample practice is fixed: no people to link, no files, no new clients */}
        {account.client?.ready && <button type="button" className={pill} onClick={account.onPeople}><Users className="w-4 h-4" />People</button>}
        {account.client?.kind === 'client' && <button type="button" className={pill} onClick={account.onFiles}><FolderUp className="w-4 h-4" />Files</button>}
        <button type="button" className={pill} onClick={account.onAddClient}><Plus className="w-4 h-4" />Add client</button>
        <button type="button" className={pill} onClick={account.onAddSample}><Plus className="w-4 h-4" />Sample client</button>
      </>}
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
