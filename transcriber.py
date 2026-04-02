from faster_whisper import WhisperModel

class Transcriber:
    def __init__(self, model_size='small', device='cpu', compute_type='int8'):
        self.model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            cpu_threads=6,          # use more CPU cores (check yours with Task Manager)
            num_workers=2           # parallel workers for decoding
        )

    def transcribe(self, audio_array):
        segments, _ = self.model.transcribe(
            audio_array,
            language='en',
            beam_size=1,                       # greedy — 3x faster
            best_of=1,
            temperature=0,
            vad_filter=True,
            vad_parameters=dict(
                min_silence_duration_ms=500    # don't wait too long on silence
            ),
            word_timestamps=True,
            condition_on_previous_text=False,  # no context overhead
            initial_prompt="Transcribe with punctuation.",
        )
        segments = list(segments)
        return self._build_with_pauses(segments)

    def _build_with_pauses(self, segments):
        if not segments:
            return ''
        words = [w for seg in segments if seg.words for w in seg.words]
        if not words:
            return ' '.join(s.text.strip() for s in segments).strip()

        tokens = []
        for i, word in enumerate(words):
            clean = word.word.strip().rstrip('.,;:!?')
            if not clean:
                continue
            tokens.append(clean)
            if i < len(words) - 1:
                gap = words[i + 1].start - word.end
                if gap >= 1.2:
                    tokens.append('STOP')
                elif gap >= 0.6:
                    tokens.append('COMMA')

        result = ''
        cap = True
        for tok in tokens:
            if tok == 'STOP':
                result = result.rstrip() + '. '
                cap = True
            elif tok == 'COMMA':
                result = result.rstrip() + ', '
            else:
                result += (tok[0].upper() + tok[1:] if cap else tok) + ' '
                cap = False
        return result.strip()