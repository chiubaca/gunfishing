for (const section of document.querySelectorAll('.native')) {
  const video = section.querySelector('video');
  const play = section.querySelector('.native-play');
  const name = section.getAttribute('aria-labelledby') === 'sprint' ? 'Sprint' : 'Run';
  const update = () => { play.textContent = `${video.paused ? 'Play' : 'Pause'} ${name}`; };
  video.playbackRate = 1;
  for (const event of ['play', 'pause', 'ended']) video.addEventListener(event, update);
  play.addEventListener('click', async () => {
    if (!video.paused) return video.pause();
    if (video.ended) video.currentTime = 0;
    try { await video.play(); } catch { play.textContent = `${name} could not load`; }
  });
  for (const button of section.querySelectorAll('[data-native-frame]')) {
    button.addEventListener('click', () => {
      video.pause();
      // Inside the exact encoded sample interval; WebM timestamps round to ms.
      video.currentTime = (Number(button.dataset.nativeFrame) - 1) / 24 + .006;
    });
  }
}
