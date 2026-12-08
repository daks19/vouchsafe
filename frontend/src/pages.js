// Every page, once: the menu, the routes and Ctrl K search read this list. A new page is one line.
// mode: 'demo' | 'real' | 'both'. No component: the client workspace, which App renders itself.
import { ListChecks, Smartphone, Sun } from 'lucide-react';
import OwnerView from './pages/OwnerView';
import Today from './pages/Today';

export const PAGES = [
  { path: 'today', title: 'Today', group: 'Work', mode: 'both', icon: Sun, component: Today },
  { path: 'cases', title: 'Cases', group: 'Work', mode: 'both', icon: ListChecks },
  { path: 'owner', title: 'Owner view', group: 'Work', mode: 'both', icon: Smartphone, component: OwnerView },
];
