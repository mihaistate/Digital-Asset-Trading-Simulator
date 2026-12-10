const $=id=>document.getElementById(id);
let latest=null,history=[],lastTime='';
const money=v=>Number(v).toLocaleString('en-US',{style:'currency',currency:'USD'});
const text=(tag,value,cls='')=>{const el=document.createElement(tag);el.textContent=value;el.className=cls;return el;};
async function post(path,body){const headers={'Content-Type':'application/json'};
if($('token').value) headers.Authorization='Bearer '+$('token').value;
const response=await fetch(path,{method:'POST',headers,body:JSON.stringify(body)});
const data=await response.json();if(!response.ok)throw Error(data.error);return data;}
function message(s){$('message').textContent=s;}
$('type').onchange=()=>{$('limit-label').hidden=$('type').value!=='limit';};
$('order').onsubmit=async ev=>{ev.preventDefault();
const data=Object.fromEntries(new FormData(ev.target));
if(data.type==='market') delete data.limit_price;data.product='BTC-USD';data.client_order_id=crypto.randomUUID();data.source='dashboard';
try{const o=await post('/api/orders',data);message(o.id+' · '+o.status+(o.reason?' · '+o.reason:''));}catch(e){message(e.message);}};
$('halt').onclick=async()=>{try{await post('/api/risk/halt',{enabled:true});message('Trading halted; open orders cancelled.');}catch(e){message(e.message);}};
$('resume').onclick=async()=>{try{await post('/api/risk/halt',{enabled:false});message('Trading resumed.');}catch(e){message(e.message);}};
function render(s){latest=s;const p=s.portfolio;$('status').textContent=s.halted?'HALTED':s.stale?'WAITING / STALE':s.mode.toUpperCase()+' · SYNCHRONIZED';$('status').style.color=s.stale||s.halted?'#ff8796':'#51dab0';$('feed').textContent=s.feed_message;
const metrics=[['MID / BTC',money(s.mid)],['EQUITY',money(p.equity)],['AVAILABLE CASH',money(p.available_cash)],['POSITION / BTC',p.position],['REALIZED P&L',money(p.realized_pnl)],['UNREALIZED P&L',money(p.unrealized_pnl)]];$('metrics').replaceChildren(...metrics.map(([k,v])=>{const el=text('div','','metric');el.append(text('small',k),text('strong',v));return el;}));
$('spread').textContent='Spread '+money(s.spread);for(const side of ['bids','asks']){$(side).replaceChildren(...s[side].slice(0,10).map(l=>{const row=text('div','','level');row.append(text('span',Number(l.price).toFixed(2),side==='bids'?'buy':'sell'),text('small',Number(l.quantity).toFixed(5)+' / '+Number(l.available).toFixed(5)));return row;}));}
$('orders').replaceChildren(...s.orders.slice().reverse().map(o=>{const row=document.createElement('tr');
const id=text('td',o.id);id.append(text('small',o.source||'manual'));row.append(id,text('td',o.side+' / '+o.type,o.side),text('td',o.quantity),text('td',o.filled_quantity),text('td',o.type==='limit'?o.limit_price:'—'));
const status=text('td',o.status);if(o.reason)status.append(text('small',o.reason));row.append(status);
const action=text('td','');if(['OPEN','PARTIALLY_FILLED'].includes(o.status)){const b=text('button','Cancel');b.onclick=async()=>{try{await post('/api/orders/'+o.id+'/cancel',{});}catch(e){message(e.message);}};action.append(b);}row.append(action);return row;}));
$('fills').replaceChildren(...s.fills.slice().reverse().map(f=>{const r=document.createElement('tr');for(const v of [f.order_id,f.side,f.quantity,f.price,f.fee])r.append(text('td',v));return r;}));$('events').replaceChildren(...s.events.slice(-35).reverse().map(e=>text('div',new Date(e.time).toLocaleTimeString()+' · '+e.type+' · '+e.message)));
if(s.updated_at!==lastTime&&Number(s.mid)>0){history.push(Number(s.mid));history=history.slice(-150);lastTime=s.updated_at;}draw();}
function draw(){const c=$('chart'),r=c.getBoundingClientRect();c.width=Math.max(200,r.width*devicePixelRatio);c.height=150*devicePixelRatio;const ctx=c.getContext('2d');if(history.length<2)return;const low=Math.min(...history)-5,high=Math.max(...history)+5;ctx.strokeStyle='#51dab0';ctx.lineWidth=2*devicePixelRatio;ctx.beginPath();history.forEach((v,i)=>{const x=i/(history.length-1)*c.width,y=(1-(v-low)/(high-low))*(c.height-20)+10;i?ctx.lineTo(x,y):ctx.moveTo(x,y);});ctx.stroke();}
const stream=new EventSource('/api/events');stream.addEventListener('state',event=>render(JSON.parse(event.data)));stream.onerror=()=>{$('status').textContent='Connection lost; reconnecting…';};window.addEventListener('resize',draw);
