"""App-style Genie page, served by the FastAPI app at /genie.

Professional food-app look, mobile-first: chat bubbles, real restaurant/dish
cards from tool results (no fake data), a cart drawer with totals,
preview + confirm buttons, order tracking steps, suggestion chips,
typing indicator, word-by-word replies, and voice input where the
browser supports it. Identity is the eval bearer token in a JS variable;
the page never sends a user_id.
"""

GENIE_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Twiggy Genie</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><rect width=%22100%22 height=%22100%22 rx=%2224%22 fill=%22%23ea580c%22/><text x=%2250%22 y=%2268%22 font-size=%2254%22 text-anchor=%22middle%22>G</text></svg>">
<style>
  :root { --accent: #e23744; --accent-dark: #c81e2b; --ink: #1c1c1c;
          --muted: #696969; --line: #e8e8e8; --surface: #ffffff;
          --bg: #f8f8f8; --radius: 12px;
          --shadow: 0 1px 4px rgba(28,28,28,.08); }
  * { box-sizing: border-box; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
         Helvetica, Arial, sans-serif; margin: 0; background: var(--bg);
         color: var(--ink); -webkit-font-smoothing: antialiased; }
  main { max-width: 960px; margin: 0 auto; padding: 0 16px 220px; }
  button { background: var(--accent); color: #fff; border: 1px solid var(--accent);
           border-radius: 8px; padding: 10px 18px; font-size: 15px;
           font-weight: 600; cursor: pointer; }
  button:hover { background: var(--accent-dark); }
  button:disabled { opacity: .5; cursor: default; }
  button.ghost { background: var(--surface); color: var(--ink);
                 border: 1px solid var(--line); }
  button.ghost:hover { border-color: #cfcfcf; background: #fafafa; }
  button.chip { background: var(--surface); color: var(--ink);
                border: 1px solid var(--line); padding: 8px 14px;
                font-size: 14px; font-weight: 500; border-radius: 999px; }
  button.chip:hover { border-color: var(--accent); color: var(--accent);
                      background: var(--surface); }
  #hero { background: var(--surface); border-bottom: 1px solid var(--line);
          margin: 0 -16px 20px; padding: 20px 16px 24px; }
  #hero .inner { max-width: 928px; margin: 0 auto; }
  #hero .brand { display: flex; align-items: center; gap: 12px; }
  .logo { width: 44px; height: 44px; border-radius: 10px; display: grid;
          place-items: center; font-size: 22px; font-weight: 800; color: #fff;
          background: var(--accent); flex: none; }
  .logo.listening { outline: 3px solid rgba(226,55,68,.35); }
  .logo.speaking { outline: 3px solid rgba(226,55,68,.6); }
  h1 { font-size: 28px; margin: 0; letter-spacing: -.02em; }
  #hero .tag { margin: 2px 0 0; color: var(--muted); font-size: 14px; }
  .greet { margin: 22px 0 4px; font-size: clamp(20px, 4vw, 26px);
           font-weight: 700; letter-spacing: -.01em; }
  .greet small { display: block; font-weight: 400; font-size: 14px;
                 color: var(--muted); margin-top: 6px; line-height: 1.5;
                 max-width: 640px; }
  #moodChips { display: flex; flex-wrap: wrap; gap: 8px; margin: 14px 0 2px; }
  #hero .actions { display: flex; flex-wrap: wrap; gap: 10px;
                   align-items: center; margin: 16px 0 4px; }
  #heroTalk, #liveTalk { border-radius: 999px; font-weight: 700; }
  #heroTalk { font-size: 16px; padding: 13px 26px; }
  #liveTalk.active, #heroTalk.active, #mic.active {
             background: var(--ink); border-color: var(--ink); }
  .dietBtn { background: var(--surface); color: var(--muted);
             border: 1px solid var(--line); padding: 11px 16px; font-size: 14px; }
  .dietBtn:hover { background: #fafafa; }
  #dietVeg { border-radius: 999px 0 0 999px; }
  #dietNonveg { border-radius: 0 999px 999px 0; border-left: 0; }
  .dietBtn.active { background: var(--ink); color: #fff; border-color: var(--ink); }
  #profileToggle { background: var(--surface); color: var(--ink);
                   border: 1px solid var(--line); border-radius: 999px;
                   padding: 11px 16px; font-size: 14px; font-weight: 500; }
  .menuSection { border-left: 4px solid var(--accent); }
  .samplesTitle { margin: 24px 0 12px; font-size: 18px; font-weight: 700;
                  border-left: 4px solid var(--accent); padding-left: 10px; }
  .dish, .rest { transition: transform .15s ease, box-shadow .15s ease; }
  .dish:hover, .rest:hover { transform: translateY(-2px);
                             box-shadow: 0 6px 18px rgba(28,28,28,.12); }
  .rating { display: inline-block; background: #24963f; color: #fff;
            border-radius: 6px; padding: 2px 7px; font-size: 12px;
            font-weight: 700; margin-left: 8px; vertical-align: 2px; }
  button:focus-visible, input:focus-visible, select:focus-visible {
    outline: 3px solid rgba(226,55,68,.4); outline-offset: 2px; }
  #composer { box-shadow: 0 -4px 18px rgba(28,28,28,.07); }
  .liveDot { width: 10px; height: 10px; border-radius: 50%; flex: none;
             background: #4ade80; animation: blink 1.2s infinite; }
  #samples { display: grid; gap: 14px; padding-bottom: 28px;
             grid-template-columns: repeat(auto-fill,minmax(200px,1fr)); }
  #samples:empty { display: none; }
  .card { background: var(--surface); border: 1px solid var(--line);
          border-radius: var(--radius); padding: 16px; margin-bottom: 14px;
          box-shadow: var(--shadow); }
  label { display: block; font-size: 13px; font-weight: 600; margin: 10px 0 4px;
          color: var(--muted); }
  input, select { width: 100%; padding: 11px 12px; border: 1px solid #d6d6d6;
                  border-radius: 8px; font-size: 15px; background: var(--surface);
                  color: var(--ink); }
  input:focus, select:focus { outline: 2px solid rgba(226,55,68,.35);
                              border-color: var(--accent); }
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  #chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0 2px; }
  #log { display: flex; flex-direction: column; gap: 12px; padding-bottom: 28px; }
  .msg { white-space: pre-wrap; padding: 12px 16px; border-radius: 16px;
         max-width: 85%; line-height: 1.55; font-size: 15px; }
  .me { align-self: flex-end; background: var(--ink); color: #fff;
        border-bottom-right-radius: 4px; }
  .genie { align-self: flex-start; background: var(--surface);
           border: 1px solid var(--line); border-bottom-left-radius: 4px;
           box-shadow: var(--shadow); }
  .typing { display: inline-flex; gap: 4px; align-items: center; }
  .typing span { width: 7px; height: 7px; border-radius: 50%;
                 background: #b5b5b5; animation: blink 1s infinite; }
  .typing span:nth-child(2) { animation-delay: .2s; }
  .typing span:nth-child(3) { animation-delay: .4s; }
  @keyframes blink { 0%,100% { opacity: .25; } 50% { opacity: 1; } }
  .cards { display: grid; grid-template-columns: repeat(auto-fill,minmax(210px,1fr));
           gap: 14px; align-self: stretch; padding-bottom: 28px;
           margin-bottom: 8px; }
  .dish, .rest { background: var(--surface); color: var(--ink);
                 border: 1px solid var(--line); border-radius: var(--radius);
                 padding: 12px; box-shadow: var(--shadow); }
  .dish h3, .rest h3 { margin: 10px 0 4px; font-size: 16px; line-height: 1.35; }
  .dish img, .rest img { width: 100%; height: 164px; object-fit: cover;
                         object-position: center 38%;
                         border-radius: 8px; display: block; background: #eeeeee; }
  .imgfallback { width: 100%; height: 164px; border-radius: 8px;
                 display: grid; place-items: center; font-size: 36px;
                 font-weight: 800; color: var(--muted); background: #f0f0f0; }
  .meta { color: var(--muted); font-size: 13px; line-height: 1.55; }
  .price { font-weight: 700; font-size: 16px; }
  .badge { display: inline-grid; place-items: center; width: 16px; height: 16px;
           border: 2px solid #24963f; border-radius: 4px; vertical-align: -2px;
           margin-top: 10px; }
  .badge::after { content: ""; width: 8px; height: 8px; border-radius: 50%;
                  background: #24963f; }
  .badge.nonveg { border-color: #b3261e; }
  .badge.nonveg::after { background: #b3261e; border-radius: 0;
                         clip-path: polygon(50% 0, 100% 100%, 0 100%); }
  .badge.egg { border-color: #b26a00; }
  .badge.egg::after { background: #b26a00; }
  .addrow { display: flex; justify-content: space-between; align-items: center;
            gap: 10px; margin-top: 12px; }
  .addrow button { padding: 8px 22px; text-transform: uppercase;
                   font-size: 13px; letter-spacing: .04em; }
  #cartBar { position: fixed; left: 50%; transform: translateX(-50%);
             bottom: 84px; width: min(720px, calc(100% - 28px));
             background: var(--surface); color: var(--ink);
             border: 1px solid var(--line); border-radius: var(--radius);
             padding: 16px; display: none; z-index: 5;
             max-height: 45vh; overflow-y: auto;
             box-shadow: 0 8px 28px rgba(28,28,28,.16); }
  #cartBar.open { display: block; }
  #cartBar .items { font-size: 14px; line-height: 1.6; margin: 10px 0; }
  #cartBar button { padding: 9px 16px; font-size: 14px; margin-right: 8px; }
  .qtyBtn { padding: 3px 12px !important; font-size: 15px !important;
            border-radius: 999px; background: var(--surface) !important;
            color: var(--ink) !important; border: 1px solid var(--line) !important;
            margin-right: 0 !important; }
  .cartRow { display: flex; align-items: center; gap: 8px; padding: 4px 0; }
  .cartRow .grow { flex: 1; }
  #cartReopen { position: fixed; right: 16px; bottom: 92px; z-index: 5;
                display: none; border-radius: 999px; padding: 12px 20px;
                box-shadow: 0 8px 24px rgba(28,28,28,.2); }
  #cartReopen.open { display: block; }
  .steps { display: flex; gap: 4px; margin: 14px 0 6px; }
  .step { flex: 1; text-align: center; font-size: 11px; color: #a8a8a8; }
  .step .dot { width: 22px; height: 22px; margin: 0 auto 4px; border-radius: 50%;
               background: #eeeeee; display: grid; place-items: center;
               font-size: 12px; }
  .step.done { color: var(--ink); font-weight: 600; }
  .step.done .dot { background: var(--accent); color: #fff; }
  #composer { position: fixed; left: 50%; transform: translateX(-50%);
              bottom: 0; width: min(960px, 100%); display: flex; gap: 8px;
              padding: 12px 16px calc(12px + env(safe-area-inset-bottom));
              background: var(--surface); border-top: 1px solid var(--line);
              z-index: 6; }
  #composer input { flex: 1; border-radius: 999px; padding: 12px 18px; min-width: 0; }
  #composer button { border-radius: 999px; }
  #mic { background: var(--surface); color: var(--ink);
         border: 1px solid var(--line); display: none; }
  .hidden { display: none !important; }
  #liveBar { display: none; align-items: center; gap: 12px; margin: 0 0 14px;
             position: sticky; top: 12px; z-index: 50;
             background: var(--ink); color: #fff; border-radius: 999px;
             padding: 8px 8px 8px 20px; font-size: 15px; font-weight: 600;
             box-shadow: 0 8px 24px rgba(28,28,28,.25); }
  #liveBar.open { display: flex; }
  #liveBar button { background: var(--accent); border-color: var(--accent);
                    border-radius: 999px; padding: 12px 26px; font-size: 16px;
                    font-weight: 700; min-width: 96px; min-height: 48px; }
  #log { transition: padding-top .2s ease; }
  .cards, .card, .msg, .menuSection { scroll-margin-top: 96px; }
  #liveCaption { color: #cfcfcf; font-weight: 400; font-style: italic;
                 overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
                 max-width: 42%; }
  #connecting { display: none; text-align: center; color: var(--muted);
                font-weight: 600; padding: 10px; }
  body.connecting #connecting { display: block; }
  body.connecting button { opacity: .55; }

  /* Professional polish: clear hierarchy, calm spacing, one accent,
     solid surfaces only - no gradients, glass or decorative clutter. */
  body { font-size: 15px; line-height: 1.55; }
  main { padding-top: 4px; }
  #hero { padding: 26px 16px 28px; }
  .greet { margin-top: 26px; }
  .greet small { font-size: 14.5px; }
  .samplesTitle { margin-top: 28px; font-size: 19px; }
  #samples, .cards { gap: 16px; }
  .dish, .rest { padding: 14px; border-radius: 14px; }
  .dish h3, .rest h3 { font-size: 16.5px; font-weight: 650;
                       letter-spacing: -.01em; margin-top: 12px; }
  .dish img, .rest img { height: 172px; border-radius: 10px; }
  .meta { font-size: 13px; line-height: 1.6; }
  .price { font-size: 17px; letter-spacing: -.01em; }
  .addrow { margin-top: 14px; padding-top: 12px;
            border-top: 1px solid var(--line); }
  .msg { padding: 13px 17px; animation: msgIn .18s ease-out; }
  @keyframes msgIn { from { opacity: 0; transform: translateY(4px); }
                     to { opacity: 1; transform: none; } }
  button { transition: background .15s ease, border-color .15s ease,
                       transform .08s ease, box-shadow .15s ease; }
  button:active:not(:disabled) { transform: scale(.98); }
  button.chip:hover { transform: translateY(-1px);
                      box-shadow: 0 3px 10px rgba(28,28,28,.08); }
  .dish:focus-within, .rest:focus-within {
    outline: 3px solid rgba(226,55,68,.35); outline-offset: 2px; }
  #composer input:focus { outline: none; border-color: var(--accent);
    box-shadow: 0 0 0 3px rgba(226,55,68,.15); }
  #samples:empty { display: block; min-height: 196px; border-radius: 14px;
    background: #efefef; animation: pulse 1.4s ease-in-out infinite; }
  #samples:empty::after { content: "Loading safe picks for you\2026";
    display: block; padding: 18px; color: var(--muted); font-size: 14px; }
  @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: .55; } }
  .card { border-radius: 14px; padding: 18px; }
  #cartBar { border-radius: 16px; padding: 18px; }
  @media (prefers-reduced-motion: reduce) {
    .msg, #samples:empty, .typing span, .liveDot { animation: none; }
    button, .dish, .rest { transition: none; }
  }
  @media (max-width: 640px) {
    main { padding: 0 12px 190px; }
    #hero { margin: 0 -12px 16px; padding: 16px 12px 20px; }
    .cards, #samples { grid-template-columns: repeat(auto-fill,minmax(158px,1fr)); }
    .dish img, .rest img, .imgfallback { height: 110px; }
    .msg { max-width: 92%; }
    .row { grid-template-columns: 1fr; }
    #composer #liveTalk { padding: 10px 14px; font-size: 14px; }
    #composer { gap: 6px; padding-left: 10px; padding-right: 10px; }
    #composer button { padding: 10px 13px; font-size: 14px; }
    #composer input { padding: 11px 14px; font-size: 15px; }
    .dish, .rest { padding: 11px; }
    .samplesTitle { font-size: 17px; margin-top: 22px; }
    #samples:empty { min-height: 150px; }
    #liveCaption { display: block; max-width: 34%; font-size: 13px; }
  }
