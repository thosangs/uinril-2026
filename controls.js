/* Full-screen button for the deck.
 * A small button bottom-left toggles full screen for the whole page (the F key does the same).
 * The button and the mouse cursor hide after 2.5 s without mouse movement, so nothing shows on stage.
 */
(function () {
  'use strict';
  if (/print-pdf/.test(location.search) || typeof Reveal === 'undefined') return;

  var bar = document.createElement('div');
  bar.className = 'ctl';
  bar.innerHTML =
    '<button type="button" title="Full screen (F)">' +
    '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6" fill="none" stroke="currentColor" stroke-width="2.6"/></svg>' +
    '<span>Full screen</span></button>';
  document.body.appendChild(bar);
  var label = bar.querySelector('span');

  var idle;
  function wake() {
    document.body.classList.add('ctl-on');
    clearTimeout(idle);
    idle = setTimeout(function () { document.body.classList.remove('ctl-on'); }, 2500);
  }
  document.addEventListener('mousemove', wake, { passive: true });
  wake();

  function toggleFullscreen() {
    if (document.fullscreenElement) { document.exitFullscreen(); return; }
    var el = document.documentElement;
    var p = el.requestFullscreen ? el.requestFullscreen({ navigationUI: 'hide' }) : null;
    if (p && p.catch) p.catch(function () {});
  }
  document.addEventListener('fullscreenchange', function () {
    label.textContent = document.fullscreenElement ? 'Exit full screen' : 'Full screen';
  });

  bar.querySelector('button').addEventListener('click', function (e) { e.currentTarget.blur(); toggleFullscreen(); });
  // F normally makes only the slide area full screen; make it the whole page, same as the button.
  Reveal.addKeyBinding({ keyCode: 70, key: 'F', description: 'Full screen' }, toggleFullscreen);
})();
