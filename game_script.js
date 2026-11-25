/* ── 06 雪场试滑 / Slope Test ─────────────────────────────
   自研 H5 侧视滑雪小游戏，注入单文件网页后直接运行。
   人物 / 滑雪服 / 单板双板的扩展入口在下方 WARDROBE 配置区。
   不依赖 Lato / libGDX，不引入 GPLv3。
------------------------------------------------------------ */
(function () {
  'use strict';

  var W = 800, H = 560;
  var stage = document.getElementById('sg-stage');
  var canvas = document.getElementById('sg-canvas');
  var ctx = canvas.getContext('2d');

  // 内嵌背景图（21:9 卡通雪山）。加载失败时 drawSky 回退到手绘天空。
  var bgImg = null, bgReady = false;
  if (window.__SNOWLINE_BG__) {
    bgImg = new Image();
    bgImg.onload = function () { bgReady = true; };
    bgImg.onerror = function () { bgReady = false; };
    bgImg.src = window.__SNOWLINE_BG__;
  }
  var DPR = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = W * DPR;
  canvas.height = H * DPR;
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);

  var g$ = function (id) { return document.getElementById(id); };
  var rand = function (a, b) { return a + Math.random() * (b - a); };
  var clamp = function (v, a, b) { return Math.max(a, Math.min(b, v)); };
  var normAngle = function (a) { return Math.atan2(Math.sin(a), Math.cos(a)); };
  var mod = function (n, m) { return ((n % m) + m) % m; };
  var TAU = Math.PI * 2;

  /* =========================================================
     装备配置区 — 后续替换人物 / 滑雪服 / 单板双板，只改这里
     新增滑雪服：往 outfits 追加一项（id 唯一），并可挂到品牌映射。
     新增板型：往 boards 追加一项，并在 drawPlayer 里加绘制分支。
     ========================================================= */
  var WARDROBE = {
    outfits: [
      { id: 'red',    name: '经典红', brand: 'JOHN SNOW',    jacket: '#e8433a', jacketDark: '#b62f2a', jacketLight: '#ff8a7d', pants: '#243447', helmet: '#f8fafc', helmetDark: '#cbd5e1', glove: '#1b2a33', scarf: '#ffd166', skin: '#f2c9a0' },
      { id: 'blue',   name: '冰川蓝', brand: 'COSONE',       jacket: '#2f6fed', jacketDark: '#1e40af', jacketLight: '#7ea8ff', pants: '#1e293b', helmet: '#e0f2fe', helmetDark: '#94a3b8', glove: '#0f172a', scarf: '#fb923c', skin: '#f2c9a0' },
      { id: 'white',  name: '雪原白', brand: 'INWIND',       jacket: '#f1f5f9', jacketDark: '#cbd5e1', jacketLight: '#ffffff', pants: '#334155', helmet: '#1b2a33', helmetDark: '#0f172a', glove: '#1b2a33', scarf: '#38bdf8', skin: '#f2c9a0' },
      { id: 'green',  name: '松林绿', brand: 'ARCTIC QUEEN', jacket: '#22a45d', jacketDark: '#14532d', jacketLight: '#86efac', pants: '#1e293b', helmet: '#fef3c7', helmetDark: '#d6b677', glove: '#111827', scarf: '#fde68a', skin: '#f2c9a0' },
      { id: 'orange', name: '信号橙', brand: 'JEEP',         jacket: '#ef7c2b', jacketDark: '#9a3412', jacketLight: '#fdba74', pants: '#243447', helmet: '#fff7ed', helmetDark: '#fed7aa', glove: '#1b2a33', scarf: '#0ea5e9', skin: '#f2c9a0' }
    ],
    boards: [
      { id: 'snowboard', name: '单板', type: 'single', color: '#f5a524' },
      { id: 'skis',      name: '双板', type: 'double', color: '#38bdf8' }
    ]
  };
  var BRAND_OUTFIT = {
    'JOHN SNOW': 'red', 'COSONE': 'blue', 'INWIND': 'white',
    'ARCTIC QUEEN': 'green', 'JEEP': 'orange', 'B家': 'orange'
  };
  var chosen = { outfit: 'red', board: 'snowboard', product: -1, sound: true };
  var STORE_KEY = 'snowline-ski-game';
  /* ========================================================= */

  /* =========================================================
     声音引擎 — 纯 Web Audio 合成，不依赖任何音频文件
     包括：起跳 / 落地 / 空翻 / 撞击 / 雪崩 / 滑行摩擦 / BGM
     ========================================================= */
  var Sound = (function () {
    var actx = null, master = null, enabled = true;
    var slideSrc = null, slideGain = null, slideFilter = null;
    var bgmTimer = null, bgmStep = 0, bgmOn = false;
    var BGM = [0, 4, 7, 12, 7, 4, 9, 4, 0, 4, 7, 11, 7, 4, 2, 4]; // 半音阶简单旋律

    function ensure() {
      if (actx) return true;
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return false;
      try {
        actx = new AC();
        master = actx.createGain();
        master.gain.value = enabled ? 0.5 : 0;
        master.connect(actx.destination);
      } catch (e) { actx = null; return false; }
      return true;
    }
    function resume() {
      if (!ensure()) return;
      if (actx.state === 'suspended') { try { actx.resume(); } catch (e) {} }
    }
    // 单个音符：type 波形，dur 秒，freq 起始频率，to 结束频率（做滑音）
    function tone(freq, dur, type, vol, to, delay) {
      if (!enabled || !ensure()) return;
      resume();
      var t = actx.currentTime + (delay || 0);
      var o = actx.createOscillator(), g = actx.createGain();
      o.type = type || 'sine';
      o.frequency.setValueAtTime(freq, t);
      if (to) o.frequency.exponentialRampToValueAtTime(Math.max(20, to), t + dur);
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(Math.max(0.0002, vol || 0.18), t + 0.012);
      g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      o.connect(g); g.connect(master);
      o.start(t); o.stop(t + dur + 0.02);
    }
    // 噪声段：用于雪地、撞击、刷擦声
    function noise(dur, vol, filterFreq, q, delay) {
      if (!enabled || !ensure()) return;
      resume();
      var t = actx.currentTime + (delay || 0);
      var len = Math.max(1, Math.floor(actx.sampleRate * dur));
      var buf = actx.createBuffer(1, len, actx.sampleRate);
      var d = buf.getChannelData(0);
      for (var i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
      var src = actx.createBufferSource(); src.buffer = buf;
      var f = actx.createBiquadFilter(); f.type = 'bandpass';
      f.frequency.value = filterFreq || 1200; f.Q.value = q || 0.8;
      var g = actx.createGain();
      g.gain.setValueAtTime(Math.max(0.0002, vol || 0.15), t);
      g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      src.connect(f); f.connect(g); g.connect(master);
      src.start(t); src.stop(t + dur + 0.02);
    }

    function jump() { tone(300, 0.24, 'triangle', 0.2, 760); noise(0.18, 0.09, 2600, 0.6); }
    function land(perfect) {
      noise(0.22, 0.16, 700, 0.7);
      tone(perfect ? 620 : 190, 0.16, 'triangle', 0.2, perfect ? 1040 : 90);
      if (perfect) { tone(1240, 0.26, 'sine', 0.13, 1660, 0.06); }
    }
    function flip(n) {
      var base = 520;
      for (var i = 0; i < Math.min(3, n); i++) {
        tone(base * Math.pow(1.26, i), 0.13, 'square', 0.1, null, i * 0.07);
      }
      tone(1040, 0.22, 'sine', 0.1, 1560, 0.16);
    }
    function combo(n) {
      for (var i = 0; i < 3; i++) tone(660 * Math.pow(1.25, i), 0.12, 'triangle', 0.11, null, i * 0.06);
    }
    function crash() { noise(0.34, 0.26, 380, 0.6); tone(160, 0.32, 'sawtooth', 0.18, 52); }
    function avalanche() { noise(0.6, 0.2, 240, 0.5); tone(80, 0.5, 'sawtooth', 0.13, 42); }
    function click() { tone(760, 0.07, 'sine', 0.09, 980); }

    // 持续滑行摩擦声：音量随速度变化
    function slide(level) {
      if (!enabled) { if (slideGain) slideGain.gain.value = 0; return; }
      if (level <= 0.01) { if (slideGain) slideGain.gain.value = 0; return; }
      if (!ensure()) return;
      resume();
      if (!slideSrc) {
        var len = Math.floor(actx.sampleRate * 1.5);
        var buf = actx.createBuffer(1, len, actx.sampleRate);
        var d = buf.getChannelData(0);
        for (var i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
        slideSrc = actx.createBufferSource(); slideSrc.buffer = buf; slideSrc.loop = true;
        slideFilter = actx.createBiquadFilter(); slideFilter.type = 'bandpass';
        slideFilter.frequency.value = 1500; slideFilter.Q.value = 0.6;
        slideGain = actx.createGain(); slideGain.gain.value = 0;
        slideSrc.connect(slideFilter); slideFilter.connect(slideGain); slideGain.connect(master);
        try { slideSrc.start(); } catch (e) {}
      }
      slideFilter.frequency.value = 1100 + level * 1600;
      slideGain.gain.value = 0.055 * level;
    }

    function bgmTick() {
      if (!enabled || !bgmOn) return;
      resume();
      var semi = BGM[bgmStep % BGM.length];
      var f = 440 * Math.pow(2, semi / 12);
      tone(f, 0.2, 'triangle', 0.075);
      if (bgmStep % 4 === 0) tone(f / 2, 0.34, 'sine', 0.09);
      if (bgmStep % 2 === 1) noise(0.05, 0.02, 5200, 0.5);
      bgmStep++;
    }
    function bgmStart() {
      resume();
      if (bgmTimer || !enabled) return;
      bgmOn = true; bgmStep = 0;
      bgmTimer = setInterval(bgmTick, 235);
      bgmTick();
    }
    function bgmStop() {
      bgmOn = false;
      if (bgmTimer) { clearInterval(bgmTimer); bgmTimer = null; }
      slide(0);
    }
    function setEnabled(on) {
      enabled = !!on;
      if (master && actx) master.gain.value = enabled ? 0.5 : 0;
      if (!enabled) { slide(0); bgmStop(); }
      else if (bgmOn && !bgmTimer) { bgmTimer = setInterval(bgmTick, 235); }
    }
    return { resume: resume, jump: jump, land: land, flip: flip, combo: combo,
      crash: crash, avalanche: avalanche, click: click, slide: slide,
      bgmStart: bgmStart, bgmStop: bgmStop, setEnabled: setEnabled,
      isEnabled: function () { return enabled; } };
  })();

  function currentOutfit() {
    for (var i = 0; i < WARDROBE.outfits.length; i++) {
      if (WARDROBE.outfits[i].id === chosen.outfit) return WARDROBE.outfits[i];
    }
    return WARDROBE.outfits[0];
  }
  function currentBoard() {
    for (var i = 0; i < WARDROBE.boards.length; i++) {
      if (WARDROBE.boards[i].id === chosen.board) return WARDROBE.boards[i];
    }
    return WARDROBE.boards[0];
  }
  function saveGear() {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(chosen)); } catch (e) {}
  }
  function loadGear() {
    try {
      var raw = localStorage.getItem(STORE_KEY);
      if (!raw) return;
      var d = JSON.parse(raw);
      if (d && d.outfit) chosen.outfit = d.outfit;
      if (d && d.board) chosen.board = d.board;
      if (typeof d.product === 'number') chosen.product = d.product;
      if (typeof d.sound === 'boolean') chosen.sound = d.sound;
    } catch (e) {}
  }

  // ---- 与导购目录联动 ----
  function populateSelect() {
    var sel = g$('sg-tryon-select');
    if (!sel || typeof SUITS === 'undefined') return;
    sel.innerHTML = SUITS.map(function (p, i) {
      var nm = String(p['商品名称'] || ('款式 ' + (i + 1)));
      var short = nm.length > 30 ? nm.slice(0, 30) + '…' : nm;
      return '<option value="' + i + '">' + String(i + 1).padStart(2, '0') + ' / ' + escA(short) + '</option>';
    }).join('');
  }

  function updateTryonCard() {
    var p = (typeof SUITS !== 'undefined' && chosen.product >= 0) ? SUITS[chosen.product] : null;
    var brandEl = g$('sg-tryon-brand'), priceEl = g$('sg-tryon-price');
    var nameEl = g$('sg-tryon-name'), metaEl = g$('sg-tryon-meta');
    if (p) {
      var b = (typeof brandOf === 'function') ? brandOf(p['商品名称']) : { name: 'UNLISTED' };
      var price = num(p['售价']);
      brandEl.textContent = b.name;
      priceEl.textContent = price !== null ? '¥' + Math.round(price) : '—';
      nameEl.textContent = String(p['商品名称'] || '—');
    } else {
      brandEl.textContent = 'UNLISTED';
      priceEl.textContent = '—';
      nameEl.textContent = '尚未选择装备 · 使用默认外观';
    }
    metaEl.textContent = currentOutfit().name + ' / ' + currentBoard().name;
    var sel = g$('sg-tryon-select');
    if (sel && chosen.product >= 0 && sel.value !== String(chosen.product)) sel.value = String(chosen.product);
  }

  function applyTryon(index) {
    var p = (typeof SUITS !== 'undefined') ? SUITS[index] : null;
    if (!p) return;
    var b = (typeof brandOf === 'function') ? brandOf(p['商品名称']) : { name: 'UNLISTED' };
    chosen.outfit = BRAND_OUTFIT[b.name] || 'red';
    var ride = String(p['适配滑行类型'] || '');
    chosen.board = ride.indexOf('双板') >= 0 ? 'skis' : 'snowboard';
    chosen.product = index;
    updateTryonCard();
    saveGear();
    buildChips();
  }

  function renderChipSet(id, list, key) {
    var el = g$(id);
    if (!el) return;
    el.innerHTML = '';
    list.forEach(function (o) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'sg-chip';
      btn.setAttribute('aria-pressed', chosen[key] === o.id ? 'true' : 'false');
      if (key === 'outfit') {
        var dot = document.createElement('span');
        dot.className = 'sg-dot';
        dot.style.background = o.jacket;
        btn.appendChild(dot);
      }
      btn.appendChild(document.createTextNode(o.name));
      btn.onclick = function () {
        chosen[key] = o.id;
        saveGear();
        updateTryonCard();
        buildChips();
      };
      el.appendChild(btn);
    });
  }
  function buildChips() {
    renderChipSet('sg-outfit-chips', WARDROBE.outfits, 'outfit');
    renderChipSet('sg-board-chips', WARDROBE.boards, 'board');
    renderChipSet('sg-menu-outfit', WARDROBE.outfits, 'outfit');
    renderChipSet('sg-menu-board', WARDROBE.boards, 'board');
  }

  // ---- 菜单 / 结算 ----
  function soundLabel() { return chosen.sound ? '♪ 声音：开' : '♪ 声音：关'; }
  function bindSoundBtn() {
    var el = g$('sg-sound-btn');
    if (!el) return;
    el.textContent = soundLabel();
    el.setAttribute('aria-pressed', chosen.sound ? 'true' : 'false');
    el.onclick = function () {
      chosen.sound = !chosen.sound;
      Sound.setEnabled(chosen.sound);
      saveGear();
      if (chosen.sound) Sound.click();
      bindSoundBtn();
      bindSoundHud();
    };
  }
  function bindSoundHud() {
    var el = g$('sg-sound-hud');
    if (!el) return;
    el.textContent = chosen.sound ? '♪' : '♪̸';
    el.setAttribute('aria-label', chosen.sound ? '关闭声音' : '打开声音');
    el.title = chosen.sound ? '关闭声音' : '打开声音';
  }

  var MENU_HTML =
    '<div class="sg-card">' +
      '<span class="sg-badge">Side view · H5 · SNOWLINE</span>' +
      '<h3>雪道飞驰</h3>' +
      '<p class="sg-sub">长坡加速，看到 JUMP 旗就起跳——大跳台能飞得很高。厚描边卡通滑手、雪雾拖尾和空翻连击；越过大石头与小石头，别被翻滚的雪崩追上。带起跳、落地、空翻、撞击音效和背景音乐。</p>' +
      '<div class="sg-gear-row">' +
        '<div><span class="sg-label">滑雪服 / Outfit</span><div class="sg-chips" id="sg-menu-outfit"></div></div>' +
        '<div><span class="sg-label">板型 / Board</span><div class="sg-chips" id="sg-menu-board"></div></div>' +
      '</div>' +
      '<button type="button" class="sg-btn" id="sg-start-btn">开始滑雪 ↗</button>' +
      '<button type="button" class="sg-btn ghost" id="sg-sound-btn" aria-pressed="true">♪ 声音：开</button>' +
      '<div class="sg-hint">← → 压低 / 加速　空格 / ↑ 起跳（速度越快跳越高）　空中 ← 后空翻 / → 前空翻（慢速，松手自动回正）<br>手机：拖动转向，点按跳跃，或用屏幕按钮</div>' +
    '</div>';

  function showMenu() {
    state = 'menu';
    Sound.bgmStop();
    g$('sg-overlay').innerHTML = MENU_HTML;
    g$('sg-overlay').classList.remove('sg-hidden');
    g$('sg-hud').classList.add('sg-hidden');
    g$('sg-touch').classList.add('sg-hidden');
    buildChips();
    bindSoundBtn();
    g$('sg-start-btn').onclick = start;
  }

  function gameOver() {
    state = 'over';
    g$('sg-overlay').innerHTML =
      '<div class="sg-card">' +
        '<span class="sg-badge">本局结束 / Run over</span>' +
        '<h3>摔倒了！</h3>' +
        '<div class="sg-stats">' +
          '<div class="sg-stat"><b>' + score + '</b><span>得分</span></div>' +
          '<div class="sg-stat"><b>' + Math.floor(distance) + 'm</b><span>距离</span></div>' +
          '<div class="sg-stat"><b>' + flipCount + '</b><span>空翻</span></div>' +
        '</div>' +
        '<button type="button" class="sg-btn" id="sg-restart-btn">再来一局</button>' +
        '<button type="button" class="sg-btn ghost" id="sg-menu-btn">更换装备</button>' +
        '<button type="button" class="sg-btn ghost" id="sg-sound-btn" aria-pressed="true">♪ 声音：开</button>' +
      '</div>';
    g$('sg-overlay').classList.remove('sg-hidden');
    g$('sg-hud').classList.add('sg-hidden');
    g$('sg-touch').classList.add('sg-hidden');
    bindSoundBtn();
    g$('sg-restart-btn').onclick = start;
    g$('sg-menu-btn').onclick = showMenu;
  }

  // ---- 地形：长缓坡 + 大跳台（去掉密集的小山坡）----
  var KICK_PERIOD = 1900;
  var KICK_FIRST = 1425;
  var KICK_W = 115;
  var KICK_H = 125;

  // 跳台中心的世界坐标，和 kickD 保持同一套周期
  function kickOffset(x) {
    return mod(x - KICK_FIRST + KICK_PERIOD / 2, KICK_PERIOD) - KICK_PERIOD / 2;
  }
  function kickD(x) { return kickOffset(x) / KICK_W; }
  function kickerY(x) {
    var d = kickD(x);
    return -KICK_H * Math.exp(-d * d);
  }
  function kickerSlope(x) {
    var d = kickD(x);
    return (2 * KICK_H / KICK_W) * d * Math.exp(-d * d);
  }
  function nearKicker(x, pad) {
    return Math.abs(kickOffset(x)) < (pad || 280);
  }
  function groundY(x) {
    return 150 + x * 0.135
      + 88 * Math.sin(x * 0.0016 + 0.6)
      + 14 * Math.sin(x * 0.0042 + 2.2)
      + kickerY(x);
  }
  function slopeAt(x) {
    return 0.135
      + 88 * 0.0016 * Math.cos(x * 0.0016 + 0.6)
      + 14 * 0.0042 * Math.cos(x * 0.0042 + 2.2)
      + kickerSlope(x);
  }

  // ---- 状态 ----
  var GRAVITY = 1150; // 滞空更久，慢速空翻也能转完一整圈
  var state = 'menu', time = 0, lastTime = 0, shake = 0;
  var distance = 0, score = 0, flipBonus = 0, flipCount = 0, health = 3, invincible = 0;
  var combo = 0, comboTimer = 0, crashAnim = 0;
  var camX = 0, camY = 0, avaX = -560, nextObstacle = 700;
  var obstacles = [], popups = [], flakes = [], spray = [], dust = [];
  var p = { x: 0, y: 0, vx: 220, vy: 0, angle: 0, spin: 0, airRot: 0, onGround: true };
  // 动作状态机：各计时器由事件触发后随时间衰减，drawPlayer 据此切换姿态
  var animPose = {
    land: 0,    // 落地屈膝缓冲
    jump: 0,    // 起跳伸展
    cheer: 0,   // 庆祝/连击举手
    crash: 0,   // 摔倒翻滚
    air: 0,     // 空中舒展
    crouch: 0   // 加速下蹲
  };
  function firePose(name, v) { animPose[name] = Math.max(animPose[name], v === undefined ? 1 : v); }

  for (var fi = 0; fi < 70; fi++) {
    flakes.push({ x: rand(0, W), y: rand(0, H), r: rand(1, 3), sp: rand(18, 46), ph: rand(0, 6.28) });
  }

  function reset() {
    distance = 0; score = 0; flipBonus = 0; flipCount = 0; health = 3; invincible = 0;
    combo = 0; comboTimer = 0; crashAnim = 0; shake = 0; avaX = -560; nextObstacle = 700;
    p.x = 0; p.y = groundY(0); p.vx = 220; p.vy = 0;
    p.angle = Math.atan(slopeAt(0)); p.spin = 0; p.airRot = 0; p.onGround = true;
    for (var pk in animPose) animPose[pk] = 0;
    camX = p.x - 190; camY = p.y - H * 0.52;
    obstacles = []; popups = []; spray = []; dust = [];
  }

  function start() {
    reset();
    state = 'playing';
    Sound.setEnabled(chosen.sound);
    Sound.resume();
    Sound.bgmStart();
    g$('sg-overlay').classList.add('sg-hidden');
    g$('sg-hud').classList.remove('sg-hidden');
    g$('sg-touch').classList.remove('sg-hidden');
    bindSoundHud();
    stage.focus();
  }

  function addPopup(text, x, y, color, size) {
    popups.push({ text: text, x: x, y: y, color: color, life: 1.3, size: size || 20 });
  }

  function burstSnow(x, y, n, spread) {
    spread = spread || 150;
    for (var i = 0; i < n; i++) {
      dust.push({
        x: x + rand(-12, 12), y: y + rand(-4, 4),
        vx: rand(-spread, spread * 0.55), vy: -rand(35, 190),
        life: rand(0.35, 0.75), size: rand(2, 6.5)
      });
    }
  }

  function crash(msg) {
    if (invincible > 0 || state !== 'playing') return;
    health--;
    invincible = 1.5;
    crashAnim = 1;
    firePose('crash', 1);
    animPose.cheer = 0;
    shake = 18;
    combo = 0; comboTimer = 0;
    burstSnow(p.x, p.y, 26, 230);
    addPopup(msg, 210, H * 0.42, '#e2451b', 22);
    Sound.crash();
    if (health <= 0) gameOver();
  }

  function jump() {
    if (state !== 'playing' || !p.onGround) return;
    var th = Math.atan(slopeAt(p.x));
    var power = 680 + Math.min(200, Math.max(0, p.vx - 220) * 0.5);
    if (nearKicker(p.x, 190)) power += 110; // 跳台起跳再加一把
    p.vy -= power; // 垂直起跳，不被陡坡角度抵消
    p.vx += 120 * Math.max(0.35, Math.cos(th));
    p.y -= 6;
    p.onGround = false;
    p.spin = 0; p.airRot = 0;
    p.angle = clamp(th, -0.32, 0.32); // 起跳就抬头，不要在跳台上倒着飞出去
    firePose('jump', 1); // 起跳伸展动作
    burstSnow(p.x, p.y, 16, 150);
    Sound.jump();
  }

  // ---- 输入：只在游戏区域获得焦点/悬停时接管键盘 ----
  var keys = { left: false, right: false, down: false };
  var dragDir = 0, touchStartX = null, touchMoved = 0;

  function keyboardMine() {
    return state === 'playing' && (stage.matches(':hover') || stage.contains(document.activeElement));
  }
  document.addEventListener('keydown', function (e) {
    if (state !== 'playing' && stage.contains(document.activeElement) &&
        (e.code === 'Space' || e.code === 'Enter')) {
      start(); e.preventDefault(); return;
    }
    if (!keyboardMine()) return;
    if (e.code === 'ArrowLeft' || e.code === 'KeyA') keys.left = true;
    if (e.code === 'ArrowRight' || e.code === 'KeyD') keys.right = true;
    if (e.code === 'ArrowDown' || e.code === 'KeyS') keys.down = true;
    if (e.code === 'Space' || e.code === 'ArrowUp' || e.code === 'KeyW') jump();
    if (['ArrowLeft', 'ArrowRight', 'ArrowDown', 'ArrowUp', 'Space'].indexOf(e.code) >= 0) e.preventDefault();
  });
  document.addEventListener('keyup', function (e) {
    if (e.code === 'ArrowLeft' || e.code === 'KeyA') keys.left = false;
    if (e.code === 'ArrowRight' || e.code === 'KeyD') keys.right = false;
    if (e.code === 'ArrowDown' || e.code === 'KeyS') keys.down = false;
  });

  function toLocalX(e) {
    var r = canvas.getBoundingClientRect();
    return (e.clientX - r.left) / r.width * W;
  }
  canvas.addEventListener('pointerdown', function (e) {
    if (state !== 'playing') return;
    touchStartX = toLocalX(e); touchMoved = 0;
    try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
  });
  canvas.addEventListener('pointermove', function (e) {
    if (touchStartX === null) return;
    var dx = toLocalX(e) - touchStartX;
    touchMoved = Math.max(touchMoved, Math.abs(dx));
    dragDir = Math.abs(dx) > 18 ? Math.sign(dx) : 0;
  });
  ['pointerup', 'pointercancel'].forEach(function (t) {
    canvas.addEventListener(t, function () {
      if (touchStartX !== null && touchMoved < 18) jump();
      touchStartX = null; dragDir = 0;
    });
  });

  function bindMove(id, key) {
    var el = g$(id);
    if (!el) return;
    el.addEventListener('pointerdown', function (e) { keys[key] = true; el.classList.add('pressed'); e.preventDefault(); });
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (t) {
      el.addEventListener(t, function () { keys[key] = false; el.classList.remove('pressed'); });
    });
  }
  bindMove('sg-left', 'left');
  bindMove('sg-right', 'right');
  if (g$('sg-jump')) g$('sg-jump').addEventListener('pointerdown', function (e) { jump(); e.preventDefault(); });

  // ---- 更新 ----
  function update(dt) {
    var steer = 0;
    if (keys.left) steer -= 1;
    if (keys.right) steer += 1;
    if (dragDir !== 0) steer = dragDir;
    var wasGround = p.onGround;

    if (steer > 0) p.vx += 260 * dt;
    else if (steer < 0) p.vx -= 390 * dt;
    if (keys.down) p.vx -= 490 * dt;

    p.vy += GRAVITY * dt;
    p.x += p.vx * dt;
    p.y += p.vy * dt;

    var gy = groundY(p.x);
    if (p.y >= gy) {
      var th = Math.atan(slopeAt(p.x));
      var tx = Math.cos(th), ty = Math.sin(th);
      var vt = p.vx * tx + p.vy * ty;

      if (!wasGround) {
        // 宽容一点：慢速翻转转够八成圈就算一整周
        var flips = Math.floor((Math.abs(p.airRot) + 1.3) / TAU);
        var diff = Math.abs(normAngle(p.angle - th));
        var limit = flips > 0 ? 2.0 : 1.6;
        if (diff > limit) {
          crash('落地失败!');
          vt *= 0.35;
          burstSnow(p.x, gy, 22, 190);
        } else {
          var perfect = diff < 0.28;
          if (flips > 0) {
            flipCount += flips;
            combo++;
            comboTimer = 2.4;
            var gain = flips * 200 * (perfect ? 2 : 1);
            flipBonus += gain;
            p.vx += 70;
            var flipName = p.airRot >= 0 ? '前空翻' : '后空翻'; // → 前翻，← 后翻
            addPopup((perfect ? 'PERFECT ' : '') + flipName + ' ×' + flips + ' +' + gain, 210, H * 0.34, '#e2451b', perfect ? 24 : 21);
            firePose('cheer', 1);
            Sound.flip(flips);
          } else if (perfect) {
            combo++;
            comboTimer = 2.4;
            flipBonus += 100;
            p.vx += 45;
            firePose('cheer', 0.85);
            addPopup('完美落地 +100', 210, H * 0.36, '#2e6b91', 20);
          }
          if (combo >= 3) { addPopup(combo + ' COMBO!', 210, H * 0.27, '#f59e0b', 19); firePose('cheer', 1); Sound.combo(combo); }
          if (flips === 0) Sound.land(perfect);
          burstSnow(p.x, gy, 14, 140);
        }
      }

      vt = clamp(vt, 0, 760);
      vt -= 42 * dt;
      if (vt < 0) vt = 0;
      p.vx = vt * tx;
      p.vy = vt * ty;
    p.y = gy;
    p.onGround = true;
    animPose.land = 1; // 落地屈膝缓冲动作
    // 卡通角色不跟着陡坡竖起来，视觉上始终保持滑手姿态
      p.angle += (clamp(th, -0.55, 0.55) - p.angle) * Math.min(1, dt * 15);
      p.spin = 0;
      p.airRot = 0;
    } else {
      if (wasGround) { p.angle = clamp(p.angle, -0.4, 0.4); p.spin = 0; } // 被跳台弹飞时也抬头
      p.onGround = false;
      if (steer !== 0) p.spin += steer * 1500 * dt;
      p.spin *= Math.exp((steer !== 0 ? -0.5 : -3.4) * dt);
      p.spin = clamp(p.spin, -5.5, 5.5); // 约 0.9 转/秒，比之前慢四成，能看清是前翻还是后翻
      p.angle += p.spin * dt;
      p.airRot += p.spin * dt;
      // 松开方向键时自动回正到落点坡角，大跳台后才不会莫名其妙摔
      if (Math.abs(p.spin) < 1.2) {
        var landTh = clamp(Math.atan(slopeAt(p.x + p.vx * 0.2)), -0.65, 0.65);
        p.angle += (landTh - p.angle) * Math.min(1, dt * 7);
      }
    }

    if (p.onGround && p.vx > 150) {
      var n = p.vx > 430 ? 3 : 2;
      for (var si = 0; si < n; si++) {
        spray.push({
          x: p.x - 22 + rand(-8, 8), y: p.y + 2,
          vx: -p.vx * rand(0.18, 0.34) + rand(-30, 30),
          vy: -rand(35, 130), life: rand(0.25, 0.58), size: rand(1.5, 4.5)
        });
      }
    }

    if (invincible > 0) invincible -= dt;
    if (crashAnim > 0) crashAnim -= dt * 1.6;

    // 动作计时器衰减
    animPose.jump = Math.max(0, animPose.jump - dt * 2.6);
    animPose.land = Math.max(0, animPose.land - dt * 3.2);
    animPose.cheer = Math.max(0, animPose.cheer - dt * 1.1);
    animPose.crash = Math.max(0, animPose.crash - dt * 1.6);
    animPose.air = p.onGround ? Math.max(0, animPose.air - dt * 3) : Math.min(1, animPose.air + dt * 4);
    animPose.crouch = (p.onGround && keys.down) ? Math.min(1, animPose.crouch + dt * 5) : Math.max(0, animPose.crouch - dt * 4);

    if (comboTimer > 0) { comboTimer -= dt; if (comboTimer <= 0) combo = 0; }

    distance += Math.max(0, p.vx) * dt / 12;
    score = Math.floor(distance) + flipBonus;

    nextObstacle -= p.vx * dt;
    if (nextObstacle <= 0) {
      var ox = p.x + rand(760, 1080);
      var guard = 0;
      while (nearKicker(ox, 320) && guard++ < 6) ox += 260; // 跳台前后留空，专门留给腾空
      obstacles.push({ x: ox, type: Math.random() < 0.58 ? 'boulder' : 'pebble', hit: false });
      nextObstacle = rand(900, 1500);
    }
    obstacles.forEach(function (o) {
      if (o.hit) return;
      var oy = groundY(o.x);
      var big = o.type === 'boulder';
      if (Math.abs(p.x - o.x) < (big ? 30 : 15) && p.y > oy - (big ? 58 : 22) && p.y < oy + 24 && p.onGround) {
        o.hit = true;
        crash(big ? '撞上大石头!' : '撞上小石头!');
        p.vx *= big ? 0.4 : 0.62;
      }
    });
    obstacles = obstacles.filter(function (o) { return o.x > p.x - 280; });

    // 滑行摩擦声：只在贴地且有速度时响
    Sound.slide(p.onGround ? clamp((p.vx - 90) / 520, 0, 1) : 0);

    avaX += (285 + Math.min(120, distance * 0.011)) * dt;
    if (p.x - avaX < 28) {
      if (invincible <= 0) Sound.avalanche();
      crash('被雪崩追上!');
      avaX = p.x - 590;
      p.vx = 260;
    }

    camX = p.x - 190 + clamp((p.vx - 220) * 0.14, 0, 70);
    // 腾空时镜头少跟一点，让玩家真的看得出飞了多高
    var camTargetY = p.y - H * 0.52;
    var camFloorY = groundY(p.x + Math.max(0, p.vx) * 0.1) - H * 0.52 - 170;
    camY += (Math.max(camTargetY, camFloorY) - camY) * Math.min(1, dt * 7);

    popups.forEach(function (q) { q.y -= 34 * dt; q.life -= dt; });
    popups = popups.filter(function (q) { return q.life > 0; });
    [spray, dust].forEach(function (arr) {
      arr.forEach(function (s) {
        s.x += s.vx * dt;
        s.y += s.vy * dt;
        s.vy += 520 * dt;
        s.life -= dt;
      });
    });
    spray = spray.filter(function (s) { return s.life > 0; });
    dust = dust.filter(function (s) { return s.life > 0; });
    flakes.forEach(function (f) {
      f.y += f.sp * dt;
      f.x -= (f.sp * 0.35 + 12) * dt;
      if (f.y > H + 4) { f.y = -4; f.x = rand(0, W); }
      if (f.x < -4) f.x = W + 4;
    });
  }

  // ---- 绘制工具 ----
  function roundRect(x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }
  function poly(points, fill, stroke, lw) {
    ctx.beginPath();
    ctx.moveTo(points[0][0], points[0][1]);
    for (var i = 1; i < points.length; i++) ctx.lineTo(points[i][0], points[i][1]);
    ctx.closePath();
    ctx.fillStyle = fill; ctx.fill();
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw || 2; ctx.stroke(); }
  }

  function drawSky() {
    // 每帧先铺满清屏，杜绝 shake 平移或边缘空隙导致的上一帧残留（残影）。
    ctx.fillStyle = '#8fd0ee';
    ctx.fillRect(-40, -40, W + 80, H + 80);

    if (bgReady) {
      // cover 整个画布：按高度铺满（bh === H），宽度溢出用偏移裁切。
      // 关键——背景必须每帧覆盖整块画布，否则未覆盖区域会残留上一帧，形成残影/拖影。
      var scale = Math.max(W / bgImg.width, H / bgImg.height);
      var bw = bgImg.width * scale;
      var bh = bgImg.height * scale;
      // 固定基础偏移让太阳与主峰入镜，叠加极小视差，太阳始终可见。
      var baseOff = Math.min(0, W - bw) * 0.72;
      var dx = baseOff + clamp(-camX * 0.012, -38, 38);
      ctx.drawImage(bgImg, dx, 0, bw, bh);
      return; // 图片已含远山/松林/云，不再叠加手绘远景
    }

    // 回退：内嵌图不可用时，画原本的手绘天空。
    var g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, '#69b9e6');
    g.addColorStop(0.48, '#cfe8f7');
    g.addColorStop(1, '#f8fcff');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);

    ctx.fillStyle = 'rgba(255,214,120,.28)';
    ctx.beginPath(); ctx.arc(W - 112, 86, 56, 0, TAU); ctx.fill();
    ctx.fillStyle = '#ffd36e';
    ctx.beginPath(); ctx.arc(W - 112, 86, 31, 0, TAU); ctx.fill();

    [[0.0040, 78, 148, 0.18, 'rgba(96,148,200,.42)'],
     [0.0066, 52, 205, 0.40, 'rgba(62,120,172,.48)']].forEach(function (m) {
      var f = m[0], amp = m[1], base = m[2], par = m[3];
      ctx.beginPath(); ctx.moveTo(0, H);
      for (var sx = 0; sx <= W; sx += 9) {
        var wx = sx + camX * par;
        var peak = Math.abs(Math.sin(wx * f + 0.5));
        var y = base + amp * 0.6 - amp * peak + amp * 0.14 * Math.sin(wx * f * 3.1 + 1);
        ctx.lineTo(sx, y);
      }
      ctx.lineTo(W, H); ctx.closePath();
      ctx.fillStyle = m[4]; ctx.fill();
    });

    ctx.fillStyle = 'rgba(36,85,112,.24)';
    var spacing = 86, off = mod(-camX * 0.34, spacing);
    for (var x = off - spacing; x < W + spacing; x += spacing) {
      var seed = Math.floor((x + camX * 0.34) / spacing);
      var h = 32 + mod(seed * 37, 26);
      var tw = h * 0.42, base = 322;
      ctx.beginPath();
      ctx.moveTo(x, base - h); ctx.lineTo(x + tw, base); ctx.lineTo(x - tw, base);
      ctx.closePath(); ctx.fill();
      poly([[x, base - h - 9], [x + tw * 0.72, base - h + 2], [x - tw * 0.72, base - h + 2]],
        'rgba(255,255,255,.62)', null, 0);
    }

    ctx.fillStyle = 'rgba(255,255,255,.78)';
    for (var i = 0; i < 4; i++) {
      var cx = mod(i * 260 - camX * 0.12 + 200, W + 320) - 150;
      var cy = 66 + (i % 3) * 44;
      ctx.beginPath();
      ctx.ellipse(cx, cy, 50, 15, 0, 0, TAU);
      ctx.ellipse(cx + 27, cy - 10, 31, 17, 0, 0, TAU);
      ctx.ellipse(cx - 25, cy - 4, 26, 12, 0, 0, TAU);
      ctx.fill();
    }
  }

  function drawTerrain() {
    var start = Math.floor(camX / 5) * 5 - 5, end = camX + W + 10;
    var x, sx, sy;
    ctx.beginPath();
    ctx.moveTo(start - camX, H + 10);
    for (x = start; x <= end; x += 5) ctx.lineTo(x - camX, groundY(x) - camY);
    ctx.lineTo(end - camX, H + 10);
    ctx.closePath();
    ctx.fillStyle = '#ffffff'; ctx.fill();

    ctx.beginPath();
    for (x = start; x <= end; x += 5) {
      sx = x - camX; sy = groundY(x) - camY + 9;
      if (x === start) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
    }
    ctx.strokeStyle = 'rgba(147,197,253,.85)'; ctx.lineWidth = 8; ctx.stroke();

    ctx.beginPath();
    for (x = start; x <= end; x += 5) {
      sx = x - camX; sy = groundY(x) - camY;
      if (x === start) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
    }
    ctx.strokeStyle = '#94a3b8'; ctx.lineWidth = 2.5; ctx.stroke();

    ctx.strokeStyle = 'rgba(148,163,184,.35)'; ctx.lineWidth = 1.5;
    for (x = Math.floor(start / 60) * 60; x <= end; x += 60) {
      sx = x - camX;
      var sl = slopeAt(x);
      ctx.beginPath();
      ctx.moveTo(sx, groundY(x) - camY + 17);
      ctx.lineTo(sx + 24, groundY(x + 24) - camY + 17 + sl * 2);
      ctx.stroke();
    }
    ctx.fillStyle = 'rgba(255,255,255,.95)';
    for (x = Math.floor(start / 170) * 170; x <= end; x += 170) {
      sx = x - camX;
      ctx.beginPath();
      ctx.ellipse(sx + 40, groundY(x) - camY + 26, 4, 1.5, -0.3, 0, TAU);
      ctx.fill();
    }

    // 跳台标记：两面小旗 + JUMP，提醒玩家这里能起飞
    var k0 = Math.floor((camX - 200 - KICK_FIRST) / KICK_PERIOD);
    ctx.save();
    ctx.textAlign = 'center';
    ctx.lineJoin = 'round';
    for (var ki = k0; ki <= k0 + 2; ki++) {
      var kx = KICK_FIRST + ki * KICK_PERIOD;
      var ksx = kx - camX;
      if (ksx < -130 || ksx > W + 130) continue;
      var ky = groundY(kx) - camY;
      [-48, 48].forEach(function (off, idx) {
        var fx = ksx + off, fy = groundY(kx + off) - camY;
        ctx.strokeStyle = '#1b2a33'; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.moveTo(fx, fy - 2); ctx.lineTo(fx, fy - 32); ctx.stroke();
        poly([[fx, fy - 32], [fx + (idx ? -17 : 17), fy - 27], [fx, fy - 21]],
          idx ? '#2f6fed' : '#e8433a', '#1b2a33', 1.5);
      });
      ctx.font = '800 16px "Barlow Condensed", system-ui, sans-serif';
      ctx.lineWidth = 4.5; ctx.strokeStyle = '#1b2a33';
      ctx.strokeText('JUMP', ksx, ky - 46);
      ctx.fillStyle = '#f59e0b';
      ctx.fillText('JUMP', ksx, ky - 46);
    }
    ctx.restore();
  }

  function drawObstacles() {
    obstacles.forEach(function (o) {
      var sx = o.x - camX, sy = groundY(o.x) - camY;
      if (sx < -80 || sx > W + 80) return;
      ctx.save(); ctx.translate(sx, sy);
      if (o.type === 'boulder') {
        // 大石头：必须跳起来才能过
        ctx.fillStyle = 'rgba(15,23,42,.14)';
        ctx.beginPath(); ctx.ellipse(2, 3, 36, 8, 0, 0, TAU); ctx.fill();
        poly([[-33, 0], [-28, -26], [-14, -46], [4, -56], [22, -42], [32, -14], [34, 0]], '#64748b', '#1b2a33', 3);
        poly([[-28, -26], [-14, -46], [4, -56], [-6, -34]], '#94a3b8', null, 0);
        poly([[4, -56], [22, -42], [32, -14], [10, -30]], '#475569', null, 0);
        poly([[-14, -46], [4, -56], [14, -49], [-2, -40]], '#ffffff', null, 0);
        ctx.strokeStyle = '#1b2a33'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(-10, -36); ctx.lineTo(-2, -30); ctx.moveTo(14, -28); ctx.lineTo(20, -20); ctx.stroke();
      } else {
        // 小石头：低矮，轻轻一跳就过
        ctx.fillStyle = 'rgba(15,23,42,.12)';
        ctx.beginPath(); ctx.ellipse(1, 3, 17, 5, 0, 0, TAU); ctx.fill();
        poly([[-15, 0], [-12, -11], [-3, -20], [9, -15], [15, -3], [16, 0]], '#94a3b8', '#1b2a33', 2.5);
        poly([[-12, -11], [-3, -20], [5, -17], [-3, -12]], '#e2e8f0', null, 0);
        poly([[-3, -20], [9, -15], [15, -3], [4, -12]], '#64748b', null, 0);
        poly([[-6, -19], [-3, -22], [2, -21], [-1, -17]], '#ffffff', null, 0);
      }
      ctx.restore();
    });
  }

  function drawAvalanche() {
    var sx = avaX - camX;
    if (sx > 80) return;
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(-12, -12);
    ctx.lineTo(sx + 50, -12);
    for (var y = -12; y <= H + 24; y += 14) {
      ctx.lineTo(sx + 28 + 16 * Math.sin(y * 0.045 + time * 6) + 9 * Math.sin(y * 0.11 - time * 4), y);
    }
    ctx.lineTo(-12, H + 24);
    ctx.closePath();
    ctx.fillStyle = '#f8fafc'; ctx.fill();
    ctx.strokeStyle = '#cbd5e1'; ctx.lineWidth = 2.5; ctx.stroke();

    for (var i = 0; i < 9; i++) {
      var yy = mod(i * 74 + time * 46, H + 90) - 45;
      var rr = 12 + mod(i * 13, 16);
      var xx = sx + 16 + 13 * Math.sin(yy * 0.05 + time * 5) + mod(i * 29, 18);
      ctx.beginPath(); ctx.arc(xx, yy, rr, 0, TAU);
      ctx.fillStyle = 'rgba(255,255,255,.96)'; ctx.fill();
      ctx.strokeStyle = 'rgba(148,163,184,.7)'; ctx.lineWidth = 1.5; ctx.stroke();
    }
    ctx.restore();
  }

  function drawParticles() {
    ctx.save();
    [dust, spray].forEach(function (arr, layer) {
      arr.forEach(function (s) {
        ctx.globalAlpha = clamp(s.life * 1.7, 0, 0.95);
        ctx.fillStyle = layer === 0 ? '#ffffff' : 'rgba(224,242,254,.95)';
        ctx.beginPath();
        ctx.arc(s.x - camX, s.y - camY, s.size, 0, TAU);
        ctx.fill();
      });
    });
    ctx.globalAlpha = 1;
    ctx.restore();
  }

  // 空中时在地面画落点阴影，方便判断大跳台的落点
  function drawLandingShadow() {
    if (state !== 'playing' || p.onGround) return;
    var h = clamp((groundY(p.x) - p.y) / 280, 0, 1);
    ctx.save();
    ctx.globalAlpha = 0.3 * (1 - h * 0.62);
    ctx.fillStyle = '#1b2a33';
    ctx.beginPath();
    ctx.ellipse(p.x - camX, groundY(p.x) - camY + 5, 30 - h * 11, 6 - h * 2, 0, 0, TAU);
    ctx.fill();
    ctx.restore();
  }

  // 卡通滑手：板 / 腿 / 躯干 / 手臂 / 头盔 / 围巾
  function drawPlayer() {
    var o = currentOutfit(), b = currentBoard();
    var speedFactor = clamp((p.vx - 180) / 420, 0, 1);
    var A = animPose;
    var cheer = A.cheer, landSq = A.land, jumpEx = A.jump, crouchPose = A.crouch;
    var airPose = A.air;
    var bob = p.onGround ? Math.sin(time * 15) * 1.7 * speedFactor : 0;
    // 下蹲：加速 + 手动下蹲 + 落地屈膝缓冲；起跳时身体拉长
    var crouch = p.onGround ? (0.3 + speedFactor * 0.3 + crouchPose * 0.5 + landSq * 0.65 - jumpEx * 0.55) : 0;
    crouch = clamp(crouch, -0.5, 1.6);
    var airTuck = p.onGround ? 0 : clamp(Math.abs(p.airRot) / 4, 0, 1);
    var crashPose = Math.max(clamp(crashAnim, 0, 1), A.crash);
    var dark = '#1b2a33';
    // 庆祝时整体轻微上抬，落地时下沉
    var lift = cheer * 3 - landSq * 4 - crouchPose * 2;

    ctx.save();
    ctx.translate(p.x - camX, p.y - camY + lift);
    ctx.rotate(p.angle + (crashPose > 0 ? Math.sin(time * 26) * 0.55 * crashPose : 0));

    ctx.fillStyle = 'rgba(15,23,42,.14)';
    ctx.beginPath(); ctx.ellipse(-2, 7, p.onGround ? 34 : 24, p.onGround ? 6 : 4, 0, 0, TAU); ctx.fill();

    if (b.type === 'single') {
      roundRect(-35, -3, 70, 10, 5);
      ctx.fillStyle = b.color; ctx.fill();
      ctx.strokeStyle = dark; ctx.lineWidth = 2.5; ctx.stroke();
      roundRect(-28, -1, 56, 2.5, 1);
      ctx.fillStyle = 'rgba(255,255,255,.65)'; ctx.fill();
      [-13, 13].forEach(function (bx) {
        roundRect(bx - 5, -6, 10, 6, 2);
        ctx.fillStyle = dark; ctx.fill();
      });
    } else {
      [-4, 4].forEach(function (dy) {
        ctx.beginPath();
        ctx.moveTo(-35, dy + 2);
        ctx.lineTo(29, dy + 2);
        ctx.quadraticCurveTo(37, dy + 1, 34, dy - 5);
        ctx.lineTo(27, dy - 1);
        ctx.lineTo(-35, dy - 1);
        ctx.closePath();
        ctx.fillStyle = b.color; ctx.fill();
        ctx.strokeStyle = dark; ctx.lineWidth = 2; ctx.stroke();
        roundRect(-6, dy - 3, 12, 4, 1.5);
        ctx.fillStyle = dark; ctx.fill();
      });
    }

    var hipY = -31 + bob * 0.4 + airTuck * 3 + landSq * 3 + jumpEx * 3 - cheer * 2;
    var kneeY = -19 + crouch * 6 - airTuck * 9 + crashPose * 6 - jumpEx * 4 + cheer * 3;
    var footY = -5;

    var scarfY = -51 + bob;
    ctx.strokeStyle = dark; ctx.lineWidth = 8; ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(-3, scarfY);
    ctx.quadraticCurveTo(-24 + Math.sin(time * 12) * 6, scarfY - 6, -40 + Math.sin(time * 9) * 8, scarfY + 10 + speedFactor * 5);
    ctx.stroke();
    ctx.strokeStyle = o.scarf; ctx.lineWidth = 5.5; ctx.stroke();
    ctx.strokeStyle = dark; ctx.lineWidth = 7;
    ctx.beginPath();
    ctx.moveTo(-1, scarfY + 2);
    ctx.quadraticCurveTo(-19 + Math.sin(time * 10 + 1) * 5, scarfY + 6, -33 + Math.sin(time * 8) * 6, scarfY + 17);
    ctx.stroke();
    ctx.strokeStyle = o.scarf; ctx.lineWidth = 4.5; ctx.stroke();

    function limbPath() {
      ctx.beginPath();
      ctx.moveTo(-8, hipY); ctx.lineTo(-11 - crashPose * 6, kneeY); ctx.lineTo(-13 - crashPose * 10, footY);
      ctx.moveTo(9, hipY); ctx.lineTo(11 + crashPose * 5, kneeY); ctx.lineTo(13 + crashPose * 9, footY);
    }
    ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    limbPath(); ctx.strokeStyle = dark; ctx.lineWidth = 13; ctx.stroke();
    limbPath(); ctx.strokeStyle = o.pants; ctx.lineWidth = 9; ctx.stroke();
    ctx.fillStyle = o.glove;
    roundRect(-19 - crashPose * 8, footY - 3, 12, 7, 2.5); ctx.fill(); ctx.strokeStyle = dark; ctx.lineWidth = 2; ctx.stroke();
    roundRect(7 + crashPose * 7, footY - 3, 12, 7, 2.5); ctx.fill(); ctx.stroke();

    var torsoY = bob - landSq * 3 - jumpEx * 3 + cheer * 2;
    roundRect(-15, -51 + torsoY, 30, 23, 8);
    ctx.fillStyle = o.jacket; ctx.fill();
    ctx.strokeStyle = dark; ctx.lineWidth = 2.5; ctx.stroke();
    roundRect(3, -50 + torsoY, 9, 20, 4);
    ctx.fillStyle = o.jacketDark; ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,.7)'; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(0, -49 + torsoY); ctx.lineTo(0, -30 + torsoY); ctx.stroke();
    roundRect(-12, -54 + torsoY, 24, 7, 3);
    ctx.fillStyle = o.scarf; ctx.fill(); ctx.strokeStyle = dark; ctx.lineWidth = 2; ctx.stroke();

    // 手臂姿态：滑行时前伸，空中张开，起跳上扬，庆祝时双手高举过头
    var backHand, frontHand;
    var armSpread = airPose * 0.7 + jumpEx * 0.5;
    if (cheer > 0.05) {
      var cw = Math.sin(time * 16) * 4 * cheer;
      backHand = [-24 - 6 * cheer + cw, -68 - 16 * cheer];
      frontHand = [22 + 6 * cheer - cw, -72 - 18 * cheer];
    } else if (!p.onGround) {
      backHand = [-30 - 10 * armSpread, -44 - 14 * armSpread - airTuck * 4];
      frontHand = [28 + 10 * armSpread, -46 - 12 * armSpread - airTuck * 4];
    } else if (b.type === 'skis') {
      backHand = [-27, -34 + bob];
      frontHand = [24, -39 + bob];
    } else {
      backHand = [-28 - crashPose * 5, -45 + bob + airTuck * 8];
      frontHand = [26 + crashPose * 4, -50 + bob + airTuck * 6];
    }
    ctx.beginPath();
    ctx.moveTo(-11, -45 + bob); ctx.lineTo(backHand[0], backHand[1]);
    ctx.moveTo(11, -45 + bob); ctx.lineTo(frontHand[0], frontHand[1]);
    ctx.strokeStyle = dark; ctx.lineWidth = 11; ctx.stroke();
    ctx.strokeStyle = o.jacket; ctx.lineWidth = 7.5; ctx.stroke();
    if (b.type === 'skis') {
      ctx.strokeStyle = dark; ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(backHand[0], backHand[1]); ctx.lineTo(backHand[0] - 26, backHand[1] + 24);
      ctx.moveTo(frontHand[0], frontHand[1]); ctx.lineTo(frontHand[0] - 20, frontHand[1] + 26);
      ctx.stroke();
    }
    ctx.fillStyle = o.glove;
    [backHand, frontHand].forEach(function (hp) {
      ctx.beginPath(); ctx.arc(hp[0], hp[1], 5, 0, TAU); ctx.fill();
      ctx.strokeStyle = dark; ctx.lineWidth = 2; ctx.stroke();
    });

    ctx.fillStyle = o.skin;
    ctx.beginPath(); ctx.arc(3, -63 + bob, 10.5, 0, TAU); ctx.fill();
    ctx.strokeStyle = dark; ctx.lineWidth = 2.5; ctx.stroke();
    ctx.fillStyle = o.helmet;
    ctx.beginPath();
    ctx.arc(3, -65 + bob, 11.5, Math.PI * 1.02, Math.PI * 1.98);
    ctx.lineTo(15, -61 + bob); ctx.lineTo(-9, -61 + bob); ctx.closePath();
    ctx.fill(); ctx.strokeStyle = dark; ctx.lineWidth = 2.5; ctx.stroke();
    roundRect(-7, -68 + bob, 20, 4.5, 2);
    ctx.fillStyle = o.helmetDark; ctx.fill();
    roundRect(0, -66 + bob, 17, 9, 3.5);
    ctx.fillStyle = dark; ctx.fill();
    roundRect(2, -65 + bob, 13, 6, 2.5);
    ctx.fillStyle = '#38bdf8'; ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,.85)';
    roundRect(4, -64 + bob, 5, 2, 1); ctx.fill();
    poly([[14, -60 + bob], [18, -58 + bob], [14, -56 + bob]], o.skin, dark, 1.2);

    // 庆祝动作：头顶旋转的小星星/闪光
    if (cheer > 0.05) {
      for (var si = 0; si < 3; si++) {
        var sa = time * 5 + si * TAU / 3;
        var sx = Math.cos(sa) * 22, sy = -82 + Math.sin(sa) * 5 + bob;
        var sr = (3 + si) * cheer;
        ctx.save(); ctx.translate(sx, sy); ctx.rotate(sa);
        poly([[0, -sr], [sr * 0.4, -sr * 0.4], [sr, 0], [sr * 0.4, sr * 0.4],
              [0, sr], [-sr * 0.4, sr * 0.4], [-sr, 0], [-sr * 0.4, -sr * 0.4]],
          '#fbbf24', '#b45309', 1);
        ctx.restore();
      }
    }

    ctx.restore();
  }

  function drawFlakes() {
    ctx.fillStyle = 'rgba(255,255,255,.85)';
    flakes.forEach(function (f) {
      ctx.beginPath();
      ctx.arc(f.x + Math.sin(time * 2 + f.ph) * 3, f.y, f.r, 0, TAU);
      ctx.fill();
    });
  }

  function drawPopups() {
    popups.forEach(function (q) {
      ctx.globalAlpha = Math.min(1, q.life * 1.7);
      ctx.font = '800 ' + q.size + 'px "Barlow Condensed", system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.lineJoin = 'round';
      ctx.lineWidth = 5;
      ctx.strokeStyle = '#1b2a33';
      ctx.strokeText(q.text, q.x, q.y);
      ctx.fillStyle = q.color;
      ctx.fillText(q.text, q.x, q.y);
      ctx.globalAlpha = 1;
    });
  }

  function updateHud() {
    g$('sg-score').textContent = score;
    g$('sg-dist').textContent = Math.floor(distance) + 'm';
    g$('sg-flips').textContent = flipCount;
    g$('sg-hearts').textContent = '♥'.repeat(health) + '♡'.repeat(Math.max(0, 3 - health));
  }

  function frame(now) {
    var dt = Math.min((now - lastTime) / 1000, 0.033);
    lastTime = now;
    time += dt;

    if (state === 'playing') {
      update(dt);
      if (state !== 'playing') { requestAnimationFrame(frame); return; }
      ctx.save();
      if (shake > 0) { ctx.translate(rand(-shake, shake), rand(-shake, shake)); shake -= dt * 34; }
      drawSky();
      drawTerrain();
      drawObstacles();
      drawParticles();
      drawAvalanche();
      drawLandingShadow();
      if (invincible <= 0 || Math.floor(time * 12) % 2 === 0) drawPlayer();
      drawFlakes();
      drawPopups();
      ctx.restore();
      updateHud();
    } else {
      camX += 55 * dt;
      camY = groundY(camX + 190) - H * 0.52;
      drawSky();
      drawTerrain();
      drawFlakes();
      drawPlayer();
    }
    requestAnimationFrame(frame);
  }

  // ---- HUD 声音开关 ----
  if (g$('sg-sound-hud')) {
    g$('sg-sound-hud').addEventListener('click', function () {
      chosen.sound = !chosen.sound;
      Sound.setEnabled(chosen.sound);
      saveGear();
      if (chosen.sound) Sound.click();
      bindSoundHud();
      bindSoundBtn();
    });
  }

  // ---- 目录按钮 ----
  if (g$('sg-tryon-select')) {
    g$('sg-tryon-select').addEventListener('change', function (e) { applyTryon(Number(e.target.value)); });
  }
  if (g$('sg-try-filtered')) {
    g$('sg-try-filtered').addEventListener('click', function () {
      var list = (typeof filtered === 'function') ? filtered() : [];
      if (!list.length || typeof SUITS === 'undefined') return;
      var idx = SUITS.indexOf(list[0]);
      if (idx >= 0) applyTryon(idx);
    });
  }
  if (g$('sg-try-random')) {
    g$('sg-try-random').addEventListener('click', function () {
      if (typeof SUITS === 'undefined' || !SUITS.length) return;
      applyTryon(Math.floor(Math.random() * SUITS.length));
    });
  }

  // ---- 初始化 ----
  populateSelect();
  loadGear();
  Sound.setEnabled(chosen.sound);
  if (typeof SUITS !== 'undefined' && chosen.product >= 0 && chosen.product < SUITS.length) {
    applyTryon(chosen.product);
  } else {
    updateTryonCard();
    buildChips();
  }
  reset();
  showMenu();
  requestAnimationFrame(function (t) { lastTime = t; frame(t); });
})();
