"""Assemble real browser takes with the locally cloned voice, captions and zooms."""
import json
import os
from pathlib import Path
import re
import subprocess
import time
import wave

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'presentation/walkthrough-v2'
FFMPEG = os.environ.get('FFMPEG_PATH', '/tmp/clarity-browser-qa/node_modules/ffmpeg-static/ffmpeg')


def run(args):
    result = subprocess.run([FFMPEG, '-hide_banner', '-loglevel', 'error', '-y'] + args,
                            capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr)


def seconds(p):
    with wave.open(str(p)) as f:
        return f.getnframes() / f.getframerate()


def valid_clip(p):
    if not p.exists():
        return False
    info = subprocess.run([FFMPEG, '-hide_banner', '-i', str(p)], capture_output=True, text=True).stderr
    return 'Duration:' in info and 'Video: h264' in info and 'Audio: aac' in info


def spotlight_bounds(p):
    image = np.array(Image.open(p).convert('RGB'))
    # The recording spotlight has its own unique border color.
    mask = (abs(image[:, :, 0].astype(int) - 72) < 3) & (abs(image[:, :, 1].astype(int) - 231) < 3) & (abs(image[:, :, 2].astype(int) - 208) < 3)
    yy, xx = np.where(mask)
    if len(xx) < 50:
        return None
    return [int(xx.min()), int(yy.min()), int(xx.max() - xx.min()), int(yy.max() - yy.min())]


