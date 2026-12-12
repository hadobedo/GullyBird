"""Embed the five effects as interleaved 48 kHz stereo samples."""
import subprocess
import sys
import numpy as np

# Skip the quiet lead-in on the point and the silent tail on the menu sound.
clips = {'tapwing': [], 'uisound': ['-t', '0.65'], 'point': ['-ss', '0.12'], 'smack': [], 'die': []}
with open(sys.argv[1], 'w') as out:
    for name, trim in clips.items():
        raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', f'sounds/gully_{name}.ogg',
                                       *trim, '-ar', '48000', '-ac', '2', '-f', 's16le', '-'])
        samples = np.frombuffer(raw, dtype='<i2')
        print(f'static const int16_t pcm_{name}[] = {{', file=out)
        for i in range(0, len(samples), 32):
            print(','.join(map(str, samples[i:i+32])) + ',', file=out)
        print('};', file=out)
