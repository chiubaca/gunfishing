const get = id => document.getElementById(id);
const rough = get('rough'), ankle = get('ankle'), videos = [rough, ankle];
const play = get('play'), seek = get('seek'), time = get('time'), status = get('status');
const bookmarks = [...document.querySelectorAll('[data-time], [data-tick]')];
let pending = false;
let failed = false;

function update() {
  seek.value = rough.currentTime;
  time.value = `${rough.currentTime.toFixed(2)} / ${(rough.duration || 20.2).toFixed(2)} s`;
  play.textContent = rough.paused ? 'Play both' : 'Pause both';
}
function pause() {
  videos.forEach(v => v.pause());
  update();
}
function fail(message) {
  failed = true;
  pause();
  [play, seek, ...bookmarks].forEach(control => { control.disabled = true; });
  status.textContent = message;
}
function ready() {
  if (failed || !videos.every(v => v.readyState >= 2)) return;
  if (Math.abs(rough.duration - ankle.duration) > .001) {
    fail('Video durations differ; comparison unavailable.');
    return;
  }
  seek.max = Math.min(rough.duration, ankle.duration);
  [play, seek, ...bookmarks].forEach(control => { control.disabled = false; });
  status.textContent = '';
  update();
}
function setTime(video, target) {
  if (!video.seeking && Math.abs(video.currentTime - target) < .001) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const controller = new AbortController();
    const finish = error => {
      controller.abort();
      clearTimeout(timer);
      if (error) reject(error);
      else resolve();
    };
    const timer = setTimeout(() => finish(Error('Seek timed out')), 10000);
    video.addEventListener('seeked', () => finish(), { signal: controller.signal });
    video.addEventListener('error', () => finish(Error('Video error')), { signal: controller.signal });
    video.currentTime = target;
  });
}
async function jump(target, start = false) {
  if (pending || failed) return;
  pending = true;
  [play, seek, ...bookmarks].forEach(control => { control.disabled = true; });
  pause();
  try {
    await Promise.all(videos.map(v => setTime(v, target)));
    if (start) await Promise.all(videos.map(v => v.play()));
  } catch {
    fail('Both videos could not load. Reload to retry.');
  } finally {
    pending = false;
    if (!failed) [play, seek, ...bookmarks].forEach(control => { control.disabled = false; });
    update();
  }
}

for (const v of videos) {
  v.playbackRate = 1;
  v.addEventListener('loadeddata', ready);
  v.addEventListener('error', () => fail('Video could not load. Reload to retry.'));
  v.addEventListener('ended', pause);
}
ready();
play.addEventListener('click', () => {
  if (!rough.paused) pause();
  else jump(rough.ended || rough.currentTime === rough.duration ? 0 : rough.currentTime, true);
});
seek.addEventListener('change', () => jump(Number(seek.value)));
bookmarks.forEach(button => button.addEventListener('click', () => {
  // Seek slightly inside the frame interval to avoid WebM's millisecond timestamp rounding.
  jump(button.dataset.tick ? Number(button.dataset.tick) / 60 + .008 : Number(button.dataset.time));
}));
function monitor() {
  if (!pending && !failed && !rough.paused) {
    // Keep actual playback rates at 1×. Only re-align if playback drifts >2 frames.
    if (!ankle.seeking && Math.abs(ankle.currentTime - rough.currentTime) > 2 / 30)
      ankle.currentTime = rough.currentTime;
    if (document.activeElement !== seek) update();
  }
  requestAnimationFrame(monitor);
}
requestAnimationFrame(monitor);
