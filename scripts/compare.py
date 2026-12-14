"""compare.py DIR FRAMES OUT.png [colour|breakdown] : new stills (left) beside the lossless C++ frames (right)"""
import sys, glob, subprocess, os, numpy as np, cv2
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def cpp(f, style='colour'):
    st = max(s for s in (0, 107, 182, 257, 335, 400, 465) if s <= f)
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', f'{ROOT}/work/cpp/{style}-{st:03d}.mkv', '-vf', f'select=eq(n\\,{f - st})', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], capture_output=True).stdout
    return np.frombuffer(b, 'u1').reshape(1080, 1920, 3)
if __name__ == '__main__':
    d, spec, out, *st = sys.argv[1:]; rows = []
    for f in map(int, spec.split(',')):
        a = cv2.resize(cv2.imread(f'{d}/{f:03d}.png'), (960, 540), interpolation=cv2.INTER_AREA); b = cv2.resize(cpp(f, *(st or ['colour'])), (960, 540), interpolation=cv2.INTER_AREA)
        print(f, 'mean new', a.mean((0, 1)).round(), 'C++', b.mean((0, 1)).round(), 'mean abs difference %.1f' % np.abs(a.astype(int) - b).mean()); rows.append(np.hstack([a, b]))
    cv2.imwrite(out, np.vstack(rows))
