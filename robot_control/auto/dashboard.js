const $ = id => document.getElementById(id);
const CASES = {case_1_1:'1-1 (haut gauche)', case_1_2:'1-2 (haut droite)', case_2_1:'2-1 (bas gauche)', case_2_2:'2-2 (bas droite)'};
const CASE_IDS = {star:'caseStar', triangle:'caseTriangle', hexagon:'caseHexagon', circle:'caseCircle'};
for (const id of Object.values(CASE_IDS)) $(id).innerHTML = Object.entries(CASES).map(([key, text]) => `<option value="${key}">${text}</option>`).join('');

// Parameter names stay in English (the code's names); the explanation is in the tooltip.
const TIPS = {
  speed: 'Vitesse du bras pendant l\'approche et la prise, en multiple de la vitesse des démonstrations (1 = identique à la démonstration, plage 0,4 à 1). Pas de valeur au-dessus de 1 : jamais essayé. Prochain calcul.',
  exchangeSpeed: 'Vitesse du trajet enregistré vers la case de la zone d\'échange, et du retour au repos. 1 = vitesse de la démonstration. Plus bas = plus lent et plus doux. Prochaine dépose.',
  trashSpeed: 'Vitesse du trajet enregistré vers la poubelle. 1 = vitesse de la démonstration. Prochaine dépose.',
  maxAttempts: 'Essais sur une même pièce (1 à 10). Si la prise rate, le bras revient au repos, regarde de nouveau et réessaie jusqu\'à ce nombre, puis met la pièce de côté.',
  closeS: 'Temps de fermeture lente, en secondes (0,2 à 3) : la pince ferme vite jusqu\'à la zone de contact, puis cette durée jusqu\'à fermé. 0,2 = la fermeture rapide d\'avant. Utile avec les doigts en V : la pièce a le temps de glisser et de se caler. Prochain essai ; la pince ne dit « pièce tenue » qu\'une fois fermée.',
  retreatLift: 'Montée de retrait, en cm (0 à 8) : après une prise ratée ou un arrêt, la pince monte d\'abord tout droit de cette hauteur, puis le bras rentre au repos par le haut (il ne balaie plus le tapis). 0 = retour direct, comme avant. Prochain essai.',
  oneGrip: 'Coché : une seule fermeture de pince par essai. Si le modèle ferme puis rouvre sans tenir la pièce, l\'essai est raté : le bras monte, rentre au repos, reprend une photo et réessaie au lieu de chercher sur place (ce qui poussait les pièces). Décoché : comportement d\'avant.',
  graspCheck: 'Coché : pendant la dépose, quand la pince s\'est éloignée de 8 cm, la caméra du dessus vérifie que la pièce a quitté sa place. Si elle y est encore, la dépose est abandonnée et l\'essai compte comme raté. Gratuit, sans Gemini.',
  finishGrasp: 'v4, non testé sur le bras. off : le modèle fait toute la prise (comme avant). firm grip : quand le modèle commence à fermer, il n\'est plus consulté ; le bras reste où il est et la pince se ferme franchement en 0,2 s. geometry : d\'abord la pince monte de 2 cm, va au-dessus de la posture calculée (traducteur v3) et redescend, puis le même serrage ; seulement au-delà de 200 mm de la base. Prochain essai.',
  stiffArm: 'Coché : gain P 48 au lieu de 16 sur l\'épaule et le coude, pour un bras qui suit mieux sa cible au loin (idée du dépôt so101-leap-teleop). Le modèle a appris avec 16 : à comparer sur 20 pièces. Pris en compte au PROCHAIN lancement : cochez, Appliquer, Garder comme défaut, puis relancez la cellule. Non testé sur le bras.',
  graspTimeout: 'Durée maximale, en secondes (10 à 90), laissée au modèle pour saisir. Passé ce délai le bras rentre au repos et compte un échec. Ce n\'est pas une vitesse : c\'est le temps avant d\'abandonner un essai.',
  tolerance: 'Écart de taille accepté pour une pièce conforme, en % de sa surface de référence (5 à 40). Plus petit = plus de pièces jugées non conformes. L\'équivalent en millimètres est affiché dessous. Prochaine pièce.',
  caseStar: 'Case de la zone d\'échange où va toute étoile conforme. Vue du dessus : 1-1 en haut à gauche, 1-2 en haut à droite, 2-1 en bas à gauche, 2-2 en bas à droite. Prochaine pièce.',
  caseTriangle: 'Case de la zone d\'échange où va tout triangle conforme.',
  caseHexagon: 'Case de la zone d\'échange où va tout hexagone conforme.',
  caseCircle: 'Case de la zone d\'échange où va tout cercle conforme.',
  gripperSpeed: 'Vitesse de la pince, de 0,2 à 1 (1 = les ordres du modèle, sans limite). En dessous, la pince ferme et ouvre plus doucement : sa cible avance au plus de 6 unités × cette valeur par pas. Agit à la prise comme à la dépose. Non testé sur le bras.',
  gripperForce: 'Force de la pince, de 20 à 100 %. 100 % = la limite de couple que LeRobot règle déjà (jamais plus). Plus bas = serrage plus doux, mais la pièce peut glisser. Écrit dans le moteur de la pince, une fois à chaque changement. Non testé sur le bras.',
  diveFrom: 'Début de la plongée, en mm de la base du bras (100 à 400, 200 par défaut) : au-delà de cette distance, la pièce est visée plus bas (voir Dive / 100 mm).',
  divePer100: 'Plongée, en mm par 100 mm au-delà de « Dive from » (0 à 15, 0 = éteint) : plus la pièce est loin de la base, plus la posture cible est abaissée, en plus de Grasp lower, 30 mm au plus en tout. Jamais essayé sur le bras : à essayer seul.',
  graspLower: 'Descente de la cible, en mm (0 à 30) : la posture cible donnée au modèle est abaissée de cette valeur (le bras est visé plus bas au moment de la prise), sans déplacement latéral. 0 = comme le traducteur la donne. À utiliser si le bras ferme la pince au-dessus de la pièce ; les mesures du 17 novembre ne montraient pas de prise trop haute, commencez par 3 à 5 mm. Prochaine pièce.',
  carryLift: 'Hauteur de transport, en cm (0 à 6) : pendant le trajet vers la case ou la poubelle, la pièce passe plus haut que sur le trajet enregistré, puis redescend exactement au point de dépose. 0 = trajet enregistré tel quel. Utile quand la pièce frôle les autres (cases 1-2 et 2-2). Prochaine dépose.',
  triangleAim: 'Visée du triangle (0 à 1, par pas de 0,05) : 0 = le modèle vise le centre du triangle ; 1 = la pointe PRINCIPALE (le sommet entre les deux côtés égaux) ; 0,5 = à mi-chemin. Si la caméra n\'est pas sûre de la pointe principale, la visée reste au centre. Expérimental : c\'est une aide, pas une garantie de saisir par la pointe. Prochaine pièce.',
  triangleRoll: 'Coché : le roulis du poignet est ramené, pendant l\'approche, à celui des démonstrations (mâchoires le long d\'une pointe et du milieu du bord opposé). Seul le roulis est changé, de 2,5 degrés au plus par pas. Déduit de 63 démonstrations du triangle ; pas encore essayé sur le bras. Prochaine pièce.',
  stars: 'Coché : les étoiles vertes sont traitées comme les autres pièces. Décoché : elles restent sur le tapis (utile si une ombre ou un câble vert est pris pour une étoile). Prochaine pièce.',
  crosscheck: 'Coché : une pièce vue du dessus doit aussi être vue par la caméra Paysage (câbles et ombres écartés). L\'étoile verte ne peut pas être vérifiée ainsi : elle est gardée. Si Paysage ne confirme aucune pièce (caméra déplacée), le contrôle est ignoré. Prochaine pièce.',
  erase: 'Coché : le modèle ne voit que la pièce visée, les autres sont effacées des images (comme à l\'entraînement). Décoché : il voit toutes les pièces, ce qui permet de comparer. Prochain calcul.',
  noise: 'Part de hasard au départ du calcul du modèle (0 à 1). 1 = comportement habituel, gestes plus variés et plus de secousses. Plus bas = gestes plus réguliers, mais le modèle peut viser moins juste. 0,55 est la valeur retenue au laboratoire. Prochain calcul.',
  inference: 'async : le bras continue de bouger pendant que le modèle calcule la suite (plus fluide). sync : le bras attend la fin du calcul à chaque paquet. Change à la prochaine pièce.',
  numSteps: 'Étapes de calcul du modèle pour chaque paquet de 50 ordres. Plus d\'étapes = calcul plus long, pas forcément une meilleure prise. 10 est la valeur d\'entraînement. Prochain calcul.',
  horizon: 'Ordres joués sur les 50 d\'un paquet avant d\'en demander un nouveau (30 ordres = 1 seconde). 50 = le paquet entier. Moins = le modèle regarde plus souvent les caméras, avec plus de calculs. Essayez 25.',
  threshold: 'Mode async : un nouveau calcul est demandé quand il reste cette part des ordres du paquet (0,5 à 0,9). 0,7 = quand il en reste 70 %. Plus bas = on attend plus longtemps.',
  progressive: 'Expérimental : réduit le hasard quand le bras est proche des angles cibles. Ne mesure pas la hauteur au-dessus de la pièce.',
  nearNoise: 'Hasard utilisé près de la cible (0 à 1). Doit être inférieur ou égal au Noise de départ.',
};
for (const [id, text] of Object.entries(TIPS)) {
  const label = document.querySelector(`label[for="${id}"]`);
  if (!label) continue;
  const tip = document.createElement('span');tip.className = 'tip';tip.tabIndex = 0;tip.textContent = 'i';tip.dataset.tip = text;
  tip.setAttribute('role', 'note');tip.setAttribute('aria-label', text);
  label.appendChild(tip);
}

