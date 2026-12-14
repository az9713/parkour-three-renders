"""python render_webgpu.py "colour:0-553;breakdown:19-75,139-241" [sub-frames=48] [folder under work/webgpu]
Opens web/film.html in its own Chrome window-less process and waits for the frames. serve.py must run on port 8123."""
import sys, os, time, subprocess, tempfile, scene as S
L = os.path.join(S.ROOT, 'work', 'webgpu', 'report.log'); start = os.path.getsize(L) if os.path.exists(L) else 0
url = f'http://localhost:8123/film.html?jobs={sys.argv[1]}&n={sys.argv[2] if len(sys.argv) > 2 else 48}' + (f'&to={sys.argv[3]}' if len(sys.argv) > 3 else '')
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    p = subprocess.Popen([r'C:\Program Files\Google\Chrome\Application\chrome.exe', '--headless=new', '--user-data-dir=' + d, '--no-first-run', '--force_high_performance_gpu', url], stdout=-3, stderr=-3)
    text, size, last = '', start, time.time()
    while p.poll() is None and not any(l.startswith(('DONE', 'ERROR')) for l in text.splitlines()) and time.time() - last < 180:
        time.sleep(.5)
        if os.path.exists(L) and os.path.getsize(L) != size: size, last = os.path.getsize(L), time.time(); f = open(L, 'rb'); f.seek(start); text = f.read().decode('utf8', 'replace'); f.close()
    subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True)  # only the process started above
lines = text.splitlines(); print('\n'.join(lines[:14] + ['...'] + lines[-3:] if len(lines) > 17 else lines)[:6000]); sys.exit(0 if 'DONE' in lines else 1)
