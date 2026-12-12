// The landing's scroll motion: smooth scrolling and the film (filmTimeline.js), played by the scroll. Loaded after first
// paint and only on a wide screen with motion allowed; a phone and anyone who asked for less motion keep the plain page
// (each phase's still). It only sets inline styles, so React's own DOM is never changed.
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import Lenis from 'lenis';
import filmTimeline from './filmTimeline';

export const WANTS_MOTION = '(min-width: 1024px) and (prefers-reduced-motion: no-preference)';

export default function start(root) {
  gsap.registerPlugin(ScrollTrigger);
  const lenis = new Lenis({ lerp: 0.09, anchors: true });
  lenis.on('scroll', ScrollTrigger.update);
  const tick = (t) => lenis.raf(t * 1000);
  gsap.ticker.add(tick);
  gsap.ticker.lagSmoothing(0);

  // the film follows the picked bill and its language: build it again when either changes
  let stop = filmTimeline(root), again = 0;
  const rebuild = () => {
    cancelAnimationFrame(again);
    again = requestAnimationFrame(() => { stop(); stop = filmTimeline(root); ScrollTrigger.refresh(); });
  };
  const changed = new MutationObserver(rebuild);
  changed.observe(root, { subtree: true, attributes: true, attributeFilter: ['data-kind', 'data-lang'] });

  // a phase's words change height when the bill changes: measure the runway again
  const watch = new ResizeObserver(() => ScrollTrigger.refresh());
  watch.observe(root.querySelector('main') ?? root);
  void document.fonts?.ready.then(() => ScrollTrigger.refresh());

  return () => {
    cancelAnimationFrame(again); changed.disconnect(); watch.disconnect(); stop();
    gsap.ticker.remove(tick); lenis.destroy();
  };
}