let runtime = null, dirty = false, sending = false, session = null, lastImage = null;
const fmt = value => Number(value).toLocaleString('fr-FR', {maximumFractionDigits: 2});
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function feedback(text, error=false) {$('settingsFeedback').textContent=text;$('settingsFeedback').classList.toggle('error',error);}

// Tolerance is a % of the piece's area; show what it means in millimetres on a piece 26 mm wide.
function readTolerance() {
  const t = Number($('tolerance').value) / 100;
  $('tolReadout').textContent = Number.isFinite(t) ? `≈ ± ${fmt(26 * (Math.sqrt(1 + t) - 1))} mm sur une pièce de 26 mm de large` : '';
}

function fill(settings) {
  $('noise').value=$('noiseNumber').value=settings.noise_scale;
  $('inference').value=settings.inference;$('numSteps').value=settings.num_steps;
  $('speed').value=settings.speed??$('speed').value;
  $('exchangeSpeed').value=settings.exchange_speed??$('exchangeSpeed').value;
  $('trashSpeed').value=settings.trash_speed??$('trashSpeed').value;
  $('maxAttempts').value=settings.max_attempts??$('maxAttempts').value;
  $('gripperSpeed').value=settings.gripper_speed??$('gripperSpeed').value;$('gripperForce').value=settings.gripper_force??$('gripperForce').value;
  $('erase').checked=settings.erase??$('erase').checked;$('crosscheck').checked=settings.crosscheck??$('crosscheck').checked;$('stars').checked=settings.stars??$('stars').checked;$('triangleRoll').checked=settings.triangle_roll??$('triangleRoll').checked;
  $('graspLower').value=settings.grasp_lower??$('graspLower').value;$('diveFrom').value=settings.dive_from_mm??$('diveFrom').value;$('divePer100').value=settings.dive_per_100mm??$('divePer100').value;$('carryLift').value=settings.carry_lift??$('carryLift').value;$('triangleAim').value=settings.triangle_aim??$('triangleAim').value;
  $('dropDx').value=settings.drop_dx_mm??0;$('dropDy').value=settings.drop_dy_mm??0;
  $('graspTimeout').value=settings.grasp_timeout??$('graspTimeout').value;
  $('closeS').value=settings.close_s??$('closeS').value;$('retreatLift').value=settings.retreat_lift??$('retreatLift').value;$('oneGrip').checked=settings.one_grip??$('oneGrip').checked;
  $('graspCheck').checked=settings.grasp_check??$('graspCheck').checked;$('stiffArm').checked=settings.stiff_arm??$('stiffArm').checked;$('finishGrasp').value=settings.finish??$('finishGrasp').value;
  if (settings.tolerance!=null) $('tolerance').value=Math.round(settings.tolerance*100);
  readTolerance();
  for (const [shape, id] of Object.entries(CASE_IDS)) $(id).value=settings.cases?.[shape]??$(id).value;
  $('horizon').value=settings.horizon??$('horizon').value;$('threshold').value=settings.threshold??$('threshold').value;
  $('progressive').checked=settings.near_noise_scale!==null;
  $('nearNoise').value=settings.near_noise_scale??.3;
  $('nearField').hidden=!$('progressive').checked;
}
function edit() {dirty=true;feedback('Modifié. Cliquez sur Appliquer.');}
for (const [slider, number] of [['noise','noiseNumber']]) {
  $(slider).oninput=()=>{$(number).value=$(slider).value;edit();};
  $(number).oninput=()=>{$(slider).value=$(number).value;edit();};
}
for(const id of ['closeS','inference','numSteps','nearNoise','horizon','threshold','maxAttempts','graspTimeout','speed','exchangeSpeed','trashSpeed','gripperSpeed','gripperForce','erase','crosscheck','stars','triangleRoll','carryLift','graspLower','diveFrom','divePer100','triangleAim','dropDx','dropDy','retreatLift','oneGrip','graspCheck','stiffArm','finishGrasp',...Object.values(CASE_IDS)]) $(id).onchange=edit;
$('resetDropOffset').onclick=()=>{$('dropDx').value=$('dropDy').value=0;edit();};
$('standardTriangle').onclick=()=>{$('triangleAim').value=0;$('triangleRoll').checked=false;edit();};
$('tolerance').onchange=()=>{readTolerance();edit();};$('tolerance').oninput=readTolerance;
$('progressive').onchange=()=>{$('nearField').hidden=!$('progressive').checked;edit();};
document.querySelectorAll('[data-noise]').forEach(button=>button.onclick=()=>{
  $('noise').value=$('noiseNumber').value=button.dataset.noise;edit();
});
$('keepSettings').onclick=async()=>{
  try{const response=await fetch('/save-settings',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    const result=await response.json();if(!response.ok)throw new Error(result.error||'Refusé.');
    feedback('Réglages enregistrés : chaque nouvelle session démarrera avec eux. (Appliquez d\'abord ce que vous venez de modifier.)');}
  catch(error){feedback(error.message,true);}
};
$('reloadSettings').onclick=()=>{if(runtime){fill(runtime.requested);dirty=false;feedback('Valeurs relues.');}};
$('tuningForm').onsubmit=async event=>{
  event.preventDefault();if(!runtime||sending)return;
  const settings={noise_scale:Number($('noiseNumber').value),near_noise_scale:$('progressive').checked?Number($('nearNoise').value):null,
                  num_steps:Number($('numSteps').value),inference:$('inference').value,
                  speed:Number($('speed').value),horizon:Number($('horizon').value),threshold:Number($('threshold').value),
                  exchange_speed:Number($('exchangeSpeed').value),trash_speed:Number($('trashSpeed').value),max_attempts:Number($('maxAttempts').value),
                  drop_dx_mm:Number($('dropDx').value),drop_dy_mm:Number($('dropDy').value),
                  grasp_timeout:Number($('graspTimeout').value),gripper_speed:Number($('gripperSpeed').value),gripper_force:Number($('gripperForce').value),erase:$('erase').checked,crosscheck:$('crosscheck').checked,stars:$('stars').checked,triangle_roll:$('triangleRoll').checked,carry_lift:Number($('carryLift').value),grasp_lower:Number($('graspLower').value),dive_from_mm:Number($('diveFrom').value),dive_per_100mm:Number($('divePer100').value),triangle_aim:Number($('triangleAim').value),tolerance:Number($('tolerance').value)/100,
                  close_s:Number($('closeS').value),retreat_lift:Number($('retreatLift').value),one_grip:$('oneGrip').checked,grasp_check:$('graspCheck').checked,stiff_arm:$('stiffArm').checked,finish:$('finishGrasp').value,
                  cases:Object.fromEntries(Object.entries(CASE_IDS).map(([shape,id])=>[shape,$(id).value]))};
  if($('progressive').checked&&!$('nearNoise').value.trim()){feedback('Renseignez le Near-target noise.',true);return;}
  if(settings.near_noise_scale!==null&&settings.near_noise_scale>settings.noise_scale){feedback('Near-target noise doit être inférieur ou égal à Noise.',true);return;}
  sending=true;$('applySettings').disabled=true;feedback('Envoi…');
  try {
    const response=await fetch('/settings',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({settings,revision:runtime.revision,session_id:runtime.session_id})});
    const result=await response.json();if(!response.ok)throw new Error(result.error||'Réglages refusés.');
    runtime.revision=result.revision;runtime.requested=result.settings;dirty=false;
    feedback('Reçu. Noise au prochain calcul ; mode et décalage de dépose à la prochaine pièce.');
  } catch(error){feedback(error.message,true);}
  finally{sending=false;$('applySettings').disabled=false;}
};

