"use client";
import {useEffect, useRef, useState} from "react";

type Point = number|string|null;
export type Courbe = {nom:string; x:Point[]; y:Point[]; type?:"bar"|"scatter"; mode?:string};
export type Figure = {titre:string; unite:string; axe?:string; date?:boolean; courbes:Courbe[]; lecture:string; formule:string; limite:string; source:string; actualise:string; demo?:boolean};
type Moteur = {react:(element:HTMLElement, series:unknown[], disposition:object, options:object)=>Promise<unknown>; purge:(element:HTMLElement)=>void; Plots:{resize:(element:HTMLElement)=>Promise<unknown>}};
declare global { interface Window {Plotly?:Moteur; katex?:{render:(tex:string,el:HTMLElement,options:object)=>void}} }
let moteur:Promise<Moteur>|undefined;
function charger():Promise<Moteur> {
  if (!moteur) moteur = new Promise((ok,ko)=>{
    const script=document.createElement("script"); script.src="/ressources/plotly.js";
    script.onload=()=>window.Plotly?ok(window.Plotly):ko(Error()); script.onerror=()=>{moteur=undefined;ko(Error())};
    document.head.appendChild(script);
  });
  return moteur;
}
export function Maths({formule,limite}:{formule:string;limite:string}) {
  const ref=useRef<HTMLSpanElement>(null);
  useEffect(()=>{let actif=true;import("katex").then(k=>{if(actif&&ref.current)k.default.render(formule,ref.current,{throwOnError:false,output:"mathml"})});return()=>{actif=false}},[formule]);
  return <details className="maths"><summary>Les mathématiques</summary><p><span ref={ref}>{formule}</span></p><p>{limite}</p><small>Dérivation à compléter par l’étudiant.</small></details>;
}
export function Graphique({g,sombre}:{g:Figure;sombre:boolean}) {
  const cible=useRef<HTMLDivElement>(null);
  const [erreur,setErreur]=useState(false);
  const [debut,changerDebut]=useState("");const [fin,changerFin]=useState("");
  useEffect(()=>{let actif=true;let resize:ResizeObserver|undefined;const el=cible.current;
    if(!el)return;
    charger().then(async p=>{
      if(!actif)return;
      const couleur=sombre?"#e1e9e3":"#183a31";
      const grille=sombre?"#345245":"#dce4dc";
      const dates=g.date?g.courbes.flatMap(s=>s.x.map(String)).sort():[];
      const range=g.date&&(debut||fin)?[debut||dates[0],fin||dates[dates.length-1]]:undefined;
      const series=g.courbes.map(s=>({x:s.x,y:s.y,name:s.nom,type:s.type||"scatter",mode:s.mode||"lines+markers",connectgaps:false,
        hovertemplate:(g.date?"%{x|%d/%m/%Y}":"%{x}")+" · %{y:.3~f} "+g.unite+"<extra>"+s.nom+"</extra>"}));
      await p.react(el,series,{paper_bgcolor:"transparent",plot_bgcolor:"transparent",colorway:["#25856e","#c76b36","#649bd1","#ae70a1","#b1952f"],font:{family:"Arial, sans-serif",color:couleur},margin:{l:65,r:15,t:22,b:70},autosize:true,height:310,showlegend:series.length>1,legend:{orientation:"h",y:-.25},separators:", ",xaxis:{range,type:g.date?"date":typeof g.courbes[0]?.x[0]==="string"?"category":"linear",title:{text:g.axe||""},tickformat:g.date?"%d/%m/%y":undefined,gridcolor:grille,automargin:true},yaxis:{title:{text:g.unite},gridcolor:grille,automargin:true}},{displayModeBar:false,responsive:false});
      if(actif){resize=new ResizeObserver(()=>{
        if(actif&&el.isConnected&&el.getBoundingClientRect().width>0)
          p.Plots.resize(el).catch(()=>{if(actif&&el.isConnected&&el.offsetWidth)setErreur(true)});
      });resize.observe(el)}
    }).catch(()=>{if(actif)setErreur(true)});
    return()=>{actif=false;resize?.disconnect();if(el&&window.Plotly)window.Plotly.purge(el)};
  },[g,sombre,debut,fin]);
  return <article className="figure"><div className="fighead"><h3>{g.titre}</h3>{g.demo&&<strong className="demo">DONNÉES SYNTHÉTIQUES</strong>}</div>
    {g.date&&<div className="dates"><label>Du <input type="date" value={debut} max={fin||undefined} onChange={e=>changerDebut(e.target.value)}/></label>
      <label>au <input type="date" value={fin} min={debut||undefined} onChange={e=>changerFin(e.target.value)}/></label></div>}
    {erreur&&<p role="alert">Le graphique n’a pas pu être affiché. Les valeurs sont disponibles ci-dessous.</p>}
    <div className="dessin" ref={cible} role="img" aria-label={g.titre}/>
    <p className="source">Source : {g.source} · Observation : {g.actualise}</p>
    <p><b>Comment le lire ?</b> {g.lecture}</p><Maths formule={g.formule} limite={g.limite}/>
    <details><summary>Valeurs du graphique</summary><div className="tablebox"><table><thead><tr><th>Série</th><th>{g.axe||(g.date?"Date":"Abscisse")}</th><th>{g.unite}</th></tr></thead><tbody>{g.courbes.flatMap((s,si)=>s.x.map((x,i)=><tr key={si+"-"+i}><td>{s.nom}</td><td>{x}</td><td>{typeof s.y[i]==="number"?Number(s.y[i]).toLocaleString("fr-FR"):s.y[i]}</td></tr>))}</tbody></table></div></details>
  </article>
}
