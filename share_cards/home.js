/* Five homepage directions, English and Hindi */
(function(g){const{D,HD,M,IM,TAB,WM,PX,IC}=g.Paksh.h,ph=(f,fx=50,fy=50)=>({f,fx,fy});
const big=(x,y,w,h,t,sz,s='')=>`<div class="hd" style="${PX(x,y,w,h)};font-size:${sz}px;white-space:nowrap;${s}">${t}</div>`;
// Default chosen by the owner on 1 January 2027: D, Read once. A, B, C and E stay available.
g.HomeDefault='d';
// B is the only homepage card with photographs. If any of the eight fails the permission gate, D is used instead.
g.HomeB=['snow','fog','rbi','island','dish','metro','rail','kyiv'];
g.homeCard=(k,hi,rec)=>{k=k||g.HomeDefault;if(k==='b'&&!g.HomeB.every(f=>g.Paksh.usable((rec||{})[f],900)))k=g.HomeDefault;return{k,html:g.Home[k](hi)}};
g.Home={
a:hi=>D('c-white',0,0,1200,630)+(hi?`<div style="left:40px;top:-8px;color:#171433;font-weight:800;font-size:520px;line-height:1;letter-spacing:-.03em;white-space:nowrap">पक्ष</div>`:`<div class="wm" style="left:24px;top:-70px;color:#171433;font-size:626px;line-height:.98">Paksh</div>`)
 +D('c-sun',0,496,1200,134)+(hi?big(46,520,1100,90,'एक ख़बर। हर पक्ष।',74,'color:#1D1605;line-height:1.24'):big(46,517,1100,90,'One story. Every <span style="font-size:.88em;letter-spacing:0">पक्ष</span>.',86,'color:#1D1605;line-height:1.08')),
b:hi=>IM(0,0,279,312,ph('snow',50,60))+IM(0,318,279,312,ph('fog',62,30))+IM(921,0,279,206,ph('rbi',40,25))+IM(921,212,279,206,ph('island',40,45))+IM(921,424,279,206,ph('dish',85,45))+IM(285,0,312,206,ph('metro',45,50))+IM(603,0,312,206,ph('rail',60,60))+IM(285,424,630,206,ph('kyiv',55,60))
 +D('c-white',285,212,630,206)+`<div style="${PX(285,212,630,206)};display:flex;align-items:center;justify-content:center;color:#171433">${WM(hi,hi?206:228)}</div>`,
c:hi=>{const n=hi?['अमर उजाला','द हिंदू','दैनिक जागरण','एनडीटीवी','आज तक','द वायर','जनसत्ता','मिंट']:['The Hindu','Amar Ujala','NDTV','Swarajya','The Wire','India Today','Mint','Deccan Herald'];
 return D('c-ink',0,0,1200,630)+n.map((t,i)=>`<div class="hd" style="right:${640}px;top:${-10+i*80}px;font-size:${hi?64:82}px;line-height:${hi?1.24:1};white-space:nowrap;color:#fff">${t}</div>`).join('')
 +D('c-ver',590,0,610,630)+HD(632,54,540,400,hi?'सबकी एक ख़बर।':'All of them. One story.',hi?150:172,70,3,'color:#fff;align-items:flex-start')+TAB(684,524,232,106,hi,76)},
d:hi=>D('c-ink',0,0,1200,370)+(hi?big(40,34,1150,320,'एक बार पढ़ें।',224,'color:#fff;line-height:1.3'):big(34,-2,1150,380,'Read once.',326,'color:#fff;line-height:1.08;letter-spacing:-.045em'))
 +[['c-ind',0],['c-sky',302],['c-sun',604]].map(([c,x],i)=>D(c,x,376,296,254)+big(x+24,hi?412:400,270,220,(hi?['हर','पक्ष','देखें।']:['See','every','side.'])[i],hi?112:142,IC(c.slice(2))+(hi?'line-height:1.4':'line-height:1.1'))).join('')+D('c-white',906,376,294,254)+`<div style="${PX(906,376,294,254)};display:flex;align-items:center;justify-content:center;color:#171433">${WM(hi,118)}</div>`,
e:hi=>D('c-sky',0,0,597,630)+D('c-ver',603,0,597,630)+`<div class="wm" style="right:606px;top:84px;color:#171433;font-size:420px;line-height:1;letter-spacing:-.05em;font-stretch:75%">Pa</div><div style="left:612px;top:69px;color:#fff;font-weight:800;font-size:336px;line-height:1.3;letter-spacing:-.02em;white-space:nowrap">क्ष</div>`
 +(hi?big(46,520,520,80,'एक ख़बर।',62,'color:#0E2233;line-height:1.24')+big(646,520,520,80,'हर पक्ष।',62,'color:#fff;line-height:1.24'):big(46,526,520,80,'One story.',72,'color:#0E2233')+big(646,526,520,80,'Every side.',72,'color:#fff'))};
})(typeof window!=='undefined'?window:globalThis);
