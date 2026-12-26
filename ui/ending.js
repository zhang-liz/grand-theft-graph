// The end of a run: how you got away. Three clues link the police to you, and you cut them one by one. Then the title card.
// Look and motion come from the FalkorDB template: big tiles, one hero, pink lines, and its springs (ui/spring.js).
import {inline} from "/ui/board.js";
const W=1920,H=1080,CX=880,YS=[318,578,838],POL=[300,578],YOU=[1490,560],CUT=[2.6,4.3,6.0],FREE=7.6,CARD=10.6;
const sp=n=>{const p=window.Spring.preset(n);return t=>t<=0?0:p.x(t)},S={},x=(n,t)=>(S[n]??=sp(n))(t),mix=(a,b,p)=>a+(b-a)*p,cl=v=>Math.max(0,Math.min(1,v));
const CSS=`#end{position:fixed;inset:0;z-index:6;overflow:hidden;background:radial-gradient(ellipse 80% 60% at 50% 40%,#1B1C22 0%,#0E0F12 100%);cursor:default}#end[hidden]{display:none}
#end .st{position:absolute;left:50%;top:50%;width:${W}px;height:${H}px;transform-origin:0 0}#end .st>*,#end .pp>*{position:absolute}
#end svg.l{inset:0;width:${W}px;height:${H}px;overflow:visible}#end svg.l path{fill:none;stroke:#FF66B3;stroke-width:7}#end svg.l .k line{stroke:#fff;stroke-width:7;stroke-linecap:round}
#end .t{left:0;right:0;text-align:center;font:400 112px/1.04 GameBig,sans-serif;text-transform:uppercase;letter-spacing:.01em;color:#fff;white-space:nowrap}#end .t b{font-weight:400;color:#FF66B3}
#end .n{width:0;height:0}#end .pic{position:absolute;overflow:hidden;background:#fff;box-shadow:0 24px 60px rgba(0,0,0,.45)}#end .pic img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}#end .bk{position:absolute;background:#131418}#end .pp .bk{display:none}#end .ro{border-radius:50%;box-shadow:0 0 0 7px #FF66B3,0 24px 60px rgba(0,0,0,.45)}
#end .cap{position:absolute;transform:translateX(-50%);font:600 34px/1 Poppins,sans-serif;color:#fff;white-space:nowrap}
#end .glow{left:${YOU[0]}px;top:${YOU[1]}px;width:1000px;height:1000px;margin:-500px;border-radius:50%;background:radial-gradient(circle,rgba(255,102,179,.55),rgba(116,102,255,.22) 42%,transparent 68%)}
#end .chip{display:flex;align-items:center;gap:16px;height:84px;padding:0 34px 0 16px;border-radius:42px;font:600 36px/1 Poppins,sans-serif;white-space:nowrap;transform:translateX(-50%)}#end .chip img{width:54px;height:54px;border-radius:50%;background:#fff;padding:5px;box-sizing:border-box}
#end .dk{background:#24252C;color:#fff}#end .lt{background:#fff;color:#15151A;box-shadow:0 14px 40px rgba(20,20,30,.16)}
#end .pp{inset:-2000px;background:#ECE6DA}#end .pw{inset:2000px}#end .pw>*{position:absolute}#end .pp .pic{box-shadow:0 16px 40px rgba(20,20,30,.2)}#end .pp .ro{box-shadow:0 0 0 7px #FF66B3,0 16px 40px rgba(20,20,30,.2)}
#end .dot{width:38px;height:38px;margin:-19px;border-radius:50%;background:linear-gradient(135deg,#FF66B3,#7466FF)}#end .ul{left:825px;top:790px;width:270px;height:9px;border-radius:5px;background:linear-gradient(90deg,#FF66B3,#7466FF)}
#end nav{position:absolute;left:0;right:0;bottom:22px;justify-content:center;opacity:0;transition:opacity .3s}`;
export class Ending{
  constructor(el){this.el=el;const c=document.createElement('style');c.textContent=CSS;document.head.append(c);this.st=document.createElement('div');this.st.className='st';el.prepend(this.st);addEventListener('resize',()=>this.fit());this.on=false}
  fit(){const k=Math.min(innerWidth/W,innerHeight/H);this.st.style.transform=`scale(${k}) translate(-50%,-50%)`}
  // p: {police, car, jacket, mate, before, after} are pictures; carName and jacketName are the words under them
  show(p){
    const bk=(s,round)=>`<div class="bk" style="width:${s}px;height:${s}px;left:${-s/2}px;top:${-s/2}px;border-radius:${round?'50%':s*.23+'px'}"></div>`,pic=(q,s,round,src2)=>`${bk(s,round)}<div class="pic ${round?'ro':''}" style="width:${s}px;height:${s}px;left:${-s/2}px;top:${-s/2}px;${round?'':`border-radius:${s*.23}px`}"><img src="${q}">${src2?`<img class="b" src="${src2}">`:''}</div>`;
    const node=(cls,[a,b],inner,cap,s)=>`<div class="n ${cls}" style="left:${a}px;top:${b}px">${inner}${cap?`<div class="cap" style="top:${s/2+22}px">${cap}</div>`:''}</div>`;
    const into=i=>`M${POL[0]} ${POL[1]}C${POL[0]+300} ${POL[1]} ${CX-300} ${YS[i]} ${CX} ${YS[i]}`,out=i=>`M${CX} ${YS[i]}C${CX+260} ${YS[i]} ${YOU[0]-300} ${YOU[1]} ${YOU[0]} ${YOU[1]}`;
    const rays=[...Array(8)].map((_,i)=>{const a=i*Math.PI/4+.3;return `<line x1="${Math.cos(a)*22}" y1="${Math.sin(a)*22}" x2="${Math.cos(a)*48}" y2="${Math.sin(a)*48}"/>`}).join('');
    const T=['How to get <b>away</b>','Leave the <b>car</b>','Change <b>jacket</b>','Split from <b>Max</b>','You got <b>away</b>'];
    const G=[[730,215,p.witness,1],[730,440,p.car],[1190,215,p.jacket],[1190,440,p.mate,1]];
    this.st.innerHTML=`<div class="glow"></div><svg class="l">${YS.map((_,i)=>`<path class="i${i}" pathLength="1" d="${into(i)}"/><path class="o${i}" pathLength="1" d="${out(i)}"/>`).join('')}${YS.map((_,i)=>`<g class="k k${i}">${rays}</g>`).join('')}</svg>`
      +T.map((t,i)=>`<div class="t t${i}" style="top:78px">${t}</div>`).join('')
      +node('po',POL,pic(p.police,210),'Police',210)+node('c0',[CX,YS[0]],pic(p.car,156),p.carName,156)+node('c1',[CX,YS[1]],pic(p.jacket,156),p.jacketName,156)+node('c2',[CX,YS[2]],pic(p.mate,156,1),'Max',156)
      +node('yo',YOU,pic(p.before,330,1,p.after),'You',330)+`<div class="chip dk" style="left:${YOU[0]}px;top:850px"><img src="/assets/ui/falkordb_icon_color.svg"><span></span></div>`
      +`<div class="pp"><div class="pw"><svg class="l"><path pathLength="1" d="M560 330L730 215L960 330L730 440Z"/><path pathLength="1" d="M1360 330L1190 215L960 330L1190 440Z"/></svg><div class="dot" style="left:560px;top:330px"></div><div class="dot" style="left:1360px;top:330px"></div>${G.map(([a,b,q,r])=>node('g',[a,b],pic(q,150,r))).join('')}${node('g',[960,330],pic(p.before,210,1))}<div class="t gt" style="top:590px;font-size:150px;color:#15151A">Grand Theft <b>Graph</b></div><div class="ul"></div><div class="chip lt" style="left:960px;top:850px"><img src="/assets/ui/falkordb_icon_color.svg">Built with FalkorDB</div></div></div>`;
    const q=s=>this.st.querySelector(s);this.q={};for(const k of ['glow','po','c0','c1','c2','yo','i0','i1','i2','o0','o1','o2','k0','k1','k2','t0','t1','t2','t3','t4','pp','gt','ul'])this.q[k]=q('.'+k);
    this.chip=q('.dk');this.cnt=q('.dk span');this.after=q('.yo .b');this.lt=q('.lt');this.gs=[...this.st.querySelectorAll('.g')];this.dots=[...this.st.querySelectorAll('.dot')];this.gl=[...this.st.querySelectorAll('.pw svg path')];
    YS.forEach((_,i)=>{const o=this.q['o'+i],m=o.getPointAtLength(o.getTotalLength()/2);this.q['k'+i].dataset.at=`translate(${m.x} ${m.y})`});
    this.el.hidden=false;this.fit();this.t0=performance.now();this.on=true;this.hold=null;this.render(0);const loop=()=>{if(!this.on)return;this.render(this.hold??(performance.now()-this.t0)/1000);requestAnimationFrame(loop)};requestAnimationFrame(loop)}
  hide(){this.on=false;this.el.hidden=true;this.st.replaceChildren()}
  render(t){const Q=this.q,set=(e,o,tr,f)=>{e.style.opacity=cl(o);if(tr!==undefined)e.style.transform=tr;if(f!==undefined)e.style.filter=f},pop=(e,at,k=1,o=1,f)=>{set(e,cl((t-at)*8),`scale(${Math.max(0,mix(.5,1,x('pop',t-at)))*k})`);if(f!==undefined)for(const c of e.children)if(c.className!=='bk'){c.style.opacity=o;c.style.filter=f}};
    this.el.style.opacity=cl(t/.45);
    // titles: one at a time, each arrives on the template's focus spring
    const TT=[.25,...CUT,FREE,CARD];for(let i=0;i<5;i++){const at=TT[i]+(i?.13:0),a=x('panel',t-at),z=i<4?cl((t-TT[i+1])/.13):0;set(Q['t'+i],a*(1-z),`translateY(${mix(40,0,a)-z*26}px) scale(${mix(.94,1,a)})`,t-at<.6?`blur(${Math.max(0,16*(1-a))}px)`:'none')}
    const fr=cl(x('settle',t-FREE));
    pop(Q.po,.5,1,mix(1,.28,fr),`grayscale(${fr})`);
    let left=3;for(let i=0;i<3;i++){const c=t-CUT[i],g=cl(x('settle',c)),d=cl(x('settle',t-.75-i*.14)),d2=cl(x('settle',t-1.2-i*.14));if(c>=0)left--;
      pop(Q['c'+i],.8+i*.14,mix(1,.9,g),mix(1,.32,g),`grayscale(${g})`);
      Q['i'+i].style.strokeDasharray=`${d} 2`;Q['i'+i].style.opacity=d>.002?mix(1,.28,g):0;
      const h=c<0?.5:Math.max(0,.5*(1-x('snap',c*.8)));Q['o'+i].style.strokeDasharray=c<0?`${d2} 2`:`${h} ${1-2*h} ${h} 2`;Q['o'+i].style.opacity=d2>.002&&h>.004?1:0;
      const b=c<0?0:cl(1-c/.45);Q['k'+i].style.opacity=b;Q['k'+i].setAttribute('transform',`${Q['k'+i].dataset.at} scale(${mix(.5,1.7,cl(x('snap',c)))})`)}
    const j=t-CUT[1]-.18,bump=c=>c>0&&c<1.2?Math.sin(Math.min(1,c/.5)*Math.PI)*.05:0;pop(Q.yo,1.1,1+bump(j)+.1*x('pop',t-FREE));this.after.style.opacity=cl(j/.3);
    set(Q.glow,cl((t-1.1)/.6)*mix(.4,1,fr),`scale(${mix(.75,1.12,fr)+.02*Math.sin(t*2)})`);
    const txt=`${left} ${left===1?'link leads':'links lead'} to you`;if(this.cnt.textContent!==txt)this.cnt.textContent=txt;const last=CUT.filter(c=>t>=c).pop();
    const ca=x('snap',t-1.7);set(this.chip,ca,`translateX(-50%) translateY(${mix(24,0,ca)+fr*24}px) scale(${1+(last?bump(t-last)*1.4:0)})`);
    // the title card
    const e=t-CARD;Q.pp.style.visibility=e<0?'hidden':'visible';if(e<0)return;Q.pp.style.clipPath=`circle(${Math.max(0,x('settle',e*.8))*2100}px at ${2000+YOU[0]}px ${2000+YOU[1]}px)`;if(e>1.6)Q.pp.style.clipPath='none';
    this.gl.forEach(p=>p.style.strokeDasharray=`${cl(x('settle',e-.35))} 2`);this.dots.forEach(d=>pop(d,CARD+.35));this.gs.forEach((g,i)=>pop(g,CARD+(i===4?.3:.45+i*.1)));
    const a=x('panel',e-.6);set(Q.gt,a,`translateY(${mix(40,0,a)}px) scale(${mix(.94,1,a)})`,e<1.4?`blur(${Math.max(0,16*(1-a))}px)`:'none');
    set(Q.ul,e>.95?1:0,`scaleX(${Math.max(0,x('settle',e-.95))})`);const b=x('snap',e-1.2);set(this.lt,b,`translateX(-50%) translateY(${mix(24,0,b)}px)`)}
}
