// N9 in the GTK shell: a detached terminal opens in its own window with the focus in its xterm.
// The sensor's --eval runs in the main window AND in each popout. The main window creates a terminal and detaches it.
// The popout checks document.activeElement (not document.hasFocus(), which depends on the window manager).
(function () {
  var popout = location.hash.indexOf('#/popout/') === 0;
  var tag = popout ? 'N9: o foco não chegou ao xterm da janela destacada' : 'N9: a janela principal não destacou o terminal';
  window.__vtErrors.push(tag);
  var done = function () { var i = window.__vtErrors.indexOf(tag); if (i >= 0) window.__vtErrors.splice(i, 1); };
  var fail = function (m) { window.__vtErrors.push('N9: ' + m); };
  if (popout) {
    var t = setInterval(function () {
      var el = document.activeElement;
      if (el && el.closest && el.closest('#popout-root .xterm')) { clearInterval(t); done(); }
    }, 100);
    return;
  }
  import('./js/terminals.mjs').then(function (m) {
    return m.terminals.create({ cwd: window.__ROOT || null, title: 'n9' }).then(function (session) {
      setTimeout(function () { m.terminals.popout(session.info.id); done(); }, 300);
    });
  }).catch(function (e) { fail('terminal: ' + (e.message || e)); });
})();
