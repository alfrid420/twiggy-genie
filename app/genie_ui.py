"""App-style Genie page, served by the FastAPI app at /genie.

Warm food-app look, mobile-first: chat bubbles, real restaurant/dish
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
  * { box-sizing: border-box; }
  body { font-family: system-ui, -apple-system, sans-serif; margin: 0;
         background: linear-gradient(180deg, #fff7ed, #ffedd5 220px, #fff7ed);
         color: #1f2937; }
  main { max-width: 920px; margin: 0 auto; padding: 14px 14px 170px; }
  header { display: flex; align-items: center; gap: 12px; padding: 8px 2px; }
  .logo { width: 46px; height: 46px; border-radius: 14px; display: grid;
          place-items: center; font-size: 24px; color: #fff;
          background: linear-gradient(135deg, #ea580c, #f59e0b); }
  h1 { font-size: 26px; margin: 0; }
  p.sub { margin: 2px 0 0; color: #6b7280; font-size: 14px; }
  .card { background: #fff; border: 1px solid #fed7aa; border-radius: 16px;
          padding: 14px; margin-bottom: 14px;
          box-shadow: 0 4px 18px rgba(234,88,12,.08); }
  label { display: block; font-size: 13px; margin: 8px 0 2px; color: #6b7280; }
  input, select { width: 100%; padding: 10px; border: 1px solid #d1d5db;
                  border-radius: 10px; font-size: 15px; background: #fff; }
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  button { background: #ea580c; color: #fff; border: 0; border-radius: 10px;
           padding: 10px 16px; font-size: 15px; cursor: pointer; }
  button:disabled { opacity: .55; cursor: wait; }
  button.ghost { background: #fff; color: #9a3412; border: 1px solid #fdba74; }
  button.chip { background: #fff; color: #9a3412; border: 1px solid #fdba74;
                padding: 7px 12px; font-size: 13px; border-radius: 999px; }
  #chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0 2px; }
  #log { display: flex; flex-direction: column; gap: 10px; }
  .msg { white-space: pre-wrap; padding: 11px 14px; border-radius: 18px;
         max-width: 88%; line-height: 1.5; font-size: 15px; }
  .me { align-self: flex-end; background: #ea580c; color: #fff;
        border-bottom-right-radius: 6px; }
  .genie { align-self: flex-start; background: #fff;
           border: 1px solid #ffedd5; border-bottom-left-radius: 6px; }
  .typing { display: inline-flex; gap: 4px; align-items: center; }
  .typing span { width: 7px; height: 7px; border-radius: 50%;
                 background: #f59e0b; animation: blink 1s infinite; }
  .typing span:nth-child(2) { animation-delay: .2s; }
  .typing span:nth-child(3) { animation-delay: .4s; }
  @keyframes blink { 0%,100% { opacity: .25; } 50% { opacity: 1; } }
  .cards { display: grid; grid-template-columns: repeat(auto-fill,minmax(210px,1fr));
           gap: 10px; align-self: stretch; }
  .dish, .rest { background: #fff; color: #1f2937; border: 1px solid #ffedd5;
                 border-radius: 14px; padding: 12px;
                 box-shadow: 0 3px 12px rgba(0,0,0,.05); }
  .dish h3, .rest h3 { margin: 6px 0 2px; font-size: 16px; }
  .meta { color: #6b7280; font-size: 13px; line-height: 1.5; }
  .price { font-weight: 700; font-size: 16px; }
  .badge { display: inline-grid; place-items: center; width: 16px; height: 16px;
           border: 2px solid #16a34a; border-radius: 4px; vertical-align: -2px; }
  .badge::after { content: ""; width: 8px; height: 8px; border-radius: 50%;
                  background: #16a34a; }
  .badge.nonveg { border-color: #dc2626; }
  .badge.nonveg::after { background: #dc2626; border-radius: 0;
                         clip-path: polygon(50% 0, 100% 100%, 0 100%); }
  .badge.egg { border-color: #d97706; }
  .badge.egg::after { background: #d97706; }
  .addrow { display: flex; justify-content: space-between; align-items: center;
            margin-top: 10px; }
  #cartBar { position: fixed; left: 50%; transform: translateX(-50%);
             bottom: 76px; width: min(692px, calc(100% - 28px));
             background: #111827; color: #fff; border-radius: 14px;
             padding: 12px 14px; display: none; z-index: 5;
             box-shadow: 0 10px 30px rgba(0,0,0,.25); }
  #cartBar.open { display: block; }
  #cartBar .items { font-size: 14px; line-height: 1.6; margin: 6px 0; }
  #cartBar button { padding: 8px 12px; font-size: 14px; }
  .steps { display: flex; gap: 4px; margin: 12px 0 4px; }
  .step { flex: 1; text-align: center; font-size: 11px; color: #9ca3af; }
  .step .dot { width: 22px; height: 22px; margin: 0 auto 4px; border-radius: 50%;
               background: #e5e7eb; display: grid; place-items: center;
               font-size: 12px; }
  .step.done { color: #9a3412; font-weight: 600; }
  .step.done .dot { background: #ea580c; color: #fff; }
  #composer { position: fixed; left: 50%; transform: translateX(-50%);
              bottom: 0; width: min(920px, 100%); display: flex; gap: 8px;
              padding: 12px 14px calc(12px + env(safe-area-inset-bottom));
              background: rgba(255,247,237,.94); backdrop-filter: blur(6px);
              z-index: 6; }
  #composer input { flex: 1; border-radius: 999px; padding: 12px 16px; }
  #composer button { border-radius: 999px; }
  #mic { background: #fff; color: #9a3412; border: 1px solid #fdba74;
         display: none; }
  .hidden { display: none !important; }
  .dish img, .rest img { width: 100%; height: 130px; object-fit: cover;
                         border-radius: 10px; display: block;
                         background: linear-gradient(135deg,#ffedd5,#fed7aa); }
  .dish, .rest, .msg, .card { animation: rise .35s ease both; }
  @keyframes rise { from { opacity: 0; transform: translateY(8px); }
                    to { opacity: 1; transform: none; } }
  .logo.listening { animation: pulse 1s infinite; }
  .logo.speaking { animation: pulse .6s infinite; }
  @keyframes pulse { 0%,100% { transform: scale(1); }
                     50% { transform: scale(1.12); } }
  #liveBar { display: none; align-items: center; gap: 10px; margin: 10px 0;
             background: #111827; color: #fff; border-radius: 999px;
             padding: 8px 8px 8px 16px; font-size: 14px; }
  #liveBar.open { display: flex; }
  #liveBar button { background: #dc2626; border-radius: 999px;
                    padding: 8px 14px; }
  #liveTalk { background: linear-gradient(135deg,#ea580c,#f59e0b);
              border-radius: 999px; font-weight: 600; }
  .photonote { color: #9ca3af; font-size: 11px; margin-top: 6px; }
  .imgfallback { width: 100%; height: 130px; border-radius: 10px;
                 display: grid; place-items: center; font-size: 34px;
                 font-weight: 700; color: #9a3412;
                 background: linear-gradient(135deg,#ffedd5,#fdba74); }
  @media (max-width: 640px) { #composer #liveTalk { display: none; } }
  .dietBtn { background: rgba(255,255,255,.16); color: #fff;
             border: 1px solid rgba(255,255,255,.55); padding: 10px 14px;
             font-size: 14px; backdrop-filter: blur(4px); }
  #dietVeg { border-radius: 999px 0 0 999px; }
  #dietNonveg { border-radius: 0 999px 999px 0; border-left: 0; }
  .dietBtn.active { background: #fff; color: #9a3412; font-weight: 700; }
  .qtyBtn { padding: 2px 10px; font-size: 15px; border-radius: 999px;
            background: #374151; }
  .cartRow { display: flex; align-items: center; gap: 8px; }
  .cartRow .grow { flex: 1; }
  #connecting { display: none; text-align: center; color: #9a3412;
                font-weight: 600; padding: 8px; }
  body.connecting #connecting { display: block; }
  body.connecting button { opacity: .55; }
  #hero { position: relative; border-radius: 22px; overflow: hidden;
          margin-bottom: 14px; color: #fff;
          box-shadow: 0 14px 40px rgba(154,52,18,.28); }
  #hero img.bg { position: absolute; inset: 0; width: 100%; height: 100%;
                 object-fit: cover; }
  #hero .shade { position: absolute; inset: 0;
    background: linear-gradient(100deg, rgba(67,20,7,.88) 30%,
                                rgba(67,20,7,.45) 65%, rgba(67,20,7,.15)); }
  #hero .inner { position: relative; padding: 26px 24px 20px; }
  #hero .brand { display: flex; align-items: center; gap: 12px; }
  #hero h1 { font-size: clamp(30px, 6vw, 44px); text-shadow: 0 2px 14px rgba(0,0,0,.4); }
  #hero .tag { margin: 4px 0 0; color: #ffedd5; font-size: 15px; }
  .greet { background: rgba(255,255,255,.96); color: #1f2937;
           border-radius: 18px; border-bottom-left-radius: 6px;
           padding: 14px 16px; margin: 18px 0 12px; max-width: 560px;
           font-size: clamp(17px, 3.4vw, 21px); font-weight: 600;
           line-height: 1.45; box-shadow: 0 8px 24px rgba(0,0,0,.25); }
  .greet small { display: block; font-weight: 400; font-size: 14px;
                 color: #6b7280; margin-top: 4px; }
  #hero .actions { display: flex; flex-wrap: wrap; gap: 8px;
                   align-items: center; margin: 12px 0 4px; }
  #heroTalk { background: linear-gradient(135deg,#ea580c,#f59e0b);
              font-size: 17px; font-weight: 700; border-radius: 999px;
              padding: 13px 22px; box-shadow: 0 8px 22px rgba(234,88,12,.5); }
  #profileToggle { background: rgba(255,255,255,.16); color: #fff;
                   border: 1px solid rgba(255,255,255,.55);
                   border-radius: 999px; padding: 10px 16px; font-size: 14px;
                   backdrop-filter: blur(4px); }
  #samples { display: grid; gap: 10px; margin-top: 14px;
             grid-template-columns: repeat(auto-fill,minmax(190px,1fr)); }
  #samples:empty { display: none; }
  .samplesTitle { position: relative; margin: 16px 0 0; font-weight: 700;
                  text-shadow: 0 1px 8px rgba(0,0,0,.5); }
</style>
</head>
<body>
<main>
  <section id="hero">
    <img class="bg" alt="A spread of Indian food (category photo)"
         src="https://images.unsplash.com/photo-1589302168068-964664d93dc0?auto=format&fit=crop&w=1600&q=75" onerror="this.style.display='none'">
    <div class="shade"></div>
    <div class="inner">
      <div class="brand">
        <div class="logo" id="avatar">🧞</div>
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
        <button id="heroTalk" title="Talk live with Genie">🎙 Talk live</button>
        <span id="dietToggle" role="group" aria-label="Diet">
          <button id="dietVeg" class="dietBtn active">🟢 Veg</button><button
            id="dietNonveg" class="dietBtn">🔴 Non-veg</button></span>
        <button id="profileToggle">👤 Vegetarian · Hyderabad · no peanut · Rs 1000 - change</button>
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
        <input id="budget" type="number" value="1000" min="1"></div>
    </div>
    <p><button id="start">Use this profile</button></p>
  </section>

  <div id="connecting">Connecting to Genie…</div>
  <div id="brainStatus" class="meta" style="text-align:center"></div>
  <section id="chatCard">
    <div id="liveBar"><span id="liveStatus">🎙 Listening…</span>
      <span style="flex:1"></span>
      <button id="liveStop">Stop</button></div>
    <div id="log"></div>
    <div id="chips"></div>
  </section>
</main>

<div id="cartBar" aria-live="polite"></div>
<button id="cartReopen" style="display:none;position:fixed;right:16px;
  bottom:92px;z-index:6;border-radius:999px;box-shadow:0 8px 22px rgba(0,0,0,.25)"
  onclick="renderCart(lastCart)"></button>

<div id="composer">
  <button id="liveTalk" title="Talk live with Genie">🎙 Talk live</button>
  <button id="mic" title="Voice input" aria-label="Voice input">🎤</button>
  <input id="text" placeholder="I'm hungry, something spicy under 300…"
         autocomplete="off">
  <button id="send">Send</button>
</div>

<script>
let token = null;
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
  card.appendChild(el('div', 'meta',
    (dish.restaurant_name || dish.restaurant_id) +
    ' · ★ ' + dish.rating + ' · ' + dish.prep_minutes + ' min' +
    (dish.spice_level >= 4 ? ' · 🌶🌶' : dish.spice_level >= 3 ? ' · 🌶' : '')));
  if (dish.allergens && dish.allergens.length) {
    card.appendChild(el('div', 'meta', 'Contains: ' +
      dish.allergens.map(a => a.replace(/_/g, ' ')).join(', ')));
  }
  const row = el('div', 'addrow');
  row.appendChild(el('span', 'price', 'Rs ' + dish.price));
  const add = el('button', '', 'Add');
  add.onclick = () => { add.disabled = true; add.textContent = 'Added ✓';
                        send('add ' + dish.id); };
  row.appendChild(add);
  card.appendChild(row);
  return card;
}
function restaurantCard(rest) {
  const card = el('div', 'rest');
  card.appendChild(cardImage(rest.image_url,
    rest.cuisine + ' food (category photo)'));
  card.appendChild(el('h3', '', rest.name));
  card.appendChild(el('div', 'meta',
    rest.cuisine + ' · ★ ' + rest.rating +
    (rest.eta_minutes ? ' · about ' + rest.eta_minutes + ' min' : '') +
    (rest.cheapest_matching_dish_price
      ? ' · dishes from Rs ' + rest.cheapest_matching_dish_price : '')));
  const row = el('div', 'addrow');
  row.appendChild(el('span', 'meta', rest.can_order ? 'Open now' : 'Closed'));
  const menu = el('button', 'ghost', 'View menu');
  menu.onclick = () => send('menu ' + rest.id);
  row.appendChild(menu);
  card.appendChild(row);
  return card;
}
function renderCards(data) {
  const dishes = data.dishes || (data.menu && data.menu.dishes) || [];
  const seen = new Set();
  const unique = dishes.filter(d => {
    const key = d.name.split('(')[0].trim().toLowerCase() + '|' + d.price;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
  if (unique.length) {
    const grid = el('div', 'cards');
    unique.slice(0, 6).forEach(d => grid.appendChild(dishCard(d)));
    log.appendChild(grid);
  }
  if (data.restaurants && data.restaurants.length) {
    const title = el('div', 'meta', 'Restaurants - tap View menu:');
    title.style.marginTop = '8px';
    log.appendChild(title);
    const grid = el('div', 'cards');
    data.restaurants.slice(0, 4)
      .forEach(r => grid.appendChild(restaurantCard(r)));
    log.appendChild(grid);
  }
  scrollDown();
}
let lastCart = null;
function renderCart(cart) {
  lastCart = cart;
  const reopen = document.getElementById('cartReopen');
  if (!cart || !cart.items || !cart.items.length) {
    cartBar.className = '';
    cartBar.replaceChildren();
    if (reopen) reopen.style.display = 'none';
    document.body.style.paddingBottom = '';
    return;
  }
  if (reopen) reopen.style.display = 'none';
  cartBar.className = 'open';
  cartBar.replaceChildren();
  cartBar.appendChild(el('strong', '',
    '🛒 ' + cart.restaurant_name + ' · Rs ' + cart.subtotal));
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
  if (cart.checkout_blockers && cart.checkout_blockers.length) {
    items.appendChild(el('div', '', cart.checkout_blockers.join('; ')));
  }
  cartBar.appendChild(items);
  const preview = el('button', '', 'Preview order');
  preview.onclick = () => send('preview');
  const close = el('button', 'ghost', 'Close');
  close.onclick = () => {
    cartBar.className = '';
    document.body.style.paddingBottom = '';
    const reopen = document.getElementById('cartReopen');
    if (reopen && lastCart && lastCart.items.length) {
      reopen.textContent = '🛒 Cart · Rs ' + lastCart.subtotal;
      reopen.style.display = 'block';
    }
  };
  cartBar.append(preview, close);
  // Reserve space so the fixed cart bar never covers chips/replies.
  requestAnimationFrame(() => {
    document.body.style.paddingBottom =
      (cartBar.offsetHeight + 90) + 'px';
    scrollDown();
  });
}
async function cartQty(dishId, quantity) {
  try {
    const headers = {'Content-Type': 'application/json',
                     'Authorization': 'Bearer ' + token};
    const res = quantity <= 0
      ? await fetchRetry('/api/cart/items/' + dishId,
                         {method: 'DELETE', headers})
      : await fetchRetry('/api/cart/items/' + dishId, {
          method: 'PATCH', headers,
          body: JSON.stringify({quantity: quantity,
                                confirm_budget: false})});
    const data = await res.json();
    if (!res.ok) {
      addMsg(data.detail || 'Could not update cart.', 'genie');
      return;
    }
    renderCart(data.items ? data : data.cart);
  } catch (err) {
    addMsg('Network hiccup updating cart - try again.', 'genie');
  }
}
function renderPreview(preview) {
  if (!preview) return;
  const card = el('div', 'card');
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
    lines.appendChild(el('div', '', '⚠ ' + preview.budget_warning));
  }
  card.appendChild(lines);
  const row = el('div', 'addrow');
  const confirm = el('button', '', 'Confirm order');
  confirm.onclick = () => send(preview.requires_budget_confirmation
    ? 'confirm order budget' : 'confirm');
  const cancel = el('button', 'ghost', 'Cancel');
  cancel.onclick = () => send('cancel');
  row.append(confirm, cancel);
  card.appendChild(row);
  log.appendChild(card);
  scrollDown();
}
const STAGES = ['placed', 'accepted', 'preparing', 'out_for_delivery', 'delivered'];
const STAGE_LABELS = ['Placed', 'Accepted', 'Preparing', 'On the way', 'Delivered'];
function renderOrder(order) {
  if (!order || !order.order_id) return;
  const card = el('div', 'card');
  card.appendChild(el('strong', '',
    '🧾 ' + order.order_id + ' · ' + (order.restaurant_name || '') +
    ' · Rs ' + order.total));
  const steps = el('div', 'steps');
  const current = Math.max(0, STAGES.indexOf(order.status));
  STAGES.forEach((stage, i) => {
    const step = el('div', 'step' + (i <= current ? ' done' : ''));
    step.appendChild(el('div', 'dot', i <= current ? '✓' : '·'));
    step.appendChild(el('div', '', STAGE_LABELS[i]));
    steps.appendChild(step);
  });
  card.appendChild(steps);
  const refresh = el('button', 'ghost', 'Refresh status');
  refresh.onclick = () => send('track my order');
  card.appendChild(refresh);
  log.appendChild(card);
  scrollDown();
}
function renderChips(suggestions) {
  chipsBox.replaceChildren();
  (suggestions || []).forEach(label => {
    const chip = el('button', 'chip', label);
    chip.onclick = () => send(label.toLowerCase() === 'show my cart'
      ? 'cart' : label.toLowerCase() === 'preview my order' ? 'preview'
      : label.toLowerCase() === 'track my order' ? 'status' : label);
    chipsBox.appendChild(chip);
  });
}
function renderMoodChips() {
  const box = document.getElementById('moodChips');
  box.replaceChildren();
  box.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 2px';
  [['😌 Comfort', "I'm feeling low, need comfort food"],
   ['🎉 Celebrate', "I'm celebrating today!"],
   ['🥗 Light & healthy', 'Light and healthy mood please'],
   ['🌶 Spicy kick', 'I need a spicy kick'],
   ['💸 Budget treat', 'Budget treat please']].forEach(([label, said]) => {
    const chip = el('button', 'chip', label);
    chip.onclick = () => send(said);
    box.appendChild(chip);
  });
}
let sending = false;
let liveMode = false;
const sendQueue = [];
async function send(message) {
  if (!message.trim()) return null;
  if (!token) {
    addMsg('Connecting to Genie… one second, then try again.', 'genie');
    return null;
  }
  if (sending) { sendQueue.push(message); return null; }
  sending = true;
  document.getElementById('send').disabled = true;
  addMsg(message, 'me');
  const typing = showTyping();
  try {
    const res = await fetchRetry('/api/genie/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json',
                'Authorization': 'Bearer ' + token},
      body: JSON.stringify({message: message})
    });
    const data = await res.json();
    typing.remove();
    addMsg(data.reply || data.detail || 'Something went wrong.', 'genie', true);
    renderCards(data);
    if (data.cart) renderCart(data.cart);
    if (data.preview) renderPreview(data.preview);
    if (data.order) renderOrder(data.order);
    if (data.action === 'order_placed') renderCart(null);
    renderChips(data.suggestions);
    const brain = document.getElementById('brainStatus');
    if (brain && data.brain) {
      brain.textContent = data.brain === 'llm'
        ? '🧠 AI brain: Groq LLM'
        : data.brain_fallback
          ? '🧠 AI brain unreachable - built-in parser answered'
          : '🧠 Built-in parser (safety command)';
    }
    if (liveMode && data.reply) speak(data.reply);
    return data;
  } catch (err) {
    typing.remove();
    addMsg('Network hiccup - please try again.', 'genie');
    return null;
  } finally {
    sending = false;
    document.getElementById('send').disabled = false;
    document.getElementById('text').focus();
    if (sendQueue.length) send(sendQueue.shift());
  }
}
async function loadSamples() {
  try {
    const headers = {'Authorization': 'Bearer ' + token};
    const search = await (await fetch(
      '/api/restaurants/search?limit=3', {headers})).json();
    const box = document.getElementById('samples');
    box.replaceChildren();
    let shown = 0;
    const usedPhotos = new Set();
    const usedNames = new Set();
    for (const rest of (search.restaurants || search || [])) {
      if (shown >= 4) break;
      const menu = await (await fetch(
        '/api/restaurants/' + rest.id + '/menu', {headers})).json();
      for (const dish of (menu.dishes || [])) {
        if (shown >= 4) break;
        if (dish.price > Number(document.getElementById('budget').value)) {
          continue;  // safe picks never ignore the budget
        }
        const nameKey = dish.name.split('(')[0].trim().toLowerCase();
        if (usedPhotos.has(dish.image_url) || usedNames.has(nameKey)) continue;
        usedPhotos.add(dish.image_url);
        usedNames.add(nameKey);
        dish.restaurant_name = rest.name;
        box.appendChild(dishCard(dish));
        shown++;
      }
    }
    if (!shown) {
      box.appendChild(el('div', 'meta',
        'Nothing safe within your budget right now - raise the budget ' +
        'in your profile or ask me for cheaper options.'));
    }
  } catch (err) { /* samples are a bonus; chat still works */ }
}
async function startChat(announce) {
  const budgetValue = Number(document.getElementById('budget').value);
  if (!budgetValue || budgetValue < 1) {
    alert('Please enter a budget of at least Rs 1.');
    document.getElementById('budget').value = 1000;
    document.getElementById('profileCard').classList.remove('hidden');
    return;
  }
  const allergens = document.getElementById('allergens').value
    .split(',').map(s => s.trim()).filter(Boolean);
  const profile = {
    diet: document.getElementById('diet').value,
    city: document.getElementById('city').value,
    allergens: allergens,
    budget: budgetValue
  };
  document.body.classList.add('connecting');
  try {
    if (token) {
      // Same user, same cart/orders: update profile in place.
      const res = await fetchRetry('/api/profile', {
        method: 'POST',
        headers: {'Content-Type': 'application/json',
                  'Authorization': 'Bearer ' + token},
        body: JSON.stringify(profile)
      });
      if (!res.ok) { alert('Could not update profile'); return; }
    } else {
      const res = await fetchRetry('/api/eval/token', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(profile)
      });
      const data = await res.json();
      if (!res.ok) { alert(data.detail || 'Could not create profile'); return; }
      token = data.token;
    }
  } catch (err) {
    addMsg('Could not connect to Genie. Check your connection and ' +
           'tap your profile chip to retry.', 'genie');
    return;
  } finally {
    document.body.classList.remove('connecting');
  }
  document.getElementById('profileCard').classList.add('hidden');
  const dietLabel = document.getElementById('diet')
    .selectedOptions[0].textContent;
  const allergyNote = allergens.length
    ? ' · no ' + allergens.join(', no ') : '';
  document.getElementById('profileToggle').textContent =
    '👤 ' + dietLabel + ' · ' + document.getElementById('city').value +
    allergyNote + ' · Rs ' + document.getElementById('budget').value +
    ' - change';
  if (announce) {
    addMsg('Profile updated! Tell me what you are craving.', 'genie', true);
  }
  renderChips(['Biryani under 300', 'Something light', 'Dessert under 200']);
  renderMoodChips();
  loadSamples();
}
document.getElementById('start').onclick = () => startChat(true);
function setDiet(diet) {
  document.getElementById('diet').value = diet;
  document.getElementById('dietVeg').classList.toggle(
    'active', diet === 'veg');
  document.getElementById('dietNonveg').classList.toggle(
    'active', diet === 'nonveg');
  startChat(true);
}
document.getElementById('dietVeg').onclick = () => setDiet('veg');
document.getElementById('dietNonveg').onclick = () => setDiet('nonveg');
document.getElementById('profileToggle').onclick = () =>
  document.getElementById('profileCard').classList.toggle('hidden');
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
// Captions are the chat bubbles themselves; text always works too.
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const avatar = document.getElementById('avatar');
const liveBar = document.getElementById('liveBar');
const liveStatus = document.getElementById('liveStatus');
let recognition = null;
let speaking = false;
let utteranceSeq = 0;
let lastSpoken = '';
let noSpeechStreak = 0;
function setLiveStatus(text, mode) {
  liveStatus.textContent = text;
  avatar.className = 'logo' + (mode ? ' ' + mode : '');
}
function normalizeSpeech(text) {
  return String(text || '').toLowerCase().replace(/[^a-z0-9 ]/g, ' ')
    .replace(/\\s+/g, ' ').trim();
}
function isEcho(said) {
  // Mic hearing Genie's own TTS: transcript overlaps the last reply.
  const heard = normalizeSpeech(said);
  const spoken = normalizeSpeech(lastSpoken);
  if (!heard || !spoken) return false;
  if (spoken.includes(heard) && heard.length > 12) return true;
  const heardWords = new Set(heard.split(' '));
  const overlap = spoken.split(' ')
    .filter(word => heardWords.has(word)).length;
  return heardWords.size > 3 && overlap / heardWords.size > 0.7;
}
function speak(text) {
  if (!('speechSynthesis' in window)) { scheduleListen(400); return; }
  const clean = text.replace(/[\\u{1F300}-\\u{1FAFF}\\u2600-\\u27BF]/gu, '')
                    .replace(/Rs /g, 'rupees ').slice(0, 420);
  lastSpoken = clean;
  const mySeq = ++utteranceSeq;
  const utterance = new SpeechSynthesisUtterance(clean);
  utterance.lang = 'en-IN';
  utterance.rate = 0.98;
  utterance.pitch = 1.08;
  const voices = speechSynthesis.getVoices();
  utterance.voice = voices.find(v => /en[-_]IN/i.test(v.lang) &&
                        /female|zira|veena|priya/i.test(v.name)) ||
                    voices.find(v => /^en/i.test(v.lang)) || null;
  speaking = true;
  setLiveStatus('🧞 Genie is speaking…', 'speaking');
  const done = () => {
    if (mySeq !== utteranceSeq) return;  // stale onend from cancel()
    speaking = false;
    if (liveMode) scheduleListen(700);  // let the room go quiet first
  };
  utterance.onend = done;
  utterance.onerror = () => {
    setLiveStatus('Voice output hiccup - captions still work', '');
    done();
  };
  speechSynthesis.cancel();  // fires stale onend - guarded by mySeq
  speechSynthesis.speak(utterance);
}
function scheduleListen(delayMs) {
  setTimeout(() => { if (liveMode && !speaking) listenAgain(); }, delayMs);
}
function listenAgain() {
  if (!liveMode || !Recognition || speaking) return;
  if (!recognition) {  // single instance, reused
    recognition = new Recognition();
    recognition.lang = 'en-IN';
    recognition.interimResults = false;
    recognition.onresult = event => {
      const said = event.results[0][0].transcript;
      if (isEcho(said)) { scheduleListen(500); return; }
      if (speaking) {  // barge-in: user voice stops Genie talking
        utteranceSeq++;
        speaking = false;
        if ('speechSynthesis' in window) speechSynthesis.cancel();
      }
      noSpeechStreak = 0;
      setLiveStatus('🧞 Genie is thinking…', '');
      send(said);  // reply is spoken by send() in live mode
    };
    recognition.onerror = event => {
      if (!liveMode) return;
      if (event.error === 'no-speech') {
        noSpeechStreak++;
        if (noSpeechStreak >= 4) {
          setLiveStatus('Still here - tap Talk live when ready', '');
          return;
        }
        scheduleListen(600 * noSpeechStreak);  // backoff, no tight loop
      } else if (event.error === 'not-allowed' ||
                 event.error === 'service-not-allowed') {
        liveMode = false;
        liveBar.className = '';
        addMsg('Mic permission was denied, so live talk is off. ' +
               'Allow the mic in your browser site settings, then tap ' +
               'Talk live again - typing works meanwhile.', 'genie');
      } else if (event.error !== 'aborted') {
        setLiveStatus('Mic hiccup - recovering…', '');
        scheduleListen(1200);  // recover, never a silent dead mic
      }
    };
  }
  try { recognition.abort(); } catch (err) {}
  setLiveStatus('🎙 Listening… tell Genie how you feel', 'listening');
  setTimeout(() => {
    if (!liveMode || speaking) return;
    try { recognition.start(); } catch (err) { /* already running */ }
  }, 150);
}
function stopLive() {
  liveMode = false;
  speaking = false;
  utteranceSeq++;
  liveBar.className = '';
  avatar.className = 'logo';
  if (recognition) { try { recognition.abort(); } catch (err) {} }
  if ('speechSynthesis' in window) speechSynthesis.cancel();
}
document.getElementById('liveStop').onclick = stopLive;
function startLive() {
  if (!Recognition) {
    addMsg('Live voice needs Chrome or Edge mic support here - ' +
           'typing works perfectly too.', 'genie');
    return;
  }
  liveMode = true;
  noSpeechStreak = 0;
  liveBar.className = 'open';
  listenAgain();
}
document.getElementById('liveTalk').onclick = startLive;
document.getElementById('heroTalk').onclick = startLive;
// One-shot voice input button too, where supported.
if (Recognition) {
  const mic = document.getElementById('mic');
  mic.style.display = 'block';
  mic.onclick = () => {
    const once = new Recognition();
    once.lang = 'en-IN';
    once.onresult = event => send(event.results[0][0].transcript);
    once.onerror = () => addMsg(
      'Mic could not hear that - please try again or type.', 'genie');
    once.start();
  };
}
</script>
</body>
</html>
"""
