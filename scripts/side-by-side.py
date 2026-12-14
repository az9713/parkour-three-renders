"""python scripts/side-by-side.py : the six finished films -> work/side-by-side.mp4 (2880 x 1200) and a small moving preview for README.md"""
import os, subprocess
from PIL import Image, ImageDraw, ImageFont
W = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work'); out = f'{W}/side-by-side.mp4'; bars = f'{W}/side-by-side-labels.png'
im = Image.new('RGB', (2880, 1200), '#0f172a'); d = ImageDraw.Draw(im); font = ImageFont.truetype('segoeui.ttf', 34)
for r, style in enumerate(('colour', 'breakdown')):
    for c, name in enumerate(('C++ on the CPU (Peter Gostev)', 'WebGPU, Three.js', 'Blender Cycles')): d.text((c * 960 + 20, r * 600 + 30), f'{name} · {style}', '#e2e8f0', font, anchor='lm')
im.save(bars)
films = [f'{W}/parkour-{n}-{s}.mp4' for s in ('colour', 'breakdown') for n in ('cpp', 'webgpu', 'blender')]
f = ''.join(f'[{i + 1}:v]settb=1001/30000,setpts=N,scale=960:540:flags=area[v{i}];' for i in range(6)) + '[0:v]settb=1001/30000,setpts=N[b0];'
f += ';'.join(f'[b{i}][v{i}]overlay={i % 3 * 960}:{i // 3 * 600 + 60}:shortest=1[b{i + 1}]' for i in range(6)) + ';[b6]format=yuv420p[o]'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-framerate', '30000/1001', '-i', bars, *[x for p in films for x in ('-i', p)], '-filter_complex', f, '-map', '[o]', '-r', '30000/1001',
                '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:v', 'libx264', '-crf', '16', '-preset', 'slow', '-movflags', '+faststart', out], check=True)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', out, '-vf', 'fps=12,scale=1200:-1:flags=lanczos', '-c:v', 'libwebp_anim', '-q:v', '60', '-loop', '0', f'{W}/side-by-side-preview.webp'], check=True)
os.remove(bars)