async function post(path, body) {
  try{const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(!response.ok)throw new Error((await response.json().catch(()=>({}))).error||'Commande refusée.');return true;}
  catch(error){$('msg').textContent=error.message;if(romo&&romo.on){romoError=error.message;showRomo();}return false;}
}
// ON / OFF. OFF: the gripper lets go and the arm goes back to its start pose. ON: the modes below can be used.
let powerOn=false;
// The button names what it will do: "Activer le robot" (then the modes work) or "Éteindre le robot" (OFF: let go, back to the start pose).
function setPower(on){powerOn=on;$('power').textContent=on?'Éteindre le robot':'Activer le robot';
  $('power').title=on?'La pince lâche tout et le bras revient à sa position de départ (il reste sous tension).':'Débloque les modes : Auto, une forme, Poubelle.';
  $('power').setAttribute('aria-pressed',String(on));$('power').classList.toggle('on',on);
  $('powerState').textContent=on?'Robot actif':'Robot éteint';$('powerState').classList.toggle('on',on);
  $('modeLabel').textContent=on?'Mode':'Activez le robot pour choisir un mode';
  document.querySelectorAll('.need-on').forEach(b=>{b.disabled=!on;});}
$('power').onclick=()=>{if(powerOn){post('/off',{});setPower(false);}else setPower(true);};
setPower(false);
$('go').onclick=()=>post('/control',{run:true});$('stop').onclick=()=>post('/control',{run:false});
document.querySelectorAll('.want').forEach(b=>{b.onclick=()=>post('/request',{shape:b.dataset.shape});});

