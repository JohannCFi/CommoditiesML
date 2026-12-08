"use client";
import {useEffect,useState} from "react";
import {Figure,Graphique} from "./graphique";
import Strategie,{Contrat} from "./strategie";

type Tableau={titre:string;colonnes:string[];lignes:(string|number|null)[][];note?:string};
type Fiche={titre:string;conclusion:string;indicateurs:Record<string,string>;graphiques?:Figure[];tableaux?:Tableau[];paragraphes?:string[];notes?:{titre:string;texte:string}[];contrat?:Contrat};
type Etude={mode:string;matiere:string;pages:Record<string,Fiche>;date:string};
const grains:Record<string,string>={mais:"Maïs",ble:"Blé",soja:"Soja"};
const glossaire:Record<string,string>={"règlement":"Prix de référence d’un contrat pour une séance donnée.","volatilité":"Amplitude des variations de prix, mesurée sur la durée indiquée.","variance":"Somme ou moyenne de carrés de rendements, selon l’horizon.","qlike":"Perte de comparaison des variances. Une valeur plus faible est préférable.","implicite":"Valeur déduite des primes d’options à l’aide du modèle indiqué.","échéance":"Date ou mois auquel le contrat arrive à son terme.","quantile":"Niveau en dessous duquel se trouve une proportion fixée des observations."};
function Libelle({nom}:{nom:string}){const mot=Object.keys(glossaire).find(m=>nom.toLocaleLowerCase("fr").includes(m));return mot?<abbr tabIndex={0} title={glossaire[mot]} aria-label={nom+" : "+glossaire[mot]}>{nom}</abbr>:<>{nom}</>}
const nav:Record<string,string>={synthese:"Vue d’ensemble",terme:"Contrats à terme",volatilite:"Volatilité",risque:"Risque",dependance:"Dépendance",options:"Options",tests:"Évaluations",apprendre:"Comprendre"};
function TableauVue({t}:{t:Tableau}){return <article className="bloc"><h3>{t.titre}</h3><div className="tablebox" tabIndex={0} role="region" aria-label={t.titre}><table><thead><tr>{t.colonnes.map(c=><th key={c}>{c}</th>)}</tr></thead><tbody>{t.lignes.map((r,i)=><tr key={i}>{r.map((v,j)=><td key={j}>{v===null?"Non renseigné":typeof v==="number"?v.toLocaleString("fr-FR",{maximumFractionDigits:5}):v}</td>)}</tr>)}</tbody></table></div>{t.note&&<p className="source">{t.note}</p>}</article>}
export default function Accueil(){
 const [matiere,setMatiere]=useState("mais");const [mode,setMode]=useState("reel");const [tab,setTab]=useState("synthese");const [etude,setEtude]=useState<Etude|null>(null);
 const [sombre,setSombre]=useState(false);const [erreur,setErreur]=useState(false);
 useEffect(()=>{setSombre(localStorage.getItem("theme-grains")==="sombre")},[]);
 useEffect(()=>{document.documentElement.dataset.theme=sombre?"sombre":"clair"},[sombre]);
 useEffect(()=>{let actif=true;setEtude(null);setErreur(false);fetch("/api/etude/"+mode+"/"+matiere).then(r=>{if(!r.ok)throw Error();return r.json()}).then(e=>{if(actif)setEtude(e)}).catch(()=>{if(actif)setErreur(true)});return()=>{actif=false}},[matiere,mode]);
 const actif=etude?.pages[tab]?tab:"synthese";const fiche=etude?.pages[actif];const demo=mode==="demo";
 return <><a className="saut" href="#contenu">Aller au contenu</a><header><div className="marque"><i aria-hidden="true">∿</i>Observatoire des grains</div><div className="outils"><button onClick={()=>{localStorage.setItem("theme-grains",sombre?"clair":"sombre");setSombre(!sombre)}}>{sombre?"Thème clair":"Thème sombre"}</button></div></header>
 <div className="coquille"><aside><p className="rubrique">Céréales</p><div className="grains">{Object.entries(grains).map(([id,nom])=><button aria-pressed={id===matiere} key={id} onClick={()=>setMatiere(id)}>{nom}</button>)}</div><p className="rubrique">Étude</p><nav aria-label="Analyses">{Object.entries(nav).filter(([id])=>etude?.pages[id]).map(([id,nom])=><button key={id} aria-current={actif===id?"page":undefined} onClick={()=>setTab(id)}>{nom}</button>)}</nav>
 <label className="origine">Données affichées<select value={mode} onChange={e=>setMode(e.target.value)}><option value="reel">Observations réelles</option><option value="demo">Démonstration synthétique</option></select></label></aside>
 <main id="contenu"><div className="chemin">{grains[matiere]} <span>/</span> {nav[actif]}</div>
 {erreur?<p role="alert">Les résultats enregistrés sont indisponibles pour cette sélection. Reconstruisez les résultats depuis le dossier du projet.</p>:!fiche?<p role="status">Lecture des résultats…</p>:<>
 <div className="intro"><p className="rubrique">{demo?"DONNÉES SYNTHÉTIQUES":"ÉTUDE SUR OBSERVATIONS RÉELLES"}</p><h1>{fiche.titre}</h1><p className="conclusion">{fiche.conclusion}</p></div>
 <div className="mesures">{Object.entries(fiche.indicateurs).map(([k,v])=><div key={k}><small><Libelle nom={k}/></small><strong>{v}</strong></div>)}</div>
 {fiche.paragraphes?.map(p=><p key={p}>{p}</p>)}{fiche.graphiques?.map((g,i)=><Graphique key={mode+matiere+actif+i} g={g} sombre={sombre}/>)}
 {fiche.tableaux?.map(t=><TableauVue t={t} key={t.titre}/>)}{fiche.contrat&&<Strategie key={mode+matiere+fiche.contrat.contrat} c={fiche.contrat} sombre={sombre} demo={demo}/>}
 {fiche.notes?.map(n=><details key={n.titre}><summary>{n.titre}</summary><p>{n.texte}</p></details>)}</>}
 <footer>Outil pédagogique de recherche · <a href="/api/audit">Audit des sources (PDF)</a> · <a href="/api/methodes">Dossier de soutenance</a></footer></main></div></>
}
