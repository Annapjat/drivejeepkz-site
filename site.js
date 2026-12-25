(function () {
  // меню на телефоне
  var b = document.querySelector('.burger');
  if (b) b.addEventListener('click', function () {
    var open = document.body.classList.toggle('menu-open');
    b.setAttribute('aria-expanded', open ? 'true' : 'false');
  });

  // прозрачная шапка на главной темнеет при прокрутке
  var top = document.querySelector('.top.over');
  if (top) {
    var f = function () { top.classList.toggle('solid', window.scrollY > 40); };
    window.addEventListener('scroll', f, { passive: true }); f();
  }

  // фильтр расписания
  var chips = document.querySelectorAll('.filt [data-f]');
  chips.forEach(function (c) {
    c.addEventListener('click', function () {
      chips.forEach(function (x) { x.classList.toggle('on', x === c); });
      var v = c.dataset.f;
      document.querySelectorAll('.srow').forEach(function (r) { r.hidden = !!v && r.dataset.tip !== v; });
      document.querySelectorAll('.month').forEach(function (m) { m.hidden = !m.querySelector('.srow:not([hidden])'); });
    });
  });

  // форма запроса → WhatsApp с готовым текстом
  document.querySelectorAll('form.req').forEach(function (form) {
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var lines = [form.dataset.start];
      form.querySelectorAll('input,select,textarea').forEach(function (el) {
        if (el.value.trim()) lines.push(el.name + ': ' + el.value.trim());
      });
      window.open('https://wa.me/' + form.dataset.wa + '?text=' + encodeURIComponent(lines.join('\n')), '_blank', 'noopener');
    });
  });
})();
