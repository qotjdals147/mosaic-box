/* 모자이크 공방 — 사진 개인정보 가리기 (100% 브라우저 로컬 처리) */
(function () {
  'use strict';

  var KEY = 'ap_mosaicbox_settings_v1';

  var $ = function (sel) { return document.querySelector(sel); };
  var preview = $('#preview');
  var overlay = $('#overlay');
  var stage = $('#stage');
  var stageEmpty = $('#stageEmpty');
  var stageNote = $('#stageNote');
  var fileInput = $('#fileInput');
  var sampleBtn = $('#sampleBtn');
  var undoBtn = $('#undoBtn');
  var resetBtn = $('#resetBtn');
  var saveBtn = $('#saveBtn');
  var regionCount = $('#regionCount');
  var strength = $('#strength');
  var strengthVal = $('#strengthVal');
  var strengthLabel = $('#strengthLabel');
  var strengthHelp = $('#strengthHelp');
  var brushSize = $('#brushSize');
  var brushVal = $('#brushVal');
  var brushField = $('#brushField');
  var saveHint = $('#saveHint');
  var toastEl = $('#toast');
  var helpBtn = $('#helpBtn');
  var helpModal = $('#helpModal');
  var helpClose = $('#helpClose');

  var octx = overlay.getContext('2d');

  var state = {
    img: null,
    iw: 0,
    ih: 0,
    regions: [],
    tool: 'rect',
    style: 'mosaic',
    strength: 6,
    brush: 5,
    format: 'png',
    dragging: null,
    scale: 1,
    srcCanvas: null
  };

  /* ---------- 저장된 설정 ---------- */
  function loadSettings() {
    try {
      var raw = localStorage.getItem(KEY);
      if (!raw) return;
      var s = JSON.parse(raw);
      if (s && typeof s === 'object') {
        if (s.tool === 'rect' || s.tool === 'brush') state.tool = s.tool;
        if (s.style === 'mosaic' || s.style === 'blur' || s.style === 'box') state.style = s.style;
        if (s.format === 'png' || s.format === 'jpeg') state.format = s.format;
        var n = parseInt(s.strength, 10);
        if (n >= 1 && n <= 10) state.strength = n;
        var b = parseInt(s.brush, 10);
        if (b >= 1 && b <= 10) state.brush = b;
      }
    } catch (e) { /* 저장된 설정이 없거나 읽을 수 없으면 기본값 */ }
  }

  function persist() {
    try {
      localStorage.setItem(KEY, JSON.stringify({
        tool: state.tool,
        style: state.style,
        strength: state.strength,
        brush: state.brush,
        format: state.format
      }));
    } catch (e) { /* 사생활 보호 모드 등 저장이 막힌 경우 무시 */ }
  }

  /* ---------- 도움말 ---------- */
  var toastTimer = null;
  function toast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('show'); }, 2600);
  }

  /* ---------- 이미지 열기 ---------- */
  function clamp(v, lo, hi) { return v < lo ? lo : (v > hi ? hi : v); }

  function loadHTMLImage(src) {
    return new Promise(function (resolve, reject) {
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = function () { reject(new Error('image load failed')); };
      img.src = src;
    });
  }

  function isImageFile(file) {
    if (!file) return false;
    if (file.type && file.type.indexOf('image/') === 0) return true;
    return /\.(jpe?g|png|webp|gif|bmp|avif|heic|heif)$/i.test(file.name || '');
  }

  async function loadFile(file) {
    if (!isImageFile(file)) {
      toast('이미지 파일을 골라 주세요.');
      return;
    }
    var drawable = null;
    if (typeof createImageBitmap === 'function') {
      try {
        drawable = await createImageBitmap(file, { imageOrientation: 'from-image' });
      } catch (e1) {
        try { drawable = await createImageBitmap(file); } catch (e2) { drawable = null; }
      }
    }
    if (drawable) {
      setImage(drawable);
      return;
    }
    var url = null;
    try {
      url = URL.createObjectURL(file);
      var img = await loadHTMLImage(url);
      setImage(img);
    } catch (e) {
      toast('이 사진은 브라우저에서 열 수 없습니다. JPG·PNG로 바꿔 보세요.');
    } finally {
      if (url) setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
    }
  }

  function setImage(src) {
    state.img = src;
    state.iw = src.width || src.naturalWidth || 0;
    state.ih = src.height || src.naturalHeight || 0;
    if (!state.iw || !state.ih) {
      toast('사진 크기를 읽지 못했습니다.');
      state.img = null;
      return;
    }
    state.regions = [];
    state.dragging = null;
    document.documentElement.dataset.hasImg = '1';
    stage.classList.add('has-img');
    stageEmpty.hidden = true;
    layout();
    updateUi();
    toast('사진을 열었습니다. 가릴 곳을 문질러 보세요.');
  }

  /* ---------- 화면 배치 ---------- */
  function layout() {
    if (!state.img) return;
    var maxW = Math.max(120, stage.clientWidth - 2);
    var maxH = Math.min(Math.round(window.innerHeight * 0.58), 540);
    var w = maxW;
    var h = w * state.ih / state.iw;
    if (h > maxH) { h = maxH; w = h * state.iw / state.ih; }

    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var pw = Math.max(1, Math.round(w * dpr));
    var ph = Math.max(1, Math.round(h * dpr));

    preview.style.width = Math.round(w) + 'px';
    preview.style.height = Math.round(h) + 'px';
    preview.width = pw;
    preview.height = ph;
    overlay.style.width = Math.round(w) + 'px';
    overlay.style.height = Math.round(h) + 'px';
    overlay.width = pw;
    overlay.height = ph;

    state.scale = pw / state.iw;

    // 효과는 항상 '원본'에서 떠서 만든다(이미 가린 곳이 겹쳐도 뭉개지지 않게)
    var src = document.createElement('canvas');
    src.width = pw;
    src.height = ph;
    var sctx = src.getContext('2d');
    sctx.imageSmoothingEnabled = true;
    sctx.imageSmoothingQuality = 'high';
    sctx.drawImage(state.img, 0, 0, pw, ph);
    state.srcCanvas = src;

    render();
    drawOverlay();
    stageNote.hidden = false;
    updateNote();
  }

  function updateNote() {
    if (!state.img) { stageNote.hidden = true; return; }
    stageNote.hidden = false;
    stageNote.textContent = '원본 ' + state.iw.toLocaleString('ko-KR') + '×' +
      state.ih.toLocaleString('ko-KR') + 'px · 화면은 맞춰 보여 주는 크기입니다';
  }

  /* ---------- 효과 그리기 ---------- */
  function mosaicBlock() { return 6 + state.strength * 4; }      // 10 ~ 46 이미지 px
  function blurRadius() { return 3 + state.strength * 2.5; }     // 5.5 ~ 28 이미지 px
  function brushRadius() { return Math.max(4, state.iw * (0.008 + (state.brush - 1) * 0.006)); }

  function makeCanvas(w, h) {
    var c = document.createElement('canvas');
    c.width = Math.max(1, w);
    c.height = Math.max(1, h);
    return c;
  }

  function regionBounds(r) {
    if (r.kind === 'rect') {
      return { x0: r.x, y0: r.y, x1: r.x + r.w, y1: r.y + r.h };
    }
    var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (var i = 0; i < r.points.length; i++) {
      var p = r.points[i];
      if (p[0] < x0) x0 = p[0];
      if (p[1] < y0) y0 = p[1];
      if (p[0] > x1) x1 = p[0];
      if (p[1] > y1) y1 = p[1];
    }
    var pad = r.radius;
    return { x0: x0 - pad, y0: y0 - pad, x1: x1 + pad, y1: y1 + pad };
  }

  // bbox 를 기기 픽셀 사각형으로 바꾸고 캔버스 경계로 자른다
  function deviceRect(r, scale, canvas) {
    var b = regionBounds(r);
    var x0 = clamp(Math.round(b.x0 * scale), 0, canvas.width);
    var y0 = clamp(Math.round(b.y0 * scale), 0, canvas.height);
    var x1 = clamp(Math.round(b.x1 * scale), 0, canvas.width);
    var y1 = clamp(Math.round(b.y1 * scale), 0, canvas.height);
    return { x: x0, y: y0, w: Math.max(0, x1 - x0), h: Math.max(0, y1 - y0) };
  }

  // rect 는 대상 캔버스의 기기 픽셀 좌표. src 는 같은 기기 픽셀 크기의 원본.
  function paintEffect(tctx, src, rect, style, scale) {
    if (style === 'box') {
      tctx.fillStyle = '#000000';
      tctx.fillRect(0, 0, rect.w, rect.h);
      return;
    }
    if (style === 'mosaic') {
      var block = Math.max(2, Math.round(mosaicBlock() * scale));
      // 얇은 영역에서도 픽셀 결이 보이도록 짧은 변 기준 최소 4블록을 남긴다
      var shortSide = Math.min(rect.w, rect.h);
      block = Math.min(block, Math.max(2, Math.floor(shortSide / 4)));
      var sw = Math.max(1, Math.ceil(rect.w / block));
      var sh = Math.max(1, Math.ceil(rect.h / block));
      var small = makeCanvas(sw, sh);
      var sctx = small.getContext('2d');
      sctx.imageSmoothingEnabled = true;
      sctx.drawImage(src, rect.x, rect.y, rect.w, rect.h, 0, 0, sw, sh);
      tctx.imageSmoothingEnabled = false;
      tctx.drawImage(small, 0, 0, sw, sh, 0, 0, rect.w, rect.h);
      tctx.imageSmoothingEnabled = true;
      return;
    }
    // blur
    var rad = Math.max(0.6, blurRadius() * scale);
    var pad = Math.ceil(rad * 2);
    tctx.save();
    tctx.filter = 'blur(' + rad.toFixed(2) + 'px)';
    tctx.drawImage(
      src,
      rect.x - pad, rect.y - pad, rect.w + pad * 2, rect.h + pad * 2,
      -pad, -pad, rect.w + pad * 2, rect.h + pad * 2
    );
    tctx.restore();
  }

  function drawBrushMask(mctx, r, rect, scale) {
    mctx.clearRect(0, 0, rect.w, rect.h);
    mctx.fillStyle = '#ffffff';
    mctx.strokeStyle = '#ffffff';
    mctx.lineCap = 'round';
    mctx.lineJoin = 'round';
    var rad = Math.max(1, r.radius * scale);
    var pts = r.points;
    if (pts.length === 1) {
      mctx.beginPath();
      mctx.arc(pts[0][0] * scale - rect.x, pts[0][1] * scale - rect.y, rad, 0, Math.PI * 2);
      mctx.fill();
      return;
    }
    mctx.lineWidth = rad * 2;
    mctx.beginPath();
    mctx.moveTo(pts[0][0] * scale - rect.x, pts[0][1] * scale - rect.y);
    for (var i = 1; i < pts.length; i++) {
      mctx.lineTo(pts[i][0] * scale - rect.x, pts[i][1] * scale - rect.y);
    }
    mctx.stroke();
  }

  function drawRegion(ctx, r, scale, src) {
    var rect = deviceRect(r, scale, ctx.canvas);
    if (rect.w < 1 || rect.h < 1) return;
    var temp = makeCanvas(rect.w, rect.h);
    var tctx = temp.getContext('2d');
    paintEffect(tctx, src, rect, state.style, scale);
    if (r.kind === 'brush') {
      var mask = makeCanvas(rect.w, rect.h);
      drawBrushMask(mask.getContext('2d'), r, rect, scale);
      tctx.globalCompositeOperation = 'destination-in';
      tctx.drawImage(mask, 0, 0);
      tctx.globalCompositeOperation = 'source-over';
    }
    ctx.drawImage(temp, rect.x, rect.y);
  }

  function render() {
    if (!state.img || !state.srcCanvas) return;
    var ctx = preview.getContext('2d');
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, preview.width, preview.height);
    ctx.drawImage(state.srcCanvas, 0, 0);
    for (var i = 0; i < state.regions.length; i++) {
      drawRegion(ctx, state.regions[i], state.scale, state.srcCanvas);
    }
  }

  function renderFull() {
    var c = makeCanvas(Math.round(state.iw), Math.round(state.ih));
    var ctx = c.getContext('2d');
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(state.img, 0, 0, c.width, c.height);
    for (var i = 0; i < state.regions.length; i++) {
      drawRegion(ctx, state.regions[i], 1, state.img);
    }
    return c;
  }

  /* ---------- 그리는 중 표시 ---------- */
  function drawOverlay() {
    octx.setTransform(1, 0, 0, 1, 0, 0);
    octx.clearRect(0, 0, overlay.width, overlay.height);
    var d = state.dragging;
    if (!d) return;
    var s = state.scale;
    if (state.tool === 'rect') {
      var a = d.start;
      var b = d.points[1] || d.start;
      var x = Math.min(a[0], b[0]) * s;
      var y = Math.min(a[1], b[1]) * s;
      var w = Math.abs(b[0] - a[0]) * s;
      var h = Math.abs(b[1] - a[1]) * s;
      octx.fillStyle = 'rgba(15,23,42,.42)';
      octx.fillRect(x, y, w, h);
      octx.strokeStyle = 'rgba(255,255,255,.95)';
      octx.lineWidth = 2;
      octx.setLineDash([6, 4]);
      octx.strokeRect(x + 1, y + 1, Math.max(0, w - 2), Math.max(0, h - 2));
      octx.setLineDash([]);
      return;
    }
    var rad = Math.max(2, brushRadius() * s);
    octx.strokeStyle = 'rgba(15,23,42,.5)';
    octx.lineWidth = rad * 2;
    octx.lineCap = 'round';
    octx.lineJoin = 'round';
    var pts = d.points;
    octx.beginPath();
    octx.moveTo(pts[0][0] * s, pts[0][1] * s);
    if (pts.length === 1) {
      octx.lineTo(pts[0][0] * s + 0.1, pts[0][1] * s);
    } else {
      for (var i = 1; i < pts.length; i++) octx.lineTo(pts[i][0] * s, pts[i][1] * s);
    }
    octx.stroke();
  }

  /* ---------- 포인터 ---------- */
  function pointFromEvent(e) {
    var r = overlay.getBoundingClientRect();
    if (!r.width || !r.height) return null;
    var x = (e.clientX - r.left) * (overlay.width / r.width) / state.scale;
    var y = (e.clientY - r.top) * (overlay.height / r.height) / state.scale;
    return [clamp(x, 0, state.iw), clamp(y, 0, state.ih)];
  }

  overlay.addEventListener('pointerdown', function (e) {
    if (!state.img) return;
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    if (state.dragging) return;
    var p = pointFromEvent(e);
    if (!p) return;
    e.preventDefault();
    state.dragging = { id: e.pointerId, start: p, points: [p] };
    try { overlay.setPointerCapture(e.pointerId); } catch (err) { /* 무시 */ }
    drawOverlay();
  });

  overlay.addEventListener('pointermove', function (e) {
    var d = state.dragging;
    if (!d || d.id !== e.pointerId) return;
    var p = pointFromEvent(e);
    if (!p) return;
    e.preventDefault();
    if (state.tool === 'rect') {
      d.points[1] = p;
    } else {
      var last = d.points[d.points.length - 1];
      if (Math.hypot(p[0] - last[0], p[1] - last[1]) > Math.max(1.5, state.iw * 0.002)) {
        d.points.push(p);
      }
    }
    drawOverlay();
  });

  function endStroke(e) {
    var d = state.dragging;
    if (!d || (e && d.id !== e.pointerId)) return;
    state.dragging = null;
    if (e) { try { overlay.releasePointerCapture(e.pointerId); } catch (err) { /* 무시 */ } }
    var added = false;
    if (state.tool === 'rect') {
      var a = d.start;
      var b = d.points[1] || d.start;
      var x0 = Math.min(a[0], b[0]);
      var y0 = Math.min(a[1], b[1]);
      var w = Math.abs(b[0] - a[0]);
      var h = Math.abs(b[1] - a[1]);
      var min = Math.max(5, state.iw * 0.003);
      if (w >= min && h >= min) {
        state.regions.push({ kind: 'rect', x: x0, y: y0, w: w, h: h });
        added = true;
      } else {
        toast('조금 더 크게 잡아 주세요.');
      }
    } else {
      var rad = brushRadius();
      var pts = d.points.slice();
      // 이미지 경계에서 반지름만큼 안쪽으로 다듬기
      state.regions.push({ kind: 'brush', points: pts, radius: rad });
      added = true;
    }
    drawOverlay();
    if (added) {
      render();
      updateUi();
    }
  }

  overlay.addEventListener('pointerup', endStroke);
  overlay.addEventListener('pointercancel', function (e) {
    if (state.dragging && state.dragging.id === e.pointerId) {
      state.dragging = null;
      drawOverlay();
    }
  });

  /* ---------- UI 상태 ---------- */
  function updateUi() {
    var has = !!state.img;
    var n = state.regions.length;
    regionCount.textContent = '가린 곳 ' + n + '곳';
    undoBtn.disabled = !has || n === 0;
    resetBtn.disabled = !has || n === 0;
    saveBtn.disabled = !has;
    saveHint.textContent = has
      ? '원본 ' + state.iw.toLocaleString('ko-KR') + '×' + state.ih.toLocaleString('ko-KR') + 'px · 위치정보(EXIF) 없이 저장됩니다.'
      : '사진을 고르면 저장할 수 있습니다. 위치정보(EXIF)는 저장 파일에 들어가지 않습니다.';
    brushField.hidden = state.tool !== 'brush';
    strength.disabled = state.style === 'box';
    if (state.style === 'box') {
      strengthLabel.textContent = '강도';
      strengthHelp.textContent = '검은 박스는 강도 없이 영역을 완전히 덮습니다.';
    } else if (state.style === 'blur') {
      strengthLabel.textContent = '흐림 강도';
      strengthHelp.textContent = '숫자가 클수록 더 넓게 흐립니다. 번호판은 8 이상을 권합니다.';
    } else {
      strengthLabel.textContent = '모자이크 크기';
      strengthHelp.textContent = '숫자가 클수록 더 굵게 가립니다. 얼굴·번호판은 8 이상을 권합니다.';
    }
    var label = state.style === 'box' ? '—' : String(state.strength);
    strengthVal.textContent = label;
  }

  function setTool(tool) {
    state.tool = tool;
    document.getElementById('toolRect').setAttribute('aria-pressed', String(tool === 'rect'));
    document.getElementById('toolBrush').setAttribute('aria-pressed', String(tool === 'brush'));
    updateUi();
    persist();
  }

  function setStyle(style) {
    state.style = style;
    var btns = document.querySelectorAll('[data-style]');
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute('aria-pressed', String(btns[i].getAttribute('data-style') === style));
    }
    updateUi();
    render();
    persist();
  }

  function setFormat(format) {
    state.format = format;
    var btns = document.querySelectorAll('[data-format]');
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute('aria-pressed', String(btns[i].getAttribute('data-format') === format));
    }
    persist();
  }

  /* ---------- 저장 ---------- */
  function stamp() {
    var d = new Date();
    var p = function (n) { return String(n).padStart(2, '0'); };
    return '' + d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + '-' + p(d.getHours()) + p(d.getMinutes());
  }

  function fmtSize(bytes) {
    if (bytes < 1024) return bytes + 'B';
    if (bytes < 1024 * 1024) return Math.round(bytes / 1024) + 'KB';
    return (bytes / 1024 / 1024).toFixed(1) + 'MB';
  }

  function save() {
    if (!state.img) return;
    var canvas = renderFull();
    var mime = state.format === 'png' ? 'image/png' : 'image/jpeg';
    var quality = state.format === 'png' ? undefined : 0.92;
    saveBtn.disabled = true;
    var done = function (blob) {
      saveBtn.disabled = false;
      if (!blob) {
        toast('저장에 실패했습니다. 사진이 너무 큰지 확인해 주세요.');
        return;
      }
      var name = 'mosaic-' + stamp() + (state.format === 'png' ? '.png' : '.jpg');
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = name;
      a.rel = 'noopener';
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
      toast('저장했습니다 · ' + state.iw + '×' + state.ih + ' · ' + fmtSize(blob.size));
    };
    try {
      canvas.toBlob(done, mime, quality);
    } catch (e) {
      saveBtn.disabled = false;
      toast('저장에 실패했습니다. 다른 사진으로 해보세요.');
    }
  }

  /* ---------- 이벤트 묶기 ---------- */
  document.getElementById('toolRect').addEventListener('click', function () { setTool('rect'); });
  document.getElementById('toolBrush').addEventListener('click', function () { setTool('brush'); });

  var styleBtns = document.querySelectorAll('[data-style]');
  for (var i = 0; i < styleBtns.length; i++) {
    styleBtns[i].addEventListener('click', function () {
      setStyle(this.getAttribute('data-style'));
    });
  }
  var formatBtns = document.querySelectorAll('[data-format]');
  for (var j = 0; j < formatBtns.length; j++) {
    formatBtns[j].addEventListener('click', function () {
      setFormat(this.getAttribute('data-format'));
    });
  }

  var rafId = 0;
  strength.addEventListener('input', function () {
    state.strength = parseInt(this.value, 10);
    updateUi();
    persist();
    if (rafId) cancelAnimationFrame(rafId);
    rafId = requestAnimationFrame(function () { rafId = 0; render(); });
  });

  brushSize.addEventListener('input', function () {
    state.brush = parseInt(this.value, 10);
    var names = ['아주 얇게', '얇게', '보통', '굵게', '아주 굵게'];
    brushVal.textContent = names[Math.min(4, Math.floor((state.brush - 1) / 2))];
    persist();
  });

  undoBtn.addEventListener('click', function () {
    if (!state.regions.length) return;
    state.regions.pop();
    render();
    updateUi();
  });

  resetBtn.addEventListener('click', function () {
    if (!state.regions.length) return;
    state.regions = [];
    render();
    updateUi();
    toast('가린 곳을 모두 지웠습니다. 원본 사진으로 돌아왔습니다.');
  });

  saveBtn.addEventListener('click', save);

  fileInput.addEventListener('change', function () {
    var f = this.files && this.files[0];
    if (f) loadFile(f);
    this.value = '';
  });

  sampleBtn.addEventListener('click', function () {
    sampleBtn.disabled = true;
    loadHTMLImage('/sample.png').then(function (img) {
      setImage(img);
      sampleBtn.disabled = false;
    }).catch(function () {
      sampleBtn.disabled = false;
      toast('샘플 사진을 열지 못했습니다. 내 사진으로 해보세요.');
    });
  });

  if (helpBtn && helpModal && typeof helpModal.showModal === 'function') {
    helpBtn.addEventListener('click', function () { helpModal.showModal(); });
    helpClose.addEventListener('click', function () { helpModal.close(); });
    helpModal.addEventListener('click', function (e) {
      if (e.target === helpModal) helpModal.close();
    });
  }

  var resizeTimer = null;
  window.addEventListener('resize', function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(layout, 160);
  });

  /* ---------- 시작 ---------- */
  loadSettings();
  document.getElementById('toolRect').setAttribute('aria-pressed', String(state.tool === 'rect'));
  document.getElementById('toolBrush').setAttribute('aria-pressed', String(state.tool === 'brush'));
  strength.value = String(state.strength);
  brushSize.value = String(state.brush);
  brushVal.textContent = ['아주 얇게', '얇게', '보통', '굵게', '아주 굵게'][Math.min(4, Math.floor((state.brush - 1) / 2))];
  (function () {
    var btns = document.querySelectorAll('[data-style]');
    for (var k = 0; k < btns.length; k++) {
      btns[k].setAttribute('aria-pressed', String(btns[k].getAttribute('data-style') === state.style));
    }
    var fbtns = document.querySelectorAll('[data-format]');
    for (var m = 0; m < fbtns.length; m++) {
      fbtns[m].setAttribute('aria-pressed', String(fbtns[m].getAttribute('data-format') === state.format));
    }
  })();
  stageEmpty.hidden = false;
  updateUi();

  // 테스트·검증에서 상태를 읽을 수 있게 최소한만 노출
  window.__mosaicBox = {
    state: state,
    loadSample: function () { return loadHTMLImage('/sample.png').then(setImage); },
    loadFile: loadFile,
    renderFull: renderFull
  };
})();
