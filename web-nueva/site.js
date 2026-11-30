// José A. Cuesta — small helpers shared by every page.

// Phone menu: the button shows and hides the list of sections.
(function () {
  var header = document.querySelector('.site-header');
  var button = document.querySelector('.menu-toggle');
  if (!header || !button) return;
  button.addEventListener('click', function () {
    var open = header.classList.toggle('open');
    button.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
})();

// Publications page: filter the list as you type.
(function () {
  var input = document.getElementById('pub-search');
  var list = document.getElementById('pub-list');
  if (!input || !list) return;
  var none = document.getElementById('pub-none');
  var pubs = Array.prototype.slice.call(list.querySelectorAll('.pub'));
  var heads = Array.prototype.slice.call(list.querySelectorAll('.year-head'));
  function norm(s) {
    return s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  }
  var texts = pubs.map(function (p) { return norm(p.textContent); });
  input.addEventListener('input', function () {
    var words = norm(input.value).split(/\s+/).filter(Boolean);
    var shown = 0;
    pubs.forEach(function (p, i) {
      var ok = words.every(function (w) { return texts[i].indexOf(w) >= 0; });
      p.hidden = !ok;
      if (ok) shown++;
    });
    heads.forEach(function (h) {
      var y = h.id.slice(1);
      h.hidden = !list.querySelector('.pub[data-year="' + y + '"]:not([hidden])');
    });
    if (none) none.hidden = shown > 0;
  });
})();
