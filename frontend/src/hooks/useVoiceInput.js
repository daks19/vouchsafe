import { useCallback, useEffect, useRef, useState } from 'react';
import { transcribe } from '../api';

const engine = () => window.SpeechRecognition || window.webkitSpeechRecognition;
const canRecord = () => !!window.MediaRecorder && !!navigator.mediaDevices?.getUserMedia;
const errors = {
  'not-allowed': 'Microphone blocked. Allow it or type instead.',
  'no-speech': "Didn't hear anything. Try again.",
  network: 'Speech service unavailable. Type instead.',
};

// Dictation only: never submits the transcript. Cancel invalidates pending permission/STT work.
export default function useVoiceInput({ lang, onText }) {
  const [phase, setPhase] = useState('idle');
  const [note, setNote] = useState('');
  const control = useRef(null), generation = useRef(0);
  const cancel = useCallback(() => {
    generation.current++;
    control.current?.abort();
    control.current = null;
    setPhase('idle');
  }, []);
  useEffect(() => () => { generation.current++; control.current?.abort(); }, []);
  const toggle = () => {
    if (phase === 'listening') { control.current?.stop(); return; }
    if (phase !== 'idle') { cancel(); return; }
    const id = ++generation.current;
    const valid = () => id === generation.current;
    const finish = (message = '') => {
      if (!valid()) return;
      control.current = null; setPhase('idle'); setNote(message);
    };
    const record = async () => {
      setPhase('permission');
      let stream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (!valid()) { stream.getTracks().forEach(t => t.stop()); return; }
        const rec = new MediaRecorder(stream), chunks = [];
        const cleanup = () => { clearTimeout(timer); stream.getTracks().forEach(t => t.stop()); };
        const stop = () => { if (rec.state === 'recording') rec.stop(); };
        const timer = setTimeout(stop, 12000);
        control.current = { stop, abort: () => { rec.onstop = rec.ondataavailable = rec.onerror = null; stop(); cleanup(); } };
        rec.ondataavailable = e => chunks.push(e.data);
        rec.onerror = () => { cleanup(); finish('Recording failed. Type instead.'); };
        rec.onstop = async () => {
          cleanup();
          if (!valid()) return;
          setPhase('transcribing');
          try {
            const { text } = await transcribe(new Blob(chunks, { type: rec.mimeType || 'audio/webm' }));
            if (!valid()) return;
            if (text) onText(text.slice(0, 500));
            finish(text ? 'Review the transcript before sending.' : "Didn't catch that. Try again.");
          } catch (e) { finish(e.message); }
        };
        rec.start(); setPhase('listening');
      } catch { stream?.getTracks().forEach(t => t.stop()); finish(errors['not-allowed']); }
    };
    setNote('');
    if (!engine()) { if (canRecord()) record(); else finish('Voice typing unavailable.'); return; }
    const r = new (engine())();
    let got = false, fallback = false, failed = false;
    r.lang = lang || 'en-IN';
    r.interimResults = true;
    r.onresult = e => {
      if (!valid()) return;
      got = true; onText(Array.from(e.results).map(x => x[0].transcript).join(' ').trim().slice(0, 500));
    };
    r.onerror = e => {
      if (!valid()) return;
      failed = true;
      if (!got && ['network', 'service-not-allowed'].includes(e.error) && canRecord()) {
        fallback = true; record();
      } else finish(errors[e.error] || 'Voice typing stopped. Type instead.');
    };
    r.onend = () => { if (!fallback && !failed) finish(got ? 'Review the transcript before sending.' : "Didn't catch that. Try again."); };
    control.current = r;
    try { r.start(); setPhase('listening'); } catch { finish('Voice typing unavailable. Type instead.'); }
  };
  return { phase, note, toggle, cancel, available: typeof window !== 'undefined' && Boolean(engine() || canRecord()) };
}
