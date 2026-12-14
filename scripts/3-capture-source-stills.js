// Run in the page https://developer.apple.com/videos/play/wwdc2024/101/?time=3052 (DevTools console or chrome-devtools MCP).
// Returns two PNG sheets as data URLs, plus the media time of every frame that was shown.
async () => {
  const START = 90973, FR = 1001 / 30000;              // film frame 0 in Apple's video
  const v = document.querySelector('video'); v.muted = true;
  try { await v.play(); } catch (e) {}
  await new Promise(r => setTimeout(r, 4000)); v.pause();
  const log = [];
  const show = f => new Promise((ok, bad) => {
    const want = START + f, timer = setTimeout(() => bad(new Error('seek timeout at film frame ' + f)), 15000);
    const check = (_, m) => {
      const got = Math.floor(m.mediaTime / FR + 0.01);
      if (Math.abs(got - want) > 3) return v.requestVideoFrameCallback(check);   // stale frame from before the seek
      clearTimeout(timer); log.push([f, got - START, m.mediaTime]); ok();
    };
    v.requestVideoFrameCallback(check);
    v.currentTime = (want + 0.5) * FR;
  });
  const sheet = async (frames, cols, W, H) => {
    const c = document.createElement('canvas'); c.width = W * cols; c.height = H * Math.ceil(frames.length / cols);
    const g = c.getContext('2d'); g.imageSmoothingQuality = 'high';
    for (let i = 0; i < frames.length; i++) {
      await show(frames[i]); g.drawImage(v, (i % cols) * W, Math.floor(i / cols) * H, W, H);
    }
    return c.toDataURL('image/png');
  };
  const big = await sheet([48, 100, 140, 214, 294, 407, 440, 553], 1, 960, 540);
  const grid = await sheet([...Array(56).keys()].map(i => i * 10), 8, 320, 180);
  return { size: [v.videoWidth, v.videoHeight], log, big, grid };
}
