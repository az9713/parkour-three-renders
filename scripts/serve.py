"""python serve.py [port] : serves web/ on this computer only (127.0.0.1).
The film page also uses /full/NNN (full performer mesh), /plate/NNN (lossless plate), and POST /frame/STYLE/NNN (raw RGBA -> PNG)."""
import sys, os, re, time, json, functools, http.server, numpy as np, cv2, pack, scene as S
FILM = os.path.join(S.ROOT, 'work', 'webgpu')
class H(http.server.SimpleHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def send(self, b, kind='application/octet-stream', code=200):
        self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def end_headers(self): self.send_header('Cache-Control', 'no-cache'); super().end_headers()
    def do_GET(self):
        m = re.fullmatch(r'/(full|plate|set)/(\d{3})', self.path)
        if not m: return super().do_GET()
        f = int(m[2])
        if f > 553: return self.send(b'', code=404)
        self.send(pack.actor(f, True) if m[1] == 'full' else pack.sets(m[2], 257 <= f < 335) if m[1] == 'set' else open(f'{S.SCENE}/plates/{m[2]}.png', 'rb').read())
    def do_POST(self):
        n = int(self.headers['Content-Length']); m = re.fullmatch(r'/frame/(colour|breakdown|test)/(\d{3})', self.path)
        if self.headers.get('Origin') not in (None, 'http://' + self.headers.get('Host', '')) or n > 1920 * 1080 * 4: return self.send(b'', code=403)
        b = self.rfile.read(n)
        if m and n == 1920 * 1080 * 4:
            os.makedirs(f'{FILM}/{m[1]}', exist_ok=True); p = f'{FILM}/{m[1]}/{m[2]}.png'
            cv2.imwrite(p + '.tmp.png', np.frombuffer(b, 'u1').reshape(1080, 1920, 4)[:, :, 2::-1], [cv2.IMWRITE_PNG_COMPRESSION, 2]); os.replace(p + '.tmp.png', p)
        elif self.path == '/report':
            os.makedirs(FILM, exist_ok=True); open(f'{FILM}/report.log', 'a', encoding='utf8').write(b.decode('utf8', 'replace') + '\n')
        else: return self.send(b'', code=404)
        self.send(b'ok')
if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8123
    print(f'http://localhost:{port}/', flush=True)
    http.server.ThreadingHTTPServer(('127.0.0.1', port), functools.partial(H, directory=os.path.join(S.ROOT, 'web'))).serve_forever()