</style>
</head>
<body>
<main>
  <section id="hero">
    <div class="inner">
      <div class="brand">
        <div class="logo" id="avatar">G</div>
        <div>
          <h1>Twiggy Genie</h1>
          <p class="tag">Order food by just talking - from any AI assistant, over MCP.</p>
        </div>
      </div>
      <div class="greet">How are you feeling today?
        <small>Tell me your mood and craving - I check your diet, allergies
        and budget, and never order without your confirm. Dish photos are
        category visuals.</small></div>
      <div id="moodChips"></div>
      <div class="actions">
        <span id="dietToggle" role="group" aria-label="Diet">
          <button id="dietVeg" class="dietBtn active">Veg</button><button
            id="dietNonveg" class="dietBtn">Non-veg</button></span>
        <button id="profileToggle">Vegetarian · Hyderabad · no peanut · Rs 1000 - change</button>
      </div>
      <p class="samplesTitle">Safe picks for you right now</p>
      <div id="samples"></div>
    </div>
  </section>

  <section class="card hidden" id="profileCard">
    <strong>Your profile</strong>
    <div class="row">
      <div><label>Diet</label>
        <select id="diet">
          <option value="veg">Vegetarian</option>
          <option value="jain">Jain</option>
          <option value="vegan">Vegan</option>
          <option value="egg">Eggetarian</option>
          <option value="nonveg">Non-veg</option>
        </select></div>
      <div><label>City</label>
        <select id="city">
          <option>Hyderabad</option><option>Bengaluru</option>
          <option>Mumbai</option><option>Delhi</option>
          <option>Chennai</option><option>Pune</option>
        </select></div>
    </div>
    <div class="row">
      <div><label>Allergies (comma separated)</label>
        <input id="allergens" value="peanut" placeholder="peanut, dairy"></div>
      <div><label>Budget (Rs)</label>
        <input id="budget" type="number" value="1000" min="1" max="100000" required>
        <div id="budgetError" class="meta" role="alert" style="color:#b91c1c"></div></div>
    </div>
    <p><button id="start">Use this profile</button> <button id="profileCancel" class="ghost">Cancel</button></p>
  </section>

  <div id="connecting">Connecting to Genie…</div>
  <section id="chatCard">
    <div id="liveBar"><span class="liveDot" aria-hidden="true"></span><span id="liveStatus">Listening</span>
      <span id="liveCaption" aria-live="polite"></span>
      <span style="flex:1"></span>
      <button id="liveStop" aria-label="Stop live voice">Stop</button></div>
    <div id="log"></div>
    <div id="chips"></div>
  </section>
