import { Square, Volume2 } from 'lucide-react';
import useVoicePlayback from '../../hooks/useVoicePlayback';

export default function ReadAloud({ text, lang = 'en-IN', voiceId, label = 'Listen' }) {
  const player = useVoicePlayback();
  return (
    <div className="flex flex-wrap items-center gap-2">
      <button type="button" onClick={() => player.playing ? player.stop() : player.play('read', { text, lang, voice_id: voiceId })}
        className="inline-flex items-center gap-2 rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm font-semibold text-gray-800">
        {player.playing ? <Square className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
        {player.playing ? 'Stop audio' : label}
      </button>
      <span role="status" className="text-xs text-gray-600">{player.note}</span>
    </div>
  );
}
