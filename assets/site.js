(function () {
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  // подписи на языке страницы: русский — в коде, остальные приходят словарём
  var slova = $('#slova') ? JSON.parse($('#slova').textContent) : {};
  var T = function (s) { return slova[s] || s; };
  var F = function (s, o) { return s.replace(/\{(\w+)\}/g, function (m, k) { return o[k]; }); };
  var tiho = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // меню на телефоне
  var b = $('.burger');
  function menyu(open) {
    document.body.classList.toggle('menu-open', open);
    b.setAttribute('aria-expanded', open ? 'true' : 'false');
    b.setAttribute('aria-label', open ? T('Закрыть меню') : T('Открыть меню'));
  }
  if (b) {
    b.addEventListener('click', function () { menyu(!document.body.classList.contains('menu-open')); });
    document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && document.body.classList.contains('menu-open')) { menyu(false); b.focus(); } });
    window.addEventListener('pageshow', function () { menyu(false); });
  }

  // шапка на главной темнеет при прокрутке
  if (document.body.classList.contains('home')) {
    var top = $('.top'), f = function () { top.classList.toggle('solid', window.scrollY > 40); document.body.classList.toggle('edem', window.scrollY > innerHeight * .5); };
    window.addEventListener('scroll', f, { passive: true }); f();
  }
  var video = $('.hero-video');
  if (video && tiho) { video.removeAttribute('autoplay'); video.pause(); }

  // фильтры: лента на главной, сетка туров, расписание
  $$('.filtr').forEach(function (g) {
    var kn = $$('button', g);
    kn.forEach(function (c) {
      c.addEventListener('click', function () {
        kn.forEach(function (x) { x.classList.toggle('on', x === c); x.setAttribute('aria-pressed', x === c ? 'true' : 'false'); });
        var v = c.dataset.f;
        if (g.hasAttribute('data-setka')) $$('.setka .tcard').forEach(function (r) { r.hidden = !!v && r.dataset.napr !== v; });
        else if (g.hasAttribute('data-raspis')) {
          $$('.srow').forEach(function (r) { r.hidden = !!v && r.dataset.tip !== v; });
          $$('.month').forEach(function (m) { m.hidden = !$('.srow:not([hidden])', m); });
        } else {
          $$('.lenta .tcard').forEach(function (r) { r.hidden = !!v && r.dataset.tip !== v; });
          lenta.scrollLeft = 0; if (merit) merit();
        }
      });
    });
  });

  // дорога: машинка листает ленту маршрутов, лента везёт машинку
  var lenta = $('#lenta'), dor = $('#doroga'), merit = null;
  if (lenta && dor) {
    var jeep = $('#jeep'), sled = $('#proehali'), pods = $('#podskazka'), kol = $$('.koleso', jeep), proshl = 0, tyan = false, zahvat = 0;
    var maks = function () { return lenta.scrollWidth - lenta.clientWidth; };
    var karty = function () { return $$('.tcard:not([hidden])', lenta); };
    var put = function () { return Math.max(1, dor.clientWidth - jeep.offsetWidth); };
    var risuy = function () {
      var m = maks(), d = m > 4 ? Math.min(1, Math.max(0, lenta.scrollLeft / m)) : 0, x = d * put(), dx = x - proshl;
      jeep.style.transform = 'translate3d(' + x + 'px,0,0)';
      sled.style.transform = 'scaleX(' + (x + jeep.offsetWidth / 2) / dor.clientWidth + ')';
      if (Math.abs(dx) > .6) { jeep.classList.toggle('nazad', dx < 0); pods.classList.add('off'); proshl = x; }
      if (!tiho) kol.forEach(function (k) { k.setAttribute('transform', 'rotate(' + x * 5.8 + ')'); });
      var kk = karty(), i = Math.min(kk.length, Math.round(d * (kk.length - 1)) + 1);
      jeep.setAttribute('aria-valuenow', i);
      if (kk[i - 1]) jeep.setAttribute('aria-valuetext', $('.tname', kk[i - 1]).textContent);
    };
    merit = function () { dor.hidden = maks() <= 4; jeep.setAttribute('aria-valuemax', karty().length); risuy(); };
    var zhdyom = false;
    lenta.addEventListener('scroll', function () { if (!zhdyom) { zhdyom = true; requestAnimationFrame(function () { zhdyom = false; risuy(); }); } }, { passive: true });
    window.addEventListener('resize', merit);
    var vesti = function (cx) {
      var r = dor.getBoundingClientRect();
      lenta.scrollLeft = Math.min(1, Math.max(0, (cx - r.left - zahvat) / put())) * maks();
    };
    dor.addEventListener('pointerdown', function (ev) {
      if (ev.button) return;
      tyan = true;
      zahvat = jeep.contains(ev.target) ? ev.clientX - jeep.getBoundingClientRect().left : jeep.offsetWidth / 2;
      dor.setPointerCapture(ev.pointerId); dor.classList.add('tyanem'); lenta.classList.add('tyanem'); vesti(ev.clientX);
    });
    dor.addEventListener('pointermove', function (ev) { if (tyan) vesti(ev.clientX); });
    var stop = function () {
      if (!tyan) return;
      tyan = false; dor.classList.remove('tyanem');
      // доехать до ближайшей карточки плавно и только потом вернуть прилипание
      var l = lenta.getBoundingClientRect().left + parseFloat(getComputedStyle(lenta).paddingLeft), luch = 0, min = 1e9;
      karty().forEach(function (k) { var o = k.getBoundingClientRect().left - l; if (Math.abs(o) < Math.abs(min)) min = o; });
      luch = Math.min(maks(), lenta.scrollLeft + min);
      lenta.scrollTo({ left: luch, behavior: tiho ? 'auto' : 'smooth' });
      setTimeout(function () { if (!tyan) lenta.classList.remove('tyanem'); }, 500);
    };
    dor.addEventListener('pointerup', stop); dor.addEventListener('pointercancel', stop);
    jeep.addEventListener('keydown', function (ev) {
      var k = karty()[0], sh = k ? k.offsetWidth + 20 : 340, n = { ArrowRight: sh, ArrowUp: sh, ArrowLeft: -sh, ArrowDown: -sh }[ev.key];
      if (ev.key === 'Home') lenta.scrollTo({ left: 0 }); else if (ev.key === 'End') lenta.scrollTo({ left: maks() });
      else if (n) lenta.scrollBy({ left: n, behavior: tiho ? 'auto' : 'smooth' }); else return;
      ev.preventDefault();
    });
    merit(); window.addEventListener('load', merit);
  }

  // маршрут тура: джип едет по дороге вместе с прокруткой
  $$('[data-put]').forEach(function (p) {
    var doroga = $('.put-sled', p), j = $('.jeep-verh', p), li = $$('li', p), dl = doroga.getTotalLength(), y0 = -1;
    var tochki = $$('.put-znak circle', p).map(function (c) { return +c.getAttribute('cy'); });
    var gde = function () {
      var r = p.getBoundingClientRect(), d = tiho ? 1 : Math.min(1, Math.max(0, (innerHeight * .62 - r.top - 40) / (r.height - 80)));
      if (d === y0) return; y0 = d;
      var l = d * dl, a = doroga.getPointAtLength(l), z = doroga.getPointAtLength(Math.min(dl, l + 2)), n = doroga.getPointAtLength(Math.max(0, l - 2));
      j.setAttribute('transform', 'translate(' + a.x + ' ' + a.y + ') rotate(' + Math.atan2(z.y - n.y, z.x - n.x) * 180 / Math.PI + ')');
      doroga.style.strokeDashoffset = 1 - d;
      li.forEach(function (x, i) { x.classList.toggle('byli', a.y >= tochki[i] - 12); });
    };
    window.addEventListener('scroll', function () { requestAnimationFrame(gde); }, { passive: true });
    window.addEventListener('resize', function () { y0 = -1; gde(); }); gde();
  });

  // подбор за три вопроса. Всё, что из таблицы, вставляется текстом, а не разметкой
  var box = $('#qbox'), qd = $('#qdata');
  if (box && qd) {
    var tury = JSON.parse(qd.textContent), otv = {}, nachato = false;
    var el = function (t, c, x) { var n = document.createElement(t); if (c) n.className = c; if (x) n.textContent = x; return n; };
    var uniq = function (a) { return a.filter(function (x, i) { return x && a.indexOf(x) === i; }); };
    var podh = function () { return tury.filter(function (t) { return (!otv.t || t.t === otv.t) && (!otv.d || t.d === otv.d); }); };
    var voprosy = [
      { k: 't', v: T('Сколько у вас времени?'), o: function () { return uniq(tury.map(function (t) { return t.t; })).map(function (x) { return [x === 'многодневный' ? T('Несколько дней') : T('Один день'), x]; }).concat([[T('Пока не решили'), '']]); } },
      { k: 'd', v: T('Куда хочется?'), o: function () { return uniq(podh().map(function (t) { return t.d; })).map(function (x) { return [x, x]; }).concat([[T('Удивите меня'), '']]); } },
      { k: 's', v: T('Кто поедет?'), o: function () { return [[T('Я один или одна'), T('еду один человек')], [T('Вдвоём'), T('нас двое')], [T('Семья с детьми'), T('едем семьёй с детьми')], [T('Компания или коллектив'), T('едем компанией')]]; } }
    ];
    var pokaz = function (i) {
      box.textContent = '';
      var h;
      if (i < voprosy.length) {
        var q = voprosy[i], sp = el('div', 'q-otv');
        box.appendChild(el('p', 'q-hod', F(T('Вопрос {i} из {n}'), { i: i + 1, n: voprosy.length })));
        box.appendChild(h = el('h3', '', q.v));
        q.o().forEach(function (o) {
          var kn = el('button', '', o[0]); kn.type = 'button';
          kn.addEventListener('click', function () { otv[q.k] = o[1]; nachato = true; pokaz(i + 1); });
          sp.appendChild(kn);
        });
        box.appendChild(sp);
      } else {
        var r = podh().slice(0, 2);
        box.appendChild(h = el('h3', '', r.length > 1 ? T('Вам подойдут эти маршруты') : T('Вам подойдёт этот маршрут')));
        r.forEach(function (t) {
          var a = el('a', 'q-res'), d = el('div'), im = el(t.f ? 'img' : 'i');
          a.href = box.dataset.tur + t.id + '/';
          if (t.f) { im.src = t.f; im.alt = ''; }
          d.appendChild(el('b', '', t.n)); d.appendChild(el('span', '', t.c)); a.appendChild(im); a.appendChild(d); box.appendChild(a);
        });
        var w = el('a', 'btn btn-wa', T('Спросить дату в WhatsApp'));
        w.href = 'https://wa.me/' + box.dataset.wa + '?text=' + encodeURIComponent(F(T('Здравствуйте! Интересует тур {t}, {s}. Подскажите ближайшую дату.'), { t: r.map(function (t) { return '«' + t.n + '»'; }).join(' / '), s: otv.s }));
        w.target = '_blank'; w.rel = 'noopener'; box.appendChild(w);
      }
      if (i > 0) { var n = el('button', 'q-nazad', i < voprosy.length ? T('Назад') : T('Начать заново')); n.type = 'button'; n.addEventListener('click', function () { if (i >= voprosy.length) { otv = {}; pokaz(0); } else pokaz(i - 1); }); box.appendChild(n); }
      if (nachato) { h.tabIndex = -1; h.focus({ preventScroll: true }); }
      if (nachato && !tiho && box.animate) box.animate([{ opacity: .2, transform: 'translateX(16px)' }, { opacity: 1, transform: 'none' }], { duration: 240, easing: 'cubic-bezier(.23,1,.32,1)' });
    };
    // ответ на прошлый вопрос не должен мешать, когда вернулись назад
    var pokaz0 = pokaz; pokaz = function (i) { if (i < voprosy.length) voprosy.slice(i).forEach(function (q) { delete otv[q.k]; }); pokaz0(i); };
    pokaz(0);
  }

  // фото во весь экран
  var kadry = $$('[data-foto]');
  if (kadry.length && window.HTMLDialogElement) {
    var d = document.createElement('dialog'), n = 0; d.className = 'lupa'; d.setAttribute('aria-label', T('Фото'));
    var zn = function (p) { return '<svg class="ik" viewBox="0 0 24 24" aria-hidden="true"><path d="' + p + '"/></svg>'; };
    d.innerHTML = '<button class="l-x" aria-label="' + T('Закрыть') + '">' + zn('M12 5v14M5 12h14') + '</button><img alt=""><button class="l-n" aria-label="' + T('Предыдущее фото') + '">' + zn('M20 12H5M11 6l-6 6 6 6') + '</button><button class="l-d" aria-label="' + T('Следующее фото') + '">' + zn('M4 12h15M13 6l6 6-6 6') + '</button>';
    document.body.appendChild(d);
    var kadr = function (i) { n = (i + kadry.length) % kadry.length; $('img', d).src = kadry[n].dataset.foto; };
    kadry.forEach(function (k, i) { k.addEventListener('click', function () { kadr(i); d.showModal(); }); });
    $('.l-n', d).onclick = function () { kadr(n - 1); }; $('.l-d', d).onclick = function () { kadr(n + 1); }; $('.l-x', d).onclick = function () { d.close(); };
    d.addEventListener('click', function (ev) { if (ev.target === d) d.close(); });
    d.addEventListener('keydown', function (ev) { if (ev.key === 'ArrowLeft') kadr(n - 1); if (ev.key === 'ArrowRight') kadr(n + 1); });
    if (kadry.length < 2) { $('.l-n', d).hidden = $('.l-d', d).hidden = true; }
  }

  // форма запроса → WhatsApp с готовым текстом
  $$('form.req').forEach(function (form) {
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var lines = [form.dataset.start];
      $$('input,select,textarea', form).forEach(function (x) { if (x.value.trim()) lines.push(x.name + ': ' + x.value.trim()); });
      window.open('https://wa.me/' + form.dataset.wa + '?text=' + encodeURIComponent(lines.join('\n')), '_blank', 'noopener');
    });
  });
})();
