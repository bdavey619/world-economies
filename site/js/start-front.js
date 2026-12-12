// Front page pieces for the Option A layout: the hero tile map, the event-card strip,
// big-number stats and the "updated" date. Every number is read from site/data/.
(function(){
function el(tag,cls,txt){const e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e;}
function busy(node,ids){node.classList.toggle('dash-skeleton',ids.some(i=>dash.data(i).status==='loading'));}
function ok(ids){return ids.every(i=>dash.data(i).status==='ok');}
const MONTHS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];

// Tile map: each economy placed roughly by geography (column, row on an 8 x 4 grid).
const TILES={'United States':['US',1,2],'Mexico':['MX',1,3],'Brazil':['BR',2,4],'United Kingdom':['UK',4,1],'Germany':['DE',5,1],'Nigeria':['NG',4,3],'Saudi Arabia':['SA',5,2],'India':['IN',6,3],'China':['CN',7,2],'Vietnam':['VN',7,3],'South Korea':['KR',8,1],'Japan':['JP',8,2]};
function money(b){return '$'+(b/1000).toFixed(1)+'T';}
dash.draw('tilemap',node=>{const ids=['personalities','gdp_size'];busy(node,ids);node.replaceChildren();if(!ok(ids))return;
  const year=+node.dataset.year||2024;
  dash.data('personalities').data.forEach(p=>{const t=TILES[p.country];if(!t)return;
    const g=dash.data('gdp_size').data.find(r=>r.country===p.country&&+r.year===year);
    const a=el('a','tile');a.href='#profile';a.dataset.country=p.country;
    a.style.gridColumn=t[1];a.style.gridRow=t[2];
    const c=window.TW_LENS?window.TW_LENS.color(p.country):null;if(c)a.style.background=c;
    const gdp=g?money(+g.gdp_b):'—';
    a.setAttribute('aria-label',p.country+', '+p.type+'. GDP '+gdp+' in '+year+'. Open its profile.');
    a.title=p.country;
    a.append(el('span','tile-code',t[0]),el('span','tile-gdp',gdp));
    a.addEventListener('click',()=>{const s=document.getElementById('tw-country');if(s){s.value=p.country;s.dispatchEvent(new Event('change'));}});
    node.appendChild(a);});
});

// Big numbers. data-pick: 'last' (newest row by data-order, default year), 'max' (largest data-field),
// or 'field=value'. data-fmt: 'k' (signed thousands), 'pct' (rounded %), 'date', or text by default.
function pick(node){const rows=dash.data(node.dataset.source).data;const f=node.dataset.field,how=node.dataset.pick||'last';
  if(how==='max'){const by=node.dataset.by||f;return rows.filter(r=>r[by]!=null&&r[by]!=='').reduce((m,r)=>!m||+r[by]>+m[by]?r:m,null);}
  if(how.includes('=')){const p=how.split('=');return rows.find(r=>String(r[p[0]])===p[1]);}
  const o=node.dataset.order||'year';const has=rows.filter(r=>r[f]!=null&&r[f]!=='');if(!has.length)return null;if(!(o in has[0]))return has[has.length-1];return rows.filter(r=>r[f]!=null&&r[f]!=='').reduce((m,r)=>!m||String(r[o]).localeCompare(String(m[o]),undefined,{numeric:true})>0?r:m,null);}
dash.draw('stat',node=>{const id=node.dataset.source;busy(node,[id]);if(!ok([id])){node.textContent='—';return;}
  const r=pick(node);const v=r?r[node.dataset.field]:null;if(v==null||v===''){node.textContent='—';return;}
  const fmt=node.dataset.fmt;const dec=+(node.dataset.dec||0);
  if(fmt==='k'){const n=+v;node.textContent=(n<0?'−':n>0?'+':'')+Math.abs(n).toFixed(dec)+'K';}
  else if(fmt==='pct'){node.textContent=(+v).toFixed(dec)+'%';}
  else if(fmt==='date'){const d=String(v).split('-');node.textContent=d.length===3?MONTHS[+d[1]-1]+' '+(+d[2])+', '+d[0]:String(v);}
  else node.textContent=String(v);
});

// Event cards: mark this month's featured card from play_news.csv.
dash.draw('news_cards',node=>{busy(node,['play_news']);const d=dash.data('play_news');const f=d.status==='ok'&&d.data.length?d.data[0]:null;
  node.querySelectorAll('[data-card]').forEach(a=>{const on=!!f&&a.dataset.card===f.card;a.classList.toggle('news',on);const k=a.querySelector('.ev-k');if(k)k.textContent=on?'In the news':k.dataset.n;});
});
})();
