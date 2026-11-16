const $ = id => document.getElementById(id);
const CASES = {case_1_1:'1-1 (haut gauche)', case_1_2:'1-2 (haut droite)', case_2_1:'2-1 (bas gauche)', case_2_2:'2-2 (bas droite)'};
const CASE_IDS = {star:'caseStar', triangle:'caseTriangle', hexagon:'caseHexagon', circle:'caseCircle'};
for (const id of Object.values(CASE_IDS)) $(id).innerHTML = Object.entries(CASES).map(([key, text]) => `<option value="${key}">${text}</option>`).join('');

// Parameter names stay in English (the code's names); the explanation is in the tooltip.
const TIPS = {
  speed: 'Vitesse du bras pendant l\'approche et la prise, en multiple de la vitesse des démonstrations (1 = identique, plage 0,4 à 1,5). Au-dessus de 1 le bras va plus vite que ce que le modèle a vu : risque de rater. Prochain calcul.',
  exchangeSpeed: 'Vitesse du trajet enregistré vers la case de la zone d\'échange, et du retour au repos. 1 = vitesse de la démonstration. Plus bas = plus lent et plus doux. Prochaine dépose.',
  trashSpeed: 'Vitesse du trajet enregistré vers la poubelle. 1 = vitesse de la démonstration. Prochaine dépose.',
  maxAttempts: 'Essais sur une même pièce (1 à 5). Si la prise rate, le bras revient au repos, regarde de nouveau et réessaie jusqu\'à ce nombre, puis met la pièce de côté.',
  graspTimeout: 'Durée maximale, en secondes (10 à 90), laissée au modèle pour saisir. Passé ce délai le bras rentre au repos et compte un échec. Ce n\'est pas une vitesse : c\'est le temps avant d\'abandonner un essai.',
  tolerance: 'Écart de taille accepté pour une pièce conforme, en % de sa surface de référence (5 à 40). Plus petit = plus de pièces jugées non conformes. L\'équivalent en millimètres est affiché dessous. Prochaine pièce.',
  caseStar: 'Case de la zone d\'échange où va toute étoile conforme. Vue du dessus : 1-1 en haut à gauche, 1-2 en haut à droite, 2-1 en bas à gauche, 2-2 en bas à droite. Prochaine pièce.',
  caseTriangle: 'Case de la zone d\'échange où va tout triangle conforme.',
  caseHexagon: 'Case de la zone d\'échange où va tout hexagone conforme.',
  caseCircle: 'Case de la zone d\'échange où va tout cercle conforme.',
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
  $('speed').value=$('speedNumber').value=settings.speed??$('speed').value;
  $('exchangeSpeed').value=$('exchangeSpeedNumber').value=settings.exchange_speed??$('exchangeSpeed').value;
  $('trashSpeed').value=$('trashSpeedNumber').value=settings.trash_speed??$('trashSpeed').value;
  $('maxAttempts').value=settings.max_attempts??$('maxAttempts').value;
  $('graspTimeout').value=settings.grasp_timeout??$('graspTimeout').value;
  if (settings.tolerance!=null) $('tolerance').value=Math.round(settings.tolerance*100);
  readTolerance();
  for (const [shape, id] of Object.entries(CASE_IDS)) $(id).value=settings.cases?.[shape]??$(id).value;
  $('horizon').value=settings.horizon??$('horizon').value;$('threshold').value=settings.threshold??$('threshold').value;
  $('progressive').checked=settings.near_noise_scale!==null;
  $('nearNoise').value=settings.near_noise_scale??.3;
  $('nearField').hidden=!$('progressive').checked;
}
function edit() {dirty=true;feedback('Modifié. Cliquez sur Appliquer.');}
for (const [slider, number] of [['noise','noiseNumber'],['speed','speedNumber'],['exchangeSpeed','exchangeSpeedNumber'],['trashSpeed','trashSpeedNumber']]) {
  $(slider).oninput=()=>{$(number).value=$(slider).value;edit();};
  $(number).oninput=()=>{$(slider).value=$(number).value;edit();};
}
for(const id of ['inference','numSteps','nearNoise','horizon','threshold','maxAttempts','graspTimeout',...Object.values(CASE_IDS)]) $(id).onchange=edit;
$('tolerance').onchange=()=>{readTolerance();edit();};$('tolerance').oninput=readTolerance;
$('progressive').onchange=()=>{$('nearField').hidden=!$('progressive').checked;edit();};
document.querySelectorAll('[data-noise]').forEach(button=>button.onclick=()=>{
  $('noise').value=$('noiseNumber').value=button.dataset.noise;edit();
});
$('reloadSettings').onclick=()=>{if(runtime){fill(runtime.requested);dirty=false;feedback('Valeurs relues.');}};
$('tuningForm').onsubmit=async event=>{
  event.preventDefault();if(!runtime||sending)return;
  const settings={noise_scale:Number($('noiseNumber').value),near_noise_scale:$('progressive').checked?Number($('nearNoise').value):null,
                  num_steps:Number($('numSteps').value),inference:$('inference').value,
                  speed:Number($('speedNumber').value),horizon:Number($('horizon').value),threshold:Number($('threshold').value),
                  exchange_speed:Number($('exchangeSpeedNumber').value),trash_speed:Number($('trashSpeedNumber').value),max_attempts:Number($('maxAttempts').value),
                  grasp_timeout:Number($('graspTimeout').value),tolerance:Number($('tolerance').value)/100,
                  cases:Object.fromEntries(Object.entries(CASE_IDS).map(([shape,id])=>[shape,$(id).value]))};
  if($('progressive').checked&&!$('nearNoise').value.trim()){feedback('Renseignez le Near-target noise.',true);return;}
  if(settings.near_noise_scale!==null&&settings.near_noise_scale>settings.noise_scale){feedback('Near-target noise doit être inférieur ou égal à Noise.',true);return;}
  sending=true;$('applySettings').disabled=true;feedback('Envoi…');
  try {
    const response=await fetch('/settings',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({settings,revision:runtime.revision,session_id:runtime.session_id})});
    const result=await response.json();if(!response.ok)throw new Error(result.error||'Réglages refusés.');
    runtime.revision=result.revision;runtime.requested=result.settings;dirty=false;
    feedback('Reçu. Noise et calcul au prochain calcul ; mode à la prochaine pièce.');
  } catch(error){feedback(error.message,true);}
  finally{sending=false;$('applySettings').disabled=false;}
};

