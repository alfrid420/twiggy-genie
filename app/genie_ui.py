"""Simple first-view Genie chat page, served by the FastAPI app at /genie.

No external assets and no LLM key: the page creates an eval profile via
POST /api/eval/token, keeps the bearer token in a JS variable, and talks
to POST /api/genie/chat. Identity is always that token; the page never
sends a user_id.
"""

GENIE_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Twiggy Genie</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 0; background: #fff7ed;
         color: #1f2937; }
  main { max-width: 640px; margin: 0 auto; padding: 16px; }
  h1 { font-size: 28px; margin: 8px 0 4px; }
  p.sub { margin: 0 0 16px; color: #6b7280; }
  .card { background: #fff; border: 1px solid #fed7aa; border-radius: 12px;
          padding: 14px; margin-bottom: 14px; }
  label { display: block; font-size: 13px; margin: 8px 0 2px; }
  input, select { width: 100%; box-sizing: border-box; padding: 9px;
                  border: 1px solid #d1d5db; border-radius: 8px; }
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  button { background: #ea580c; color: #fff; border: 0; border-radius: 8px;
           padding: 10px 16px; font-size: 15px; cursor: pointer; }
  button.chip { background: #ffedd5; color: #9a3412; padding: 6px 10px;
                font-size: 13px; margin: 2px; }
  #log { display: flex; flex-direction: column; gap: 8px; min-height: 180px; }
  .msg { white-space: pre-wrap; padding: 10px 12px; border-radius: 12px;
         max-width: 88%; line-height: 1.45; }
  .me { align-self: flex-end; background: #ea580c; color: #fff; }
  .genie { align-self: flex-start; background: #f3f4f6; }
  #composer { display: flex; gap: 8px; margin-top: 12px; }
  #composer input { flex: 1; }
  .hidden { display: none; }
</style>
</head>
<body>
<main>
  <h1>Twiggy Genie</h1>
  <p class="sub">Tell Genie what you feel like eating. It checks your diet,
  allergies and budget, and never orders without your confirm.</p>

  <section class="card" id="profileCard">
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
    <p><button id="start">Start chatting</button></p>
  </section>

  <section class="card hidden" id="chatCard">
    <div id="log"></div>
    <div id="chips"></div>
    <div id="composer">
      <input id="text" placeholder="biryani in Hyderabad under 300"
             autocomplete="off">
      <button id="send">Send</button>
    </div>
  </section>
</main>
<script>
let token = null;
const log = document.getElementById('log');
function addMsg(text, who) {
  const div = document.createElement('div');
  div.className = 'msg ' + who;
  div.textContent = text;
  log.appendChild(div);
  div.scrollIntoView({behavior: 'smooth', block: 'end'});
}
async function send(message) {
  if (!message.trim()) return;
  addMsg(message, 'me');
  const res = await fetch('/api/genie/chat', {
    method: 'POST',
    headers: {'Content-Type': 'application/json',
              'Authorization': 'Bearer ' + token},
    body: JSON.stringify({message: message})
  });
  const data = await res.json();
  addMsg(data.reply || data.detail || 'Something went wrong.', 'genie');
}
document.getElementById('start').onclick = async () => {
  const allergens = document.getElementById('allergens').value
    .split(',').map(s => s.trim()).filter(Boolean);
  const res = await fetch('/api/eval/token', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      diet: document.getElementById('diet').value,
      city: document.getElementById('city').value,
      allergens: allergens,
      budget: Number(document.getElementById('budget').value) || null
    })
  });
  const data = await res.json();
  if (!res.ok) { alert(data.detail || 'Could not create profile'); return; }
  token = data.token;
  document.getElementById('profileCard').classList.add('hidden');
  document.getElementById('chatCard').classList.remove('hidden');
  addMsg('Hi, I am Genie. Tell me a cuisine, dish or city, like ' +
         '"biryani under 300". Then: add 1, cart, preview, confirm.', 'genie');
  ['biryani under 300', 'jain lunch', 'dessert under 200', 'cart',
   'preview', 'confirm', 'status'].forEach(label => {
    const chip = document.createElement('button');
    chip.className = 'chip'; chip.textContent = label;
    chip.onclick = () => send(label);
    document.getElementById('chips').appendChild(chip);
  });
  document.getElementById('text').focus();
};
document.getElementById('send').onclick = () => {
  const input = document.getElementById('text');
  send(input.value); input.value = '';
};
document.getElementById('text').addEventListener('keydown', e => {
  if (e.key === 'Enter') document.getElementById('send').click();
});
</script>
</body>
</html>
"""