</main>

<div id="cartBar" aria-live="polite"></div>
<button id="cartReopen">View cart</button>

<div id="composer">
  <button id="liveTalk" title="Talk live with Genie">Talk live</button>
  <button id="mic" title="Dictate one message" aria-label="Dictate one message">Dictate</button>
  <input id="text" placeholder="I'm hungry, something spicy under 300…"
         autocomplete="off">
  <button id="send">Send</button>
</div>

<script>
let token = null;
let reissuingToken = null;
function currentProfile() {
  const budget = Number(document.getElementById('budget').value);
  return {
    diet: document.getElementById('diet').value,
    city: document.getElementById('city').value,
    allergens: document.getElementById('allergens').value
      .split(',').map(s => s.trim()).filter(Boolean),
    budget: Number.isFinite(budget) && budget >= 1 ? budget : 1000
  };
}
async function reissueToken() {
  // Redeploy/restart wipes in-memory tokens. Reissue silently with the
  // same profile and retry once -- the user never sees raw auth errors.
  if (reissuingToken) return reissuingToken;
  reissuingToken = (async () => {
    try {
      const res = await fetchRetry('/api/eval/token', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(currentProfile())
      });
      const data = await res.json();
      if (!res.ok || !data.token) return false;
      token = data.token;
      return true;
    } catch (err) { return false; }
    finally { reissuingToken = null; }
  })();
  return reissuingToken;
}
async function authFetch(url, options, timeoutMs) {
  const call = () => fetchRetry(url, {...(options || {}), headers: {
    ...((options || {}).headers || {}),
    'Authorization': 'Bearer ' + token}}, timeoutMs);
  let res = await call();
  if (res.status === 401 && await reissueToken()) res = await call();
  return res;
}
function friendlyDetail(detail, fallback) {
  if (!detail || /bearer|token|unauthori[sz]ed/i.test(String(detail)))
    return fallback || 'Reconnecting to Genie - please try that again.';
  return String(detail).replace(/\b[DR]\d{3,4}\b/g, 'that item')
    .replace(/replace_cart/g, 'starting a new cart')
    .replace(/confirmation_id/g, 'preview');
}
async function fetchRetry(url, options, timeoutMs) {
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), timeoutMs || 20000);
      const res = await fetch(url, {...options, signal: controller.signal});
      clearTimeout(timer);
      return res;
    } catch (err) {
      if (attempt === 1) throw err;
    }
  }
}
const log = document.getElementById('log');
const chipsBox = document.getElementById('chips');
const cartBar = document.getElementById('cartBar');
const cartReopen = document.getElementById('cartReopen');
let lastCart = null;
cartReopen.onclick = () => { if (lastCart) renderCart(lastCart); };

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}
function scrollDown() {
  window.scrollTo({top: document.body.scrollHeight, behavior: 'smooth'});
}
function addMsg(text, who, animate) {
  const div = el('div', 'msg ' + who);
  log.appendChild(div);
  if (animate && who === 'genie') {
    const words = String(text).split(' ');
    let i = 0;
    const timer = setInterval(() => {
      div.textContent = words.slice(0, ++i).join(' ');
      if (i >= words.length) clearInterval(timer);
      scrollDown();
    }, 24);
  } else {
    div.textContent = text;
  }
  scrollDown();
  return div;
}
function showTyping() {
  const div = el('div', 'msg genie');
  const dots = el('span', 'typing');
  dots.append(el('span'), el('span'), el('span'));
  div.appendChild(dots);
  log.appendChild(div);
  scrollDown();
  return div;
}
function vegBadge(dish) {
  const kind = dish.veg_type === 'veg' ? '' :
               dish.veg_type === 'egg' ? ' egg' : ' nonveg';
  const badge = el('span', 'badge' + kind);
  badge.title = dish.veg_type + (dish.jain_friendly ? ', Jain friendly' : '');
  return badge;
}
function cardImage(url, alt) {
  const img = document.createElement('img');
  img.src = url || '';
  img.alt = alt;
  img.loading = 'eager';
  img.onerror = () => {
    const fallback = el('div', 'imgfallback', (alt || 'G').trim()[0]);
    img.replaceWith(fallback);
  };
  return img;
}
function dishCard(dish) {
  const card = el('div', 'dish');
  card.appendChild(cardImage(dish.image_url,
    dish.name + ' (category photo)'));
  card.appendChild(vegBadge(dish));
  card.appendChild(el('h3', '', dish.name));
  const dishMeta = el('div', 'meta',
    (dish.restaurant_name || dish.restaurant_id) +
    (dish.eta_minutes ? ' · ETA about ' + dish.eta_minutes + ' min'
                      : ' · ' + dish.prep_minutes + ' min prep') +
    (dish.spice_level >= 4 ? ' · Very spicy' : dish.spice_level >= 3 ? ' · Spicy' : ''));
  dishMeta.appendChild(el('span', 'rating', '★ ' + dish.rating));
  card.appendChild(dishMeta);
  if (dish.allergens && dish.allergens.length) {
    card.appendChild(el('div', 'meta', 'Contains: ' + dish.allergens.map(a => a.replace(/_/g, ' ')).join(', ')));
  }
  const row = el('div', 'addrow');
  row.appendChild(el('span', 'price', 'Rs ' + dish.price));
  const add = el('button', 'actionBtn addBtn', 'Add');
  add.dataset.dishId = dish.id;
  add.onclick = async () => {
    add.disabled = true;
    const data = await send('add ' + dish.id, 'Add ' + dish.name);
    if (data && data.action === 'added') {
      add.textContent = 'Added';
      add.disabled = true;
    } else {
      // Rejected add: never shows Added, button works again.
      add.textContent = 'Add';
      add.disabled = false;
    }
  };
  row.appendChild(add);
  card.appendChild(row);
  return card;
}
function restaurantCard(rest) {
  const card = el('div', 'rest');
  card.appendChild(cardImage(rest.image_url,
    rest.cuisine + ' food (category photo)'));
  card.appendChild(el('h3', '', rest.name));
  const restMeta = el('div', 'meta',
    rest.cuisine +
    (rest.eta_minutes ? ' · ETA from about ' + rest.eta_minutes + ' min' : '') +
    (rest.cheapest_matching_dish_price
      ? ' · dishes from Rs ' + rest.cheapest_matching_dish_price : ''));
  restMeta.appendChild(el('span', 'rating', '★ ' + rest.rating));
  card.appendChild(restMeta);
  const row = el('div', 'addrow');
  row.appendChild(el('span', 'meta', rest.can_order ? 'Open now' : 'Closed'));
  const menu = el('button', 'ghost actionBtn', 'View menu');
  if (!rest.can_order) {
    menu.disabled = true;
    menu.textContent = 'Closed';
  } else {
    menu.setAttribute('aria-expanded', 'false');
    menu.onclick = async () => {
      menu.disabled = true;
      menu.textContent = 'Opening menu…';
      menu.setAttribute('aria-expanded', 'true');
      await send('menu ' + rest.id, 'View menu at ' + rest.name);
      menu.disabled = false;  // never stuck on Opening
      menu.textContent = 'View menu';
    };
  }
  row.appendChild(menu);
  card.appendChild(row);
  return card;
}
function renderCards(data, voiceTurn) {
  // Text/cards sync: refusal/clarify/chat replies never re-render
  // stale cards from an earlier search.
  if (!['search', 'menu', 'large_order_confirm', 'diet_switch_offer',
        'refused_with_alternative'].includes(data.action)) return;
  // B3: search results show restaurant cards (with View menu) AND dish
  // cards -- restaurants are not just a text list any more.
  // Voice recommendations: top 3 dish cards only, never the whole menu.
  if (!voiceTurn && data.action !== 'menu' &&
      data.action !== 'closed_restaurant' &&
      data.restaurants && data.restaurants.length) {
    const grid = el('div', 'cards');
    data.restaurants.slice(0, 5)
      .forEach(r => grid.appendChild(restaurantCard(r)));
    log.appendChild(grid);
  }
  const dishes = data.action === 'closed_restaurant' ? []
    : data.dishes || (data.menu && data.menu.dishes) || [];
  const seenNames = new Set();
  const seenPhotos = new Set();
  const shown = dishes.filter(d => {
    const key = d.name.split('(')[0].trim().toLowerCase();
    const photo = String(d.image_url || '').split('?')[0];
    if (seenNames.has(key) || (photo && seenPhotos.has(photo)))
      return false;  // no duplicate dish, no repeated photo
    seenNames.add(key);
    if (photo) seenPhotos.add(photo);
    return true;
  }).slice(0, voiceTurn ? 3
    : (data.action === 'menu' ? 25 : 6));
  if (data.action === 'menu' || data.action === 'closed_restaurant') {
    // One section: heading + dish cards together, scrolled to the
    // top of the menu - never far below / jumping past it.
    const rest = (data.menu && data.menu.restaurant) || {};
    const section = el('section', 'card menuSection');
    section.id = 'menuSection';
    section.appendChild(el('strong', '',
      'Menu' + (rest.name ? ' · ' + rest.name : '')));
    section.appendChild(el('div', 'meta', shown.length
      ? shown.length + ' safe dishes for your profile - tap Add.'
      : 'No safe dishes here for your profile right now.'));
    if (shown.length) {
      const grid = el('div', 'cards');
      shown.forEach(d => grid.appendChild(dishCard(d)));
      section.appendChild(grid);
    }
    log.appendChild(section);
    section.scrollIntoView({behavior: 'auto', block: 'start'});
    return;
  }
  if (shown.length) {
    const grid = el('div', 'cards');
    shown.forEach(d => grid.appendChild(dishCard(d)));
    log.appendChild(grid);
  }
  scrollDown();
}
function syncCartSpace() {
  // B4: reserve page space equal to the fixed cart bar (+ composer), so
  // suggestion chips and the last reply can scroll clear of it and stay
  // clickable instead of hiding underneath.
  const main = document.querySelector('main');
  const open = cartBar.className === 'open';
  main.style.paddingBottom = open
    ? (cartBar.offsetHeight + 110) + 'px' : '';
}
window.addEventListener('resize', syncCartSpace);
function syncAddedButtons(cart) {
  const inCart = new Set(((cart && cart.items) || [])
    .map(i => i.dish_id));
  document.querySelectorAll('.addBtn').forEach(b => {
    const added = inCart.has(b.dataset.dishId);
    b.textContent = added ? 'Added' : 'Add';
    b.disabled = added;
  });
}
function renderCart(cart, showEmpty) {
  syncAddedButtons(cart);
  if (!cart || !cart.items || !cart.items.length) {
    lastCart = null;
    cartReopen.className = '';
    cartBar.replaceChildren();
    if (showEmpty) {
      // Empty cart still gets a visible panel, not silence.
      cartBar.className = 'open';
      cartBar.appendChild(el('strong', '', 'Cart is empty now'));
      cartBar.appendChild(el('div', 'items',
        'Your cart is empty. Add a dish and it will show here.'));
      const light = el('button', '', 'Something light');
      light.onclick = () => send('something light');
      const close = el('button', 'ghost', 'Close');
      close.onclick = () => { cartBar.className = ''; syncCartSpace(); };
      cartBar.append(light, close);
    } else {
      cartBar.className = '';
    }
    syncCartSpace();
    return;
  }
  lastCart = cart;
  cartReopen.className = '';
  cartBar.className = 'open';
  cartBar.replaceChildren();
  cartBar.appendChild(el('strong', '',
    cart.restaurant_name + ' · Rs ' + cart.subtotal));
  const items = el('div', 'items');
  cart.items.forEach(item => {
    const row = el('div', 'cartRow');
    row.appendChild(el('span', 'grow',
      item.name + ' — Rs ' + item.line_total));
    const minus = el('button', 'qtyBtn', '−');
    minus.onclick = () => cartQty(item.dish_id, item.quantity - 1);
    const qty = el('span', '', String(item.quantity));
    const plus = el('button', 'qtyBtn', '+');
    plus.onclick = () => cartQty(item.dish_id, item.quantity + 1);
    const remove = el('button', 'qtyBtn', '✕');
    remove.title = 'Remove';
    remove.onclick = () => cartQty(item.dish_id, 0);
    row.append(minus, qty, plus, remove);
    items.appendChild(row);
  });
  if (cart.budget_warning) {
    items.appendChild(el('div', '', 'Note: ' + cart.budget_warning));
  }
  if (cart.checkout_blockers && cart.checkout_blockers.length) {
    items.appendChild(el('div', '', cart.checkout_blockers.join('; ')));
  }
  cartBar.appendChild(items);
  const preview = el('button', '', 'Preview order');
  preview.onclick = () => send('preview', 'Preview my order');
  const close = el('button', 'ghost', 'Close');
  close.onclick = () => {
    cartBar.className = '';
    cartReopen.textContent = 'View cart · Rs ' + cart.subtotal;
    cartReopen.className = 'open';
    syncCartSpace();
  };
  cartBar.append(preview, close);
  syncCartSpace();
  scrollDown();
}
async function cartQty(dishId, quantity, confirmBudget) {
  try {
    const headers = {'Content-Type': 'application/json'};
    const res = quantity <= 0
      ? await authFetch('/api/cart/items/' + dishId,
                        {method: 'DELETE', headers})
      : await authFetch('/api/cart/items/' + dishId, {
          method: 'PATCH', headers,
          body: JSON.stringify({quantity: quantity,
                                confirm_budget: !!confirmBudget})});
    const data = await res.json();
    if (!res.ok) {
      const detail = friendlyDetail(data.detail, 'Could not update cart - please try again.');
      addMsg(detail, 'genie');
      if (/above your budget/i.test(detail) && !confirmBudget) {
        // Explicit budget confirmation at qty-change time (R2-4):
        // nothing changed until the user taps this button.
        const row = el('div', 'addrow');
        const yes = el('button', 'actionBtn', 'Confirm budget increase');
        yes.onclick = () => { yes.disabled = true; cartQty(dishId, quantity, true); };
        const no = el('button', 'ghost actionBtn', 'Keep quantity');
        no.onclick = () => { yes.disabled = true; no.disabled = true;
                             addMsg('Okay, quantity unchanged.', 'genie'); };
        row.append(yes, no);
        log.appendChild(row); scrollDown();
      }
      return;
    }
    const cart = data.items ? data : data.cart;
    renderCart(cart, !(cart && cart.items && cart.items.length));
    // Chips must match the cart after remove/qty, never stale.
    renderChips(cart && cart.items && cart.items.length
      ? ['Preview my order', 'Add something sweet']
      : ['Something light', 'Comfort food', 'Show my cart']);
    if (!cart || !cart.items || !cart.items.length) {
      document.querySelectorAll('.previewCard')
        .forEach(c => c.remove());
    }
    if (cart && cart.budget_warning) {
      addMsg('Note: ' + cart.budget_warning, 'genie');
    }
  } catch (err) {
    addMsg('Network hiccup updating cart - try again.', 'genie');
  }
}
function renderPreview(preview) {
  if (!preview) return;
  document.querySelectorAll('.previewCard').forEach(c => c.remove());
  const card = el('div', 'card previewCard');
  card.appendChild(el('strong', '', 'Order preview · ' + preview.restaurant_name));
  const lines = el('div', 'meta');
  preview.items.forEach(item => lines.appendChild(el('div', '',
    item.quantity + ' × ' + item.name + ' — Rs ' + item.line_total)));
  lines.appendChild(el('div', '', 'Pay on delivery (demo, no real payment)'));
  lines.appendChild(el('div', '',
    'Subtotal Rs ' + preview.subtotal + ' · Delivery Rs ' +
    preview.delivery_fee + ' · Tax Rs ' + preview.tax));
  lines.appendChild(el('div', 'price', 'Total Rs ' + preview.total +
    (preview.eta_minutes ? ' · ETA about ' + preview.eta_minutes + ' min' : '')));
  if (preview.budget_warning) {
    lines.appendChild(el('div', '', 'Note: ' + preview.budget_warning));
  }
  card.appendChild(lines);
  const row = el('div', 'addrow');
  const confirm = el('button', 'actionBtn confirmBtn', 'Confirm order');
  confirm.onclick = () => {
    confirm.disabled = true; cancel.disabled = true;
    confirm.textContent = 'Placing order…';
    send(preview.requires_budget_confirmation
      ? 'confirm order budget' : 'confirm', 'Confirm order');
  };
  const cancel = el('button', 'ghost actionBtn cancelBtn', 'Cancel');
  cancel.onclick = () => {
    confirm.disabled = true; cancel.disabled = true;
    cancel.textContent = 'Cancelling…';
    send('cancel');
  };
  row.append(confirm, cancel);
  card.appendChild(row);
  log.appendChild(card);
  scrollDown();
}
const STAGES = ['placed', 'accepted', 'preparing', 'out_for_delivery', 'delivered'];
const STAGE_LABELS = ['Placed', 'Accepted', 'Preparing', 'On the way', 'Delivered'];
function renderOrder(order) {
  if (!order || !order.order_id) return;
  document.querySelectorAll('.orderCard').forEach(c => {
    if (c.dataset.orderId === order.order_id) c.remove();
  });
  const card = el('div', 'card orderCard');
  card.dataset.orderId = order.order_id;
  card.appendChild(el('strong', '',
    'Order ' + order.order_id + ' · ' + (order.restaurant_name || '') +
    ' · Rs ' + order.total +
    (order.eta_minutes ? ' · ETA about ' + order.eta_minutes + ' min' : '')));
  const steps = el('div', 'steps');
  const current = Math.max(0, STAGES.indexOf(order.status));
  STAGES.forEach((stage, i) => {
    const step = el('div', 'step' + (i <= current ? ' done' : ''));
    step.appendChild(el('div', 'dot', i <= current ? '✓' : '·'));
    step.appendChild(el('div', '', STAGE_LABELS[i]));
    steps.appendChild(step);
  });
  card.appendChild(steps);
  const refresh = el('button', 'ghost actionBtn', 'Refresh status');
  refresh.onclick = async () => {
    refresh.disabled = true;
    refresh.textContent = 'Refreshing…';
    await send('track my order', 'Refresh status');
    if (refresh.isConnected) {  // not replaced: usable again
      refresh.disabled = false;
      refresh.textContent = 'Refresh status';
    }
  };
  card.appendChild(refresh);
  log.appendChild(card);
  scrollDown();
}
let lastSaid = '';
function feelingLine(said) {
  const t = String(said || '').toLowerCase();
  if (/tired|exhausted|long day|rough day|stressed/.test(t))
    return "Sounds like a long day - let's keep this easy.";
  if (/feeling low|sad|down|upset|bad day/.test(t))
    return "Sorry you're feeling low. Something warm and comforting might help.";
  if (/celebrat|happy|great day|promotion|birthday/.test(t))
    return "Love that energy - let's get you something worth celebrating with.";
  if (/starving|very hungry|so hungry|really hungry/.test(t))
    return "Okay, you're properly hungry - let's fix that quickly.";
  if (/sick|unwell|light|healthy|fresh/.test(t))
    return "Let's keep it light and gentle, then.";
  if (/spicy|kick/.test(t))
    return "A spicy kick, coming right up.";
  return "Got it - I found a few safe picks I think you'll like.";
}
function voiceSummary(data) {
  // Live call, like a friend: short, warm, remembers what they just
  // said, one natural follow-up. Max 2 sentences; dish/menu/price
  // lists stay silent on screen as top-3 cards, never read aloud.
  const dishes = data.dishes || (data.menu && data.menu.dishes) || [];
  if (data.preview || data.action === 'preview')
    return "Here's your preview on screen. Shall I place it, or change anything?";
  if (data.action === 'order_placed')
    return "Done, your order is placed. I'll be here if you want to track it.";
  if (dishes.length)
    return feelingLine(lastSaid) +
      " Want me to add the first one, or shall we look for something else?";
  if (data.action === 'search' || data.action === 'menu' ||
      data.action === 'closed_restaurant')
    return "Hmm, nothing safe turned up for that one. Want to try a different craving?";
  if (data.action === 'cart') {
    const count = (data.cart && data.cart.items || [])
      .reduce((n, item) => n + (item.quantity || 1), 0);
    return count
      ? "Your cart has " + count + (count === 1 ? " item" : " items") +
        ", shown on screen. Want me to preview the order?"
      : "Your cart is empty right now. What are you craving?";
  }
  if (data.action === 'added')
    return "Added - nice choice. Want anything with it, or shall we preview the order?";
  const safe = String(data.reply || '')
    .replace(/[\\u{1F300}-\\u{1FAFF}\\u2600-\\u27BF]/gu, '')
    .split(/(?<=[.!?])\\s+/)
    .map(x => x.trim())
    .filter(x => x && x.length <= 160 && !/Rs\\s?\\d/.test(x) &&
                 !x.includes(':') && !x.includes('·'));
  return safe.slice(0, 2).join(' ') ||
    "Done - the details are on screen. What sounds good next?";
}
function renderChips(suggestions) {
  chipsBox.replaceChildren();
  (suggestions || []).forEach(label => {
    const chip = el('button', 'chip', label);
    chip.onclick = () => send(label.toLowerCase() === 'show my cart'
      ? 'cart' : label.toLowerCase() === 'preview my order' ? 'preview'
      : label.toLowerCase() === 'track my order' ? 'track my order'
      : label, label);
    chipsBox.appendChild(chip);
  });
}
function renderMoodChips() {
  const box = document.getElementById('moodChips');
  box.replaceChildren();
  box.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 2px';
  // Cuisines that really exist in the selected city, plus Dessert/Soup
  // chips backed by the documented supplemental menu in every city.
  // Juice/cake/continental remain absent, so they get no chip.
  const cityCuisines = {
    'Bengaluru': ['Desserts', 'North Indian', 'Street Food', 'Chinese',
                  'South Indian'],
    'Mumbai': ['Healthy', 'South Indian', 'Biryani', 'Seafood',
               'Street Food', 'Chinese'],
    'Delhi': ['Street Food', 'Chinese', 'North Indian', 'Desserts',
              'Seafood', 'Healthy'],
    'Hyderabad': ['Biryani', 'South Indian', 'Seafood', 'Healthy'],
    'Chennai': ['Biryani', 'South Indian', 'Healthy', 'Seafood',
                'North Indian', 'Chinese'],
    'Pune': ['Chinese', 'North Indian', 'Street Food', 'Desserts',
             'South Indian']
  };
  const city = document.getElementById('city').value;
  const chips = [['Comfort', "I'm feeling low, need comfort food"],
   ['Celebrate', "I'm celebrating today!"],
   ['Light & healthy', 'Light and healthy mood please'],
   ['Spicy kick', 'I need a spicy kick'],
   ['Budget treat', 'Budget treat please'],
   ['Dessert under 200', 'dessert under 200'],
   ['Soup', 'soup']];
  (cityCuisines[city] || []).forEach(cuisine =>
    chips.push([cuisine, 'Show me ' + cuisine.toLowerCase() + ' food']));
  chips.forEach(([label, said]) => {
    const chip = el('button', 'chip', label);
    chip.onclick = () => send(said);
    box.appendChild(chip);
  });
}
function expirePreviewCards() {
  // A preview the conversation moved past is labelled expired with
  // its buttons removed - never pale unexplained disabled buttons.
  document.querySelectorAll('.previewCard').forEach(c => {
    if (c.dataset.expired) return;
    c.dataset.expired = '1';
    c.querySelectorAll('button').forEach(b => b.remove());
    c.appendChild(el('div', 'meta',
      'This preview expired because the conversation moved on - ' +
      'ask for a fresh preview when ready.'));
  });
}
let sending = false;
let liveMode = false;
const sendQueue = [];
async function send(message, displayText, voiceTurn) {
  if (!message.trim()) return null;
  if (!token) {
    addMsg('Connecting to Genie… one second, then try again.', 'genie');
    return null;
  }
  if (sending) { sendQueue.push([message, displayText, voiceTurn]); return null; }
  sending = true;
  lastSaid = message;
  if (voiceTurn && liveMode) setLiveStatus('Thinking', '');
  // Older Add buttons stay tappable (syncAddedButtons owns their
  // Added/Add state); only a superseded preview is expired, with
  // a visible explanation instead of pale disabled buttons.
  if (!/^(confirm|cancel|preview|cart|status|track|help)/.test(message) &&
      message !== 'preview my order')
    expirePreviewCards();
  document.getElementById('send').disabled = true;
  addMsg(displayText || message, 'me');
  const typing = showTyping();
  try {
    const res = await authFetch('/api/genie/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({message: message})
    });
    const data = await res.json();
    typing.remove();
    addMsg(data.reply || friendlyDetail(data.detail), 'genie',
           !voiceTurn && data.action !== 'menu');
    renderCards(data, voiceTurn || liveMode);
    if (data.action === 'menu') {
      const section = document.getElementById('menuSection');
      if (section) section.scrollIntoView({behavior: 'auto',
                                            block: 'start'});
    }
    if (data.cart) renderCart(data.cart, data.action === 'cart');
    if (data.preview) renderPreview(data.preview);
    if (data.order) renderOrder(data.order);
    if (data.action === 'order_placed') renderCart(null);
    if (data.action === 'cancelled') {
      document.querySelectorAll('.previewCard')
        .forEach(c => c.remove());
      if (data.cart) renderCart(data.cart);
    }
    renderChips(data.suggestions);
    if (liveMode && data.reply) speak(voiceSummary(data));
    else if (liveMode) { setLiveStatus('Listening', 'listening'); scheduleListen(250); }
    return data;
  } catch (err) {
    typing.remove();
    addMsg('Network hiccup - please try again.', 'genie');
    if (liveMode) { setLiveStatus('Listening - network hiccup, try again', 'listening'); scheduleListen(400); }
    return null;
  } finally {
    sending = false;
    document.getElementById('send').disabled = false;
    document.getElementById('text').focus();
    if (sendQueue.length) { const q = sendQueue.shift(); send(q[0], q[1], q[2]); }
  }
}
let samplesSeq = 0;
async function loadSamples() {
  const mySeq = ++samplesSeq;
  try {
    // B6: safe picks must respect the profile budget.
    const budget = Number(document.getElementById('budget').value) || 0;
    const search = await (await authFetch(
      '/api/restaurants/search?limit=8&max_dish_price=' + budget)).json();
    if (mySeq !== samplesSeq) return;  // stale diet toggle result
    const box = document.getElementById('samples');
    const candidates = [];
    const usedPhotos = new Set();
    const usedNames = new Set();
    for (const rest of (search.restaurants || search || [])) {
      const menu = await (await authFetch(
        '/api/restaurants/' + rest.id + '/menu?max_price=' + budget)).json();
      const withinBudget = (menu.dishes || [])
        .filter(dish => dish.price <= budget)
        .sort((a, b) => a.price - b.price);
      for (const dish of withinBudget) {
        // Dedupe Regular/Large/Combo variants by base dish name.
        const nameKey = dish.name.split('(')[0].trim().toLowerCase();
        if (usedPhotos.has(dish.image_url) || usedNames.has(nameKey)) continue;
        usedPhotos.add(dish.image_url);
        usedNames.add(nameKey);
        dish.restaurant_name = rest.name;
        candidates.push(dish);
      }
    }
    // Rotate picks by day + reload so safe picks surface more of the
    // real menu instead of the same cheapest six every time.
    const shift = candidates.length
      ? (new Date().getDate() + mySeq) % candidates.length : 0;
    if (mySeq !== samplesSeq) return;  // diet toggled meanwhile
    const rotated = candidates.slice(shift).concat(candidates.slice(0, shift));
    if (candidates.length) {
      // Swap only once new picks are ready: safe picks never blank.
      const fragment = document.createDocumentFragment();
      rotated.slice(0, 6).forEach(dish => fragment.appendChild(dishCard(dish)));
      box.replaceChildren(fragment);
    } else if (!box.children.length) {
      box.replaceChildren(el('div', 'meta',
        'No safe picks within your Rs ' + budget + ' budget right now. ' +
        'Raise the budget in your profile, or ask Genie and it will ' +
        'show the cheapest safe options clearly labelled above budget.'));
    }  // else keep existing picks rather than blanking the section
  } catch (err) {
    const box = document.getElementById('samples');
    if (!box.children.length) box.replaceChildren(el('div', 'meta',
      'Safe picks could not load right now - ask Genie below and it ' +
      'will find safe dishes for your profile.'));
  }
}
let lastProfileSig = null;
async function startChat(announce, closeProfile) {
  // B5: budget is required in the UI. An empty/invalid field must show
  // an error and keep the old profile -- never send budget=null.
  const budgetInput = document.getElementById('budget');
  const budgetValue = Number(budgetInput.value);
  const budgetError = document.getElementById('budgetError');
  if (!budgetInput.value.trim() || !Number.isFinite(budgetValue) ||
      budgetValue < 1 || budgetValue > 100000) {
    budgetError.textContent =
      'Please enter a budget between Rs 1 and Rs 100000.';
    document.getElementById('profileCard').classList.remove('hidden');
    budgetInput.focus();
    return;
  }
  budgetError.textContent = '';
  const allergens = document.getElementById('allergens').value
    .split(',').map(s => s.trim()).filter(Boolean);
  const profile = {
    diet: document.getElementById('diet').value,
    city: document.getElementById('city').value,
    allergens: allergens,
    budget: budgetValue
  };
  try { localStorage.setItem('twiggyProfile', JSON.stringify(profile)); } catch (err) {}
  document.body.classList.add('connecting');
  try {
    if (token) {
      // Same user, same cart/orders: update profile in place.
      const res = await authFetch('/api/profile', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(profile)
      });
      if (!res.ok) { alert('Could not update profile - please try again.'); return; }
    } else {
      const res = await fetchRetry('/api/eval/token', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(profile)
      });
      const data = await res.json();
      if (!res.ok) { alert(friendlyDetail(data.detail, 'Could not create profile - please try again.')); return; }
      token = data.token;
    }
  } catch (err) {
    addMsg('Could not connect to Genie. Check your connection and ' +
           'tap your profile chip to retry.', 'genie');
    return;
  } finally {
    document.body.classList.remove('connecting');
  }
  // Diet toggle must not close an open profile panel; only the
  // explicit Use-this-profile button closes it.
  if (closeProfile)
    document.getElementById('profileCard').classList.add('hidden');
  const dietLabel = document.getElementById('diet')
    .selectedOptions[0].textContent;
  const allergyNote = allergens.length
    ? ' · no ' + allergens.join(', no ') : '';
  document.getElementById('profileToggle').textContent =
    dietLabel + ' · ' + document.getElementById('city').value +
    allergyNote + ' · Rs ' + document.getElementById('budget').value +
    ' - change';
  const profileSig = JSON.stringify(profile);
  if (announce && profileSig !== lastProfileSig) {
    addMsg('Profile updated! Tell me what you are craving.', 'genie', true);
  }
  lastProfileSig = profileSig;
  renderChips(['Something light', 'Comfort food', 'Show my cart']);
  renderMoodChips();
  loadSamples();
}
document.getElementById('start').onclick = () => startChat(true, true);
document.getElementById('city').onchange = () => renderMoodChips();
let profileSnapshot = null;
function snapshotProfile() {
  profileSnapshot = {
    diet: document.getElementById('diet').value,
    city: document.getElementById('city').value,
    allergens: document.getElementById('allergens').value,
    budget: document.getElementById('budget').value};
}
document.getElementById('profileCancel').onclick = () => {
  if (profileSnapshot) {
    document.getElementById('diet').value = profileSnapshot.diet;
    document.getElementById('city').value = profileSnapshot.city;
    document.getElementById('allergens').value =
      profileSnapshot.allergens;
    document.getElementById('budget').value = profileSnapshot.budget;
    document.getElementById('budgetError').textContent = '';
    renderMoodChips();
  }
  // Cancel only closes the panel: safe picks stay exactly as shown.
  document.getElementById('profileCard').classList.add('hidden');
};
function setDiet(diet) {
  if (document.getElementById('diet').value === diet && token) return;
  document.getElementById('diet').value = diet;
  document.getElementById('dietVeg').classList.toggle(
    'active', diet === 'veg');
  document.getElementById('dietNonveg').classList.toggle(
    'active', diet === 'nonveg');
  startChat(true, false);
}
document.getElementById('diet').onchange = event => {
  document.getElementById('dietVeg').classList.toggle(
    'active', event.target.value === 'veg');
  document.getElementById('dietNonveg').classList.toggle(
    'active', event.target.value === 'nonveg');
};
document.getElementById('dietVeg').onclick = () => setDiet('veg');
document.getElementById('dietNonveg').onclick = () => setDiet('nonveg');
document.getElementById('profileToggle').onclick = () => {
  const card = document.getElementById('profileCard');
  card.classList.toggle('hidden');
  if (!card.classList.contains('hidden')) {
    snapshotProfile();  // open in place, no page jump
    document.getElementById('diet').focus({preventScroll: true});
  }
};
try {
  const saved = JSON.parse(localStorage.getItem('twiggyProfile') || 'null');
  if (saved) {
    if (saved.diet) document.getElementById('diet').value = saved.diet;
    if (saved.city) document.getElementById('city').value = saved.city;
    if (saved.allergens) document.getElementById('allergens').value =
      saved.allergens.join(', ');
    if (saved.budget) document.getElementById('budget').value = saved.budget;
  }
} catch (err) {}
document.getElementById('dietVeg').classList.toggle(
  'active', document.getElementById('diet').value === 'veg');
