/* Reading a reader's own account list while the new pages are open. Loaded only when this browser is already signed in.
   Signing in, the code email and the account page stay in /static/account.js. The key is the public one, guarded by
   row-level security, the same as there. */
(function(){
const U='__SUPABASE_URL__',K='__SUPABASE_KEY__',LS='paksh-auth';
const read=()=>{try{return JSON.parse(localStorage.getItem(LS)||'null')}catch(e){return null}},write=s=>{try{s?localStorage.setItem(LS,JSON.stringify(s)):localStorage.removeItem(LS)}catch(e){}};
let busy=null;
async function ensure(){const s=read();if(!s||!s.refresh_token)return null;if((s.expires_at||0)-Date.now()/1000>=120)return s;
 busy=busy||(async()=>{const r=await fetch(U+'/auth/v1/token?grant_type=refresh_token',{method:'POST',headers:{apikey:K,'Content-Type':'application/json'},body:JSON.stringify({refresh_token:s.refresh_token})});
  if(r.status===400||r.status===401||r.status===403){write(null);const e=new Error('expired');e.expired=1;throw e}if(!r.ok)throw new Error('HTTP '+r.status);const b=await r.json(),n={access_token:b.access_token,refresh_token:b.refresh_token,expires_at:Math.floor(Date.now()/1000)+(b.expires_in||3600),user:b.user||s.user||null};write(n);return n})();
 try{return await busy}finally{busy=null}}
async function db(path,o){const s=await ensure();if(!s)throw new Error('signed out');const r=await fetch(U+'/rest/v1'+path,Object.assign({},o,{headers:Object.assign({apikey:K,Authorization:'Bearer '+s.access_token,'Content-Type':'application/json'},(o||{}).headers||{})}));if(!r.ok)throw new Error('HTTP '+r.status);return (r.headers.get('content-type')||'').includes('json')?r.json():null}
const uid=()=>{const s=read();return s&&s.user?s.user.id:null},up=(t,b)=>db('/'+t,{method:'POST',headers:{Prefer:'resolution=merge-duplicates,return=minimal'},body:JSON.stringify(Object.assign({user_id:uid()},b))}),rm=(t,id)=>db('/'+t+'?story_id=eq.'+encodeURIComponent(String(id)),{method:'DELETE',headers:{Prefer:'return=minimal'}});
const st=e=>({story_id:String(e.id),topic:e.topic||null,title:String(e.title||'').slice(0,300)}),side=n=>{const[l,c,r]=n;return l+c+r===0?null:r>l&&r>=c?'right':l>=c&&l>=r?'left':'center'};
window.PakshAccount={email(){const s=read();return s&&s.user&&s.user.email||''},ensure,
 saved:()=>db('/saved_stories?select=story_id,topic,title,saved_at&order=saved_at.desc'),save:e=>up('saved_stories',Object.assign(st(e),{saved_at:new Date().toISOString()})),unsave:id=>rm('saved_stories',id),
 read:(e,n)=>up('reading_history',Object.assign(st(e),{side:side(n),opened_at:new Date().toISOString()})).catch(()=>{}),
 followsT:k=>db('/follows_topic?select=topic&topic=eq.'+encodeURIComponent(k)).then(r=>!!(r&&r.length)),followT:k=>up('follows_topic',{topic:k}),unfollowT:k=>db('/follows_topic?topic=eq.'+encodeURIComponent(k),{method:'DELETE',headers:{Prefer:'return=minimal'}}),
 follows:id=>db('/follows_story?select=story_id&story_id=eq.'+encodeURIComponent(String(id))).then(r=>!!(r&&r.length)),follow:e=>up('follows_story',st(e)),unfollow:id=>rm('follows_story',id)};
})();