async function post(path, body) {
  try{const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(!response.ok)throw new Error('Commande refusée.');}
  catch(error){$('msg').textContent=error.message;}
}
$('go').onclick=()=>post('/control',{run:true});$('stop').onclick=()=>post('/control',{run:false});
document.querySelectorAll('.want').forEach(b=>{b.onclick=()=>post('/request',{shape:b.dataset.shape});});

// Cameras: the top view is always shown; PC and landscape are added on request, and only then fetched (2 pictures a second).
function picture(parent, alt) {const img=document.createElement('img');img.alt=alt;parent.prepend(img);return img;}
const top = picture($('camTop'), 'Caméra du dessus, pièces entourées');
const OTHERS = [{box:'camPc', toggle:'showPc', url:'/cam/pc.jpg', alt:'Caméra PC'}, {box:'camLandscape', toggle:'showLandscape', url:'/cam/paysage.jpg', alt:'Caméra paysage'}];
function stored(key) {try{return localStorage.getItem(key)==='1';}catch(error){return false;}}
function remember(key, on) {try{localStorage.setItem(key, on?'1':'0');}catch(error){}}
function layout() {
  const shown = OTHERS.filter(c => $(c.toggle).checked).length;
  $('side').hidden = !shown;$('cams').classList.toggle('multi', shown>0);
  for (const c of OTHERS) $(c.box).hidden = !$(c.toggle).checked;
}
for (const camera of OTHERS) {
  const img = picture($(camera.box), camera.alt);
  const refresh = () => {if ($(camera.toggle).checked) img.src = camera.url + '?' + Date.now();};
  img.onload = img.onerror = () => setTimeout(refresh, 500);
  $(camera.toggle).checked = stored(camera.toggle);
  $(camera.toggle).onchange = () => {remember(camera.toggle, $(camera.toggle).checked);layout();refresh();};
  refresh();
}
layout();

async function tick(){
  try{
    const response=await fetch('/state.json',{cache:'no-store'});if(!response.ok)throw new Error();const s=await response.json();
    $('status').textContent=s.status;$('dot').className='dot '+(s.status==='marche'?'marche':'');
    $('msg').textContent=s.message||'';for(const id of ['delivered','trashed','failed'])$(id).textContent=s[id]??0;
    $('queue').innerHTML=(s.queue||[]).map(p=>`<tr class="${p.etat==='en cours'?'cours':''}"><td>${escapeHTML(p.n)}</td><td>${escapeHTML(p.label)}</td><td><span class="pill ${p.conform?'conform':'non'}">${p.conform?'conforme':'non conforme'}</span>${p.conform?'':' '+escapeHTML((p.raisons||[]).join(', '))}</td><td>${escapeHTML(p.etat)}</td></tr>`).join('')||'<tr><td colspan="4" class="mute">Aucune pièce sur le tapis.</td></tr>';
    $('log').textContent=(s.log||[]).join('\n');
    if(s.updated!==lastImage){lastImage=s.updated;top.src='/view.jpg?'+Math.floor(s.updated*10);}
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
      $('activeMode').textContent='Mode actif : '+a.inference+(runtime.pending_piece?' · changement à la prochaine pièce.':'');
      if(!dirty&&!sending){
        if(runtime.pending_prediction)feedback('En attente du prochain calcul.');
        else if(runtime.pending_piece)feedback('Le mode changera à la prochaine pièce.');
        else if(runtime.prediction_revision!==null)feedback('À jour. Régler ne lance pas le bras.');
      }
    } else if(!sending){feedback(s.mode?.startsWith('jumeau')?'Réglages en attente du jumeau.':'Réglages disponibles quand le modèle sera chargé.');}
    const t=s.telemetry||{};
    $('calcTime').textContent=t.calculation_ms==null?'—':Math.round(t.calculation_ms)+' ms';
    $('prepTime').textContent=t.preparation_ms==null?'—':Math.round(t.preparation_ms)+' ms';
    $('queueTime').textContent=t.queue_seconds==null?'—':fmt(t.queue_seconds)+' s · '+t.queue_actions+' ordres';
    $('loopRate').textContent=t.loop_hz==null?'—':fmt(t.loop_hz)+' Hz / 30';
    $('chunkCount').textContent=t.chunks_calculated??'—';$('waitCount').textContent=t.wait_ticks??'—';
  }catch(error){$('status').textContent='Connexion interrompue';$('dot').className='dot erreur';$('settingsFields').disabled=true;}
  finally{setTimeout(tick,700);}
}
tick();