document.getElementById('dietNonveg').classList.toggle(
  'active', document.getElementById('diet').value === 'nonveg');
renderMoodChips();
startChat(false);  // one-tap: prefilled profile, Genie is ready instantly
document.getElementById('send').onclick = () => {
  const input = document.getElementById('text');
  send(input.value); input.value = '';
};
document.getElementById('text').addEventListener('keydown', e => {
  if (e.key === 'Enter') document.getElementById('send').click();
});
// Live voice talk: speak -> Genie answers aloud -> mic reopens.
// R2-3 recovery: permission pre-check, onend restart, specific errors,
// barge-in, chunked TTS, one-shot feedback. Real mic still needs
// Monu's Chrome to verify (UNVERIFIED in test browsers).
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let cachedVoices = [];
function refreshVoices() {
  if ('speechSynthesis' in window) cachedVoices = speechSynthesis.getVoices();
}
refreshVoices();
if ('speechSynthesis' in window) speechSynthesis.onvoiceschanged = refreshVoices;
const avatar = document.getElementById('avatar');
const liveBar = document.getElementById('liveBar');
const liveStatus = document.getElementById('liveStatus');
let recognition = null;
let oneShot = null;
let speaking = false;
let thinking = false;
let utteranceSeq = 0;
let lastSpoken = '';
let noSpeechStreak = 0;
function setLiveStatus(text, mode) {
  liveStatus.textContent = text;
  avatar.className = 'logo' + (mode ? ' ' + mode : '');
}
function setCaption(text) {
  document.getElementById('liveCaption').textContent = text || '';
  syncLiveSpace();
}
function syncLiveSpace() {
  // Listening bar reserves space like the cart bar: sticky bar height
  // becomes log padding, so cards/chips scroll clear, never covered.
  const open = liveBar.className === 'open';
  log.style.paddingTop = open ? (liveBar.offsetHeight + 16) + 'px' : '';
}
window.addEventListener('resize', syncLiveSpace);
function setTalkActive(on) {
  ['liveTalk'].forEach(id => {
    const b = document.getElementById(id);
    b.classList.toggle('active', on);
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
    b.textContent = on ? 'Live - tap to interrupt' : 'Talk live';
  });
}
function normalizeSpeech(text) {
  return String(text || '').toLowerCase().replace(/[^a-z0-9 ]/g, ' ')
    .replace(/\s+/g, ' ').trim();
}
const COMMAND_WORDS = ['add', 'confirm', 'cancel', 'stop', 'preview',
  'cart', 'biryani', 'order', 'yes', 'no', 'cheaper', 'spicy', 'light',
  'dessert', 'sweet', 'track', 'status', 'menu'];
