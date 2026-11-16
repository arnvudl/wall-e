const $ = id => document.getElementById(id);
let runtime = null, dirty = false, sending = false, session = null, lastImage = null;
const fmt = value => Number(value).toLocaleString('fr-FR', {maximumFractionDigits: 2});
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function feedback(text, error=false) {$('settingsFeedback').textContent=text;$('settingsFeedback').classList.toggle('error',error);}
function fill(settings) {
  $('noise').value=$('noiseNumber').value=settings.noise_scale;
  $('inference').value=settings.inference;$('numSteps').value=settings.num_steps;
  $('speed').value=$('speedNumber').value=settings.speed??$('speed').value;
  $('exchangeSpeed').value=$('exchangeSpeedNumber').value=settings.exchange_speed??$('exchangeSpeed').value;
  $('trashSpeed').value=$('trashSpeedNumber').value=settings.trash_speed??$('trashSpeed').value;
  $('maxAttempts').value=settings.max_attempts??$('maxAttempts').value;
  $('horizon').value=settings.horizon??$('horizon').value;$('threshold').value=settings.threshold??$('threshold').value;
  $('progressive').checked=settings.near_noise_scale!==null;
  $('nearNoise').value=settings.near_noise_scale??.3;
  $('nearField').hidden=!$('progressive').checked;
}
function edit() {dirty=true;feedback('Valeurs préparées. Cliquez sur Appliquer les réglages.');}
$('noise').oninput=()=>{$('noiseNumber').value=$('noise').value;edit();};
$('noiseNumber').oninput=()=>{$('noise').value=$('noiseNumber').value;edit();};
$('speed').oninput=()=>{$('speedNumber').value=$('speed').value;edit();};
$('speedNumber').oninput=()=>{$('speed').value=$('speedNumber').value;edit();};
$('exchangeSpeed').oninput=()=>{$('exchangeSpeedNumber').value=$('exchangeSpeed').value;edit();};
$('exchangeSpeedNumber').oninput=()=>{$('exchangeSpeed').value=$('exchangeSpeedNumber').value;edit();};
$('trashSpeed').oninput=()=>{$('trashSpeedNumber').value=$('trashSpeed').value;edit();};
$('trashSpeedNumber').oninput=()=>{$('trashSpeed').value=$('trashSpeedNumber').value;edit();};
for(const id of ['inference','numSteps','nearNoise','horizon','threshold','maxAttempts']) $(id).onchange=edit;
$('progressive').onchange=()=>{$('nearField').hidden=!$('progressive').checked;edit();};
document.querySelectorAll('[data-noise]').forEach(button=>button.onclick=()=>{
  fill({noise_scale:Number(button.dataset.noise),near_noise_scale:null,num_steps:10,inference:'async'});edit();
});
$('reloadSettings').onclick=()=>{if(runtime){fill(runtime.requested);dirty=false;feedback('Valeurs demandées relues.');}};
$('tuningForm').onsubmit=async event=>{
  event.preventDefault();if(!runtime||sending)return;
  const settings={noise_scale:Number($('noiseNumber').value),near_noise_scale:$('progressive').checked?Number($('nearNoise').value):null,
                  num_steps:Number($('numSteps').value),inference:$('inference').value,
                  speed:Number($('speedNumber').value),horizon:Number($('horizon').value),threshold:Number($('threshold').value),
                  exchange_speed:Number($('exchangeSpeedNumber').value),trash_speed:Number($('trashSpeedNumber').value),max_attempts:Number($('maxAttempts').value)};
  if($('progressive').checked&&!$('nearNoise').value.trim()){feedback('Renseignez le hasard proche de la cible.',true);return;}
  if(settings.near_noise_scale!==null&&settings.near_noise_scale>settings.noise_scale){feedback('Le hasard proche doit être inférieur ou égal au hasard de départ.',true);return;}
  sending=true;$('applySettings').disabled=true;feedback('Envoi des réglages…');
  try {
    const response=await fetch('/settings',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({settings,revision:runtime.revision,session_id:runtime.session_id})});
    const result=await response.json();if(!response.ok)throw new Error(result.error||'Réglages refusés.');
    runtime.revision=result.revision;runtime.requested=result.settings;dirty=false;
    feedback('Demande reçue. Bruit et étapes au prochain calcul ; mode à la prochaine pièce.');
  } catch(error){feedback(error.message,true);}
  finally{sending=false;$('applySettings').disabled=false;}
};
async function control(run){
  try{const response=await fetch('/control',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({run})});
    if(!response.ok)throw new Error('Commande refusée.');}
  catch(error){$('msg').textContent=error.message;}
}
$('go').onclick=()=>control(true);$('stop').onclick=()=>control(false);
async function tick(){
  try{
    const response=await fetch('/state.json',{cache:'no-store'});if(!response.ok)throw new Error();const s=await response.json();
    $('status').textContent=s.status;$('status').style.color=s.status==='marche'?'var(--ok)':'var(--mute)';
    $('msg').textContent=s.message||'';for(const id of ['delivered','trashed','failed'])$(id).textContent=s[id]??0;
    $('queue').innerHTML=(s.queue||[]).map(p=>`<tr class="${p.etat==='en cours'?'cours':''}"><td>${escapeHTML(p.n)}</td><td>${escapeHTML(p.label)}</td><td><span class="pill ${p.conform?'conform':'non'}">${p.conform?'conforme':'non conforme'}</span>${p.conform?'':' '+escapeHTML((p.raisons||[]).join(', '))}</td><td>${escapeHTML(p.etat)}</td></tr>`).join('')||'<tr><td colspan="4" class="mute">Aucune pièce à prendre.</td></tr>';
    $('log').textContent=(s.log||[]).join('\n');
    if(s.updated!==lastImage){lastImage=s.updated;$('view').src='/view.jpg?'+Math.floor(s.updated*10);}
    $('model').textContent='Modèle : '+(s.settings?.model||'en cours de chargement');
    $('device').textContent='Calculateur : '+(s.gpu_name||s.device||'en attente');
    const ready=!!(s.live_controls&&s.runtime);$('settingsFields').disabled=!ready;
    if(ready){
      runtime=s.runtime;
      if(session!==runtime.session_id){session=runtime.session_id;dirty=false;fill(runtime.requested);feedback('Session prête. Préparez un réglage, puis appliquez-le.');}
      else if(!dirty&&!sending)fill(runtime.requested);
      $('progressive').disabled=!runtime.supports_target;
      $('targetSupport').textContent=runtime.supports_target?'Disponible : le modèle reçoit une posture cible.':'Profil progressif indisponible : ce modèle ne reçoit pas de posture cible.';
      const a=runtime.active;
      $('activeSettings').textContent=runtime.prediction_revision===null?'Dernier calcul : aucun pour le moment.':
        'Dernier calcul : hasard '+fmt(a.noise_scale)+(a.near_noise_scale!==null?' → '+fmt(a.near_noise_scale):'')+' · '+a.num_steps+' étapes · vitesse '+fmt(a.speed??1)+' · '+(a.horizon??50)+' pas · dépose ×'+fmt(a.exchange_speed??1)+' / poubelle ×'+fmt(a.trash_speed??1)+' · '+(a.max_attempts??2)+' essais'+
        (runtime.effective_noise!==null?' · facteur utilisé '+fmt(runtime.effective_noise):'');
      $('activeMode').textContent='Mode actif : '+(a.inference==='async'?'asynchrone':'synchrone')+(runtime.pending_piece?' · changement demandé pour la prochaine pièce.':'');
      if(!dirty&&!sending){
        if(runtime.pending_prediction)feedback('En attente du prochain calcul. Les commandes déjà en file se terminent normalement.');
        else if(runtime.pending_piece)feedback('Bruit et étapes prêts. Le mode changera à la prochaine pièce.');
        else if(runtime.prediction_revision!==null)feedback('Dernier calcul à jour. Les réglages ne démarrent pas le bras.');
      }
    } else if(!sending){feedback(s.mode?.startsWith('jumeau')?'Réglages en attente du jumeau.':'Les réglages seront disponibles quand le modèle sera chargé.');}
    const t=s.telemetry||{};
    $('calcTime').textContent=t.calculation_ms==null?'—':Math.round(t.calculation_ms)+' ms';
    $('prepTime').textContent=t.preparation_ms==null?'—':Math.round(t.preparation_ms)+' ms';
    $('queueTime').textContent=t.queue_seconds==null?'—':fmt(t.queue_seconds)+' s · '+t.queue_actions+' ordres';
    $('loopRate').textContent=t.loop_hz==null?'—':fmt(t.loop_hz)+' Hz / 30 visés';
    $('chunkCount').textContent=t.chunks_calculated??'—';$('waitCount').textContent=t.wait_ticks??'—';
  }catch(error){$('status').textContent='Connexion interrompue';$('settingsFields').disabled=true;}
  finally{setTimeout(tick,700);}
}
tick();
