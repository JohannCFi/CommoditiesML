"use client";
import {useState} from "react";
import {Figure,Graphique} from "./graphique";
export type Contrat={date:string;contrat:string;terme:number;echeance_option:string;exercices:number[];volatilite?:number|null};
type Jambe={sens:"achat"|"vente";quantite:number;exercice:number};
export default function Strategie({c,sombre,demo}:{c:Contrat;sombre:boolean;demo:boolean}) {
 const atm=c.exercices.reduce((a,b)=>Math.abs(a-c.terme)<Math.abs(b-c.terme)?a:b);
 const [jambes,setJambes]=useState<Jambe[]>([{sens:"achat",quantite:1,exercice:atm}]);
 const [taux,setTaux]=useState(3);const [vol,setVol]=useState(c.volatilite?Math.round(c.volatilite*1000)/10:22);const [choc,setChoc]=useState(0);
 const [resultat,setResultat]=useState<{indicateurs:Record<string,string>;graphique:Figure}|null>(null);
 const [erreur,setErreur]=useState("");const [occupe,setOccupe]=useState(false);
 const modifier=(i:number,patch:Partial<Jambe>)=>{setResultat(null);setJambes(p=>p.map((j,k)=>k===i?{...j,...patch}:j))};
 async function calculer(e:React.FormEvent){e.preventDefault();setErreur("");setResultat(null);setOccupe(true);
   try{const r=await fetch("/api/strategie",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({contrat:c.contrat,echeance:c.echeance_option,date:c.date,terme:c.terme,mode:demo?"demo":"reel",taux:taux/100,volatilite:vol/100,choc_vol:choc/100,jambes})});if(!r.ok)throw Error();setResultat(await r.json());}
   catch{setErreur("Calcul impossible. Vérifiez les paramètres de la stratégie et réessayez.")}finally{setOccupe(false)}}
 return <section className="bloc"><h3>Construire une stratégie sur cette échéance</h3><p>Le prix théorique utilise le taux et la volatilité que vous choisissez ; la volatilité proposée est la volatilité implicite à la monnaie de la chaîne observée, et la prime observée est rappelée à côté de la prime théorique. Une quantité négative représente une position vendeuse. Les montants sont exprimés par boisseau.</p>
 <form onSubmit={calculer} onChange={()=>setResultat(null)}><div className="controles">
 <label>Taux annuel (%)<input type="number" step=".1" min="0" max="25" value={taux} onChange={e=>setTaux(+e.target.value)}/></label>
 <label>Volatilité annuelle (%)<input type="number" step=".1" min="1" max="200" value={vol} onChange={e=>setVol(+e.target.value)}/></label>
 <label>Choc de volatilité (points)<input type="number" min={1-vol} max={250-vol} value={choc} onChange={e=>setChoc(+e.target.value)}/></label></div>
 {jambes.map((j,i)=><fieldset key={i}><legend>Position {i+1}</legend><div className="controles"><label>Option<select value={j.sens} onChange={e=>modifier(i,{sens:e.target.value as Jambe["sens"]})}><option value="achat">Option d’achat</option><option value="vente">Option de vente</option></select></label>
 <label>Prix d’exercice<select value={j.exercice} onChange={e=>modifier(i,{exercice:+e.target.value})}>{c.exercices.map(k=><option key={k} value={k}>{k}</option>)}</select></label><label>Quantité signée<input type="number" min="-50" max="50" value={j.quantite} onChange={e=>modifier(i,{quantite:+e.target.value})}/></label>
 {jambes.length>1&&<button type="button" onClick={()=>{setResultat(null);setJambes(jambes.filter((_,k)=>k!==i))}}>Retirer</button>}</div></fieldset>)}
 <div className="actions">{jambes.length<4&&<button type="button" onClick={()=>{setResultat(null);setJambes([...jambes,{sens:"vente",exercice:atm,quantite:1}])}}>Ajouter une position</button>}<button className="primaire" disabled={occupe}>{occupe?"Calcul en cours…":"Calculer les scénarios"}</button></div></form>
 {erreur&&<p role="alert">{erreur}</p>}{resultat&&<><div className="mesures">{Object.entries(resultat.indicateurs).map(([k,v])=><div key={k}><small>{k}</small><strong>{v}</strong></div>)}</div><Graphique g={resultat.graphique} sombre={sombre}/></>}
 </section>
}
