import { useCallback, useEffect, useRef, useState } from 'react';
import { route } from '../api';

// The server speaks only its own guarded answer. Device fallback reads that exact transcript,
// using a matching language voice (never silently reading Tamil etc. with an English voice).
export default function useVoicePlayback() {
  const [playing, setPlaying] = useState(null);
  const [note, setNote] = useState('');
  const active = useRef(null), generation = useRef(0);
  const release = useCallback(() => {
    generation.current++;
    const a = active.current;
    active.current = null;
    a?.abort?.();
    if (a?.audio) { a.audio.pause(); a.audio.removeAttribute('src'); }
    if (a?.url) URL.revokeObjectURL(a.url);
    if (a?.speech) window.speechSynthesis?.cancel();
  }, []);
  const stop = useCallback(() => { release(); setPlaying(null); setNote(''); }, [release]);
  useEffect(() => release, [release]);
  const play = async (id, answer) => {
    release();
    const run = generation.current;
    const valid = () => generation.current === run;
    setPlaying(id); setNote('Preparing audio…');
    const finish = (message = '') => {
      if (!valid()) return;
      release(); setPlaying(null); setNote(message);
    };
    if (answer.voice_id) {
      try {
        const controller = new AbortController();
        active.current = { abort: () => controller.abort() };
        const res = await fetch(route('/api/ask/audio/' + encodeURIComponent(answer.voice_id)), {
          method: 'POST', signal: controller.signal, cache: 'no-store',
        });
        if (!res.ok) throw new Error('Voice unavailable');
        const blob = await res.blob();
        if (!valid()) return;
        const url = URL.createObjectURL(blob), audio = new Audio(url);
        active.current = { audio, url };
        audio.onended = () => finish();
        audio.onerror = () => finish('Audio could not play. Read the transcript or tap Listen again.');
        await audio.play();
        if (valid()) setNote('Sarvam audio');
        return;
      } catch (e) {
        if (!valid()) return;
        if (active.current?.url) URL.revokeObjectURL(active.current.url);
        active.current = null;
        if (e.name === 'NotAllowedError') { finish('Tap Listen to allow audio playback.'); return; }
      }
    }
    if (!valid()) return;
    const synth = window.speechSynthesis;
    const language = answer.lang || 'en-IN';
    const voices = synth?.getVoices() || [];
    const voice = voices.find(v => v.lang.toLowerCase() === language.toLowerCase()) ||
                  voices.find(v => v.lang.split('-')[0] === language.split('-')[0]);
    if (!voice || !window.SpeechSynthesisUtterance) { finish('No voice for this language is available. Read the transcript.'); return; }
    const speech = new SpeechSynthesisUtterance(answer.text);
    speech.lang = language; speech.voice = voice;
    speech.onend = () => finish();
    speech.onerror = () => finish('Device audio unavailable. Read the transcript.');
    active.current = { speech };
    setNote('Device read-aloud (not Sarvam)');
    synth.speak(speech);
  };
  return { play, stop, playing, note };
}