def stamp(s):
    ms = round(s * 1000)
    return '%02d:%02d:%02d,%03d' % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def main():
    deadline = time.monotonic() + 2400
    while True:
        try:
            manifest = json.loads((OUT / 'takes.json').read_text())
            if manifest.get('raw') and len(manifest['takes']) == 32:
                break
        except (OSError, ValueError):
            pass
        if time.monotonic() > deadline:
            raise RuntimeError('Timed out waiting for browser recording')
        time.sleep(2)
    clips = OUT / 'clips'
    clips.mkdir(exist_ok=True)
    timeline = []
    cursor = 0
    for i, shot in enumerate(manifest['takes'], 1):
        pickup = OUT / 'pickups' / shot['id'] / 'takes.json'
        if pickup.parent.exists():
            while True:
                try:
                    data = json.loads(pickup.read_text())
                    if data.get('raw'):
                        replacement = data['takes'][0]
                        shot = dict(shot, start=replacement['start'], end=replacement['end'],
                                    screenshot=str(pickup.parent / replacement['screenshot']),
                                    raw=data['raw'])
                        break
                except (OSError, ValueError):
                    pass
                if time.monotonic() > deadline:
                    raise RuntimeError('Timed out waiting for pickup ' + shot['id'])
                time.sleep(1)
        audio = OUT / 'voice' / ('%02d-%s.wav' % (i, shot['id']))
        while not audio.exists():
            if time.monotonic() > deadline:
                raise RuntimeError('Timed out waiting for ' + str(audio))
            time.sleep(2)
        length = seconds(audio)
        duration = length + 0.55
        speed = duration / (shot['end'] - shot['start'])
        bounds = spotlight_bounds(OUT / shot['screenshot'])
        zoom_ids = {'severity', 'quoted-language', 'source-paragraph', 'why', 'suggested-fix',
                    'show-page', 'privacy-finding', 'comment', 'saved-comment', 'answer', 'demo-claim', 'demo-privacy'}
        crop = None
        if bounds and shot['id'] in zoom_ids:
            x, y, width, height = bounds
            cw, ch = 1280, 602
            if width < cw - 35 and height < ch - 35:
                cx = min(1600 - cw, max(0, round(x + width / 2 - cw / 2)))
                cy = min(752 - ch, max(0, round(y - 34 + height / 2 - ch / 2)))
                crop = (cw, ch, cx, cy)
        video = '[0:v]setpts=%.6f*(PTS-STARTPTS),fps=30' % speed
        if crop:
            cw, ch, cx, cy = crop
            video += ',split=3[top][body][caption];[top]crop=1600:34:0:0[t];[body]crop=1600:752:0:34,crop=%d:%d:%d:%d,scale=1600:752[b];[caption]crop=1600:114:0:786[c];[t][b][c]vstack=inputs=3' % (cw, ch, cx, cy)
        video += ',scale=1920:1080,setsar=1,tpad=stop_mode=clone:stop_duration=1,trim=duration=%.4f[v]' % duration
        video += ';[1:a]alimiter=limit=0.95,apad,atrim=duration=%.4f[a]' % duration
        clip = clips / ('%02d.mp4' % i)
        if not valid_clip(clip):
            run(['-ss', str(shot['start']), '-t', str(shot['end'] - shot['start']), '-i', shot.get('raw', manifest['raw']), '-i', str(audio), '-filter_complex', video,
                 '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-threads', '2',
                 '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-ar', '24000', '-movflags', '+faststart', str(clip)])
        timeline.append(dict(shot, audio=str(audio), voice_duration=length, duration=duration,
                             final_start=cursor, zoom=crop))
        cursor += duration
        print('Rendered %02d/%02d: %s (%.1fs)' % (i, len(manifest['takes']), shot['id'], duration), flush=True)
    (OUT / 'edit-timeline.json').write_text(json.dumps(timeline, indent=2))
    concat = OUT / 'clips.txt'
    concat.write_text('\n'.join("file '%s'" % (clips / ('%02d.mp4' % i)) for i in range(1, len(timeline) + 1)))
    joined = OUT / 'joined.mp4'
    run(['-f', 'concat', '-safe', '0', '-i', str(concat), '-c', 'copy', str(joined)])
    info = subprocess.run([FFMPEG, '-hide_banner', '-i', str(joined)], capture_output=True, text=True).stderr
    match = re.search(r'Duration: (\d+):(\d+):([\d.]+)', info)
    if not match:
        raise RuntimeError('Joined video has no duration')
    actual = int(match[1]) * 3600 + int(match[2]) * 60 + float(match[3])
    if abs(actual - cursor) > 2:
        raise RuntimeError('Joined video duration %.2f differs from expected %.2f' % (actual, cursor))
    subtitles = []
    for shot in timeline:
        # Short readable subtitle cues; full narration is also visible in the recording.
        words = shot['text'].split()
        groups, group = [], []
        for word in words:
            if len(' '.join(group + [word])) > 76 and group:
                groups.append(' '.join(group)); group = []
            group.append(word)
        if group:
            groups.append(' '.join(group))
        total = sum(len(g) for g in groups)
        offset = 0
        for text in groups:
            length = shot['voice_duration'] * len(text) / total
            subtitles.append('%d\n%s --> %s\n%s\n' % (len(subtitles) + 1, stamp(shot['final_start'] + offset),
                                                       stamp(shot['final_start'] + offset + length), text))
            offset += length
    srt = OUT / 'Clarity-walkthrough-v2.srt'
    srt.write_text('\n'.join(subtitles))
    metadata = [';FFMETADATA1', 'title=Clarity walkthrough', 'comment=AI-generated narration based on the owner-provided voice recording. Real browser demonstration.']
    for shot in timeline:
        metadata += ['[CHAPTER]', 'TIMEBASE=1/1000', 'START=' + str(round(shot['final_start'] * 1000)),
                     'END=' + str(round((shot['final_start'] + shot['duration']) * 1000)), 'title=' + shot['chapter']]
    meta = OUT / 'chapters.ffmetadata'
    meta.write_text('\n'.join(metadata) + '\n')
    dest = OUT / 'Clarity-walkthrough-v2.mp4'
    run(['-i', str(joined), '-i', str(srt), '-i', str(meta), '-map', '0:v', '-map', '0:a', '-map', '1:0',
         '-map_metadata', '2', '-map_chapters', '2', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k',
         '-af', 'loudnorm=I=-16:TP=-1.5:LRA=9', '-ar', '48000', '-c:s', 'mov_text', '-metadata:s:s:0', 'language=eng',
         '-disposition:s:0', '0', '-movflags', '+faststart', str(dest)])
    (OUT / 'Narration-transcript.txt').write_text('\n\n'.join(s['chapter'] + '\n' + s['text'] for s in timeline))
    print('Finished: %s (%.1f seconds)' % (dest, cursor), flush=True)


if __name__ == '__main__':
    main()
