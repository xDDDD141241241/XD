// Value section of the Risk Monitor.
// Renders into <div id="valueApp"> inside its own shadow DOM, so its styles and the
// Risk Monitor's styles can't interfere. Data: value/data/*.enc (encrypted), written by value_robot.py.
//
// Idea: different businesses need different yardsticks. Every stock gets a business type
// (automatic from its sector, overridable), is valued with that type's yardstick, and is
// also compared with its OWN valuation history (like every gauge in the Risk Monitor).
(function(){
"use strict";
const BASE = "value/";
const REPO = "xDDDD141241241/XD";
const CSS = `
:host{display:block;font-size:15.5px;line-height:1.5;
  --bg:transparent;--panel:#0b0b0b;--panel2:#111;--line:#232323;--line2:#2e2e2e;
  --text:#e6e6e6;--dim:#a0a0a0;--faint:#666;
  --amber:#ffa21f;--amberbg:#ff8c00;--yellow:#ffd23f;--green:#35d07f;--red:#ff5252;--blue:#4fb3ff;--violet:#c58cff;
}
*{box-sizing:border-box}
a{color:var(--blue);text-decoration:none}a:hover{text-decoration:underline}
button{font:inherit;cursor:pointer}
.num{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}
.g{color:var(--green)}.r{color:var(--red)}.a{color:var(--amber)}.y{color:var(--yellow)}.b{color:var(--blue)}.d{color:var(--dim)}.f{color:var(--faint)}

/* toolbar */
.top{display:flex;align-items:center;gap:8px;padding:0 0 10px;flex-wrap:wrap}
.lede{color:var(--dim);margin:0 0 6px;flex-basis:100%}
.spacer{flex:1}
.chip{border:1px solid var(--line2);padding:2px 8px;color:var(--dim);white-space:nowrap;font-size:13px}
.chip b{color:var(--text);font-weight:500}
.chip .dot{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:6px;background:var(--green);vertical-align:1px}
.chip.stale .dot{background:var(--yellow)}.chip.dead .dot{background:var(--red)}
.btn{background:var(--amberbg);color:#000;border:0;padding:4px 12px;font-weight:700}
.btn.ghost{background:#000;color:var(--amber);border:1px solid var(--amber)}
.linkbtn{background:none;border:1px solid var(--amber);color:var(--amber);padding:2px 8px}

/* settings */
.bar{display:flex;gap:22px;align-items:center;padding:10px 12px;border:1px solid var(--line);background:var(--panel);flex-wrap:wrap}
.bar label{color:var(--dim);font-size:13px;letter-spacing:.4px}
.bar .val{color:var(--yellow);font-weight:600;min-width:46px;display:inline-block}
input[type=range]{accent-color:var(--amber);width:130px;vertical-align:middle}
.seg button{background:#000;border:1px solid var(--line2);color:var(--dim);padding:1px 8px}
.seg button.on{border-color:var(--amber);color:var(--amber)}

/* bottom line */
.verdict{padding:12px;border:1px solid var(--line);border-top:0;border-left:4px solid var(--amber);background:var(--panel);margin-bottom:12px;display:flex;gap:16px;align-items:baseline;flex-wrap:wrap}
.verdict .lbl{background:#1a1a1a;color:var(--amber);padding:1px 8px;font-weight:600;font-size:13px;letter-spacing:.5px}
.verdict .txt{flex:1;min-width:280px}
.stats{display:flex;gap:18px}
.stats div{font-size:13px;color:var(--dim)}.stats b{display:block;font-size:21px;font-weight:600}

/* table */
.wrap{overflow-x:auto}
table{border-collapse:collapse;width:100%;min-width:1000px;font-size:14.5px}
th{background:#000;color:var(--amber);font-weight:500;font-size:13px;letter-spacing:.3px;text-align:right;padding:7px 7px;border-bottom:1px solid var(--line2);cursor:pointer;white-space:normal;vertical-align:bottom;user-select:none;max-width:120px}
th.l{text-align:left}th .s{color:var(--faint);margin-left:3px}
th small{display:block;color:var(--faint);font-size:12px;letter-spacing:0;font-weight:400}
td{padding:6px 7px;border-bottom:1px solid #141414;white-space:nowrap}
tr.row{cursor:pointer}tr.row:hover td{background:#0d0d0d}
tr.row.sel td{background:#0b1a2a}
td.sym{color:var(--amber);font-weight:600}
.nm2{display:block;color:var(--dim);font-weight:400;font-size:12.5px;max-width:170px;overflow:hidden;text-overflow:ellipsis}
td.nm{color:var(--dim);max-width:190px;overflow:hidden;text-overflow:ellipsis}
.tag{display:inline-block;padding:0 7px;font-size:13px;font-weight:600;letter-spacing:.3px}
.t-lo{background:#0f3b24;color:#5cf2a0}.t-fair{background:#3a2c08;color:var(--yellow)}.t-hi{background:#43120f;color:#ff7b70}.t-na{background:#1a1a1a;color:var(--dim)}
.pill{font-size:13px;color:var(--faint);margin-left:4px}
.checks{font-size:13px;letter-spacing:1px}
.x{background:none;border:0;color:var(--faint);padding:0 4px}.x:hover{color:var(--red)}
.empty{padding:40px 12px;color:var(--dim);text-align:center}

/* detail */
.detail{scroll-margin-top:96px;margin-top:14px;border-top:2px solid var(--amber);background:var(--panel);padding:14px 12px 20px;display:none}
.detail.show{display:block}
.dhead{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap;margin-bottom:12px}
.dhead .sym{color:#000;background:var(--amber);font-weight:700;padding:1px 8px}
.dhead .nm{color:var(--text);font-weight:600}
.dhead .meta{color:var(--dim);font-size:13px}
.grid{display:grid;grid-template-columns:minmax(320px,1.1fr) minmax(320px,1fr);gap:14px}
@media(max-width:900px){.grid{grid-template-columns:1fr}}
.box{border:1px solid var(--line2);background:#000}
.box h3{margin:0;padding:5px 10px;font-size:13px;letter-spacing:.6px;color:var(--amber);font-weight:600;border-bottom:1px solid var(--line2);background:#070707}
.box .in{padding:10px}
.napkin p{margin:0 0 8px}
.napkin .eq{border:1px dashed var(--line2);padding:8px 10px;margin:8px 0;color:var(--text)}
.napkin .eq b{color:var(--yellow);font-weight:600}
.guess{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:6px}
.big{font-size:23px;font-weight:600}
table.mini{min-width:0;width:100%}
table.mini th{position:static;cursor:default;font-size:12px;padding:4px 6px;color:var(--dim)}
table.mini td{padding:4px 6px;font-size:14px}
.cell-g{background:#0d2a1a;color:#6ff0a8}.cell-r{background:#2e0f0d;color:#ff8a80}.cell-a{color:var(--yellow)}
.cl{list-style:none;margin:0;padding:0}
.cl li{padding:3px 0;display:flex;gap:8px}
.cl .ic{width:14px;flex:none;text-align:center}
.flags{list-style:none;margin:0;padding:0}
.flags li{padding:6px 0;border-bottom:1px dotted #1d1d1d;display:flex;gap:8px}
.flags li:last-child{border:0}
.flags .lv{flex:none;font-size:12px;font-weight:700;padding:0 5px;height:19px;line-height:19px;margin-top:2px}
.lv.bad{background:var(--red);color:#000}.lv.warn{background:var(--yellow);color:#000}.lv.ok{background:var(--green);color:#000}.lv.info{background:#2a2a2a;color:var(--text)}
.src{font-size:13px;color:var(--dim);margin-top:10px}

/* help + modal */
.help{margin-top:16px;border:1px solid var(--line2);background:var(--panel);padding:0 14px}
.help summary{cursor:pointer;padding:10px 0;color:var(--amber);font-weight:600}
.help[open]{padding-bottom:14px}
.help h2{color:var(--amber);font-size:15px;letter-spacing:.6px;margin:18px 0 6px}
.help p,.help li{color:#bdbdbd}
@media(max-width:700px){.nm2{display:none}table{min-width:760px}.bar{gap:12px}}
.lock{display:none;border:1px solid var(--amber);background:#0a0a0a;padding:14px 16px;margin:10px 0}
.lock.show{display:block}
.lock h3{margin:0 0 6px;color:var(--amber);font-size:15px}
.lock p{color:var(--dim);font-size:14px;margin:4px 0 10px}
.lock input[type=password]{background:#000;border:1px solid var(--line2);color:var(--yellow);padding:6px 8px;font:inherit;font-size:16px;width:min(320px,70vw)}
.lock .err{color:var(--red,#ff5a5a);font-size:14px;min-height:1em;margin-top:6px}
.lockrow{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.modal{position:fixed;inset:0;background:rgba(0,0,0,.75);display:none;align-items:center;justify-content:center;z-index:20}
.modal.show{display:flex}
.modal .card{background:#0a0a0a;border:1px solid var(--amber);width:min(520px,92vw);padding:16px}
.modal h3{margin:0 0 10px;color:var(--amber);font-size:15px}
.modal input{width:100%;background:#000;border:1px solid var(--line2);color:var(--yellow);padding:8px;font:inherit;font-size:17px;text-transform:uppercase}
.modal p{color:var(--dim);font-size:14px}
.modal .row2{display:flex;gap:8px;justify-content:flex-end;margin-top:12px}

/* business types, yardstick, own-history chart */
.ty{display:inline-block;font-size:11.5px;font-weight:600;letter-spacing:.4px;padding:1px 6px;border:1px solid var(--line2);color:var(--text)}
.ty-compounder{border-color:#3c6e9e;color:#8cc4ff}.ty-heavy{border-color:#7a5a2a;color:#ffc070}.ty-cyclical{border-color:#6a3f86;color:#d4a5ff}
.ty-fin{border-color:#2f6b55;color:#7fe0b5}.ty-exchange{border-color:#4d6b2a;color:#c3e88d}.ty-early{border-color:#555;color:#bbb}
td.yd{color:var(--text);font-size:13.5px;white-space:nowrap}
td .sub{display:block;font-size:12.5px}
td.num small{font-size:10px}
.typebar{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap;border:1px solid var(--line2);background:#000;padding:8px 10px;margin:-4px 0 14px}
.typebar select{background:#000;color:var(--amber);border:1px solid var(--amber);font:inherit;font-size:13px;padding:2px 4px}
.hc{width:100%;height:auto;display:block;margin-top:4px}
.hc .ax{fill:var(--dim);font-size:10px;font-family:inherit}
.hc .gl{stroke:#1d1d1d;stroke-width:1}
.hc .md{stroke:var(--dim);stroke-dasharray:4 4;stroke-width:1}
.hc .ln{fill:none;stroke:var(--amber);stroke-width:1.6}
.hc .now{fill:var(--yellow);stroke:#000;stroke-width:1.5}
.hscroll{overflow-x:auto}
.srcy{font-size:9.5px;color:var(--faint);margin-left:5px}
th small{display:block;color:var(--faint);font-size:10.5px;letter-spacing:0;font-weight:400}
`;

const TYPES = {
  compounder: {name:"Asset-light compounder", short:"COMPOUNDER", hist:"P/E", histLong:"price ÷ profit",
    why:"Little capital needed to grow, so the cash it throws off is the real output. Valued on free cash after upkeep investment."},
  heavy: {name:"Asset-heavy / infrastructure", short:"ASSET-HEAVY", hist:"P/OCF", histLong:"price ÷ operating cash flow",
    why:"Swallows a lot of capital. What matters is whether that capital earns more than it costs, so it's valued on return on invested capital."},
  cyclical: {name:"Cyclical", short:"CYCLICAL", hist:"P/S", histLong:"price ÷ sales",
    why:"Profits swing with the cycle. Valued at its AVERAGE margin, so a peak doesn't make it look cheap (or a trough expensive)."},
  fin: {name:"Insurer / bank / holding", short:"INSURER·HOLDING", hist:"P/B", histLong:"price ÷ book value",
    why:"Profits swing with financial markets and cash flow mixes in customer money. Valued on book value and the return it earns on it."},
  exchange: {name:"Exchange / financial data", short:"EXCHANGE", hist:"P/E", histLong:"price ÷ profit",
    why:"Its cash-flow statement is distorted by customer money passing through, so it's valued on profit."},
  early: {name:"Not yet profitable", short:"EARLY", hist:"P/S", histLong:"price ÷ sales",
    why:"No positive profit or cash yet, so any 'value' number would be false precision. Shown: sales growth, cash runway, price vs sales."},
};

const TEMPLATE = `
<div class="lock" id="lock">
  <h3>VALUE SECTION IS LOCKED</h3>
  <p>The stock list and figures are stored encrypted, so the public repo shows nothing. Enter the password to unlock them on this device.</p>
  <div class="lockrow">
    <input type="password" id="pw" placeholder="password" autocomplete="current-password">
    <label style="color:var(--dim);font-size:14px"><input type="checkbox" id="pwRemember" checked> remember on this device</label>
    <button class="btn" id="pwGo">UNLOCK</button>
  </div>
  <div class="err" id="pwErr"></div>
</div>
<div class="top">
  <span class="lede">Each stock is valued with the yardstick that fits its kind of business, and compared with its own past valuation. Where both agree, the reading is fairly reliable; where they disagree, look closer. Click a row for the workings.</span>
  <span class="spacer"></span>
  <span class="chip" id="chipPx"><span class="dot"></span>PX <b>—</b></span>
  <span class="chip" id="chipFig"><span class="dot"></span>FIGURES <b>—</b></span>
  <button class="linkbtn" id="howBtn">HOW TO READ</button>
  <button class="btn" id="addBtn">+ ADD</button>
  <button class="linkbtn" id="lockBtn" title="Forget the password on this device">LOCK</button>
</div>
<div class="d" id="lastAction" style="font-size:13px;margin:4px 0"></div>
<div class="bar">
  <span><label>YOUR REQUIRED RETURN / YR</label><br><input type="range" id="rr" min="5" max="13" step="0.5"> <span class="val" id="rrV"></span></span>
  <span><label>LONG-RUN GROWTH (AFTER YEAR 10)</label><br><input type="range" id="tg" min="0" max="4" step="0.5"> <span class="val" id="tgV"></span></span>
  <span><label>CASH BASE</label><br><span class="seg" id="base"><button data-v="last">LAST YEAR</button><button data-v="avg">3-YR AVG</button></span></span>
  <span class="d" style="font-size:13px;max-width:420px">Change these and every number recalculates. Remembered on this device.</span>
</div>
<div class="verdict">
  <span class="lbl">BOTTOM LINE</span>
  <span class="txt" id="bottom">Loading…</span>
  <span class="stats" id="stats"></span>
</div>
<div class="wrap">
<table id="tbl">
  <thead><tr>
    <th class="l" data-k="sym">SYM</th>
    <th class="l" data-k="type">TYPE</th>
    <th data-k="price">PRICE<small>today</small></th>
    <th class="l" data-k="gapn">YARDSTICK<small>for this type</small></th>
    <th data-k="recent">RECENT<small>last 4 qtrs vs year before</small></th>
    <th class="l" data-k="gapn">READING</th>
    <th data-k="pct">OWN HISTORY<small>percentile, yrs</small></th>
    <th class="l" data-k="agree">BOTH</th>
    <th class="l" data-k="flags">CHECKS</th>
    <th></th>
  </tr></thead>
  <tbody id="tb"></tbody>
</table>
</div>
<div class="detail" id="detail"></div>
<details class="help" id="help">
  <summary>HOW TO READ THIS SECTION</summary>
  <h2>WHY DIFFERENT YARDSTICKS</h2>
  <p>A railway, an insurer, a chip maker and a software company make money in completely different ways. One formula for all of them misleads somewhere. So each stock gets a <b class="a">business type</b>, and each type is valued the way analysts usually value that kind of business:</p>
  <ul>
    <li><b>COMPOUNDER</b> (asset-light): free cash flow after <i>upkeep</i> investment and stock pay. Upkeep ≈ depreciation (the yearly wear and tear on its equipment); anything spent above that is expansion and not subtracted. Then: what yearly growth does the price need, vs. what it delivered?</li>
    <li><b>ASSET-HEAVY</b>: growth has to be paid for. To grow 6% a year when each new €1 earns 15%, it must reinvest 6 ÷ 15 = 40% of its profit; only the rest is yours. So the question flips: if it keeps growing as it has, <i>what must each new €1 invested earn</i> for today's price to make sense? That's compared with what it has earned on its capital (ROIC), with and without goodwill (premiums paid for past acquisitions, which new investments don't need).</li>
    <li><b>CYCLICAL</b>: free cash at its <i>average</i> cash margin over up to 10 years, not today's. Then the same "growth needed vs. delivered" test.</li>
    <li><b>INSURER · HOLDING · BANK</b>: same question as asset-heavy, with return on equity (ROE) and book value. "Normal" profit = average ROE × today's book value, which smooths market swings (for Berkshire over 10 years, because its profits include stock-market gains). Growth = growth of book value per share.</li>
    <li><b>EXCHANGE</b>: profit instead of cash flow (customer money distorts the cash flow), then "growth needed vs. delivered".</li>
    <li><b>EARLY</b>: no value number. Sales growth, cash runway and price vs. sales instead.</li>
  </ul>
  <p>The type is set automatically from the company's sector and figures. You can change it in a stock's detail view (remembered on this device), or permanently in the list file.</p>
  <h2>RECENT</h2>
  <p>DID in the yardstick is long-run growth (up to 10 years), which can flatter a company whose growth has just stalled. RECENT shows the last 4 quarters added up, compared with the 4 quarters before: <b>sales</b> on top, <b>profit per share</b> below (profit ÷ shares, so buybacks count). For companies that only report twice a year it compares the last two half-years. If there aren't enough periods, it shows the latest quarter vs. the same quarter a year earlier, marked <i>1q</i>. <b class="g">Green</b>: at least the growth the price needs. <b class="y">Yellow</b>: positive, but below that. <b class="r">Red</b>: shrinking. When a stock reads ASKS LITTLE but RECENT is clearly below DID, the checks say so: the cheap reading then depends on the old growth coming back.</p>
  <h2>OWN HISTORY</h2>
  <p>Like every gauge in the Risk Monitor, each stock is also ranked against its own past: "today's price ÷ profit is higher than on 84% of months in the last 10 years". That works for any kind of business, because it only asks "is this unusual for <i>this</i> company?". 10 years for US companies (official SEC filings), about 4 years for others (free data).</p>
  <h2>BOTH</h2>
  <p><b class="g">✓✓ LOW</b> or <b class="r">✓✓ HIGH</b>: the yardstick and the own-history ranking agree, so the reading is fairly reliable. <b class="y">≠</b>: they disagree, so look closer before concluding anything.</p>
  <h2>WHAT IT CANNOT DO</h2>
  <p>No formula judges whether a business is good or whether its past will continue. "Asks little" is not "buy". It shows what the price is betting on. Free data can contain errors, which is why every stock shows its checks and sources.</p>
  <h2>ADD OR REMOVE A STOCK</h2>
  <p>Click <b class="a">+ ADD</b> and type a symbol or name (e.g. <span class="y">AAPL</span>, <span class="y">XETR:SAP</span>, <span class="y">LSE:ULVR</span>, <span class="y">Nestle</span>). GitHub opens a pre-filled form (the stock name in it is encrypted); click the green <b>Create</b> button. To remove, click a stock's <b>×</b>. The section updates within about 3 minutes. Only your own forms are acted on.</p>
  <h2>HOW FRESH</h2>
  <p>Prices every 30 minutes on weekdays (07:00–22:30 German time), company figures every night.</p>
</details>
<div class="modal" id="modal"><div class="card">
  <h3>+ ADD A STOCK</h3>
  <input id="addIn" placeholder="AAPL · XETR:SAP · LSE:ULVR · Nestle" autocomplete="off">
  <p>Next, GitHub opens a pre-filled form. Click the green <b style="color:#fff">Create</b> button there. The stock appears here within about 3 minutes.</p>
  <div class="row2"><button class="btn ghost" id="addCancel">CANCEL</button><button class="btn" id="addGo">OPEN GITHUB FORM →</button></div>
</div></div>`;

let root = null, timer = null, onSummary = null;
let FUND = null, PX = null, ROWS = [], SEL = null;
const LS = "valuepage.v1";

/* ---------- encryption (data and list are stored encrypted in the public repo) ---------- */
const LSKEY = "valuepage.key.v1";
let KEY = null, KDFP = null;
const ub64 = t=>Uint8Array.from(atob(t), c=>c.charCodeAt(0));
const b64u = b=>btoa(String.fromCharCode(...b)).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
async function keyFromRaw(raw){ return crypto.subtle.importKey("raw", raw, "AES-GCM", false, ["encrypt","decrypt"]); }
async function deriveRaw(pw, kdf){
  const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveBits"]);
  return new Uint8Array(await crypto.subtle.deriveBits({name:"PBKDF2", hash:"SHA-256", salt:ub64(kdf.salt), iterations:kdf.iter}, base, 256));
}
function storedKey(kdf){ try{ const o=JSON.parse(localStorage.getItem(LSKEY)||"null"); return o && o.salt===kdf.salt ? ub64(o.k) : null; }catch(e){ return null; } }
async function unseal(box, key){
  const raw = new Uint8Array(await crypto.subtle.decrypt({name:"AES-GCM", iv:ub64(box.iv)}, key, ub64(box.ct)));
  if (!box.z) return new TextDecoder().decode(raw);
  const ds = new Blob([raw]).stream().pipeThrough(new DecompressionStream("deflate"));
  return await new Response(ds).text();
}
async function sealToken(text){
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ct = new Uint8Array(await crypto.subtle.encrypt({name:"AES-GCM", iv}, KEY, new TextEncoder().encode(text)));
  const all = new Uint8Array(12+ct.length); all.set(iv); all.set(ct,12);
  return "~"+b64u(all);
}
function showLock(on, err){ $("#lock").classList.toggle("show", !!on); $("#pwErr").textContent = err||""; if (on) setTimeout(()=>$("#pw").focus(),30); }
let st = {};

function mount(host, cb){
  if (!host) return;
  onSummary = cb || null;
  if (timer) clearInterval(timer);
  root = host.shadowRoot || host.attachShadow({mode:"open"});
  root.innerHTML = `<style>${CSS}</style>` + TEMPLATE;
  st = Object.assign({rr:9, tg:2.5, base:"last", sort:"gapn", dir:-1, guess:{}, types:{}}, (()=>{try{return JSON.parse(localStorage.getItem(LS))||{}}catch(e){return {}}})());
  st.guess = st.guess || {}; st.types = st.types || {};
  if (!["sym","type","price","gapn","recent","pct","agree","flags"].includes(st.sort)) { st.sort="gapn"; st.dir=-1; }
  wire(); syncControls(); load(); timer = setInterval(load, 5*60*1000);
}
const save = ()=>{try{localStorage.setItem(LS, JSON.stringify(st))}catch(e){}};
const $ = s=>root.querySelector(s);
const $$ = s=>root.querySelectorAll(s);

/* ---------- formatting ---------- */
const esc = s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fin = v=> v!=null && isFinite(v);
const pct = (v,d=1,plus=false)=> !fin(v) ? "—" : (plus&&v>0?"+":"")+(v*100).toFixed(d)+"%";
const pts = v=> !fin(v) ? "—" : (v>0?"+":"")+(v*100).toFixed(1);
const xx = (v,d=2)=> !fin(v) ? "—" : v.toFixed(d)+"×";
const money = (v,c)=>{ if(!fin(v)) return "—"; const a=Math.abs(v);
  const s = a>=1e12?(v/1e12).toFixed(2)+"T":a>=1e9?(v/1e9).toFixed(2)+"B":a>=1e6?(v/1e6).toFixed(0)+"M":a>=1e3?(v/1e3).toFixed(0)+"K":v.toFixed(0);
  return s+(c?" "+c:""); };
const pxf = v=> !fin(v)?"—": v>=1000? v.toLocaleString("en-US",{maximumFractionDigits:0}) : v.toFixed(2);
const yrs = (a,b)=> (new Date(b)-new Date(a))/(365.25*864e5);
const fmtDate = iso=>{ if(!iso) return "—"; const d=new Date(iso); return d.toLocaleDateString("de-DE",{day:"2-digit",month:"2-digit"})+" "+d.toLocaleTimeString("de-DE",{hour:"2-digit",minute:"2-digit"}); };
const ageH = iso=> iso ? (Date.now()-new Date(iso))/36e5 : Infinity;
const avg = a=>{ a=a.filter(fin); return a.length ? a.reduce((x,y)=>x+y,0)/a.length : null; };
const median = a=>{ const s=a.filter(fin).sort((x,y)=>x-y); const m=s.length>>1; return s.length? (s.length%2?s[m]:(s[m-1]+s[m])/2) : null; };
const clamp = (v,a,b)=>Math.min(Math.max(v,a),b);

/* ---------- maths ---------- */
// Value today of: base growing at g for 10 years, then at tg forever, discounted at r.
function pv(B,g,r,tg){
  if (r<=tg) return Infinity;
  let v=0, c=B;
  for (let t=1;t<=10;t++){ c*=1+g; v+=c/Math.pow(1+r,t); }
  return v + (c*(1+tg)/(r-tg))/Math.pow(1+r,10);
}
// Growth that makes that value equal to what the market charges today.
function impliedGrowth(B,target,r,tg){
  if (!(B>0) || !(target>0)) return null;
  let lo=-0.5, hi=1.0;
  if (pv(B,lo,r,tg)>target) return -Infinity;
  if (pv(B,hi,r,tg)<target) return Infinity;
  for (let i=0;i<80;i++){ const m=(lo+hi)/2; (pv(B,m,r,tg)>target)? hi=m : lo=m; }
  return (lo+hi)/2;
}
// Same, for businesses whose growth must be paid for: to grow at g with a return `ret` on
// new capital, a share g/ret of each year's profit is reinvested; only the rest is yours.
function pvDriver(B,g,r,tg,ret){
  if (r<=tg || !(ret>0)) return Infinity;
  let v=0, c=B;
  for (let t=1;t<=10;t++){ c*=1+g; v+=c*(1-g/ret)/Math.pow(1+r,t); }
  return v + (c*(1+tg)*(1-tg/ret)/(r-tg))/Math.pow(1+r,10);
}
function impliedGrowthDriver(B,target,r,tg,ret){
  if (!(B>0) || !(target>0) || !(ret>r+0.002)) return null;   // growth only adds value if it earns more than r
  let lo=-0.3, hi=Math.min(0.6, ret*0.98);
  if (pvDriver(B,lo,r,tg,ret)>target) return -Infinity;
  if (pvDriver(B,hi,r,tg,ret)<target) return Infinity;
  for (let i=0;i<80;i++){ const m=(lo+hi)/2; (pvDriver(B,m,r,tg,ret)>target)? hi=m : lo=m; }
  return (lo+hi)/2;
}
// Return on NEW capital the price needs, if the business grows at g (10 yrs, then tg).
function neededReturn(B,target,r,tg,g){
  if (!(B>0) || !(target>0)) return null;
  let lo=Math.max(g,tg,0)+0.0005, hi=3;
  if (pvDriver(B,g,r,tg,lo)>=target) return lo;        // even barely-profitable growth would do
  if (pvDriver(B,g,r,tg,hi)<target) return Infinity;
  for (let i=0;i<80;i++){ const m=(lo+hi)/2; (pvDriver(B,g,r,tg,m)>target)? hi=m : lo=m; }
  return (lo+hi)/2;
}
// Fair multiple of capital (or book): each €1 earning `ret` a year, growing at g, when you want r.
const fairMultiple = (ret,r,g)=> (fin(ret) && r>g) ? Math.max((ret-g)/(r-g),0) : null;
function cagr(series){ // [{end,val}] ascending
  const s = series.filter(x=>fin(x.val) && x.val>0);
  if (s.length<2) return null;
  const a=s[0], b=s[s.length-1], n=yrs(a.end,b.end);
  return n>0.8 ? Math.pow(b.val/a.val,1/n)-1 : null;
}
// Share counts can jump at stock splits: rescale earlier years so the series is comparable.
const SPLITS=[1.5,2,3,4,5,8,10,15,20,25,50];
function splitAdjust(vals){ // array of numbers (oldest first), returns adjusted copy
  const out = vals.slice();
  for (let i=out.length-2;i>=0;i--){
    if (!fin(out[i]) || !fin(out[i+1]) || out[i]<=0) continue;
    const q = out[i+1]/out[i];
    if (q>=1.4 || q<=0.7){
      const f = q>=1 ? q : 1/q;
      const near = SPLITS.find(sv=>Math.abs(f/sv-1)<0.1);
      if (near){ const m = q>=1? near : 1/near; for (let j=0;j<=i;j++) if (fin(out[j])) out[j]*=m; }
    }
  }
  return out;
}

/* ---------- business type ---------- */
function autoType(f, Y){
  const ind = (f.industry||"").toLowerCase(), sec = (f.sector||"").toLowerCase(), sym=f.symbol||"";
  const l = Y[Y.length-1]||{};
  if (/^BRK/.test(sym) || (sec.includes("financial") && /insurance|bank|credit|asset management|conglomerate/.test(ind))) return ["fin", "Financial company: insurance, banking or holding"];
  if (sec.includes("financial")) return ["exchange", "Financial company: exchange, data or markets"];
  const prof = fin(l.net_income) ? l.net_income : null, op = fin(l.op_income)? l.op_income : null;
  if ((prof!=null && prof<=0) && (op==null || op<=0)) return ["early", "No profit in the latest year"];
  if (/utilit|basic materials|energy|real estate/.test(sec) || /waste|railroad|airline|telecom|chemical|steel|oil|gas|power|pipeline|shipping|trucking|aluminum|copper/.test(ind))
    return ["heavy", `Capital-intensive industry (${f.industry||f.sector})`];
  if (fin(l.capex) && fin(l.ocf) && l.ocf>0 && -l.capex > l.ocf) return ["heavy", "Currently spends more on investment than its business brings in"];
  if (/semiconductor|electronic component|consumer electronics|auto|footwear|apparel|machinery|building|construction|diagnostics|homebuild|travel|lodging|memory/.test(ind))
    return ["cyclical", `Industry with a strong business cycle (${f.industry})`];
  return ["compounder", "None of the special cases apply: valued on free cash flow"];
}

/* ---------- per-stock analysis ---------- */
function analyse(sym){
  const f = FUND.stocks[sym], p = (PX&&PX.prices||{})[sym];
  const r = st.rr/100, tg = st.tg/100;
  const o = {sym, f, p, name:f?f.name:sym, flags:[], list:[]};
  if (!f){ o.missing=true; o.type="early"; o.flags.push({lv:"warn",t:"No company figures yet. If you just added this stock, wait a few minutes."}); o.reading="na"; o.score=1; return o; }
  const ccy = f.currency||"", fx = f.fx||1, fcy = f.fin_currency||ccy;
  const k = x=> fin(x)? x*fx : null;
  const Y = (f.years||[]).slice().sort((a,b)=>a.end<b.end?-1:1).map(y=>{
    const capex = fin(y.capex)? -Math.abs(y.capex) : null;
    const da = fin(y.da) && y.da>0 ? y.da : null;
    const upkeep = capex==null ? null : (da!=null ? Math.min(-capex, da) : -capex);
    const ownerAll = (fin(y.ocf) && capex!=null) ? y.ocf + capex - (y.sbc||0) : null;
    const ownerUp = (fin(y.ocf) && upkeep!=null) ? y.ocf - upkeep - (y.sbc||0) : null;
    const tax = (fin(y.tax) && fin(y.pretax) && y.pretax>0) ? clamp(y.tax/y.pretax, 0, 0.45) : null;
    return {end:y.end, src:y.src||"Yahoo", revenue:k(y.revenue), op_income:k(y.op_income), net_income:k(y.net_income), ocf:k(y.ocf),
      capex:k(capex), da:k(da), sbc:k(y.sbc), ownerAll:k(ownerAll), ownerUp:k(ownerUp), equity:k(y.equity ?? y.equity_bs),
      ic:k(y.invested_capital), gw:k(y.goodwill), shares: y.shares ?? y.diluted_shares ?? y.shares_bs, taxrate:tax, da_scaled:y.da_scaled,
      margin: (fin(y.op_income)&&y.revenue>0)? y.op_income/y.revenue : null};
  });
  o.Y = Y; o.ccy = ccy;
  const L = Y[Y.length-1]||{};
  const [at, why] = autoType(f, Y);
  o.autoType = at; o.autoWhy = why;
  o.fileType = (FUND.types||{})[sym];
  o.type = (st.types[sym] && TYPES[st.types[sym]]) ? st.types[sym] : (o.fileType && TYPES[o.fileType]) ? o.fileType : at;
  o.typeSrc = st.types[sym] ? "your choice on this device" : o.fileType ? "set in the list file" : "automatic: "+why;

  const bal = f.balance||{};
  const debt = fin(bal.debt)? bal.debt*fx : null, cash = fin(bal.cash)? bal.cash*fx : null;
  o.shares = f.shares_now; o.price = p ? p.price : null;
  o.day = (p&&p.prev_close) ? p.price/p.prev_close-1 : null;
  o.mcap = (fin(o.price) && o.shares) ? o.price*o.shares : null;
  const isFin = o.type==="fin" || o.type==="exchange";
  o.netDebt = isFin ? 0 : ((debt??0) - (cash??0));
  o.ev = fin(o.mcap) ? o.mcap + o.netDebt : null;
  const taxRate = median(Y.slice(-5).map(y=>y.taxrate)) ?? 0.21;
  o.taxRate = taxRate;

  // delivered growth: revenue over the longest clean span (10 yrs with SEC), plus last 3 yrs
  const rev = Y.filter(y=>fin(y.revenue)&&y.revenue>0).map(y=>({end:y.end,val:y.revenue}));
  const rev10 = rev.slice(-11);
  o.del = cagr(rev10); o.delYears = rev10.length>1 ? Math.round(yrs(rev10[0].end, rev10[rev10.length-1].end)) : 0;
  o.del3 = cagr(rev.slice(-4));
  o.delWhat = "revenue";
  o.rec = recentGrowth(f);

  const T = o.type, last3 = a=>a.slice(-3);
  o.method = T; o.reading = "na"; o.gapn = null;
  if (T==="compounder" || T==="exchange" || T==="cyclical"){
    let series, label;
    if (T==="compounder"){ series = Y.map(y=>y.ownerUp).filter(fin); label = "free cash after upkeep investment and stock pay"; }
    else if (T==="exchange"){ series = Y.map(y=>y.net_income).filter(fin); label = "profit"; }
    else { // cyclical: latest revenue at its average CASH margin (free cash after upkeep and stock pay)
      const ms = Y.slice(-10).map(y=>(fin(y.ownerUp)&&y.revenue>0)? y.ownerUp/y.revenue : null).filter(fin);
      o.avgMargin = median(ms); o.nowMargin = (fin(L.ownerUp)&&L.revenue>0)? L.ownerUp/L.revenue : null; o.marginYears = ms.length;
      const normal = (fin(L.revenue) && fin(o.avgMargin)) ? L.revenue*o.avgMargin : null;
      series = [normal].filter(fin); label = `free cash at its average ${o.marginYears}-yr cash margin (${pct(o.avgMargin)} of sales)`;
    }
    o.base = (T==="cyclical") ? series[0] : (T==="exchange" || st.base==="avg") ? avg(last3(series)) : series[series.length-1];
    if (T==="exchange") label += " (3-yr average)"; else if (T==="compounder" && st.base==="avg") label += " (3-yr average)";
    o.baseLabel = label;
    o.target = isFin ? o.mcap : o.ev;
    o.yld = (fin(o.base) && o.target>0) ? o.base/o.target : null;
    o.imp = (o.base>0 && o.target>0) ? impliedGrowth(o.base,o.target,r,tg) : null;
    o.gap = (fin(o.del) && fin(o.imp)) ? o.del-o.imp : (o.imp===Infinity? -1 : o.imp===-Infinity? 1 : null);
    o.gapn = o.gap;
    if (o.gap!=null) o.reading = o.gap>=0.03 ? "lo" : o.gap<=-0.03 ? "hi" : "fair";
    o.yard = fin(o.imp)||o.imp===Infinity||o.imp===-Infinity ? `needs ${impTxt(o.imp)} · did ${pct(o.del)}` : (o.base<=0 ? "no positive base" : "—");
  } else if (T==="heavy" || T==="fin"){
    if (T==="heavy"){
      const rows = Y.slice(-4).filter(y=>fin(y.op_income) && y.ic>0);
      o.ret = avg(rows.map(y=>y.op_income*(1-(y.taxrate??taxRate))/y.ic)); o.retYears = rows.length;
      o.retName = "ROIC"; o.retLong = "return on invested capital (after-tax operating profit ÷ capital invested)";
      o.cap = L.ic; o.actual = (fin(o.ev) && o.cap>0) ? o.ev/o.cap : null; o.multName = "EV/capital";
      const nop = Y.map(y=>fin(y.op_income)? y.op_income*(1-(y.taxrate??taxRate)) : null).filter(fin);
      o.base = st.base==="avg" ? avg(nop.slice(-3)) : nop[nop.length-1];
      o.baseLabel = "after-tax operating profit" + (st.base==="avg"?" (3-yr average)":"");
      o.target = o.ev;
    } else {
      const span = /^BRK/.test(sym) ? 10 : 5;
      const rows = Y.slice(-span).filter(y=>fin(y.net_income) && y.equity>0);
      o.ret = avg(rows.map(y=>y.net_income/y.equity)); o.retYears = rows.length;
      o.retName = "ROE"; o.retLong = "return on equity (profit ÷ book value)";
      o.cap = L.equity; o.actual = (fin(o.mcap) && o.cap>0) ? o.mcap/o.cap : null; o.multName = "P/B";
      o.base = (fin(o.ret) && o.cap>0) ? o.ret*o.cap : null;   // normal profit = average ROE × today's book
      o.baseLabel = `normal profit (its ${o.retYears}-yr average ROE × today's book value)`;
      o.target = o.mcap;
      // delivered growth for financials: book value per share
      const sh = splitAdjust(Y.map(y=>y.shares));
      const bv = Y.map((y,i)=>({end:y.end, val:(y.equity>0 && sh[i]>0)? y.equity/sh[i] : null})).filter(x=>fin(x.val)).slice(-11);
      const eq = Y.filter(y=>y.equity>0).map(y=>({end:y.end,val:y.equity})).slice(-11);
      if (bv.length>=6 || (bv.length>=3 && eq.length<6)){ o.del = cagr(bv); o.delYears = Math.round(yrs(bv[0].end,bv[bv.length-1].end)); o.del3 = cagr(bv.slice(-4)); o.delWhat = "book value per share"; }
      else if (eq.length>=3){ o.del = cagr(eq); o.delYears = Math.round(yrs(eq[0].end,eq[eq.length-1].end)); o.del3 = cagr(eq.slice(-4)); o.delWhat = "book value"; }
    }
    // same averages, but on capital WITHOUT goodwill (premiums paid for past acquisitions):
    // new plants or new business don't come with goodwill, so this is closer to what growth earns
    if (T==="heavy"){
      const rows = Y.slice(-4).filter(y=>fin(y.op_income) && y.ic>0 && fin(y.gw) && y.ic-y.gw>0);
      o.retX = rows.length ? avg(rows.map(y=>y.op_income*(1-(y.taxrate??taxRate))/(y.ic-y.gw))) : null;
    } else {
      const rows = Y.slice(-4).filter(y=>fin(y.net_income) && y.equity>0 && fin(y.gw) && y.equity-y.gw>0);
      o.retX = rows.length ? avg(rows.map(y=>y.net_income/(y.equity-y.gw))) : null;
    }
    o.retHi = fin(o.retX) ? Math.max(o.retX, o.ret) : o.ret;
    o.fair = fairMultiple(o.ret, r, tg);
    o.yld = (fin(o.base) && o.target>0) ? o.base/o.target : null;
    // growth to assume: average of the long and the recent rate (one-off mergers inflate the long one), capped at 12%
    o.gUse = clamp(fin(o.del)&&fin(o.del3) ? (o.del+o.del3)/2 : fin(o.del) ? o.del : 0.04, 0, 0.12);
    o.need = neededReturn(o.base, o.target, r, tg, o.gUse);
    if (o.need===Infinity){
      // even growth that costs nothing wouldn't be enough at this growth rate: say how much free growth it would need
      o.impFree = impliedGrowth(o.base, o.target, r, tg);
      o.reading = "hi"; o.gapn = -Math.log(5) - (fin(o.impFree)? o.impFree : 1);
      o.yard = `needs ${impTxt(o.impFree)} growth even if free`;
    } else if (o.need!=null && fin(o.ret)){
      o.reading = o.need <= o.ret ? "lo" : o.need > o.retHi*1.15 ? "hi" : "fair";
      o.gapn = Math.log(o.retHi/Math.min(o.need, 5));
      o.yard = `needs ${o.need===Infinity?">300%":pct(o.need,0)} · earns ${pct(o.ret,0)}${fin(o.retX)&&Math.abs(o.retX-o.ret)>0.02?`–${pct(o.retX,0)}`:""}`;
    } else o.yard = "—";
  } else { // early
    const l = Y[Y.length-1]||{};
    o.ps = (fin(o.ev) && l.revenue>0) ? o.ev/l.revenue : null;
    const burn = fin(l.ownerAll) ? -l.ownerAll : null;
    o.runway = (burn>0 && fin(cash)) ? cash/burn : null;
    o.yard = `EV/sales ${xx(o.ps,1)} · grew ${pct(o.del3)}`;
  }

  o.recTh = (fin(o.imp) && o.imp>-0.5 && o.imp<1) ? Math.max(o.imp,0) : fin(o.gUse) ? o.gUse : 0.05;

  /* ---- own history: today's multiple vs every month in the past ---- */
  histAnalyse(o, f);

  // agreement between the yardstick and the own-history ranking
  const hs = o.pct==null ? null : o.pct<=0.3 ? "lo" : o.pct>=0.7 ? "hi" : "mid";
  o.agree = (o.reading==="na" || hs==null) ? null : (o.reading==="lo" && hs==="lo") ? "lo" : (o.reading==="hi" && hs==="hi") ? "hi"
          : ((o.reading==="lo" && hs==="hi") || (o.reading==="hi" && hs==="lo")) ? "diff" : "mixed";

  checks(o, f, Y, L, debt, cash, fcy);
  return o;
}
const ord = n=> (n%100>=11&&n%100<=13)?"th":({1:"st",2:"nd",3:"rd"}[n%10]||"th");
const impTxt = v=> v==null?"—": v===Infinity?">100%": v===-Infinity?"<−50%": pct(v);

/* ---- recent growth: last 4 quarters (or 2 half-years) vs the same span a year earlier ---- */
const days = (a,b)=> (new Date(b)-new Date(a))/864e5;
function periodGrowth(pts){ // [{end,val,sh}] oldest first
  const n = pts.length; if (n<2) return null;
  const gaps = []; for (let i=1;i<n;i++) gaps.push(days(pts[i-1].end, pts[i].end));
  const gap = median(gaps), k = gap<130 ? 4 : gap<260 ? 2 : 1;
  if (n>=2*k){
    const w = pts.slice(-2*k); let ok = true;
    for (let i=1;i<w.length;i++){ const d = days(w[i-1].end, w[i].end); if (d>gap*1.5 || d<gap*0.5) ok = false; }
    if (ok) return {a:w.slice(k).reduce((s,x)=>s+x.val,0), b:w.slice(0,k).reduce((s,x)=>s+x.val,0), k, kind:"ttm",
                    end:w[w.length-1].end, lastA:w[w.length-1], lastB:w[k-1]};
  }
  const L = pts[n-1], P = pts.slice(0,-1).reverse().find(x=>Math.abs(days(x.end, L.end)-365)<=35);
  return P ? {a:L.val, b:P.val, k:1, kind:"yoy", end:L.end, lastA:L, lastB:P} : null;
}
function recentGrowth(f){
  const Q = (f.quarters||[]).slice().sort((a,b)=>a.end<b.end?-1:1);
  const pick = key=> Q.filter(q=>fin(q[key])).map(q=>({end:q.end, val:q[key], sh:q.shares}));
  const R = periodGrowth(pick("revenue")), N = periodGrowth(pick("net_income"));
  const out = {Q};
  if (R){ out.sales = R.b>0 ? R.a/R.b-1 : null; out.kind = R.kind; out.k = R.k; out.end = R.end; }
  if (N){
    out.kind = out.kind || N.kind; out.k = out.k || N.k; out.end = out.end || N.end;
    if (N.b>0){
      const sa = N.lastA.sh, sb = N.lastB.sh;
      out.perShare = sa>0 && sb>0;
      out.eps = out.perShare ? (N.a/sa)/(N.b/sb)-1 : N.a/N.b-1;
    } else out.lossBefore = true;
  }
  if (!R && !N && f.q_growth && (fin(f.q_growth.revenue) || fin(f.q_growth.earnings))){
    out.sales = f.q_growth.revenue; out.eps = f.q_growth.earnings; out.kind = "yq"; out.k = 1;
  } else if (f.q_growth){ // gaps in the quarterly figures: fill the missing half with Yahoo's one-quarter figure
    if (!fin(out.sales) && fin(f.q_growth.revenue)) out.sales = f.q_growth.revenue;
    if (!fin(out.eps) && !out.lossBefore && fin(f.q_growth.earnings)){ out.eps = f.q_growth.earnings; out.perShare = false; }
  }
  return (fin(out.sales) || fin(out.eps) || out.lossBefore) ? out : null;
}
const recPeriod = R=> R.kind==="ttm" ? (R.k===2 ? "last two half-years vs the two before" : "last 4 quarters vs the 4 before")
  : R.kind==="yoy" ? "latest quarter vs the same quarter a year earlier" : "latest quarter vs a year earlier (Yahoo's figure)";
const recTxt = R=> `sales ${pct(R.sales,1,true)}, ${R.perShare?"profit per share":"profit"} ${fin(R.eps)?pct(R.eps,Math.abs(R.eps)<0.1?1:0,true):R.lossBefore?"n/a (loss a year earlier)":"—"}`;

function histAnalyse(o, f){
  const T = TYPES[o.type]; o.histName = T.hist; o.histLong = T.histLong;
  const Y = o.Y, H = f.px_hist||[];
  const metric = y => T.hist==="P/E" ? y.net_income : T.hist==="P/S" ? y.revenue : T.hist==="P/B" ? y.equity : T.hist==="P/OCF" ? y.ocf : null;
  const sh = splitAdjust(Y.map(y=>y.shares));
  const shLast = [...sh].reverse().find(fin);
  const yrsOk = Y.map((y,i)=>({end:y.end, m:metric(y), s: (fin(sh[i]) && shLast) ? sh[i]/shLast : 1}));
  const series = [];
  for (const [d, px] of H){
    // latest fiscal year that had been published by then (~3 months after year end)
    const cut = new Date(new Date(d).getTime() - 90*864e5).toISOString().slice(0,10);
    let yr = null; for (const y of yrsOk) if (y.end<=cut) yr = y;
    if (!yr || !(yr.m>0) || !o.shares) continue;
    series.push([d, px*o.shares*yr.s / yr.m]);
  }
  const L = yrsOk[yrsOk.length-1]||{};
  o.histNow = (fin(o.mcap) && L.m>0) ? o.mcap/L.m : null;
  o.histSeries = series;
  o.histYears = series.length>1 ? yrs(series[0][0], series[series.length-1][0]) : 0;
  if (fin(o.histNow) && series.length>=24){
    const v = series.map(x=>x[1]);
    o.pct = v.filter(x=>x<o.histNow).length / v.length;
    o.histMed = median(v); o.histMin = Math.min(...v); o.histMax = Math.max(...v);
  } else o.pct = null;
}

function checks(o, f, Y, L, debt, cash, fcy){
  const F = o.flags, add=(lv,t)=>F.push({lv,t});
  if (o.type==="early") add("info","Not yet profitable: no value number is shown, on purpose. Judge it on its sales growth, cash runway and story.");
  if (/^BRK/.test(o.sym) && o.type==="fin") add("info",`Berkshire's profits include gains and losses on its stock portfolio, so its return on equity is averaged over ${o.retYears} years to smooth the market swings.`);
  // data sources
  const sec = Y.filter(y=>/SEC/.test(y.src)).length;
  if (f.check){
    const d = f.check.yahoo/f.check.sec - 1;
    if (Math.abs(d)<0.03) add("ok",`Revenue matches the official SEC filing (difference ${pct(Math.abs(d),1)}).`);
    else if (Math.abs(d)<0.10) add("info",`Yahoo and the SEC filing differ by ${pct(Math.abs(d),1)} on revenue (different definitions). The page uses the SEC figure.`);
    else add("warn",`Yahoo and the SEC filing differ by ${pct(Math.abs(d),0)} on revenue. The page uses the SEC figure; Yahoo's may count something else.`);
  }
  if (f.sec_error) add("warn","Official SEC figures couldn't be fetched last time: "+f.sec_error);
  if (o.delYears && o.delYears<6) add("info",`Only ${o.delYears} years of history${sec?"":" (no free official source outside the US)"}, so DELIVERED and OWN HISTORY are short-term.`);
  // method fit
  if (o.type==="compounder" || o.type==="cyclical"){
    const ca = Y.slice(-1).map(y=> (fin(y.capex)&&y.da>0)? -y.capex/y.da : null)[0];
    if (ca>2) add("info",`Investing ${ca.toFixed(1)}× its depreciation: most of that is expansion. Only upkeep (≈ depreciation) is subtracted. Free cash after ALL investment was ${money(L.ownerAll,o.ccy)} last year.`);
    if (Y.length && !Y.some(y=>y.da>0)) add("warn","Depreciation not found, so all investment counts as upkeep (understates free cash).");
    if (L.da_scaled) add("info","Older depreciation figures were scaled up to match the more complete recent ones.");
  }
  if (o.type==="compounder" && fin(L.margin)){
    const ms = Y.slice(-10,-1).map(y=>y.margin).filter(fin); const a = avg(ms);
    if (ms.length>=3 && L.margin>a*1.3 && L.margin-a>0.05) add("warn",`Profit margin ${pct(L.margin)} vs. ${pct(a)} on average before. If that's a cyclical high, switch the type to CYCLICAL to value it at average margins.`);
  }
  if (o.type==="cyclical" && fin(o.nowMargin) && fin(o.avgMargin)){
    add("info",`Today's margin ${pct(o.nowMargin)} vs. its ${o.marginYears}-yr average ${pct(o.avgMargin)}: valued as if ${o.nowMargin>o.avgMargin?"profits come back down":"profits recover"} to the average.`);
  }
  if ((o.type==="heavy"||o.type==="fin") && fin(o.ret)){
    const r = st.rr/100;
    if (o.retHi < r) add("warn",`It earns ${pct(o.retHi)} on its capital, below your ${st.rr}% required return: growth destroys value for you unless new investments earn more.`);
    if (o.retYears<3) add("info",`${o.retName} based on only ${o.retYears} year(s).`);
    if (!fin(o.retX)) add("info","Goodwill figure not found, so the return without goodwill isn't shown.");
  }
  if (o.type==="heavy" && !(L.ic>0)) add("warn","Invested capital not found: this yardstick can't be calculated.");
  if (Y.length && L.equity!=null && L.equity<=0 && o.type!=="fin") add("info","Negative book value (buybacks larger than its book): normal for some very profitable companies, but it's why book-based yardsticks don't fit here.");
  if (o.type==="fin" && !(L.equity>0)) add("warn","Book value not found: this yardstick can't be calculated.");
  // generic
  if (L.sbc!=null && L.ocf>0 && L.sbc/L.ocf>0.15) add("warn",`Stock pay to employees is ${pct(L.sbc/L.ocf,0)} of operating cash flow. It's subtracted, but it's a real cost to shareholders.`);
  const sh = splitAdjust(Y.slice(-6).map(y=>y.shares)), shs = Y.slice(-6).map((y,i)=>({end:y.end,val:sh[i]}));
  o.shG = cagr(shs);
  if (o.shG!=null){
    if (o.shG>0.01) add("warn",`Share count growing ${pct(o.shG)} a year: your slice shrinks.`);
    else if (o.shG<-0.01) add("ok",`Buybacks: share count shrinking ${pct(-o.shG)} a year.`);
  }
  const base = o.base ?? (L.ocf||null);
  if (!(o.type==="fin"||o.type==="exchange") && base>0 && o.netDebt/base>5) add("warn",`Net debt is ${(o.netDebt/base).toFixed(1)} years of ${o.type==="compounder"?"free cash":"cash flow"}. More fragile.`);
  if (o.type==="early" && fin(o.runway)) add(o.runway<2?"warn":"info",`Cash runway: about ${o.runway.toFixed(1)} years at last year's burn rate.`);
  if (fcy && o.ccy && fcy!==o.ccy) add("info",`Reports in ${fcy}; converted to ${o.ccy} at today's rate (${(+f.fx).toPrecision(4)}), also for past years.`);
  const ly = L.end;
  if (ly && yrs(ly,new Date())>1.25) add("warn",`Latest annual figures are from ${ly}.`);
  if (ageH(f.fetched)>48) add("warn",`Company figures last refreshed ${fmtDate(f.fetched)}.`);
  if (f.last_error) add("warn",`Last refresh attempt failed (${fmtDate(f.last_error_at)}): ${f.last_error}`);
  if (!o.p) add("bad","No price yet.");
  else if (ageH(o.p.time)>80) add("warn",`Price is from ${fmtDate(o.p.time)}.`);
  if (o.pct==null && o.type!=="early") add("info","Not enough history yet for the own-history ranking.");
  if (o.agree==="diff") add("warn","The yardstick and the own-history ranking point in opposite directions. Look at both before concluding anything.");
  const R = o.rec;
  if (R){
    const per = recPeriod(R), txt = per[0].toUpperCase()+per.slice(1)+": "+recTxt(R);
    const slump = (fin(R.eps) && R.eps<-0.05) || (fin(R.sales) && fin(o.del) && R.sales<o.del-0.05);
    if (slump && o.reading==="lo") add("warn",`${txt}. That's well below the ${pct(o.del)} a year in DID: the cheap reading assumes the long-run growth comes back. Check whether the dip is temporary before trusting it.`);
    else if (slump) add("info",`${txt}. Recent growth is running below the long-run ${pct(o.del)} a year.`);
    if (R.end && yrs(R.end, new Date())>0.6) add("info",`Latest quarterly figures are from ${R.end}.`);
  }

  const C=o.list, chk=(ok,t,na,note)=>C.push({s: na?"na": ok?"y":"n", t, note});
  const any = k=> Y.some(y=>fin(y[k]));
  chk(!!o.p,"Current price");
  chk(any("revenue"),"Revenue history");
  chk(any("ocf"),"Cash from the business", o.type==="fin"||o.type==="exchange");
  chk(Y.some(y=>y.da>0),"Depreciation (to split upkeep from expansion)", !(o.type==="compounder"||o.type==="cyclical"));
  chk(any("sbc"),"Stock pay to employees", o.type==="fin");
  chk(debt!=null && cash!=null,"Debt and cash", o.type==="fin"||o.type==="exchange");
  chk(L.ic>0,"Invested capital", o.type!=="heavy");
  chk(L.equity>0,"Book value", o.type!=="fin");
  chk(!!o.shares,"Number of shares (all share classes)");
  chk(!!(o.rec && o.rec.kind && o.rec.kind!=="yq"),"Recent quarterly figures", false, o.rec && o.rec.kind==="yq" ? "only Yahoo's one-quarter figure" : "");
  chk(o.delYears>=8,"Long history (8+ years)", false, o.delYears<8 ? `${o.delYears||0} yrs` : "");
  const usFiler = fcy==="USD" && !o.sym.includes(".");
  chk(!!f.check && Math.abs(f.check.yahoo/f.check.sec-1)<0.10,"Matches official filing", !usFiler, usFiler ? (f.sec?"":"SEC data missing") : "no free official source outside the US");
  o.bad = F.filter(x=>x.lv==="bad").length; o.warn = F.filter(x=>x.lv==="warn").length;
  o.score = o.bad*10 + o.warn;
}

/* ---------- rendering ---------- */
const readTag = r=>({lo:'<span class="tag t-lo">ASKS LITTLE</span>',fair:'<span class="tag t-fair">IN LINE</span>',hi:'<span class="tag t-hi">ASKS A LOT</span>',na:'<span class="tag t-na">N/A</span>'}[r]);
const agreeTag = a=> a==="lo" ? '<span class="g" title="yardstick and own history both say low">✓✓ LOW</span>' : a==="hi" ? '<span class="r" title="yardstick and own history both say high">✓✓ HIGH</span>' : a==="diff" ? '<span class="y" title="yardstick and own history disagree">≠ LOOK</span>' : '<span class="f">—</span>';
function dots(o){
  const total = Math.max(o.list.filter(x=>x.s!=="na").length,1), good = o.list.filter(x=>x.s==="y").length;
  const w = o.bad?`<span class="r"> ${o.bad}✖</span>`:"", y = o.warn?`<span class="y"> ${o.warn}▲</span>`:"";
  return `<span class="checks ${good===total?"g":"d"}" title="${good} of ${total} inputs present">${good}/${total}✓</span>${w}${y}`;
}
function recCell(o){
  const R = o.rec; if (!R) return '<span class="f">—</span>';
  const c = v=> !fin(v) ? "f" : v<0 ? "r" : v<o.recTh ? "y" : "g";
  const tip = esc(recPeriod(R)+(R.end?" (to "+R.end+")":"")+": "+recTxt(R));
  const tag = R.kind==="ttm" ? "" : '<span class="pill">1q</span>';
  return `<span title="${tip}"><span class="${c(R.sales)}">sales ${pct(R.sales,1,true)}</span>${tag}<span class="sub ${c(R.eps)}">${R.perShare?"profit/sh":"profit"} ${fin(R.eps)?pct(R.eps,Math.abs(R.eps)<0.1?1:0,true):R.lossBefore?"n/a":"—"}</span></span>`;
}
const pctCell = o=> o.pct==null ? '<span class="f">—</span>' :
  `<span class="${o.pct<=0.3?"g":o.pct>=0.7?"r":"y"}">${Math.round(o.pct*100)}<small>${ord(Math.round(o.pct*100))}</small></span> <span class="pill">${o.histName} · ${Math.round(o.histYears)}y</span>`;

function render(){
  if (!FUND) return;
  const order = FUND.order || Object.keys(FUND.stocks);
  ROWS = order.map((s,i)=>Object.assign(analyse(s),{i:i+1}));
  const k = st.sort, d = st.dir;
  const AG = {lo:2, mixed:0, diff:-0.5, hi:-2};
  const key = o=> k==="sym"?o.sym : k==="type"?o.type : k==="flags"?o.score : k==="agree"?(o.agree==null?null:AG[o.agree]) : k==="pct"?(o.pct==null?null:-o.pct) : k==="price"?o.day : k==="recent"?(o.rec?(fin(o.rec.eps)?o.rec.eps:o.rec.sales):null) : o[k];
  const sorted = ROWS.slice().sort((a,b)=>{ const x=key(a), y=key(b);
    if (x==null && y==null) return a.i-b.i; if (x==null) return 1; if (y==null) return -1;
    return (x<y?-1:x>y?1:0)*d; });
  $$("th[data-k]").forEach(th=>{ th.querySelector(".s")?.remove(); if(th.dataset.k===k) th.insertAdjacentHTML("beforeend",`<span class="s">${d>0?"▲":"▼"}</span>`); });
  $("#tb").innerHTML = sorted.length ? sorted.map(o=>`
    <tr class="row${SEL===o.sym?" sel":""}" data-s="${esc(o.sym)}">
      <td class="sym">${esc(o.sym)}<span class="nm2" title="${esc(o.name)}">${esc(o.name)}</span></td>
      <td><span class="ty ty-${o.type}">${TYPES[o.type].short}</span>${o.type!==o.autoType?'<span class="pill" title="type changed by you">*</span>':""}</td>
      <td class="num">${pxf(o.price)} <span class="pill">${esc(o.ccy||"")}</span><span class="sub ${o.day>0?"g":o.day<0?"r":"d"}">${pct(o.day,1,true)}</span></td>
      <td class="yd">${esc(o.yard||"—")}</td>
      <td class="num">${recCell(o)}</td>
      <td>${readTag(o.reading)}</td>
      <td class="num">${pctCell(o)}</td>
      <td>${agreeTag(o.agree)}</td>
      <td>${dots(o)}</td>
      <td><button class="x" data-rm="${esc(o.sym)}" title="Remove">×</button></td>
    </tr>`).join("") : `<tr><td colspan="10" class="empty">No data yet. The robot fills this in on its first run.</td></tr>`;
  bottomLine(); chips(); publish();
  if (SEL) renderDetail(SEL);
}

function bottomLine(){
  const c = {lo:0,fair:0,hi:0,na:0}; ROWS.forEach(o=>c[o.reading]++);
  const both = t=> ROWS.filter(o=>o.agree===t).map(o=>o.sym);
  const bl = both("lo"), bh = both("hi"), df = both("diff");
  let t = `At a ${st.rr}% required return, each with its own yardstick: <b class="g">${c.lo}</b> ask little, <b class="y">${c.fair}</b> are in line, <b class="r">${c.hi}</b> ask a lot${c.na?`, ${c.na} can't be valued (yet)`:""}.`;
  t += bl.length ? ` <b class="g">Both measures say low:</b> ${bl.join(", ")}.` : " No stock is low on both measures.";
  if (bh.length) t += ` <b class="r">Both say high:</b> ${bh.join(", ")}.`;
  if (df.length) t += ` <span class="y">Measures disagree, look closer:</span> ${df.join(", ")}.`;
  $("#bottom").innerHTML = ROWS.length ? t : "No stocks on the list.";
  $("#stats").innerHTML = `<div><b class="g">${bl.length}</b>BOTH LOW</div><div><b class="r">${bh.length}</b>BOTH HIGH</div><div><b class="y">${df.length}</b>DISAGREE</div>`;
}

function chips(){
  const set=(id,label,iso,okH,badH)=>{ const el=$(id), h=ageH(iso);
    el.className="chip"+(h>badH?" dead":h>okH?" stale":"");
    el.innerHTML=`<span class="dot"></span>${label} <b>${fmtDate(iso)}</b>`; };
  set("#chipPx","PX", PX&&PX.updated, 1.5, 72);
  set("#chipFig","FIGURES", FUND&&FUND.updated, 30, 72);
}

function publish(){
  if (!onSummary) return;
  if (!KEY){ onSummary({locked:true, counts:{}, total:0, red:0, rr:st.rr, bothLo:[], bothHi:[], diff:[]}); return; }
  const c = {lo:0,fair:0,hi:0,na:0}; ROWS.forEach(o=>c[o.reading]++);
  onSummary({counts:c, total:ROWS.length, red:ROWS.filter(o=>o.bad).length, rr:st.rr,
    bothLo:ROWS.filter(o=>o.agree==="lo").map(o=>o.sym), bothHi:ROWS.filter(o=>o.agree==="hi").map(o=>o.sym),
    diff:ROWS.filter(o=>o.agree==="diff").map(o=>o.sym),
    updated: FUND && FUND.updated, pxUpdated: PX && PX.updated});
}

/* ---------- detail ---------- */
function histChart(o){
  const S = o.histSeries||[]; if (S.length<6 || !fin(o.histNow)) return '<div class="d">Not enough history.</div>';
  const W=560, H=150, pl=44, pr=10, pt=10, pb=22;
  const vals = S.map(x=>x[1]).concat([o.histNow]);
  let lo = Math.min(...vals), hi = Math.max(...vals); const pad=(hi-lo)*0.08||1; lo=Math.max(0,lo-pad); hi+=pad;
  const t0 = new Date(S[0][0]).getTime(), t1 = Date.now();
  const X = t=> pl + (W-pl-pr)*(t-t0)/(t1-t0), Yp = v=> pt + (H-pt-pb)*(1-(v-lo)/(hi-lo));
  const path = S.map((p,i)=>(i?"L":"M")+X(new Date(p[0]).getTime()).toFixed(1)+","+Yp(p[1]).toFixed(1)).join("");
  const med = o.histMed;
  let ticks=""; for (let i=0;i<=3;i++){ const v=lo+(hi-lo)*i/3; ticks+=`<text x="${pl-6}" y="${Yp(v)+4}" text-anchor="end" class="ax">${v.toFixed(v<10?1:0)}</text><line x1="${pl}" x2="${W-pr}" y1="${Yp(v)}" y2="${Yp(v)}" class="gl"/>`; }
  let yt=""; const y0=new Date(S[0][0]).getFullYear(), y1=new Date().getFullYear(); const step=Math.max(1,Math.round((y1-y0)/6));
  for (let y=y0+1;y<=y1;y+=step){ const x=X(new Date(y+"-01-01").getTime()); yt+=`<text x="${x}" y="${H-6}" text-anchor="middle" class="ax">${y}</text>`; }
  return `<svg viewBox="0 0 ${W} ${H}" class="hc">${ticks}${yt}
    <line x1="${pl}" x2="${W-pr}" y1="${Yp(med)}" y2="${Yp(med)}" class="md"/>
    <path d="${path}" class="ln"/>
    <circle cx="${X(t1)}" cy="${Yp(o.histNow)}" r="4.5" class="now"/></svg>
    <div class="src">Line: ${o.histName} (${o.histLong}) each month, using the annual figures published by then. Dashed: median. Dot: today.</div>`;
}

function yardBox(o){
  const r = st.rr/100, tg = st.tg/100, c = o.ccy, T = o.type;
  const verdict = o.reading==="lo" ? '<span class="g">The price asks little by this yardstick.</span>' : o.reading==="hi" ? '<span class="r">The price asks a lot by this yardstick.</span>' : o.reading==="fair" ? '<span class="y">The price is roughly in line by this yardstick.</span>' : "";
  if (T==="compounder" || T==="exchange" || T==="cyclical"){
    if (!(o.base>0) || !o.target) return `<p class="r">No positive ${esc(o.baseLabel||"base")} to work with, so this yardstick can't explain the price.</p>`;
    const nap = r - o.yld;
    return `
      <p>At <b class="a">${pxf(o.price)} ${esc(c)}</b> per share you pay <b>${money(o.mcap,c)}</b> for the whole company${!(T==="exchange") && o.netDebt? (o.netDebt>0? `, plus <b>${money(o.netDebt,c)}</b> of net debt`:`, minus <b>${money(-o.netDebt,c)}</b> of net cash it holds`):""}: <b>${money(o.target,c)}</b> in total.</p>
      <p>It makes <b>${money(o.base,c)}</b> a year of ${esc(o.baseLabel)}.</p>
      <div class="eq">yield = ${money(o.base,c)} ÷ ${money(o.target,c)} = <b>${pct(o.yld)}</b><br>
      your return ${st.rr}% − yield ${pct(o.yld)} ≈ <b>${pct(nap)}</b> growth needed (napkin)<br>
      careful version (10 yrs, then ${st.tg}%): <b>${impTxt(o.imp)}</b> a year</div>
      ${(fin(o.imp) && Math.abs(o.imp-nap)>0.02) ? `<p class="d">The two differ because the napkin assumes growth lasts forever; the careful version lets it last 10 years, then slow to ${st.tg}%.</p>` : ""}
      <p>Revenue actually grew <b>${pct(o.del)}</b> a year over ${o.delYears} years${fin(o.del3)?` (last 3 years: ${pct(o.del3)})`:""}. ${verdict}</p>
      ${o.rec?`<p class="d">Recently (${esc(recPeriod(o.rec))}): ${esc(recTxt(o.rec))}.</p>`:""}`;
  }
  if (T==="heavy" || T==="fin"){
    if (!(o.base>0) || !o.target || !fin(o.ret)) return `<p class="r">No positive profit or ${o.retName||"return"} to work with, so this yardstick can't explain the price.</p>`;
    const capW = T==="heavy" ? "capital" : "book value";
    const verdict2 = o.need===Infinity ? '<span class="r">At your required return the price asks a lot: more growth than it has shown, even if that growth were free.</span>'
      : o.reading==="lo" ? '<span class="g">The price needs no more than it already earns: it asks little.</span>'
      : o.reading==="hi" ? '<span class="r">The price needs clearly more than it has been earning, even on capital without goodwill: it asks a lot.</span>'
      : '<span class="y">The price works if new investments earn what its capital without goodwill earns: roughly in line.</span>';
    return `
      <p>It makes <b>${money(o.base,c)}</b> of ${esc(o.baseLabel)}. You pay <b>${money(o.target,c)}</b>${T==="heavy"?" (incl. net debt)":""}: a yield of <b>${pct(o.yld)}</b>.</p>
      <p>Growth isn't free here: to grow, it must put profit back into the business. How much depends on what each new €1 earns: at a 15% return, growing 6% a year takes 6 ÷ 15 = 40% of profit; at 30%, only 20%.</p>
      ${o.need===Infinity ? `<div class="eq">even if growing cost nothing at all (no reinvestment needed),<br>
      the price would need <b>${impTxt(o.impFree)}</b> growth a year for 10 years, then ${st.tg}%<br>
      we assume <b>${pct(o.gUse)}</b>: the average of its 10-yr (${pct(o.del)}) and 3-yr (${pct(o.del3)}) ${o.delWhat} growth, capped at 12%</div>` : `<div class="eq">if it grows <b>${pct(o.gUse)}</b> a year (average of its 10-yr ${pct(o.del)} and 3-yr ${pct(o.del3)} ${o.delWhat} growth, capped at 12%)<br>
      the price needs each new €1 invested to earn <b>${pct(o.need)}</b> a year<br>`}${o.need===Infinity?`<div class="eq">`:""}
      it has earned <b>${pct(o.ret)}</b> on all ${capW}${fin(o.retX)?`, <b>${pct(o.retX)}</b> on ${capW} without goodwill`:""}</div>
      <p class="d">Goodwill is the premium paid for past acquisitions. It sits in the ${capW} but new investments don't need it, so the return without goodwill is closer to what growth earns. The truth for new investments is usually somewhere between the two.</p>
      <p>${verdict2}</p>
      <p class="d">${esc(o.delWhat[0].toUpperCase()+o.delWhat.slice(1))} grew ${pct(o.del)} a year over ${o.delYears} years${fin(o.del3)?` (last 3 years: ${pct(o.del3)})`:""}. Change the growth in YOUR GUESS below.</p>`;
  }
  return `<p>Price ÷ sales: <b>${xx(o.ps,1)}</b>. Sales grew <b>${pct(o.del3)}</b> a year over the last 3 years.</p>
    ${fin(o.runway)?`<p>Cash runway: about <b>${o.runway.toFixed(1)} years</b> at last year's cash burn.</p>`:""}
    <p class="d">No value number on purpose: with no profit yet, it would be a guess dressed up as a calculation.</p>`;
}

function guessBox(o){
  const sym=o.sym, r=st.rr/100, tg=st.tg/100, c=o.ccy, T=o.type;
  if ((T==="compounder"||T==="exchange"||T==="cyclical") && o.base>0 && o.shares){
    const def = fin(o.del) ? clamp(Math.round(o.del*200)/2,0,15) : 5;
    const g = st.guess[sym]!=null ? st.guess[sym] : def;
    const val = (pv(o.base,g/100,r,tg)-(T==="exchange"?0:o.netDebt))/o.shares, diff = o.price/val-1;
    const grs=[0,3,6,9,12,15], rrs=[st.rr-1,st.rr,st.rr+1];
    const grid = `<table class="mini"><tr><th class="l">growth ↓ / return →</th>${rrs.map(x=>`<th>${x}%</th>`).join("")}</tr>${
      grs.map(gg=>`<tr><td class="d">${gg}% / yr</td>${rrs.map(rx=>{ const v=(pv(o.base,gg/100,rx/100,tg)-(T==="exchange"?0:o.netDebt))/o.shares;
        return `<td class="num ${v>=o.price*1.1?"cell-g":v<=o.price*0.9?"cell-r":"cell-a"}">${pxf(v)}</td>`;}).join("")}</tr>`).join("")}</table>`;
    return `<h3>YOUR GUESS — WHAT IS IT WORTH IF IT GROWS …</h3><div class="in">
      <div class="guess"><input type="range" id="gs" min="-5" max="25" step="0.5" value="${g}"><span class="val y">${g}% / yr</span><span class="d">10 yrs, then ${st.tg}% · return ${st.rr}%</span></div>
      <div><span class="big ${diff<=-0.1?"g":diff>=0.1?"r":"y"}">${pxf(val)} ${esc(c)}</span> <span class="d">per share →</span> today's price is <b class="${diff<=-0.1?"g":diff>=0.1?"r":"y"}">${diff<0?pct(-diff,0)+" below":pct(diff,0)+" above"}</b> that.</div>
      <div class="src">Start value = delivered growth (capped 0–15%). <a href="#" id="gReset">reset</a></div>
      <div style="margin-top:10px">${grid}</div>
      <div class="src">Value per share in ${esc(c)}. Green: ≥10% above today's price. Red: ≥10% below.</div></div>`;
  }
  if ((T==="heavy"||T==="fin") && o.base>0 && o.shares && o.ret>0){
    const def = Math.round(o.gUse*200)/2;
    const g = st.guess[sym]!=null ? st.guess[sym] : def;
    const nd = T==="heavy" ? o.netDebt : 0;
    const need = neededReturn(o.base,o.target,r,tg,g/100);
    const v1 = (pvDriver(o.base,g/100,r,tg,o.ret)-nd)/o.shares, v2 = fin(o.retX) ? (pvDriver(o.base,g/100,r,tg,o.retX)-nd)/o.shares : null;
    const cls = v=> v>=o.price*1.1?"g":v<=o.price*0.9?"r":"y";
    const grs=[0,3,6,9,12], rets=[o.ret, o.retX, 0.2, 0.3].filter(fin).map(x=>Math.round(x*100)/100).filter((x,i,a)=>a.indexOf(x)===i).sort((a,b)=>a-b);
    const grid = `<table class="mini"><tr><th class="l">growth ↓ / return on new €1 →</th>${rets.map(x=>`<th>${pct(x,0)}</th>`).join("")}</tr>${
      grs.map(gg=>`<tr><td class="d">${gg}% / yr</td>${rets.map(q=>{ const v=(pvDriver(o.base,gg/100,r,tg,q)-nd)/o.shares;
        return `<td class="num ${v>=o.price*1.1?"cell-g":v<=o.price*0.9?"cell-r":"cell-a"}">${pxf(v)}</td>`;}).join("")}</tr>`).join("")}</table>`;
    return `<h3>YOUR GUESS — IF IT GROWS …</h3><div class="in">
      <div class="guess"><input type="range" id="gs" min="0" max="15" step="0.5" value="${g}"><span class="val y">${g}% / yr</span><span class="d">10 yrs, then ${st.tg}% · your return ${st.rr}%</span></div>
      <p>… ${need===Infinity ? `even growth that costs nothing wouldn't justify the price at this rate (it needs more growth).` : `the price needs new investments to earn <b class="y">${pct(need)}</b>.`}</p>
      <p>Worth per share if new investments earn ${pct(o.ret)} (all ${o.retName==="ROIC"?"capital":"book"}): <b class="${cls(v1)}">${pxf(v1)} ${esc(c)}</b>${fin(v2)?` · ${pct(o.retX)} (without goodwill): <b class="${cls(v2)}">${pxf(v2)} ${esc(c)}</b>`:""} · today <b>${pxf(o.price)}</b></p>
      <div class="src">Start value = average of 10-yr and 3-yr growth (capped 0–12%). <a href="#" id="gReset">reset</a></div>
      <div style="margin-top:10px">${grid}</div>
      <div class="src">Value per share in ${esc(c)} at your ${st.rr}% return. Green: ≥10% above today's price. Red: ≥10% below.</div></div>`;
  }
  return "";
}

function quarterTable(o){
  const Q = (o.rec && o.rec.Q) || [];
  if (!Q.length) return "";
  return `<table class="mini" style="margin-top:12px"><tr><th class="l">PERIOD TO</th><th>REVENUE</th><th>PROFIT</th><th>PROFIT / SHARE</th></tr>${
    Q.slice(-8).reverse().map(q=>`<tr><td class="d">${q.end}<span class="srcy">${/SEC/.test(q.src)?"SEC":"Y"}</span></td><td class="num">${money(q.revenue)}</td><td class="num ${q.net_income<0?"r":""}">${money(q.net_income)}</td><td class="num">${(fin(q.net_income)&&q.shares>0)?(q.net_income/q.shares).toFixed(2):"—"}</td></tr>`).join("")
  }</table><div class="src">Quarterly (or half-yearly) figures in ${esc(o.f.fin_currency||o.ccy)}, used for RECENT. A 4th quarter from the SEC is the full year minus the other three.</div>`;
}

function renderDetail(sym){
  const o = ROWS.find(x=>x.sym===sym), el = $("#detail");
  if (!o){ el.classList.remove("show"); return; }
  el.classList.add("show");
  if (o.missing){ el.innerHTML = `<div class="dhead"><span class="sym">${esc(sym)}</span><span class="d">${esc(o.flags[0].t)}</span></div>`; return; }
  const c=o.ccy, T=TYPES[o.type];
  const opts = Object.entries(TYPES).map(([k,v])=>`<option value="${k}"${k===o.type?" selected":""}>${v.name}${k===o.autoType?" (automatic)":""}</option>`).join("");
  const isCash = o.type==="compounder"||o.type==="cyclical";
  const hist = `<table class="mini"><tr><th class="l">YEAR</th><th>REVENUE</th><th>MARGIN</th><th>PROFIT</th><th>${isCash?"CASH*":"OCF"}</th><th>INVEST ÷ DEPR</th><th>STOCK PAY</th><th>${o.type==="heavy"?"ROIC":"ROE"}</th></tr>${
    o.Y.slice().reverse().map(y=>{ const ret = o.type==="heavy" ? ((fin(y.op_income)&&y.ic>0)? y.op_income*(1-(y.taxrate??o.taxRate))/y.ic : null) : ((fin(y.net_income)&&y.equity>0)? y.net_income/y.equity : null);
      const cash = isCash ? y.ownerUp : y.ocf;
      return `<tr><td class="d">${y.end.slice(0,7)}<span class="srcy">${y.src==="Yahoo"?"Y":"SEC"}</span></td><td class="num">${money(y.revenue)}</td><td class="num">${pct(y.margin)}</td><td class="num ${y.net_income<0?"r":""}">${money(y.net_income)}</td><td class="num ${cash<0?"r":""}">${money(cash)}</td><td class="num">${(fin(y.capex)&&y.da>0)?(-y.capex/y.da).toFixed(1)+"×":"—"}</td><td class="num">${(fin(y.sbc)&&y.ocf>0)?pct(y.sbc/y.ocf,0):"—"}</td><td class="num">${pct(ret)}</td></tr>`;}).join("")
    }</table><div class="src">${esc(c)}${o.f.fin_currency&&o.f.fin_currency!==c?` (converted from ${esc(o.f.fin_currency)})`:""}. ${isCash?"*Free cash: cash from the business − upkeep investment (≈ depreciation) − stock pay. ":""}INVEST ÷ DEPR above ~1.5× means expansion. Source per year: SEC = official filing, Y = Yahoo.</div>`;
  const histTxt = o.pct==null ? `<p class="d">Not enough history to rank.</p>` :
    `<p>Today's ${o.histName} is <b class="y">${xx(o.histNow,1)}</b>, higher than in <b class="${o.pct<=0.3?"g":o.pct>=0.7?"r":"y"}">${Math.round(o.pct*100)}%</b> of the last ${Math.round(o.histYears)} years (median ${xx(o.histMed,1)}, range ${xx(o.histMin,1)}–${xx(o.histMax,1)}).</p>`;
  el.innerHTML = `
  <div class="dhead"><span class="sym">${esc(sym)}</span><span class="nm">${esc(o.name)}</span>
    <span class="meta">${esc(o.f.sector||"")}${o.f.industry?" · "+esc(o.f.industry):""}${o.f.country?" · "+esc(o.f.country):""}</span>
    <span class="spacer"></span><button class="btn ghost" id="closeD">CLOSE ✕</button></div>
  <div class="typebar"><span class="ty ty-${o.type}">${T.short}</span> <span>${esc(T.why)}</span>
    <span class="d">Type: ${esc(o.typeSrc)}.</span>
    <label class="d">change: <select id="typeSel">${opts}</select></label></div>
  <div class="grid">
    <div>
      <div class="box napkin"><h3>THE YARDSTICK — ${esc(T.name.toUpperCase())}</h3><div class="in">${yardBox(o)}</div></div>
      <div class="box" style="margin-top:14px">${guessBox(o)||'<h3>YOUR GUESS</h3><div class="in d">Not available for this type.</div>'}</div>
      <div class="box" style="margin-top:14px"><h3>VS ITS OWN HISTORY — ${esc(o.histName)}</h3><div class="in">${histTxt}${histChart(o)}</div></div>
    </div>
    <div>
      <div class="box"><h3>IS THE RESULT TRUSTWORTHY? — CHECKS</h3><div class="in">
        <ul class="flags">${o.flags.length? o.flags.map(x=>`<li><span class="lv ${x.lv}">${{bad:"RED",warn:"LOOK",ok:"GOOD",info:"NOTE"}[x.lv]}</span><span>${esc(x.t)}</span></li>`).join("") : `<li><span class="lv ok">GOOD</span><span>No warnings.</span></li>`}</ul>
      </div></div>
      <div class="box" style="margin-top:14px"><h3>WHAT WENT INTO IT — COMPLETENESS</h3><div class="in">
        <ul class="cl">${o.list.map(x=>`<li><span class="ic ${x.s==="y"?"g":x.s==="n"?"r":"f"}">${x.s==="y"?"✓":x.s==="n"?"✗":"–"}</span><span class="${x.s==="na"?"f":""}">${esc(x.t)}${x.note?` <span class="d">(${esc(x.note)})</span>`:x.s==="na"?" (not needed for this type)":""}</span></li>`).join("")}</ul>
      </div></div>
      <div class="box" style="margin-top:14px"><h3>THE RAW NUMBERS</h3><div class="in"><div class="hscroll">${hist}</div>
        ${quarterTable(o)}
        <div class="src">Fetched ${fmtDate(o.f.fetched)}, price ${fmtDate(o.p&&o.p.time)}. ${o.f.sec?`Official SEC filings (CIK ${o.f.sec.cik}) plus Yahoo Finance.`:"Yahoo Finance (unofficial)."}</div></div></div>
    </div>
  </div>`;
  $("#closeD").onclick = ()=>{ SEL=null; el.classList.remove("show"); render(); };
  const gs=$("#gs"); if (gs) gs.oninput = e=>{ st.guess[sym]=+e.target.value; save(); renderDetail(sym); };
  const gr=$("#gReset"); if (gr) gr.onclick = e=>{ e.preventDefault(); delete st.guess[sym]; save(); renderDetail(sym); };
  $("#typeSel").onchange = e=>{ const v=e.target.value; if (v===o.autoType && !o.fileType) delete st.types[sym]; else st.types[sym]=v; delete st.guess[sym]; save(); render(); };
}

/* ---------- controls ---------- */
function syncControls(){
  $("#rr").value=st.rr; $("#rrV").textContent=(+st.rr).toFixed(1)+"%";
  $("#tg").value=st.tg; $("#tgV").textContent=(+st.tg).toFixed(1)+"%";
  $$("#base button").forEach(b=>b.classList.toggle("on",b.dataset.v===st.base));
}
function openIssue(title){
  const body = "Created by the + ADD / × button in the Value section. Just click **Create**. The robot answers here and closes this automatically.";
  window.open(`https://github.com/${REPO}/issues/new?title=${encodeURIComponent(title)}&body=${encodeURIComponent(body)}`,"_blank","noopener");
}
function wire(){
  $("#rr").oninput=e=>{ st.rr=+e.target.value; if(st.tg>=st.rr-1) st.tg=st.rr-1.5; save(); syncControls(); render(); };
  $("#tg").oninput=e=>{ st.tg=Math.min(+e.target.value, st.rr-1.5); save(); syncControls(); render(); };
  $$("#base button").forEach(b=>b.onclick=()=>{ st.base=b.dataset.v; save(); syncControls(); render(); });
  $$("th[data-k]").forEach(th=>th.onclick=()=>{ const k=th.dataset.k; st.dir = st.sort===k ? -st.dir : (k==="sym"||k==="type"?1:-1); st.sort=k; save(); render(); });
  $("#tb").onclick=e=>{
    const rm = e.target.closest("[data-rm]");
    if (rm){ e.stopPropagation(); const s=rm.dataset.rm;
      if (confirm(`Remove ${s} from the Value section?\n\nGitHub opens a pre-filled form. Click the green "Create" button there.\n(The stock name is sent encrypted, so the public issue doesn't show it.)`)) sealToken(s).then(t=>openIssue("remove: "+t));
      return; }
    const tr = e.target.closest("tr.row"); if(!tr) return;
    SEL = SEL===tr.dataset.s ? null : tr.dataset.s; render();
    if (SEL) $("#detail").scrollIntoView({behavior:"smooth",block:"start"});
  };
  $("#addBtn").onclick=()=>{ $("#modal").classList.add("show"); $("#addIn").value=""; setTimeout(()=>$("#addIn").focus(),30); };
  $("#addCancel").onclick=()=>$("#modal").classList.remove("show");
  $("#addGo").onclick=()=>{ const v=$("#addIn").value.trim(); if(!v || !KEY) return; sealToken(v).then(t=>openIssue("add: "+t)); $("#modal").classList.remove("show"); };
  $("#addIn").onkeydown=e=>{ if(e.key==="Enter") $("#addGo").click(); if(e.key==="Escape") $("#addCancel").click(); };
  $("#pwGo").onclick=async()=>{
    const pw=$("#pw").value; if(!pw||!KDFP) return;
    $("#pwErr").textContent="checking…";
    try{
      const raw=await deriveRaw(pw, KDFP), k=await keyFromRaw(raw);
      const r=await fetch(BASE+"data/fundamentals.enc?t="+Date.now()); if(!r.ok) throw new Error("nodata");
      await unseal(await r.json(), k);                       // throws if the password is wrong
      KEY=k; $("#pw").value="";
      if ($("#pwRemember").checked){ try{ localStorage.setItem(LSKEY, JSON.stringify({salt:KDFP.salt, k:btoa(String.fromCharCode(...raw))})); }catch(e){} }
      showLock(false); load();
    }catch(e){ $("#pwErr").textContent = e.message==="nodata" ? "No data yet - the robot hasn't run." : "Wrong password."; }
  };
  $("#pw").onkeydown=e=>{ if(e.key==="Enter") $("#pwGo").click(); };
  $("#lockBtn").onclick=()=>{ try{localStorage.removeItem(LSKEY)}catch(e){} KEY=null; FUND={stocks:{},order:[]}; PX={prices:{}}; render(); showLock(true); };
  $("#howBtn").onclick=()=>{ const h=$("#help"); h.open=true; h.scrollIntoView({behavior:"smooth",block:"start"}); };
}

async function load(){
  const bust = "?t="+Date.now();
  try{
    if (!KDFP) KDFP = await fetch(BASE+"data/kdf.json"+bust).then(r=>r.ok?r.json():null);
    if (!KEY && KDFP){ const raw=storedKey(KDFP); if (raw) KEY = await keyFromRaw(raw); }
    if (!KEY){ FUND = {stocks:{},order:[]}; PX = {prices:{}}; render(); showLock(true, KDFP?"":"No data yet - the robot hasn't run."); return; }
    const [f,p] = await Promise.all([fetch(BASE+"data/fundamentals.enc"+bust).then(r=>r.ok?r.json():null), fetch(BASE+"data/prices.enc"+bust).then(r=>r.ok?r.json():null)]);
    FUND = f ? JSON.parse(await unseal(f, KEY)) : {stocks:{},order:[]};
    PX = p ? JSON.parse(await unseal(p, KEY)) : {prices:{}};
    const la = FUND.last_action; $("#lastAction").textContent = la ? `Last list change (${fmtDate(la.at)}): ${la.msg}` : "";
  }catch(e){
    if (e && e.name==="OperationError"){ try{localStorage.removeItem(LSKEY)}catch(_){} KEY=null; showLock(true,"Stored password no longer fits - enter it again."); }
    FUND = FUND || {stocks:{},order:[]}; PX = PX || {prices:{}};
  }
  render();
}

window.ValueApp = {mount};
})();
