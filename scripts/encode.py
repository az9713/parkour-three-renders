"""python encode.py blender|webgpu : PNG frames -> work/parkour-NAME-colour.mp4 and -breakdown.mp4, with the C++ film settings.
The two films differ only in frames 19-75, 139-241, 267-331 and 391-450, so the breakdown film takes its other frames from colour."""
import sys, os, subprocess, scene as S
W = os.path.join(S.ROOT, 'work'); name = sys.argv[1]
for style in ('colour', 'breakdown'):
    files = [os.path.join(W, name, style if S.edited(f) else 'colour', f'{f:03d}.png') for f in range(554)]
    gone = [f for f in files if not os.path.exists(f)]; assert not gone, (len(gone), gone[:3])
    out = f'{W}/parkour-{name}-{style}.mp4'
    p = subprocess.Popen(f'ffmpeg -v error -y -f image2pipe -framerate 30000/1001 -c:v png -i - -vf scale=out_color_matrix=bt709:out_range=tv,format=yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:v libx264 -crf 13 -preset slow -movflags +faststart'.split() + [out], stdin=subprocess.PIPE)
    for f in files: p.stdin.write(open(f, 'rb').read())
    p.stdin.close(); assert p.wait() == 0
    print(subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-show_entries', 'stream=codec_name,width,height,r_frame_rate,nb_read_frames', '-of', 'csv', out], capture_output=True, text=True).stdout.strip(), out)
