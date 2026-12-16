// Value section of the Risk Monitor.
// Renders into <div id="valueApp"> inside its own shadow DOM, so its styles and the
// Risk Monitor's styles can't interfere. Data: value/data/*.json, written by value_robot.py.
(function(){
"use strict";
const BASE = "value/";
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
table{border-collapse:collapse;width:100%;min-width:900px;font-size:14.5px}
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
.modal{position:fixed;inset:0;background:rgba(0,0,0,.75);display:none;align-items:center;justify-content:center;z-index:20}
.modal.show{display:flex}
.modal .card{background:#0a0a0a;border:1px solid var(--amber);width:min(520px,92vw);padding:16px}
.modal h3{margin:0 0 10px;color:var(--amber);font-size:15px}
.modal input{width:100%;background:#000;border:1px solid var(--line2);color:var(--yellow);padding:8px;font:inherit;font-size:17px;text-transform:uppercase}
.modal p{color:var(--dim);font-size:14px}
.modal .row2{display:flex;gap:8px;justify-content:flex-end;margin-top:12px}
`;
const TEMPLATE = `

<div class="top">
  <span class="lede">For each of your stocks: how fast must the company grow for today's price to earn your required return, and how fast did it actually grow? Click a row for the workings and the data checks.</span>
  <span class="spacer"></span>
  <span class="chip" id="chipPx"><span class="dot"></span>PX <b>—</b></span>
  <span class="chip" id="chipFig"><span class="dot"></span>FIGURES <b>—</b></span>
  <button class="linkbtn" id="howBtn">HOW TO READ</button>
  <button class="btn" id="addBtn">+ ADD</button>
</div>

<div class="bar">
  <span><label>YOUR REQUIRED RETURN / YR</label><br><input type="range" id="rr" min="5" max="13" step="0.5"> <span class="val" id="rrV"></span></span>
  <span><label>GROWTH AFTER YEAR 10 (FOREVER)</label><br><input type="range" id="tg" min="0" max="4" step="0.5"> <span class="val" id="tgV"></span></span>
  <span><label>CASH FLOW BASE</label><br><span class="seg" id="base"><button data-v="last">LAST YEAR</button><button data-v="avg">3-YR AVG</button></span></span>
  <span class="d" style="font-size:13px;max-width:460px">Change these and every number below recalculates. They're remembered on this device.</span>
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
    <th data-k="price">PRICE</th>
    <th data-k="day">DAY</th>
    <th data-k="yld">CASH YLD<small>cash ÷ price</small></th>
    <th data-k="imp">PRICE NEEDS<small>growth / yr, 10 yrs</small></th>
    <th data-k="del">DELIVERED<small>revenue (BV) / yr</small></th>
    <th data-k="gap">GAP<small>delivered − needed</small></th>
    <th class="l" data-k="gap">READING</th>
    <th class="l" data-k="flags">CHECKS</th>
    <th></th>
  </tr></thead>
  <tbody id="tb"></tbody>
</table>
</div>

<div class="detail" id="detail"></div>

<details class="help" id="help">
  <summary>HOW TO READ THIS SECTION</summary>
  <h2>WHAT THIS SECTION DOES</h2>
  <p>For every stock it asks one question: <b class="a">how fast does this company have to grow for today's price to earn you your required return?</b> Then it puts that next to how fast the company actually grew. It doesn't pretend to know the "true value". It shows what you are betting on when you buy at today's price.</p>
  <h2>THE NAPKIN VERSION</h2>
  <p>Your yearly return ≈ <b class="y">cash yield</b> + <b class="y">growth</b>.</p>
  <p>Example: a company costs 100 (its share price, plus its debt) and produces 4 of free cash per year. The cash yield is 4 ÷ 100 = 4%. If you want 9% a year, the cash has to grow by about 9 − 4 = <b class="y">5% a year</b>, for a long time. The page does the same thing a bit more carefully: 10 years of growth, then a slowdown to the "growth after year 10" you set.</p>
  <h2>HOW TO READ THE TABLE</h2>
  <ul>
    <li><b>PRICE NEEDS</b>: growth per year the price assumes over the next 10 years.</li>
    <li><b>DELIVERED</b>: how fast revenue actually grew per year (for banks, insurers and exchanges: book value per share, marked BV). 10Y = ten years from official SEC filings (US companies); 4Y = the free data only goes back about four years.</li>
    <li><b>GAP</b> and <b>READING</b>: <span class="tag t-lo">ASKS LITTLE</span> means the price needs at least 3 points less growth than the company delivered. <span class="tag t-fair">IN LINE</span> means within 3 points. <span class="tag t-hi">ASKS A LOT</span> means it needs at least 3 points more. <span class="tag t-na">N/A</span> means this method can't value it, for example when the company has no positive cash flow yet.</li>
    <li><b>CHECKS</b>: how many inputs were found (e.g. 7/9✓), plus ▲ = worth a look and ✖ = the numbers may be wrong or don't fit the method. Click a row to see why.</li>
  </ul>
  <h2>WHAT "FREE CASH" MEANS HERE</h2>
  <p>Cash from the business, minus what it spends on investments (machines, buildings), minus what it pays employees in stock. Stock pay doesn't use cash, but it gives your slice of the company to others, so it counts as a cost. For banks, insurers and exchanges the cash-flow statement is distorted by customer money, so those use profits (3-year average) instead.</p>
  <h2>WHAT IT CANNOT DO</h2>
  <p>It can't judge whether a business is good, or whether past growth will continue. "Asks little" is not "buy". It means the price isn't demanding much compared with the past. Whether the past is a guide is your call. The free data (Yahoo Finance) is unofficial and can contain errors. That's why every stock shows its data checks and sources.</p>
  <h2>ADD OR REMOVE A STOCK</h2>
  <p>Click <b class="a">+ ADD</b> and type a symbol or name (e.g. <span class="y">AAPL</span>, <span class="y">XETR:SAP</span>, <span class="y">LSE:ULVR</span>, <span class="y">Nestle</span>). GitHub opens a form that's already filled in. Click the green <b>Create</b> button. To remove a stock, click its <b>×</b>. The page updates itself within about 3 minutes. You need to be logged in to GitHub. Forms from anyone else are ignored.</p>
  <h2>HOW FRESH IS IT</h2>
  <p>Prices update every 30 minutes on weekdays (07:00–22:30 German time). Company figures update every night. The chips at the top turn yellow when data is older than it should be.</p>
</details>


<div class="modal" id="modal"><div class="card">
  <h3>+ ADD A STOCK</h3>
  <input id="addIn" placeholder="AAPL · XETR:SAP · LSE:ULVR · Nestle" autocomplete="off">
  <p>Next, GitHub opens a pre-filled form. Click the green <b style="color:#fff">Create</b> button there. The stock appears here within about 3 minutes.</p>
  <div class="row2"><button class="btn ghost" id="addCancel">CANCEL</button><button class="btn" id="addGo">OPEN GITHUB FORM →</button></div>
</div></div>

`;
let root = null, timer = null;
let onSummary = null;

function mount(host, cb){
  if (!host) return;
  onSummary = cb || null;
  if (timer) clearInterval(timer);
  root = host.shadowRoot || host.attachShadow({mode:"open"});
  root.innerHTML = `<style>${CSS}</style>` + TEMPLATE;
  start();
}

function start(){
const REPO = "xDDDD141241241/XD";
const LS = "valuepage.v1";
const st = Object.assign({rr:9, tg:2.5, base:"last", sort:"gap", dir:-1, guess:{}}, (()=>{try{return JSON.parse(localStorage.getItem(LS))||{}}catch(e){return {}}})());
const save = ()=>{try{localStorage.setItem(LS, JSON.stringify(st))}catch(e){}};
let FUND = null, PX = null, ROWS = [], SEL = null;

const $ = s=>root.querySelector(s);
const esc = s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pct = (v,d=1,plus=false)=> v==null||!isFinite(v) ? "—" : (plus&&v>0?"+":"")+(v*100).toFixed(d)+"%";
const pts = v=> v==null||!isFinite(v) ? "—" : (v>0?"+":"")+(v*100).toFixed(1);
const money = (v,c)=>{ if(v==null||!isFinite(v)) return "—"; const a=Math.abs(v);
  const s = a>=1e12?(v/1e12).toFixed(2)+"T":a>=1e9?(v/1e9).toFixed(2)+"B":a>=1e6?(v/1e6).toFixed(0)+"M":a>=1e3?(v/1e3).toFixed(0)+"K":v.toFixed(0);
  return s+(c?" "+c:""); };
const pxf = v=> v==null?"—": v>=1000? v.toLocaleString("en-US",{maximumFractionDigits:0}) : v.toFixed(2);
const yrs = (a,b)=> (new Date(b)-new Date(a))/(365.25*864e5);
const fmtDate = iso=>{ if(!iso) return "—"; const d=new Date(iso); return d.toLocaleDateString("de-DE",{day:"2-digit",month:"2-digit"})+" "+d.toLocaleTimeString("de-DE",{hour:"2-digit",minute:"2-digit"}); };
const ageH = iso=> iso ? (Date.now()-new Date(iso))/36e5 : Infinity;
const median = a=>{ const s=[...a].sort((x,y)=>x-y); const m=s.length>>1; return s.length? (s.length%2?s[m]:(s[m-1]+s[m])/2) : null; };
const avg = a=> a.length ? a.reduce((x,y)=>x+y,0)/a.length : null;

/* ---------- valuation maths ---------- */
// Value today of: base cash growing at g for 10 years, then at tg forever, discounted at r.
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
function cagr(series){ // [{end,val}] ascending
  const s = series.filter(x=>x.val!=null && x.val>0);
  if (s.length<2) return null;
  const a=s[0], b=s[s.length-1], n=yrs(a.end,b.end);
  return n>0.8 ? Math.pow(b.val/a.val,1/n)-1 : null;
}

function analyse(sym){
  const f = FUND.stocks[sym], p = (PX&&PX.prices||{})[sym];
  const r = st.rr/100, tg = st.tg/100;
  const o = {sym, f, p, name:f?f.name:sym, flags:[], list:[]};
  if (!f){ o.missing=true; o.flags.push({lv:"warn",t:"No company figures yet. If you just added this stock, wait a few minutes."}); return o; }
  const ccy = f.currency||"", fx = f.fx||1, fin = f.fin_currency||ccy;
  const Y = (f.years||[]).slice().sort((a,b)=>a.end<b.end?-1:1).map(y=>{
    const k = x=> x==null?null:x*fx;
    const owner = (y.ocf!=null && y.capex!=null) ? k(y.ocf + y.capex - (y.sbc||0)) : null;
    return {...y, revenue:k(y.revenue), op_income:k(y.op_income), net_income:k(y.net_income), ocf:k(y.ocf), capex:k(y.capex), sbc:k(y.sbc), owner,
            margin: (y.op_income!=null&&y.revenue)? y.op_income/y.revenue : null};
  });
  o.Y = Y; o.ccy = ccy;
  const financial = /financial/i.test(f.sector||"");
  const brk = /^BRK/.test(sym);
  o.method = financial ? "profits" : "cash";
  const series = Y.map(y=> financial ? y.net_income : y.owner).filter(v=>v!=null);
  const last3 = series.slice(-3);
  o.base = financial || st.base==="avg" ? avg(last3) : series[series.length-1];
  o.baseLabel = financial ? "profit (3-yr avg)" : (st.base==="avg" ? "free cash (3-yr avg)" : "free cash (last year)");
  const bal = f.balance||{};
  const debt = bal.debt!=null? bal.debt*fx : null, cash = bal.cash!=null? bal.cash*fx : null;
  o.netDebt = financial ? 0 : ((debt??0) - (cash??0));
  o.shares = f.shares_now;
  o.price = p ? p.price : null;
  o.day = (p&&p.prev_close) ? p.price/p.prev_close-1 : null;
  o.mcap = (o.price!=null && o.shares) ? o.price*o.shares : null;
  o.target = o.mcap!=null ? o.mcap + o.netDebt : null;          // what you pay for the whole company
  o.yld = (o.base!=null && o.target>0) ? o.base/o.target : null;
  o.imp = (o.base>0 && o.target>0) ? impliedGrowth(o.base,o.target,r,tg) : null;

  // delivered growth: SEC 10y if usable, else Yahoo years
  const secRev = (f.sec&&f.sec.revenue)||[];
  const yRev = Y.filter(y=>y.revenue!=null).map(y=>({end:y.end,val:y.revenue}));
  const lastY = yRev.length? yRev[yRev.length-1].end : null;
  const secOk = secRev.length>=5 && lastY && Math.abs(yrs(secRev[secRev.length-1].end,lastY))<1.2;
  // banks/insurers/exchanges: revenue is distorted (investment gains, insurance accounting) -> book value per share
  const bvSeries = Y.filter(y=>y.equity_bs>0 && y.shares_bs>0).map(y=>({end:y.end,val:y.equity_bs/y.shares_bs}));
  const useBV = financial && bvSeries.length>=2;
  const revSeries = useBV ? bvSeries : secOk ? secRev : yRev;
  o.delWhat = useBV ? "book value per share" : "revenue";
  o.del = cagr(revSeries);
  o.delYears = revSeries.length>1 ? Math.round(yrs(revSeries[0].end, revSeries[revSeries.length-1].end)) : 0;
  o.delSrc = (secOk && !useBV) ? "SEC" : "Yahoo";
  o.gap = (o.del!=null && o.imp!=null && isFinite(o.imp)) ? o.del-o.imp : (o.imp===Infinity? -1 : o.imp===-Infinity? 1 : null);
  o.reading = o.gap==null ? "na" : o.gap>=0.03 ? "lo" : o.gap<=-0.03 ? "hi" : "fair";

  /* ---- checks: is the method right, are the inputs complete and plausible? ---- */
  const F = o.flags, add=(lv,t)=>F.push({lv,t});
  if (brk) add("warn","Berkshire's reported profits include gains and losses on its stock portfolio, so they jump with the market. Treat this result loosely. Price-to-book (below) is the more useful check here.");
  else if (financial) add("info","Bank, insurer or exchange: its cash-flow statement is distorted by customer money. So this uses profits (3-yr average) instead of free cash, leaves debt out (debt is part of the business), and measures DELIVERED as growth in book value per share (marked BV) instead of revenue.");
  if (!(o.base>0)) add("bad", series.length ? "Doesn't produce positive "+(financial?"profit":"free cash")+" yet, so this method can't put a price on it. It has to be judged on its story and balance sheet." : "Cash-flow figures are missing, so it can't be valued.");
  const margins = Y.map(y=>y.margin).filter(v=>v!=null);
  if (margins.length>=3){
    const m=margins[margins.length-1], a=avg(margins.slice(0,-1));
    if (m>a*1.25 && m-a>0.03) add("warn",`Profit margin ${pct(m)} vs. ${pct(a)} on average in earlier years. Today's profits may be a high point (cyclical peak), which makes the stock look cheaper than it is.`);
    else if (m<a*0.75 && a-m>0.03) add("info",`Profit margin ${pct(m)} vs. ${pct(a)} on average. Profits may be at a low point, which makes the stock look more expensive than it normally would.`);
  }
  const ly = Y[Y.length-1]||{};
  if (!financial && ly.sbc!=null && ly.ocf>0 && ly.sbc/ly.ocf>0.15) add("warn",`Stock pay to employees is ${pct(ly.sbc/ly.ocf,0)} of operating cash flow. It's already subtracted above, but it's a big, real cost to shareholders.`);
  const shY = Y.map(y=>({end:y.end,val:y.diluted_shares||y.shares_bs})).filter(x=>x.val);
  const shSeries = ((f.sec&&f.sec.diluted_shares&&f.sec.diluted_shares.length>=4) ? f.sec.diluted_shares : shY);
  o.shG = cagr(shSeries);
  if (o.shG!=null){
    if (o.shG>0.01) add("warn",`Share count growing ${pct(o.shG)} a year: your slice of the company shrinks over time.`);
    else if (o.shG<-0.01) add("ok",`Buybacks: share count shrinking ${pct(-o.shG)} a year, so your slice grows.`);
  }
  if (!financial && series.length>=3){
    const md = median(series.slice(0,-1)), l=series[series.length-1];
    if (md>0 && Math.abs(l/md-1)>0.4) add("warn",`Last year's free cash (${money(l,ccy)}) was unusually ${l>md?"high":"low"} vs. earlier years (median ${money(md,ccy)}). Try the 3-YR AVG switch to see if that changes the picture.`);
  }
  if (!financial && o.base>0 && o.netDebt/o.base>5) add("warn",`Net debt is ${(o.netDebt/o.base).toFixed(1)} years of free cash. High debt makes the result more fragile.`);
  if (fin && ccy && fin!==ccy) add("info",`Company reports in ${fin}. Figures converted to ${ccy} at today's rate (${(+fx).toPrecision(4)}).`);
  if (lastY && yrs(lastY,new Date())>1.25) add("warn",`Latest annual figures are from ${lastY}. They may be out of date.`);
  if (ageH(f.fetched)>48) add("warn",`Company figures last refreshed ${fmtDate(f.fetched)}.`);
  if (f.last_error) add("warn",`Last refresh attempt failed (${fmtDate(f.last_error_at)}): ${f.last_error}`);
  if (!p) add("bad","No price yet.");
  else if (ageH(p.time)>80) add("warn",`Price is from ${fmtDate(p.time)}.`);
  // official cross-check
  o.cross = null;
  if (f.sec && secRev.length && yRev.length){
    const yl = yRev[yRev.length-1], m = secRev.find(s=>Math.abs(yrs(s.end,yl.end))<0.05);
    if (m){ o.cross = yl.val/m.val-1;
      if (Math.abs(o.cross)<0.02) add("ok",`Revenue matches the official SEC filing (difference ${pct(Math.abs(o.cross),1)}).`);
      else add("bad",`Yahoo and the official SEC filing disagree on revenue by ${pct(Math.abs(o.cross),1)}. The free data may be wrong for this stock.`);
    }
  }
  if (o.delYears && o.delYears<6) add("info",`Only ${o.delYears} years of history in the free data, so DELIVERED is a short-term number.`);
  if (financial && bal.equity>0 && o.mcap) o.pb = o.mcap/(bal.equity*fx);

  /* ---- completeness checklist ---- */
  const L=o.list, chk=(ok,t,na,note)=>L.push({s: na?"na": ok?"y":"n", t, note});
  chk(!!p,"Current price");
  chk(Y.some(y=>y.ocf!=null),"Cash from the business", financial);
  chk(Y.some(y=>y.capex!=null),"Investment spending (subtracted)", financial);
  chk(Y.some(y=>y.sbc!=null),"Stock pay to employees (subtracted)", financial);
  chk(financial || (debt!=null && cash!=null),"Debt and cash", financial);
  chk(!!o.shares,"Number of shares (all share classes)");
  chk(o.shG!=null,"Share count history (dilution / buybacks)");
  chk(o.delYears>=8,"Long history (8+ years)");
  const usFiler = fin==="USD" && !sym.includes(".");
  chk(o.cross!=null && Math.abs(o.cross)<0.02,"Matches official filing", !usFiler, usFiler ? (f.sec?"":"SEC data couldn't be fetched") : "no free official source outside the US");
  o.bad = F.filter(x=>x.lv==="bad").length; o.warn = F.filter(x=>x.lv==="warn").length;
  o.score = o.bad*10 + o.warn;
  return o;
}

/* ---------- rendering ---------- */
const readTag = r=>({lo:'<span class="tag t-lo">ASKS LITTLE</span>',fair:'<span class="tag t-fair">IN LINE</span>',hi:'<span class="tag t-hi">ASKS A LOT</span>',na:'<span class="tag t-na">N/A</span>'}[r]);
const impTxt = v=> v==null?"—": v===Infinity?">100%": v===-Infinity?"<−50%": pct(v);
function dots(o){
  const total = Math.max(o.list.filter(x=>x.s!=="na").length,1), good = o.list.filter(x=>x.s==="y").length;
  const w = o.bad?`<span class="r"> ${o.bad}✖</span>`:"", y = o.warn?`<span class="y"> ${o.warn}▲</span>`:"";
  return `<span class="checks ${good===total?"g":"d"}" title="${good} of ${total} inputs present">${good}/${total}✓</span>${w}${y}`;
}

function render(){
  if (!FUND) return;
  const order = FUND.order || Object.keys(FUND.stocks);
  ROWS = order.map((s,i)=>Object.assign(analyse(s),{i:i+1}));
  const k = st.sort, d = st.dir;
  const key = o=> k==="sym"?o.sym : k==="name"?o.name : k==="flags"?o.score : k==="imp"?(o.imp==null?null:isFinite(o.imp)?o.imp:(o.imp>0?9:-9)) : o[k];
  const sorted = ROWS.slice().sort((a,b)=>{ const x=key(a), y=key(b);
    if (x==null && y==null) return a.i-b.i; if (x==null) return 1; if (y==null) return -1;
    return (x<y?-1:x>y?1:0)*d; });
  root.querySelectorAll("th[data-k]").forEach(th=>{ th.querySelector(".s")?.remove(); if(th.dataset.k===k) th.insertAdjacentHTML("beforeend",`<span class="s">${d>0?"▲":"▼"}</span>`); });
  $("#tb").innerHTML = sorted.length ? sorted.map(o=>`
    <tr class="row${SEL===o.sym?" sel":""}" data-s="${esc(o.sym)}">
      <td class="sym">${esc(o.sym)}<span class="nm2" title="${esc(o.name)}">${esc(o.name)}</span></td>
      <td class="num">${pxf(o.price)} <span class="pill">${esc(o.ccy||"")}</span></td>
      <td class="num ${o.day>0?"g":o.day<0?"r":"d"}">${pct(o.day,1,true)}</td>
      <td class="num">${pct(o.yld)}</td>
      <td class="num y">${impTxt(o.imp)}</td>
      <td class="num">${pct(o.del)}<span class="pill">${o.delYears?o.delYears+"Y":""}${o.delWhat!=="revenue"?" BV":""}</span></td>
      <td class="num ${o.gap>=0.03?"g":o.gap<=-0.03?"r":"a"}">${o.gap==null?"—":pts(o.gap)}</td>
      <td>${readTag(o.reading)}</td>
      <td>${dots(o)}</td>
      <td><button class="x" data-rm="${esc(o.sym)}" title="Remove">×</button></td>
    </tr>`).join("") : `<tr><td colspan="10" class="empty">No data yet. The robot fills this in on its first run (a few minutes after setup).</td></tr>`;
  bottomLine();
  chips();
  publish();
  if (SEL) renderDetail(SEL);
}

function bottomLine(){
  const c = {lo:0,fair:0,hi:0,na:0}; ROWS.forEach(o=>c[o.reading]++);
  const red = ROWS.filter(o=>o.bad).length;
  const lo = ROWS.filter(o=>o.reading==="lo").sort((a,b)=>b.gap-a.gap).slice(0,3).map(o=>o.sym);
  const hi = ROWS.filter(o=>o.reading==="hi").sort((a,b)=>a.gap-b.gap).slice(0,3).map(o=>o.sym);
  let t = `At a ${st.rr}% required return, <b class="g">${c.lo}</b> of ${ROWS.length} stocks are priced for less growth than they have delivered${lo.length?` (most: ${lo.join(", ")})`:""}, <b class="y">${c.fair}</b> are roughly in line, and <b class="r">${c.hi}</b> need more growth than they've shown${hi.length?` (most: ${hi.join(", ")})`:""}.`;
  if (c.na) t += ` ${c.na} can't be valued this way.`;
  if (red) t += ` <span class="r">${red} have red data checks. Look at those before trusting their numbers.</span>`;
  $("#bottom").innerHTML = ROWS.length? t : "No stocks on the list.";
  $("#stats").innerHTML = `<div><b class="g">${c.lo}</b>ASKS LITTLE</div><div><b class="y">${c.fair}</b>IN LINE</div><div><b class="r">${c.hi}</b>ASKS A LOT</div><div><b class="d">${c.na}</b>N/A</div>`;
}

function chips(){
  const set=(id,label,iso,okH,badH)=>{ const el=$(id), h=ageH(iso);
    el.className="chip"+(h>badH?" dead":h>okH?" stale":"");
    el.innerHTML=`<span class="dot"></span>${label} <b>${fmtDate(iso)}</b>`; };
  // prices: weekends/nights are expected gaps
  set("#chipPx","PX", PX&&PX.updated, 1.5, 72);
  set("#chipFig","FIGURES", FUND&&FUND.updated, 30, 72);
}

function renderDetail(sym){
  const o = ROWS.find(x=>x.sym===sym); if(!o){ $("#detail").classList.remove("show"); return; }
  const el = $("#detail"); el.classList.add("show");
  const r = st.rr/100, tg = st.tg/100, c=o.ccy;
  if (o.missing){ el.innerHTML = `<div class="dhead"><span class="sym">${esc(sym)}</span><span class="d">${esc(o.flags[0].t)}</span></div>`; return; }
  const def = o.del!=null ? Math.min(Math.max(Math.round(o.del*200)/2,0),15) : 5;
  const g = (st.guess[sym]!=null ? st.guess[sym] : def);
  const val = o.base>0 && o.shares ? (pv(o.base,g/100,r,tg)-o.netDebt)/o.shares : null;
  const diff = (val!=null && o.price) ? o.price/val-1 : null;

  const napkin = o.base>0 && o.target ? `
    <p>At <b class="a">${pxf(o.price)} ${esc(c)}</b> per share you pay <b>${money(o.mcap,c)}</b> for the whole company${o.method==="cash"&&o.netDebt? (o.netDebt>0? `, plus <b>${money(o.netDebt,c)}</b> of net debt you take on` : `, minus <b>${money(-o.netDebt,c)}</b> of net cash it already holds`):""}. That's <b>${money(o.target,c)}</b> in total.</p>
    <p>It made <b>${money(o.base,c)}</b> of ${o.baseLabel}.</p>
    <div class="eq">cash yield = ${money(o.base,c)} ÷ ${money(o.target,c)} = <b>${pct(o.yld)}</b><br>
    your return ${st.rr}% − cash yield ${pct(o.yld)} ≈ <b>${o.yld!=null?pct(r-o.yld):"—"}</b> growth needed (napkin)<br>
    careful version (10 yrs, then ${st.tg}% forever): <b>${impTxt(o.imp)}</b> a year</div>
    ${(o.yld!=null && o.imp!=null && isFinite(o.imp) && Math.abs(o.imp-(r-o.yld))>0.02) ? `<p class="d">Why the two growth numbers differ: the napkin assumes growth lasts forever. The careful version only lets it last 10 years before it slows to ${st.tg}%, so ${o.imp>r-o.yld?"those 10 years have to grow faster to make up for it":"the 10 years can grow slower"}.</p>` : ""}
    <p>Over the last ${o.delYears||"?"} years, ${o.delWhat} grew <b>${pct(o.del)}</b> a year (${o.delSrc}). ${o.reading==="lo"?'<span class="g">So the price needs less growth than the company has delivered.</span>':o.reading==="hi"?'<span class="r">So the price needs more growth than the company has delivered so far.</span>':o.reading==="fair"?'<span class="y">The price roughly matches its track record.</span>':""}</p>
    ${o.pb?`<p>Price-to-book: <b>${o.pb.toFixed(2)}×</b> (the price compared with the company's net assets on paper).</p>`:""}`
    : `<p class="r">No positive ${o.method==="cash"?"free cash":"profit"} to work with, so the price can't be explained with this method.</p>${o.pb?`<p>Price-to-book: <b>${o.pb.toFixed(2)}×</b></p>`:""}`;

  const grs=[0,3,6,9,12,15], rrs=[st.rr-1,st.rr,st.rr+1];
  const sens = o.base>0 && o.shares ? `<table class="mini"><tr><th class="l">growth ↓ / return →</th>${rrs.map(x=>`<th>${x}%</th>`).join("")}</tr>${
    grs.map(gg=>`<tr><td class="d">${gg}% / yr</td>${rrs.map(rx=>{ const v=(pv(o.base,gg/100,rx/100,tg)-o.netDebt)/o.shares;
      const cl = v>=o.price*1.1?"cell-g":v<=o.price*0.9?"cell-r":"cell-a"; return `<td class="num ${cl}">${pxf(v)}</td>`;}).join("")}</tr>`).join("")
    }</table><div class="src">Value per share in ${esc(c)}. Green: at least 10% above today's price. Red: at least 10% below.</div>` : `<div class="d">—</div>`;

  const hist = `<table class="mini"><tr><th class="l">YEAR END</th><th>REVENUE</th><th>OP MARGIN</th><th>${o.method==="cash"?"FREE CASH*":"PROFIT"}</th><th>STOCK PAY</th><th>SHARES</th></tr>${
    o.Y.slice().reverse().map(y=>`<tr><td class="d">${y.end}</td><td class="num">${money(y.revenue)}</td><td class="num">${pct(y.margin)}</td><td class="num ${(o.method==="cash"?y.owner:y.net_income)<0?"r":""}">${money(o.method==="cash"?y.owner:y.net_income)}</td><td class="num">${y.sbc!=null&&y.ocf>0?pct(y.sbc/y.ocf,0):"—"}</td><td class="num">${money(y.diluted_shares||y.shares_bs)}</td></tr>`).join("")
    }</table><div class="src">${esc(c)}${o.f.fin_currency&&o.f.fin_currency!==c?` (converted from ${esc(o.f.fin_currency)})`:""}. ${o.method==="cash"?"*Cash from the business − investment spending − stock pay. ":""}Stock pay as % of operating cash flow.</div>`;

  const secLine = o.f.sec ? `SEC filings (CIK ${o.f.sec.cik}): ${o.f.sec.revenue.length} years of revenue` : (o.f.fin_currency==="USD"&&!o.sym.includes(".")?"SEC cross-check unavailable this time":"No official cross-check for non-US companies in the free version");
  el.innerHTML = `
  <div class="dhead"><span class="sym">${esc(sym)}</span><span class="nm">${esc(o.name)}</span>
    <span class="meta">${esc(o.f.sector||"")}${o.f.industry?" · "+esc(o.f.industry):""}${o.f.country?" · "+esc(o.f.country):""}</span>
    <span class="spacer"></span><button class="btn ghost" id="closeD">CLOSE ✕</button></div>
  <div class="grid">
    <div>
      <div class="box napkin"><h3>THE NAPKIN — WHAT IS THE PRICE BETTING ON?</h3><div class="in">${napkin}</div></div>
      <div class="box" style="margin-top:14px"><h3>YOUR GUESS — WHAT IS IT WORTH IF IT GROWS …</h3><div class="in">
        <div class="guess"><input type="range" id="gs" min="-5" max="25" step="0.5" value="${g}"><span class="val y" style="font-weight:600">${g}% / yr</span>
          <span class="d">for 10 yrs, then ${st.tg}% · your return ${st.rr}%</span></div>
        ${val!=null?`<div><span class="big ${diff<=-0.1?"g":diff>=0.1?"r":"y"}">${pxf(val)} ${esc(c)}</span> <span class="d">per share →</span> today's price is <b class="${diff<=-0.1?"g":diff>=0.1?"r":"y"}">${diff<0?pct(-diff,0)+" below":pct(diff,0)+" above"}</b> that.</div>`:`<div class="d">Not possible without positive ${o.method==="cash"?"free cash":"profit"}.</div>`}
        <div class="src">Start value = delivered growth (capped 0–15%). Your setting is remembered on this device. <a href="#" id="gReset">reset</a></div>
        <div style="margin-top:12px">${sens}</div>
      </div></div>
    </div>
    <div>
      <div class="box"><h3>IS THE RESULT TRUSTWORTHY? — CHECKS</h3><div class="in">
        <ul class="flags">${o.flags.length? o.flags.map(x=>`<li><span class="lv ${x.lv}">${{bad:"RED",warn:"LOOK",ok:"GOOD",info:"NOTE"}[x.lv]}</span><span>${esc(x.t)}</span></li>`).join("") : `<li><span class="lv ok">GOOD</span><span>No warnings.</span></li>`}</ul>
      </div></div>
      <div class="box" style="margin-top:14px"><h3>WHAT WENT INTO IT — COMPLETENESS</h3><div class="in">
        <ul class="cl">${o.list.map(x=>`<li><span class="ic ${x.s==="y"?"g":x.s==="n"?"r":"f"}">${x.s==="y"?"✓":x.s==="n"?"✗":"–"}</span><span class="${x.s==="na"?"f":""}">${esc(x.t)}${x.note?` <span class="d">(${esc(x.note)})</span>`:x.s==="na"?" (not used for this type of company)":""}</span></li>`).join("")}</ul>
      </div></div>
      <div class="box" style="margin-top:14px"><h3>THE RAW NUMBERS</h3><div class="in">${hist}
        <div class="src">Sources: Yahoo Finance (figures fetched ${fmtDate(o.f.fetched)}, price ${fmtDate(o.p&&o.p.time)}) · ${secLine}.</div></div></div>
    </div>
  </div>`;
  $("#closeD").onclick = ()=>{ SEL=null; el.classList.remove("show"); render(); };
  $("#gs").oninput = e=>{ st.guess[sym]=+e.target.value; save(); renderDetail(sym); };
  $("#gReset").onclick = e=>{ e.preventDefault(); delete st.guess[sym]; save(); renderDetail(sym); };
}

/* ---------- controls ---------- */
function syncControls(){
  $("#rr").value=st.rr; $("#rrV").textContent=st.rr.toFixed(1)+"%";
  $("#tg").value=st.tg; $("#tgV").textContent=st.tg.toFixed(1)+"%";
  root.querySelectorAll("#base button").forEach(b=>b.classList.toggle("on",b.dataset.v===st.base));
}
$("#rr").oninput=e=>{ st.rr=+e.target.value; if(st.tg>=st.rr-1) st.tg=st.rr-1.5; save(); syncControls(); render(); };
$("#tg").oninput=e=>{ st.tg=Math.min(+e.target.value, st.rr-1.5); save(); syncControls(); render(); };
root.querySelectorAll("#base button").forEach(b=>b.onclick=()=>{ st.base=b.dataset.v; save(); syncControls(); render(); });
root.querySelectorAll("th[data-k]").forEach(th=>th.onclick=()=>{ const k=th.dataset.k; st.dir = st.sort===k ? -st.dir : (k==="sym"||k==="name"||k==="i"?1:-1); st.sort=k; save(); render(); });
$("#tb").onclick=e=>{
  const rm = e.target.closest("[data-rm]");
  if (rm){ e.stopPropagation(); const s=rm.dataset.rm;
    if (confirm(`Remove ${s} from the value page?\n\nGitHub opens a pre-filled form. Click the green "Create" button there.`)) openIssue("remove: "+s);
    return; }
  const tr = e.target.closest("tr.row"); if(!tr) return;
  SEL = SEL===tr.dataset.s ? null : tr.dataset.s; render();
  if (SEL) $("#detail").scrollIntoView({behavior:"smooth",block:"start"});
};
function openIssue(title){
  const body = "Created by the + ADD / × button on the value page. Just click **Create**. The robot answers here and closes this automatically.";
  window.open(`https://github.com/${REPO}/issues/new?title=${encodeURIComponent(title)}&body=${encodeURIComponent(body)}`,"_blank","noopener");
}
$("#addBtn").onclick=()=>{ $("#modal").classList.add("show"); $("#addIn").value=""; setTimeout(()=>$("#addIn").focus(),30); };
$("#addCancel").onclick=()=>$("#modal").classList.remove("show");
$("#addGo").onclick=()=>{ const v=$("#addIn").value.trim(); if(!v) return; openIssue("add: "+v); $("#modal").classList.remove("show"); };
$("#addIn").onkeydown=e=>{ if(e.key==="Enter") $("#addGo").click(); if(e.key==="Escape") $("#addCancel").click(); };

/* ---------- data ---------- */
async function load(){
  const bust = "?t="+Date.now();
  try{
    const [f,p] = await Promise.all([fetch(BASE+"data/fundamentals.json"+bust).then(r=>r.ok?r.json():null), fetch(BASE+"data/prices.json"+bust).then(r=>r.ok?r.json():null)]);
    FUND = f || {stocks:{},order:[]}; PX = p || {prices:{}};
  }catch(e){ FUND = FUND || {stocks:{},order:[]}; PX = PX || {prices:{}}; }
  render();
}
$("#howBtn").onclick=()=>{ const h=$("#help"); h.open=true; h.scrollIntoView({behavior:"smooth",block:"start"}); };
syncControls(); load(); timer = setInterval(load, 5*60*1000);

function publish(){
  if (!onSummary) return;
  const c = {lo:0,fair:0,hi:0,na:0}; ROWS.forEach(o=>c[o.reading]++);
  onSummary({counts:c, total:ROWS.length, red:ROWS.filter(o=>o.bad).length, rr:st.rr,
    lo:ROWS.filter(o=>o.reading==="lo").sort((a,b)=>b.gap-a.gap).map(o=>o.sym),
    hi:ROWS.filter(o=>o.reading==="hi").sort((a,b)=>a.gap-b.gap).map(o=>o.sym),
    updated: FUND && FUND.updated, pxUpdated: PX && PX.updated});
}
}

window.ValueApp = {mount};
})();