// Cameras: the top view is always shown; PC and landscape are added on request, and only then fetched (2 pictures a second).
function picture(parent, alt) {const img=document.createElement('img');img.alt=alt;parent.prepend(img);return img;}
const topView = picture($('camTop'), 'Caméra du dessus, pièces entourées');
topView.onerror = () => topView.classList.add('off');topView.onload = () => topView.classList.remove('off');
const OTHERS = [{box:'camLandscape', toggle:'showLandscape', url:'/cam/paysage.jpg', alt:'Caméra paysage', fallback:true}, {box:'camPc', toggle:'showPc', url:'/cam/pc.jpg', alt:'Caméra PC', fallback:false}];
function stored(key, fallback=false) {try{const v=localStorage.getItem(key);return v===null?fallback:v==='1';}catch(error){return fallback;}}
function remember(key, on) {try{localStorage.setItem(key, on?'1':'0');}catch(error){}}
function layout() {
  const shown = OTHERS.filter(c => $(c.toggle).checked).length;
  $('side').hidden = !shown;$('cams').classList.toggle('multi', shown>0);
  for (const c of OTHERS) $(c.box).hidden = !$(c.toggle).checked;
}
for (const camera of OTHERS) {
  const img = picture($(camera.box), camera.alt);
  const refresh = () => {if ($(camera.toggle).checked) img.src = camera.url + '?' + Date.now();};
  img.onload = () => {img.classList.remove('off');setTimeout(refresh, 500);};
  img.onerror = () => {img.classList.add('off');setTimeout(refresh, 1500);};          // no picture yet: a message, not a broken image
  $(camera.toggle).checked = stored(camera.toggle, camera.fallback);
  $(camera.toggle).onchange = () => {remember(camera.toggle, $(camera.toggle).checked);layout();refresh();};
  refresh();
}
layout();

