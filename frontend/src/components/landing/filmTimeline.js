// The landing film's one timeline, scrubbed by the scroll over the five phases (FilmStage.jsx). One bill stays on screen
// the whole way: it only moves, scales (0.8 to 1.1) and tilts a little. Every other piece enters by moving in and leaves by
// receding while the next arrives, so nothing is ever cut or swapped. Returns a function that undoes everything.
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { rupees } from '../case/caseWords';

// where one element's centre is, relative to another's (to send the message into the phone, the bill into its row)
const offset = (from, to) => {
  const a = from.getBoundingClientRect(), b = to.getBoundingClientRect();
  return { x: b.left + b.width / 2 - (a.left + a.width / 2), y: b.top + b.height / 2 - (a.top + a.height / 2) };
};

export default function filmTimeline(root) {
  const sec = root.querySelector('#film');
  if (!sec?.querySelector('[data-bill]')) return () => {};  // no drawn film (a placeholder clip plays instead)
  const $ = (s) => sec.querySelector(s);
  const bill = $('[data-bill]'), piece = (n) => $(`.film-canvas > [data-piece="${n}"]`);
  const [record, link, count, message, approval, answer, decide, table] =
    ['record', 'link', 'count', 'message', 'approval', 'answer', 'decide', 'table'].map(piece);
  const guard = $('.film-canvas [data-piece="guard"]'), hold = $('[data-piece="hold"]'), approved = $('[data-piece="approved"]');
  const countText = count.querySelector('[data-count]'), total = Number(countText.dataset.count);
  const phone = sec.dataset.kind === 'W1';
  // measured before any tween moves anything: where the words meet the phone, and where the bill lands on its row
  const toPhone = offset(message, answer.querySelector('.screen') ?? answer);
  const land = offset(bill, table.querySelector('[data-mine]') ?? table);

  const ctx = gsap.context(() => {
    // the hero's bill gives way as the film's bill takes over: never two bills in view
    const hero = root.querySelector('#top figure');
    if (hero) gsap.fromTo(hero, { opacity: 1 }, { opacity: 0, ease: 'none', scrollTrigger: { trigger: sec, start: 'top 85%', end: 'top 30%', scrub: 0.6 } });

    const tl = gsap.timeline({ defaults: { ease: 'none' }, scrollTrigger: { trigger: sec, start: 'top top+=61', end: 'bottom bottom', scrub: 0.6 } });
    const into = (el, from, at, d = 0.3) => tl.fromTo(el, { autoAlpha: 0, ...from }, { autoAlpha: 1, x: 0, y: 0, scale: 1, duration: d }, at);
    const away = (el, at, d = 0.3) => tl.to(el, { autoAlpha: 0, scale: 0.92, duration: d }, at);
    const shown = { v: 0 };

    // 1. find: the portal's record slides out from the bill, a line joins them, the figure counts up
    tl.fromTo(bill, { x: 0, y: 0, scale: 1, rotate: -2 }, { x: 0, y: 0, scale: 1, rotate: -2, duration: 0.15 }, 0);
    into(record, { x: -120, scale: 0.9 }, 0.12);
    tl.fromTo(link, { autoAlpha: 1, scaleX: 0 }, { scaleX: 1, duration: 0.2 }, 0.38);
    into(count, { y: 30 }, 0.5, 0.2);
    tl.to(shown, { v: total, duration: 0.35, onUpdate: () => { countText.firstChild.nodeValue = rupees(Math.round(shown.v)); } }, 0.5);  // React's own text node, so React can still update it

    // 2. ask: the message grows out of the bill's figure; the guard rings the same figure in the words
    away(record, 0.85); away(link, 0.85, 0.2); away(count, 0.9);
    tl.to(bill, { x: -10, y: -20, scale: 0.9, rotate: -3, duration: 0.4 }, 0.88);
    into(message, { x: -230, y: 60, scale: 0.6 }, 0.92, 0.4);
    if (guard) tl.fromTo(guard, { outlineColor: 'rgba(55,103,105,0)', backgroundColor: 'rgba(224,234,233,0)' },
      { outlineColor: 'rgba(55,103,105,1)', backgroundColor: 'rgba(224,234,233,1)', duration: 0.25 }, 1.45);

    // 3. approve: a hold bar fills under the same words, the fingerprint shows, a small Approved mark lands on the words
    into(approval, { y: 40 }, 2.0, 0.25);
    tl.fromTo(hold, { scaleX: 0 }, { scaleX: 1, duration: 0.4 }, 2.25);
    tl.fromTo(approved, { autoAlpha: 0, scale: 1.8, rotate: -16 }, { autoAlpha: 1, scale: 1, rotate: -7, duration: 0.15 }, 2.68);
    tl.to(bill, { x: 0, y: 0, scale: 0.95, rotate: -1, duration: 0.5 }, 2.2);

    // 4. answer: the words go to the person asked and the answer comes back; then the CA's choices beside the bill
    away(approval, 2.9, 0.25);
    if (phone) {
      tl.to(message, { x: toPhone.x, y: toPhone.y, scale: 0.55, autoAlpha: 0, duration: 0.35 }, 2.95);
      into(answer, { x: 40, scale: 0.95 }, 3.05, 0.3);
    } else {
      away(message, 2.95);
      into(answer, { x: 60 }, 3.05, 0.3);
    }
    tl.to(bill, { x: 0, y: -30, scale: 0.9, rotate: -2, duration: 0.4 }, 3.1);
    into(decide, { y: 40 }, 3.45, 0.3);

    // 5. file: the rest recedes and the bill settles onto its own line of the return
    away(answer, 3.9); away(decide, 3.9);
    into(table, { y: 60 }, 4.0, 0.35);
    tl.to(bill, { x: land.x - 150, y: land.y - 70, scale: 0.8, rotate: 0, duration: 0.55 }, 4.25);
    tl.to({}, { duration: 0.2 }, 4.8);  // hold the last frame
  }, root);

  // a link straight to a phase: go there once the runway is measured
  const at = location.hash.slice(1);
  if (at && sec.querySelector(`article#${CSS.escape(at)}`)) { ScrollTrigger.refresh(); document.getElementById(at).scrollIntoView(); }

  return () => ctx.revert();
}
