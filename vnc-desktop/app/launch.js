// A same-origin file keeps the session's strict script policy intact.
// noVNC expects the WebSocket path from the origin root, including our prefix.
(function () {
  const dir = window.location.pathname.replace(/[^/]*$/, '');
  const params = new URLSearchParams(window.location.search);
  params.delete('ticket');
  // Override noVNC's origin-wide saved connection settings for each session.
  params.set('host', window.location.hostname);
  params.set('port', window.location.port || (window.location.protocol === 'https:' ? '443' : '80'));
  params.set('encrypt', String(window.location.protocol === 'https:'));
  params.set('path', (dir + 'websockify').replace(/^\/+/, ''));
  params.set('autoconnect', 'true');
  params.set('resize', 'scale');
  window.location.replace('vnc.html?' + params.toString());
})();
