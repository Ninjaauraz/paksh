/* How Paksh search finds and orders stories. The ranking is the one measured in UX-001A, unchanged (tools/ux/search_eval.js). Loaded only on /search. */
(function(){
    const searchNorm=(x)=>String(x||"").normalize("NFKD").replace(/[\u0300-\u036f\u093c\u200c\u200d]/g,"").toLowerCase();
    // A text as plain words: " supreme court grants bail ". Dots in U.S., the 's of India's and commas in 8,000 go;
    // two ways of writing one Hindi sound (हिन्दी/हिंदी, चाँद/चांद, ज़/ज) become one. Written for speed: it runs over 18,000 stories.
    const _plain=(x)=>{ let v=String(x||""); if(!v) return "";
      if(/[.,'\u2019]/.test(v)) v=v.replace(/\b([A-Za-z])\.(?=[A-Za-z]\b\.?)/g,"$1").replace(/['\u2019]s\b/gi,"").replace(/([0-9]),(?=[0-9])/g,"$1");
      if(/[^\x00-\x7f\u0900-\u0957\u0960-\u097f\u2000-\u206f\u20b9]/.test(v)) v=searchNorm(v); else v=v.toLowerCase();
      if(/[\u0900-\u097f]/.test(v)) v=v.replace(/[\u093c\u200c\u200d]/g,"").replace(/\u0901/g,"\u0902").replace(/[\u0928\u092e]\u094d(?=[\u0915-\u092d])/g,"\u0902");
      return (v.match(/[0-9]+(?:\.[0-9]+)+|[a-z0-9\u0900-\u0963\u0966-\u097f]+/g)||[]).join(" "); };
    // One form for bank/banks, city/cities, किसान/किसानों. Only words that can change are looked at.
    const _one=(w)=>/s$/.test(w) ? (/ies$/.test(w)&&w.length>4?w.slice(0,-3)+"y":/(ss|sh|ch|x|z)es$/.test(w)?w.slice(0,-2):/[sui]s$/.test(w)?w:w.slice(0,-1))
      : w.replace(/\u093f\u092f(\u094b|\u093e)\u0902$/,"\u0940").replace(/(\u094b|\u0947)\u0902$/,"");
    const _stem=(line)=>line.replace(/\b[a-z]{3,}s\b|[\u0900-\u0963]{2,}[\u094b\u0947\u093e]\u0902(?![\u0900-\u0963])/g,_one);
    const _SMALL=new Set("a an the of in on at to for and or is are was by with from as का की के को में से पर है हैं और या ने".split(" "));
    // Two names for one thing. Kept short and by hand: [what readers type, what headlines say].
    const _NAMES=[["chief minister","cm"],["prime minister","pm"],["supreme court","sc"],["high court","hc"],["bangalore","bengaluru"],["bombay","mumbai"],["calcutta","kolkata"],["madras","chennai"],["gurgaon","gurugram"],["allahabad","prayagraj"],["dilli","delhi"],["bharat","india"],["artificial intelligence","ai"],["income tax","it"],["fuel price","petrol price"],["accident","crash"],["आंदोलन","प्रदर्शन"],["भाव","कीमत"]];
    const _seen=new Map();   // a story's words, kept between questions; made once
    const _words4=(e)=>{ const k=e.id+"|"+(e.summary?1:0); let d=_seen.get(k);
      if(!d||d.t!==e.title){ const h=" "+_plain(e.title)+" | "+_plain(e.title_hi)+" ", b=e.summary||e.summary_hi?" "+_plain(e.summary)+" | "+_plain(e.summary_hi)+" ":"";
        d={t:e.title, raw:/\.[A-Z]/.test(e.title||"")?e.title.replace(/\b([A-Z])\.(?=[A-Z]\b\.?)/g,"$1"):e.title||"", h, hs:_stem(h), b, bs:_stem(b)}; _seen.set(k,d); }
      return d; };
    // Read many stories in short steps, so a slow phone keeps answering taps meanwhile.
    const readAhead=(rows)=>new Promise(done=>{ let i=0; const step=()=>{ const end=performance.now()+12; while(i<rows.length&&performance.now()<end) _words4(rows[i++]); if(i<rows.length) setTimeout(step,0); else done(rows); }; step(); });
    // One letter wrong, missing, extra or swapped.
    const _near=(a,b)=>{ if(Math.abs(a.length-b.length)>1||a===b) return false; let i=0; while(i<a.length&&a[i]===b[i]) i++; let x=a.length-1,y=b.length-1; while(x>=i&&y>=i&&a[x]===b[y]){ x--; y--; }
      return (x-i<1&&y-i<1)||(x-i===1&&y-i===1&&a[i]===b[y]&&a[x]===b[i]); };
    /* How a story is found. Every word of the question must be there, as a WHOLE word (bank finds banks, never "banker's" or
       "powered"). In the headline it counts more than in the summary; the exact phrase counts most; among equals the newest is first.
       Only if a word is hardly ever there as a whole word is it read as a beginning ("elect" while typing) or a misspelling ("cort").
       Short names in capitals (US, AI, WHO) mean the capitals, when headlines use them so. */
    const rankSearch=(events,q)=>{
      const asked=_plain(q).split(" ").filter(Boolean); if(!asked.length) return [];
      const docs=events.map(_words4);
      const main=asked.filter(w=>!_SMALL.has(w)); const words=main.length?main:asked;
      const whole=(w)=>{ const f=" "+w+" ", g=" "+_stem(w)+" "; return { in:(d)=>d.h.includes(f)?10:d.hs.includes(g)?9:d.b.includes(f)?3:d.bs.includes(g)?2.5:0 }; };
      const read=(w)=>{
        const it=whole(w);
        if(/^[a-z]{2,3}$/.test(w)){ const caps=new RegExp("\\b"+w.toUpperCase()+"\\b"); let n=0,m=0;
          docs.forEach(d=>{ if(d.h.includes(" "+w+" ")){ m++; if(caps.test(d.raw)) n++; } });
          if(n>=5&&n>=m*0.3) return { in:(d)=>d.h.includes(" "+w+" ")?(caps.test(d.raw)?10:0):0 }; }
        let hits=0; for(const d of docs) if(it.in(d)>0&&++hits>=10) return it;
        // Hardly known as a whole word, so probably still being typed: take beginnings too, after the whole words.
        if(w.length>=3&&docs.some(d=>d.h.includes(" "+w))) return { in:(d)=>it.in(d)||(d.h.includes(" "+w)?6:d.b.includes(" "+w)?2:0) };
        if(hits) return it;
        if(w.length>=4){ const n=new Map(); docs.forEach(d=>new Set(d.h.split(" ")).forEach(x=>{ if(x.length>=3&&_near(w,x)) n.set(x,(n.get(x)||0)+1); }));
          const like=Array.from(n).sort((a,b)=>b[1]-a[1]).slice(0,4).map(x=>whole(x[0])); if(like.length) return { in:(d)=>Math.max(...like.map(x=>x.in(d)))*0.6 }; }
        return it; };
      // The question itself, then the same question with the other name put in.
      const line=" "+words.join(" ")+" "; const forms=[words];
      _NAMES.forEach(([a,b])=>[[a,b],[b,a]].forEach(([x,y])=>{ if(line.includes(" "+x+" ")) forms.push(line.replace(" "+x+" "," "+y+" ").trim().split(" ")); }));
      const best=new Map();
      forms.forEach((form,n)=>{ const parts=form.map(read), phrase=" "+_stem(form.join(" "))+" ";
        docs.forEach((d,i)=>{ let sum=0, low=10;
          for(const p of parts){ const v=p.in(d); if(!v) return; sum+=v; low=Math.min(low,v); }
          let s=sum/parts.length+(low>=6?3:0);
          if(parts.length>1){ if(d.hs.includes(phrase)) s+=6; else if(d.bs.includes(phrase)) s+=4; }
          if(n) s-=1; if(s>(best.get(i)||-1)) best.set(i,s); }); });
      return Array.from(best).map(([i,s])=>[Math.round(s*2)/2,String(events[i].published_at||""),events[i]])
        .sort((a,b)=>b[0]-a[0]||(a[1]<b[1]?1:a[1]>b[1]?-1:0)).map(x=>x[2]);
    };

const J=async u=>{const r=await fetch(u);if(!r.ok)throw new Error('HTTP '+r.status);return r.json()};
const rows=d=>d.rows.map(r=>({id:r[0],title:r[1],title_hi:r[2],topic:r[3],published_at:r[6],n:r[7]}));
let pool=null,older='',first=null,second=null;
window.PakshSearch={
 /* newest stories first; the old ones follow in the background, because they are twenty times as much to download */
 open(){return first=first||J('/data/search-index.json').then(async d=>{pool=await readAhead(rows(d));older=d.older?'loading':''}).catch(e=>{first=null;throw e})},
 rest(){if(older!=='loading'&&older!=='error')return Promise.resolve();older='loading';return second=second||J('/data/search-index-older.json').then(async d=>{const have=new Set(pool.map(e=>e.id));pool=pool.concat(await readAhead(rows(d).filter(e=>!have.has(e.id))));older=''}).catch(()=>{second=null;older='error'})},
 state:()=>older,reset(){first=second=pool=null;older=''},find:q=>pool?rankSearch(pool,q):[]};
})();
