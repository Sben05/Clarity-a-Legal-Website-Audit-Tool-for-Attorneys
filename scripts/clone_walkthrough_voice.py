"""Generate the walkthrough using the user's own authorized local voice sample.

Run in a separate environment with mlx-audio installed. Reference files stay
outside the project. No voice recording is uploaded by this script.
"""
import argparse
import json
import os
from pathlib import Path
import time
import wave

os.environ.setdefault('HF_HUB_DISABLE_PROGRESS_BARS', '1')
import mlx.core as mx
import numpy as np
from scipy.io import wavfile
from mlx_audio.tts.utils import load_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', required=True)
    parser.add_argument('--reference-text', required=True)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--only')
    parser.add_argument('--seed', type=int, default=13)
    parser.add_argument('--model', default='mlx-community/Qwen3-TTS-12Hz-0.6B-Base-4bit')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    shots = json.loads((root / 'scripts/walkthrough-v2.json').read_text())
    out = root / 'presentation/walkthrough-v2/voice'
    out.mkdir(parents=True, exist_ok=True)
    with wave.open(args.reference) as f:
        assert f.getframerate() == 24000 and f.getnchannels() == 1 and f.getsampwidth() == 2
        reference = mx.array(np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16).astype(np.float32) / 32768)
    print('Loading voice-cloning model.', flush=True)
    model = load_model(args.model)
    mx.random.seed(args.seed)
    for n, shot in enumerate(shots[:args.limit] if args.limit else shots, 1):
        if args.only and shot['id'] != args.only:
            continue
        target = out / ('%02d-%s.wav' % (n, shot['id']))
        if target.exists():
            print('Already generated:', target.name, flush=True)
            continue
        start = time.monotonic()
        print('Generating:', target.name, flush=True)
        chunks = []
        rate = 24000
        for result in model.generate(text=shot['text'], ref_audio=reference,
                                     ref_text=args.reference_text, lang_code='English',
                                     max_tokens=max(120, len(shot['text'].split()) * 7 + 40), temperature=0.65, top_p=0.9,
                                     repetition_penalty=1.5, verbose=False):
            chunks.append(np.array(result.audio).reshape(-1))
            rate = result.sample_rate
        if not chunks:
            raise RuntimeError('No generated audio for ' + shot['id'])
        data = np.concatenate(chunks)
        if not np.isfinite(data).all() or np.max(np.abs(data)) < 0.001:
            raise RuntimeError('Invalid or silent audio for ' + shot['id'])
        wavfile.write(str(target), rate, (np.clip(data, -1, 1) * 32767).astype(np.int16))
        print('Saved %.1fs audio in %.1fs: %s' % (len(data)/rate, time.monotonic()-start, target.name), flush=True)
        mx.clear_cache()


if __name__ == '__main__':
    main()
