import React from 'react';
import { ResponsiveContainer, Sankey } from 'recharts';
import { money, plural } from '../../pages/shared';
import { flowLines } from './model';
import { moneyLead } from './MoneyFlow';

const FILL = { danger: 'var(--color-red-600)', warning: 'var(--color-amber-500)', success: 'var(--color-emerald-600)',
  info: 'var(--color-accent-500)', neutral: 'var(--color-gray-400)' };
const still = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// words of a long label on two lines, so it fits beside its box
const wrap = (text, max) => text.split(' ').reduce((out, w) => {
  if (out.length && `${out[out.length - 1]} ${w}`.length <= max) out[out.length - 1] += ` ${w}`; else out.push(w);
  return out;
}, []);

function Node({ x, y, width, height, index, payload, chars }) {
  const source = index === 0;
  const lines = source ? wrap(payload.name, 11) : [...wrap(payload.name, chars), money(payload.gst)];
  return (
    <g>
      <rect x={x} y={y} width={width} height={height} fill={source ? 'var(--color-gray-600)' : FILL[payload.tone]} rx={2} />
      <text x={source ? x - 6 : x + width + 6} y={y + height / 2} textAnchor={source ? 'end' : 'start'} className="fill-gray-900 text-[11px]">
        {lines.map((l, i) => <tspan key={l} x={source ? x - 6 : x + width + 6} dy={i === 0 ? `${0.35 - (lines.length - 1) * 0.55}em` : '1.1em'}
          fontWeight={!source && i === lines.length - 1 ? 700 : 400}>{l}</tspan>)}
      </text>
    </g>
  );
}

// The same money as a flow: the month's GST splitting into where each part goes.
export default function MoneyFlowCharts({ itc, month }) {
  const lines = flowLines(itc);
  if (!lines.length) return null;
  const narrow = window.innerWidth < 640;
  const root = `${month.split(' ')[0]}'s GST`;
  const data = { nodes: [{ name: root }, ...lines.map((l) => ({ name: l.label, gst: l.gst, tone: l.tone }))],
    links: lines.map((l, i) => ({ source: 0, target: i + 1, value: Number(l.gst) })) };
  // room for each box's words: up to four lines of them on a phone
  const height = Math.max(narrow ? 240 : 320, lines.length * (narrow ? 88 : 56));
  const lead = moneyLead(lines);
  return (
    <figure aria-label={`Where ${month}'s GST goes. ${lead}`} className="card p-4 sm:p-5">
      <h2 className="font-bold text-gray-900">Where {month}'s GST goes</h2>
      <figcaption className="mt-1 text-sm text-gray-700">{lead}</figcaption>
      <div className="mt-3" aria-hidden="true">
        <ResponsiveContainer width="100%" height={height}>
          <Sankey data={data} node={<Node chars={narrow ? 18 : 30} />} nodePadding={narrow ? 52 : 30} nodeWidth={10} iterations={0}
                  margin={{ left: narrow ? 64 : 90, right: narrow ? 128 : 220, top: 20, bottom: 20 }}
                  link={{ stroke: 'var(--color-gray-400)', strokeOpacity: 0.35 }} isAnimationActive={!still()} />
        </ResponsiveContainer>
      </div>
      <ul className="sr-only">
        {lines.map((l) => <li key={l.kind}>{l.label}: {money(l.gst)}, {plural(l.bills, 'bill')}. {l.why}</li>)}
      </ul>
    </figure>
  );
}
