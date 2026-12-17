// Every page, once: the menu, the routes and Ctrl K search read this list. A new page is one line.
// mode: 'demo' | 'real' | 'both'. No component: the client workspace, which App renders itself.
import { AlertCircle, ArrowLeftRight, FileSpreadsheet, Route, Briefcase, CalendarDays, Camera, FileCheck2, Fingerprint, Gauge, ShieldCheck, Gavel, Inbox, Percent, Settings as Cog, ListChecks, MessageSquare, Smartphone, Sun, Truck, Users } from 'lucide-react';
import { lazy } from 'react';
import OwnerView from './pages/work/OwnerView';
import { Portfolio } from './pages/work/Portfolio';
import Today from './pages/work/Today';

const Ledger = lazyPage(() => import('./pages/client/Ledger'), 'Ledger');
const Bills = lazyPage(() => import('./pages/client/Bills'), 'Bills');
const Reconcile = lazyPage(() => import('./pages/client/Reconcile'), 'Reconcile');
const Missing = lazyPage(() => import('./pages/client/Missing'), 'Missing');
const Ims = lazyPage(() => import('./pages/client/Ims'), 'Ims');
const Suppliers = lazyPage(() => import('./pages/client/Suppliers'), 'Suppliers');
const ReturnPack = lazyPage(() => import('./pages/client/ReturnPack'), 'ReturnPack');
const Gstr3b = lazyPage(() => import('./pages/client/Gstr3b'), 'Gstr3b');
const Deadlines = lazyPage(() => import('./pages/client/Deadlines'), 'Deadlines');
const Notices = lazyPage(() => import('./pages/tools/Notices'), 'Notices');
const Eway = lazyPage(() => import('./pages/tools/Eway'), 'Eway');
const Tds = lazyPage(() => import('./pages/tools/Tds'), 'Tds');
const Conversations = lazyPage(() => import('./pages/records/Conversations'), 'Conversations');
const Impact = lazyPage(() => import('./pages/records/Impact'), 'Impact');
const Evidence = lazyPage(() => import('./pages/records/Evidence'), 'Evidence');
const Trace = lazyPage(() => import('./pages/records/Trace'), 'Trace');
const Audit = lazyPage(() => import('./pages/records/Audit'), 'Audit');
const Settings = lazyPage(() => import('./pages/Settings'), 'Settings');

// Pages past the CA's day load when first opened, so the landing page and Today start faster.
function lazyPage(load, name) { return lazy(() => load().then((m) => ({ default: m[name] }))); }

export const PAGES = [
  { path: 'today', title: 'Today', group: 'Work', mode: 'both', icon: Sun, component: Today },
  { path: 'cases', title: 'Cases', group: 'Work', mode: 'both', icon: ListChecks },
  { path: 'owner', title: 'Owner view', group: 'Work', mode: 'both', icon: Smartphone, component: OwnerView },
  { path: 'portfolio', title: 'Portfolio', group: 'Work', mode: 'both', icon: Briefcase, component: Portfolio },
  { path: 'bills', title: 'Bill inbox', group: 'Client', mode: 'both', icon: Camera, component: Bills },
  { path: 'ledger', title: 'Sales & purchases', group: 'Client', mode: 'both', icon: FileSpreadsheet, component: Ledger },
  { path: 'reconcile', title: 'Reconciliation', group: 'Client', mode: 'both', icon: ArrowLeftRight, component: Reconcile },
  { path: 'missing', title: 'Still missing', group: 'Client', mode: 'both', icon: AlertCircle, component: Missing },
  { path: 'ims', title: 'IMS board', group: 'Client', mode: 'both', icon: Inbox, component: Ims },
  { path: 'suppliers', title: 'Vendor chase', group: 'Client', mode: 'both', icon: Users, component: Suppliers },
  { path: 'return-pack', title: 'Return pack', group: 'Client', mode: 'both', icon: FileCheck2, component: ReturnPack },
  { path: 'gstr3b', title: 'GSTR-3B draft', group: 'Client', mode: 'both', icon: FileSpreadsheet, component: Gstr3b },
  { path: 'deadlines', title: 'Deadlines', group: 'Client', mode: 'both', icon: CalendarDays, component: Deadlines },
  { path: 'notices', title: '37A and notices', group: 'Tools', mode: 'both', icon: Gavel, component: Notices },
  { path: 'eway', title: 'E-way bill', group: 'Tools', mode: 'both', icon: Truck, component: Eway },
  { path: 'tds', title: 'TDS', group: 'Tools', mode: 'both', icon: Percent, component: Tds },
  { path: 'conversations', title: 'Conversations', group: 'Records', mode: 'both', icon: MessageSquare, component: Conversations },
  { path: 'impact', title: 'Impact', group: 'Records', mode: 'both', icon: Gauge, component: Impact },
  { path: 'evidence', title: 'Evidence', group: 'Records', mode: 'both', icon: ShieldCheck, component: Evidence },
  { path: 'trace', title: 'Trace a bill', group: 'Records', mode: 'both', icon: Route, component: Trace },
  { path: 'audit', title: 'Audit trail', group: 'Records', mode: 'both', icon: Fingerprint, component: Audit },
  { path: 'settings', title: 'Settings', group: 'Admin', mode: 'both', icon: Cog, component: Settings },
];