$('resetStats').onclick=()=>post('/reset-stats',{});
$('queue').onclick=async event=>{
  const button=event.target.closest('[data-validate]');if(!button)return;
  button.disabled=true;
  const ok=await post('/validate-piece',{n:Number(button.dataset.validate),observation_id:button.dataset.observation});
  if(ok)$('msg').textContent='Conformité validée pour la prochaine prise. Image conservée ; aucun apprentissage automatique.';
  else button.disabled=false;
};
$('clearLog').onclick=()=>post('/clear-log',{});

// Romo: one line, one main button that changes with the dialogue. Hidden when the page has no Romo link (twin).
const ROMO_TEXT={CONNEXION:'connecté, attend Romo',ATTENTE_START:'attend le départ',LIBRE:'attend une demande',DEMANDEE:'demandé',
  ATTENTE_ZONE:'attend l’accord de Romo',DEPOSE:'posez la pièce, mains sorties, puis mesurez',ATTENTE_RESERVATION:'pièce annoncée',
  ROMO_EN_ZONE:'Romo a la zone : ne pas toucher',CORRECTION:'non détectée : Romo arrêté dehors ? alors mesurez',ARRET:'terminé',DEFAUT:'défaut'};
const ROMO_SHAPES={ETOILE:'Étoile',ROND:'Rond',HEXAGONE:'Hexagone',TRIANGLE:'Triangle'};
let romo=null,romoSending=false,romoEditing=false,romoError='';
async function romoCommand(kind,extra={}){
  if(!romo||(romoSending&&kind!=='fault'&&kind!=='off'))return;
  romoSending=true;romoError='';showRomo();
  try{const response=await fetch('/romo',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({session:romo.session,seq:Date.now(),kind,...extra})});
    const result=await response.json();if(result.available)romo=result;
    if(!response.ok)romoError=result.error||'Refusé.';else if(kind==='on')romoEditing=false;}
  catch(error){romoError=error.message;}
  finally{romoSending=false;showRomo();}
}
function romoButton(id,label,action){const button=$(id);button.hidden=!label;button.textContent=label||'';button.onclick=action||null;button.disabled=romoSending;}
function showRomo(){
  $('romoBox').hidden=!romo;if(!romo)return;
  const phase=romo.phase,offer=romo.offer,live=romo.on&&romo.connected&&phase!=='ARRET'&&phase!=='DEFAUT';
  const needsAddress=!romo.on&&(romoEditing||!romo.config.host);
  $('romoHost').hidden=!needsAddress;$('romoPort').hidden=!needsAddress;
  $('romoZone').hidden=!romo.on||!romo.zone;$('romoZone').textContent='Zone : '+(romo.zone||'');
  let info='éteint';
  if(romo.on)info=phase?(ROMO_TEXT[phase]||phase):'en attente de la connexion de Romo';
  if(romo.on&&romo.automatic){const automaticText={ATTENTE_DEMANDE:'pièce non fournie : attend une autre demande de Pierre',LIBRE:'tri des non-conformes, attend une demande',DEMANDEE:'termine la tâche en cours puis vérifie la pièce demandée',DEPOSE:'prise et dépose automatiques après accord de zone',CORRECTION:'nouvelle mesure caméra, bras immobile'};info=automaticText[phase]||info;if(romo.awaiting)info=phase==='CORRECTION'?'nouvelle mesure et envoi automatiques, bras verrouillé':'pièce déposée : stabilisation, mesure et envoi automatiques, bras verrouillé';}
  if(romo.on&&romo.shape&&phase&&phase!=='DEFAUT')info=(ROMO_SHAPES[romo.shape]||romo.shape)+' : '+info;
  if(romoSending)info+=' …';
  $('romoInfo').textContent=info;
  let primary=null,secondary=null;
  if(live&&!romo.automatic&&phase==='DEMANDEE'){primary=['Pièce disponible',()=>romoCommand('available')];secondary=['Absente',()=>romoCommand('absent')];}
  if(live&&!romo.automatic&&(phase==='DEPOSE'||phase==='CORRECTION')){
    if(offer){const [x,y,a]=offer.pose;primary=[`Envoyer X ${x} · Y ${y} · ${a}°`,()=>romoCommand('confirm',{offer_id:offer.id})];secondary=['Remesurer',()=>romoCommand('measure')];}
    else primary=['Mesurer',()=>romoCommand('measure')];
  }
  romoButton('romoPrimary',primary&&primary[0],primary&&primary[1]);romoButton('romoSecondary',secondary&&secondary[0],secondary&&secondary[1]);
  $('romoFault').hidden=!live;$('romoFault').onclick=()=>romoCommand('fault');
  $('romoEdit').hidden=romo.on||needsAddress;$('romoEdit').title=romo.config.host?`${romo.config.host}:${romo.config.port}`:'';
  $('romoEdit').onclick=()=>{romoEditing=true;$('romoHost').value=romo.config.host;$('romoPort').value=romo.config.port;showRomo();};
  $('romoPower').textContent=romo.on?'Éteindre Romo':'Activer';
  if(romo.automatic&&!romo.awaiting){primary=null;secondary=null;romoButton('romoPrimary',null);romoButton('romoSecondary',null);}
  $('romoPower').title=romo.on?'Ferme le port. En plein échange : défaut, Romo est prévenu.':romo.automatic?'Ouvre le port. START lancera le tri des non-conformes ; une demande attend la fin de la tâche en cours.':'Ouvre le port et attend Romo. Le bras doit être au repos ; il ne bougera pas.';
  $('romoPower').onclick=()=>romo.on?romoCommand('off'):romoCommand('on',needsAddress?{host:$('romoHost').value,port:$('romoPort').value}:{});
  const problem=romoError||romo.problem||'';$('romoProblem').hidden=!problem;$('romoProblem').textContent=problem;
}
async function pollRomo(){
  try{const result=await (await fetch('/romo',{cache:'no-store'})).json();if(!romoSending){romo=result.available?result:null;showRomo();}}
  catch(error){if(romo){romoError='Page déconnectée de la cellule.';showRomo();}}
  setTimeout(pollRomo,700);
}
pollRomo();
// Cloud observation is manual and has its own image, status, budget and worker.
// Never route a proposal to /request, /control or /settings.
let visionPosting=false, visionImageVersion='';
const VISION_NAMES={triangle:'Triangle',circle:'Cercle',hexagon:'Hexagone',star:'Étoile'};
function showVision(v){
  const running=v.status==='running';
  $('visionAnalyze').disabled=visionPosting||running||!v.configured||!v.source_available||!!v.budget_error||v.budget_remaining_usd<=0;
  $('visionAnalyze').textContent=running?'Analyse en cours…':'Analyser avec Gemini';
  $('visionCancel').hidden=!running;$('visionCancel').disabled=!running;
  let message='Prêt. Comparer la dernière détection sur une image figée.';
  if(!v.source_available)message='Comparaison indisponible dans cette page.';
  if(!v.configured)message='Configurez GEMINI_API_KEY sur le PC du robot, puis relancez so101.';
  if(v.budget_error)message=v.budget_error;
  else if(v.budget_remaining_usd<=0)message='Budget local épuisé. Faites vérifier la consommation avant de le renouveler.';
  if(running)message='Analyse de l’image figée… Le flux en direct reste indépendant.';
  if(v.status==='done')message=`Terminé en ${fmt(v.latency_seconds)} s · image de détection datant de ${fmt(v.image_age_seconds)} s.`;
  if(v.status==='error')message=v.error;
  if(v.status==='cancelled')message='Analyse annulée. La demande déjà partie peut être facturée par Google ; sa réponse sera ignorée.';
  $('visionStatus').textContent=message;
  $('visionStatus').classList.toggle('error',v.status==='error'||!!v.budget_error);
  if(v.job_id){
    const version=v.job_id+'-'+v.status;
    if(version!==visionImageVersion){
      visionImageVersion=version;
      const url='/vision-compare/image.jpg?job='+encodeURIComponent(v.job_id)+'&state='+encodeURIComponent(v.status);
      $('visionImage').src=url;$('visionImage').hidden=false;$('visionOpen').href=url;$('visionOpen').hidden=false;
    }
  }
  const rows=[];
  if(v.status==='done'){
    rows.push(`Local : ${v.local_count} pièce(s) · Gemini : ${v.gemini_count} pièce(s)`);
    for(const m of v.matches||[])rows.push(`${VISION_NAMES[m.shape]||m.shape} : écart ${fmt(m.distance_px)} px`);
    const matches=(v.matches||[]).length;
    if(v.local_count>matches||v.gemini_count>matches)rows.push('Certaines détections n’ont pas de correspondance.');
    const uncertainty={low:'faible',medium:'moyenne',high:'forte'};
    for(const p of v.gemini||[])rows.push(`${VISION_NAMES[p.shape]||p.shape} · incertitude déclarée : ${uncertainty[p.uncertainty]||p.uncertainty}`);
    rows.push('Un accord des deux méthodes ne garantit pas une position physique exacte.');
    if(v.history_error)rows.push(v.history_error);
  }
  $('visionResults').textContent=rows.join('\n');
  $('visionCost').textContent=`Réserve cumulée : ${(v.budget_reserved_usd??0).toFixed(3)} $ / ${(v.budget_limit_usd??.5).toFixed(2)} $`+
    (v.estimated_cost_usd!=null?` · dernière estimation majorée : ${v.estimated_cost_usd.toFixed(4)} $`:'');
}
async function readVision(){
  const response=await fetch('/vision-compare',{cache:'no-store'});
  if(!response.ok)throw new Error('Comparaison indisponible. Vérifiez la connexion à la page.');
  const value=await response.json();showVision(value);return value;
}
$('visionAnalyze').onclick=async()=>{
  visionPosting=true;$('visionAnalyze').disabled=true;$('visionStatus').textContent='Préparation de l’image…';
  try{
    const response=await fetch('/vision-compare',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    const value=await response.json();
    if(!response.ok)throw new Error(value.error||'Analyse refusée.');
    await readVision();
  }catch(error){$('visionStatus').textContent=error.message;$('visionStatus').classList.add('error');}
  finally{visionPosting=false;}
};
$('visionCancel').onclick=async()=>{
  $('visionCancel').disabled=true;
  try{
    const response=await fetch('/vision-compare/cancel',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    const value=await response.json();
    if(!response.ok)throw new Error(value.error||'Annulation refusée.');
    await readVision();
  }catch(error){$('visionStatus').textContent=error.message;$('visionStatus').classList.add('error');}
};
async function visionTick(){
  try{await readVision();}
  catch(error){$('visionStatus').textContent=error.message;$('visionAnalyze').disabled=true;}
  finally{setTimeout(visionTick,$('visionPanel').open?1500:5000);}
}
visionTick();
$('recStart').onclick=()=>post('/record',{action:'start'});$('recStop').onclick=()=>post('/record',{action:'stop'});
$('keepYes').onclick=()=>{post('/record',{action:'keep'});$('keepDialog').close();};
$('keepNo').onclick=()=>{post('/record',{action:'delete'});$('keepDialog').close();};
function showRecording(r) {
  const on=!!r?.active;$('recStart').classList.toggle('on',on);$('recStart').disabled=on;$('recStop').disabled=!on;
  $('recInfo').textContent=on?`${fmt(r.seconds)} s · ${r.images} images${r.dropped?' · '+r.dropped+' perdues':''}`:'';
  if (r?.pending && !$('keepDialog').open) {
    $('keepInfo').textContent=`${fmt(r.pending.seconds)} s, ${r.pending.images} images.`;$('keepDialog').showModal();
  }
}
async function tick(){
  try{
    const response=await fetch('/state.json',{cache:'no-store'});if(!response.ok)throw new Error();const s=await response.json();
    $('status').textContent=s.status;$('dot').className='dot '+(s.status==='marche'?'marche':'');
    showRecording(s.recording);
    if(s.status==='marche'&&!powerOn)setPower(true);          // the arm is working: the page must not say OFF
    $('msg').textContent=s.message||'';for(const id of ['delivered','trashed','failed'])$(id).textContent=s[id]??0;
    $('queue').innerHTML=(s.queue||[]).map(p=>`<tr class="${p.etat==='en cours'?'cours':''}"><td>${escapeHTML(p.n)}</td><td>${escapeHTML(p.label)}</td><td><span class="pill ${p.conform?'conform':'non'}">${p.manual?'validée opérateur':p.conform?'conforme':'non conforme'}</span>${p.conform?'':' '+escapeHTML((p.raisons||[]).join(', '))}${!p.conform&&p.shape&&p.observation_id&&p.etat==='attend'?`<button class="validate-piece" data-validate="${p.n}" data-observation="${encodeURIComponent(p.observation_id)}" title="Confirmer cette pièce conforme pour sa prochaine prise, sans démarrer le bras.">Valider conforme</button>`:''}</td><td>${escapeHTML(p.etat)}</td></tr>`).join('')||'<tr><td colspan="4" class="mute">Aucune pièce sur le tapis.</td></tr>';
    $('log').textContent=(s.log||[]).join('\n');
    const out=s.rejected||[];$('rejectedBox').hidden=!out.length;$('rejected').textContent=out.map(r=>`(${r.x_mm}, ${r.y_mm}) mm : ${r.reason}`).join('\n');
    if(s.updated!==lastImage){lastImage=s.updated;topView.src='/view.jpg?'+Math.floor(s.updated*10);}
    $('model').textContent=s.settings?.model||'Modèle en cours de chargement';
    $('device').textContent='Calculateur : '+(s.gpu_name||s.device||'en attente');
    const ready=!!(s.live_controls&&s.runtime);$('settingsFields').disabled=!ready;
    if(ready){
      runtime=s.runtime;
      if(session!==runtime.session_id){session=runtime.session_id;dirty=false;fill(runtime.requested);feedback('Prêt. Modifiez, puis Appliquer.');}
      else if(!dirty&&!sending)fill(runtime.requested);
      $('progressive').disabled=!runtime.supports_target;
      $('targetSupport').textContent=runtime.supports_target?'':'Indisponible : ce modèle ne reçoit pas de posture cible.';
      const a=runtime.active;
      $('activeSettings').textContent=runtime.prediction_revision===null?'Dernier calcul : aucun pour le moment.':
        'Dernier calcul : noise '+fmt(a.noise_scale)+(a.near_noise_scale!==null?' → '+fmt(a.near_noise_scale):'')+' · '+a.num_steps+' étapes · vitesse '+fmt(a.speed??1)+' · '+(a.horizon??50)+' pas'+
        (runtime.effective_noise!==null?' · facteur utilisé '+fmt(runtime.effective_noise):'');
      $('activeMode').textContent='Mode actif : '+a.inference+(runtime.requested.inference!==a.inference?' · changement à la prochaine pièce.':'');
      const offsetPending=(runtime.requested.drop_dx_mm??0)!==(a.drop_dx_mm??0)||(runtime.requested.drop_dy_mm??0)!==(a.drop_dy_mm??0);
      $('activeDropOffset').textContent='Décalage actif : X '+(a.drop_dx_mm??0)+' mm · Y '+(a.drop_dy_mm??0)+' mm'+(offsetPending?' · modification en attente.':'');
      if(!dirty&&!sending){
        if(runtime.pending_prediction)feedback('En attente du prochain calcul.');
        else if(runtime.pending_piece)feedback('Réglages de prise/dépose ou mode : changement à la prochaine pièce.');
        else if(runtime.prediction_revision!==null)feedback('À jour. Régler ne lance pas le bras.');
      }
    } else if(!sending){feedback(s.mode?.startsWith('jumeau')?'Réglages en attente du jumeau.':'Réglages disponibles quand le modèle sera chargé.');}
    const t=s.telemetry||{};
    $('calcTime').textContent=t.calculation_ms==null?'—':Math.round(t.calculation_ms)+' ms';
    $('prepTime').textContent=t.preparation_ms==null?'—':Math.round(t.preparation_ms)+' ms';
    $('queueTime').textContent=t.queue_seconds==null?'—':fmt(t.queue_seconds)+' s · '+t.queue_actions+' ordres';
    $('loopRate').textContent=t.loop_hz==null?'—':fmt(t.loop_hz)+' Hz / 30';
    $('periodTime').textContent=t.period_p95_ms==null?'—':Math.round(t.period_p95_ms)+' / '+Math.round(t.period_max_ms)+' ms';
    $('stepTime').textContent=t.step_p95_ms==null?'—':fmt(t.step_p95_ms)+' / '+fmt(t.step_max_ms)+' ms';
    $('lateTicks').textContent=t.late_ticks??'—';
    $('chunkCount').textContent=t.chunks_calculated??'—';$('waitCount').textContent=t.wait_ticks??'—';
  }catch(error){$('status').textContent='Connexion interrompue';$('dot').className='dot erreur';$('settingsFields').disabled=true;}
  finally{setTimeout(tick,700);}
}
tick();