function isEcho(said) {
  // Only near-exact repeats of Genie's TTS are echo. A real command
  // ("add veg dum biryani") is never echo, even if words overlap.
  const heard = normalizeSpeech(said);
  const spoken = normalizeSpeech(lastSpoken);
  if (!heard || !spoken) return false;
  const heardWords = heard.split(' ');
  if (heardWords.length < 3) return false;
  const spokenWords = new Set(spoken.split(' '));
  const overlap = heardWords.filter(w => spokenWords.has(w)).length;
  const ratio = overlap / heardWords.length;
  // Command check BEFORE echo: a real command interrupts, only a
  // near-exact repeat of Genie's own summary counts as echo.
  if (heardWords.some(w => COMMAND_WORDS.includes(w)) && ratio < 0.95)
    return false;
  return ratio >= 0.85;
}
let lastMicError = {msg: '', at: 0};
function showMicError(msg) {
  // One denied-mic bubble only, never duplicated by two handlers.
  const now = Date.now();
  if (msg === lastMicError.msg && now - lastMicError.at < 4000) return;
  lastMicError = {msg: msg, at: now};
  addMsg(msg, 'genie');
}
function micErrorMessage(error, mode) {
  const map = {
    'not-allowed': 'Mic permission denied. Allow microphone access in the browser address bar, then tap Talk live again.',
    'service-not-allowed': 'Mic service blocked here. Allow microphone access, or use Chrome/Edge, then tap Talk live again.',
    'audio-capture': 'No microphone found. Connect or enable a mic, then tap Talk live again.',
    'network': 'Voice network error. Check connection, then tap Talk live again.',
    'no-speech': 'I did not hear anything. Speak a little louder, or tap Talk live when ready.',
    'aborted': 'Listening stopped. Tap Talk live to start again.',
    'language-not-supported': 'Voice language not supported here. Try Chrome, or type instead.'
  };
  const msg = map[error] ||
    ('Mic problem (' + error + '). Tap Talk live again, or type instead.');
  return mode === 'dictate' ? msg.replace(/Talk live/g, 'Dictate') : msg;
}
async function ensureMicPermission(mode) {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    return true;  // Recognition itself will surface permission errors.
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({audio: true});
    stream.getTracks().forEach(t => t.stop());
    return true;
  } catch (err) {
    const name = err && err.name;
    const msg = name === 'NotFoundError' || name === 'DevicesNotFoundError'
      ? micErrorMessage('audio-capture', mode)
      : micErrorMessage('not-allowed', mode);
    showMicError(msg);
    return false;
  }
}
function speak(text) {
  if (!('speechSynthesis' in window)) { scheduleListen(400); return; }
  const twoSentences = String(text).split(/(?<=[.!?])\\s+/).slice(0, 2).join(' ');
  const clean = twoSentences.replace(/[\\u{1F300}-\\u{1FAFF}\\u2600-\\u27BF]/gu, '')
                    .replace(/Rs /g, 'rupees ').replace(/\s+/g, ' ').trim();
  lastSpoken = clean;
  const mySeq = ++utteranceSeq;
  // Chunk by sentence (never truncate mid-sentence at a char cap).
  const chunks = [];
  let rest = clean;
  while (rest.length > 180) {
    let cut = Math.max(rest.lastIndexOf('. ', 180),
                       rest.lastIndexOf('! ', 180),
                       rest.lastIndexOf('? ', 180),
                       rest.lastIndexOf(', ', 180),
                       rest.lastIndexOf(' ', 180));
    if (cut < 40) cut = 180;
    chunks.push(rest.slice(0, cut + 1).trim());
    rest = rest.slice(cut + 1).trim();
  }
  if (rest) chunks.push(rest);
  const voices = cachedVoices.length ? cachedVoices : speechSynthesis.getVoices();
  const voiceScore = v => (/natural|neural|premium|enhanced/i.test(v.name) ? 4 : 0) +
    (/en[-_]IN/i.test(v.lang) ? 2 : /^en/i.test(v.lang) ? 1 : -10) +
    (/google|microsoft/i.test(v.name) ? 1 : 0);
  const voice = voices.slice().sort((a, b) => voiceScore(b) - voiceScore(a))[0] || null;
  speaking = true;
  setLiveStatus('Speaking - tap Talk or say stop to interrupt', 'speaking');
  setCaption(clean);
  speechSynthesis.cancel();
  chunks.forEach((chunk, i) => {
    const utterance = new SpeechSynthesisUtterance(chunk);
    utterance.lang = (voice && voice.lang) || 'en-IN';  // en-IN fallback
    utterance.rate = 1.0;
    utterance.pitch = 1.0;
    utterance.voice = voice;
    if (i === chunks.length - 1) {
      const done = () => {
        if (mySeq !== utteranceSeq) return;
        speaking = false;
        if (liveMode) scheduleListen(250);
      };
      utterance.onend = done; utterance.onerror = done;
    }
    speechSynthesis.speak(utterance);
  });
  if (!chunks.length) { speaking = false; scheduleListen(250); }
  scheduleListen(500);  // mic stays open while speaking: barge-in
}
let listening = false;
function scheduleListen(delayMs) {
  setTimeout(() => { if (liveMode && !thinking) listenAgain(); }, delayMs);
}
function listenAgain() {
  if (!liveMode || !Recognition || thinking || listening) return;
  if (!recognition) {
    recognition = new Recognition();
    recognition.lang = 'en-IN';
    recognition.interimResults = true;  // live captions as they speak
    recognition.onstart = () => { listening = true; };
    recognition.onresult = event => {
      let interim = '', finalText = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const piece = event.results[i][0].transcript;
        if (event.results[i].isFinal) finalText += piece;
        else interim += piece;
      }
      if (interim) setCaption('You: ' + interim);
      if (!finalText.trim()) return;
      const said = finalText.trim();
      setCaption('You: ' + said);
      if (isEcho(said)) { setCaption(''); return; }
      if (speaking) {  // barge-in: real command interrupts TTS instantly
        utteranceSeq++; speaking = false;
        if ('speechSynthesis' in window) speechSynthesis.cancel();
      }
      if (normalizeSpeech(said) === 'stop') { stopLive(); return; }
      noSpeechStreak = 0;
      thinking = true;
      setLiveStatus('Thinking', '');
      Promise.resolve(send(said, undefined, true)).finally(() => {
        thinking = false;
        if (liveMode && !speaking) scheduleListen(250);
      });
    };
    recognition.onerror = event => {
      listening = false;
      if (!liveMode) return;
      if (event.error === 'no-speech') {
        noSpeechStreak++;
        if (!speaking) setLiveStatus('Listening - I did not hear anything yet', 'listening');
        if (noSpeechStreak >= 6) return;
        scheduleListen(500);
      } else if (event.error === 'aborted') {
        if (!thinking) scheduleListen(250);
      } else {
        // Denied/blocked mic: live ends, bar/dot/Stop disappear,
        // one explanation bubble, no reopen loop.
        const msg = micErrorMessage(event.error);
        stopLive();
        showMicError(msg);
      }
    };
    recognition.onend = () => {
      listening = false;
      // Never stuck: reopen while live (also while speaking, for barge-in).
      if (liveMode && !thinking) scheduleListen(200);
    };
  }
  if (!speaking) setLiveStatus('Listening', 'listening');
  try { recognition.start(); listening = true; }
  catch (err) { /* already running; onend will reopen */ }
}
function stopLive() {
  liveMode = false; speaking = false; thinking = false;
  utteranceSeq++;
  liveBar.className = '';
  syncLiveSpace();
  setCaption('');
  avatar.className = 'logo';
  setTalkActive(false);
  if (recognition) { try { recognition.abort(); } catch (err) {} }
  if ('speechSynthesis' in window) speechSynthesis.cancel();
}
document.getElementById('liveStop').onclick = stopLive;
async function startLive() {
  if (liveMode && speaking) {
    // Tap Talk while Genie speaks: stop TTS instantly and listen.
    utteranceSeq++; speaking = false;
    if ('speechSynthesis' in window) speechSynthesis.cancel();
    setCaption('');
    setLiveStatus('Listening', 'listening');
    listenAgain();
    return;
  }
  if (liveMode) { stopLive(); return; }
  if (!Recognition) {
    addMsg('Live voice needs Chrome or Edge mic support here - ' +
           'typing works perfectly too.', 'genie');
    return;
  }
  if (oneShot) { try { oneShot.abort(); } catch (err) {} oneShot = null; }
  // Permission first: a denied mic never opens the live bar, so no
  // green dot or Stop button appears for a call that never started.
  if (!(await ensureMicPermission('live'))) return;
  liveMode = true;
  noSpeechStreak = 0;
  liveBar.className = 'open';
  syncLiveSpace();
  setTalkActive(true);
  liveBar.scrollIntoView({behavior: 'smooth', block: 'start'});
  listenAgain();
}
document.getElementById('liveTalk').onclick = startLive;
// One-shot voice input: interim partials are captions only and must
// NEVER submit; only a final transcript is sent. Mic button shows a
// listening indicator and acts as Stop while listening.
if (Recognition) {
  const mic = document.getElementById('mic');
  mic.style.display = 'block';
  mic.onclick = async () => {
    if (liveMode) {  // one voice path at a time, no duplicates
      setLiveStatus('Live voice is on - tap Talk live to stop it first',
                    'listening');
      return;
    }
    if (oneShot) {  // tap again = Stop, submit nothing partial
      const stop = oneShot; oneShot = null;
      try { stop.abort(); } catch (err) {}
      mic.classList.remove('active');
      mic.setAttribute('aria-pressed', 'false');
      mic.textContent = 'Dictate';
      mic.setAttribute('aria-label', 'Dictate one message');
      setCaption('');
      return;
    }
    if (!(await ensureMicPermission('dictate'))) return;
    const once = new Recognition();
    oneShot = once;
    once.lang = 'en-IN';
    once.interimResults = true;  // captions only until final
    mic.classList.add('active');
    mic.setAttribute('aria-pressed', 'true');
    mic.textContent = 'Listening - Stop';
    mic.setAttribute('aria-label', 'Listening, tap to stop');
    let submitted = false;
    const done = () => {
      if (oneShot === once) oneShot = null;
      mic.classList.remove('active');
      mic.setAttribute('aria-pressed', 'false');
      mic.textContent = 'Dictate';
      mic.setAttribute('aria-label', 'Dictate one message');
    };
    once.onresult = event => {
      let interim = '', finalText = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const piece = event.results[i][0].transcript;
        if (event.results[i].isFinal) finalText += piece;
        else interim += piece;
      }
      if (interim) setCaption('You: ' + interim);  // caption, no submit
      if (!finalText.trim() || submitted) return;
      submitted = true;
      done(); setCaption('');
      send(finalText.trim());
    };
    once.onerror = event => {
      const wasStopped = oneShot !== once;
      done(); setCaption('');
      if (!wasStopped && event.error !== 'aborted')
        showMicError(micErrorMessage(event.error, 'dictate'));
    };
    once.onend = done;
    try { once.start(); }
    catch (err) { done(); showMicError(micErrorMessage('aborted', 'dictate')); }
  };
}
</script>
</body>
</html>
"""
