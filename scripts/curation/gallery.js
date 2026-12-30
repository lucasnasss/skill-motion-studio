"use strict";
const $ = id => document.getElementById(id);
const decisions = ["Pendente", "Aprovado", "Rejeitado"];
const cohorts = ["A revisar", "MA", "Misturada", "Outra turma"];
let items = [], current = null, nextOffset = 0, clipUrl, controller;
let sequence = [], busy = false, changed = false;
const resumeKey = "motion-studio.ma-2026.album";
const options = (id, values) => values.forEach(v => $(id).add(new Option(v, v)));
const norm = value => value.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
function node(tag, value, cls) {
  const el = document.createElement(tag);
  if (value) el.textContent = value;
  if (cls) el.className = cls;
  return el;
}
function unique(field) {
  return [...new Set(items.map(i => i[field]).filter(Boolean))].sort();
}
function updateEpochs() {
  const old = $("era").value;
  $("era").replaceChildren(new Option("Todas", ""));
  options("era", unique("era"));
  if (unique("era").includes(old)) $("era").value = old;
  const suggestions = new Set([...unique("era"),"Anos iniciais","Anos finais","Ensino Médio","Conclusão · 2026"]);
  $("epochs").replaceChildren(...Array.from(suggestions, s => new Option(s)));
}
function filtered() {
  const format = $("format").value;
  return items.filter(i => (format === "photos" ? i.format !== "MP4" : !format || i.format === format)
    && ["decision","cohort","era"].every(k => !$(k).value || $(k).value === i[k])
    && norm([i.name,i.event,i.students,i.era].join(" ")).includes(norm($("search").value.trim())));
}
function render() {
  const subset = filtered();
  $("reopen").disabled = !subset.length;
  const approved = items.filter(i => i.decision === "Aprovado").length;
  $("summary").replaceChildren(node("strong", String(approved)), node("span","itens aprovados"));
  $("count").textContent = subset.length + " de " + items.length + " itens";
  $("message").textContent = subset.length ? "" : "Nenhum item corresponde aos filtros.";
  $("grid").replaceChildren(...subset.map(i => {
    const card = node("button", null, "card");
    const image = node("img");
    image.alt = ""; image.loading = "lazy";
    if (!i.issue) image.src = "/thumb/" + i.id;
    const caption = node("span",null,"caption");
    const meta = node("span",null,"meta");
    meta.append(node("span", i.format === "MP4" ? "▶ MP4 · " + Math.round(i.duration || 0) + " s" : i.format),
      node("span", i.decision, i.decision === "Aprovado" ? "approved" : i.decision === "Rejeitado" ? "rejected" : ""));
    caption.append(node("b", i.event || i.name), meta);
    card.append(i.issue ? node("span","Prévia indisponível","missing") : image, caption);
    card.onclick = () => beginAlbum(i);
    return card;
  }));
}
function releaseMedia() {
  controller?.abort();
  $("stage").querySelector("video")?.pause();
  $("stage").replaceChildren();
  if (clipUrl) URL.revokeObjectURL(clipUrl);
  clipUrl = null;
}
async function playPreview(offset) {
  const end = Number($("end").value);
  const duration = current.duration;
  const length = Math.min(12, end-offset);
  if (!(0 <= offset && offset < end && end <= duration && length > 0)) {
    $("feedback").textContent = "Revise o início e o fim do trecho."; return;
  }
  releaseMedia();
  controller = new AbortController();
  const {signal} = controller;
  $("stage").textContent = "Preparando prévia local…";
  $("advance").disabled = true;
  $("clipHint").textContent = "Prévia de " + offset.toFixed(1) + " a " + (offset+length).toFixed(1) + " s · original de " + duration.toFixed(1) + " s";
  try {
    const response = await fetch("/clip/"+current.id+"?from="+offset+"&length="+length,{signal});
    if (!response.ok) throw Error();
    const blob = await response.blob();
    if (signal.aborted) return;
    clipUrl = URL.createObjectURL(blob);
    const video = node("video"); video.controls = true; video.playsInline = true;
    video.src = clipUrl;
    video.onerror = () => { $("feedback").textContent = "O navegador não conseguiu reproduzir esta prévia."; };
    $("stage").replaceChildren(video);
    nextOffset = offset + length;
    $("advance").disabled = nextOffset >= end - 0.001;
  } catch {
    if (!signal.aborted) $("stage").textContent = "Falha ao preparar o trecho. Tente novamente.";
  }
}
function beginAlbum(first) {
  sequence = filtered();
  if (!sequence.length) return;
  let saved;
  try { saved = Number(localStorage.getItem(resumeKey)); } catch {}
  openItem(first || sequence.find(i => i.id === saved) || sequence.find(i => i.decision === "Pendente") || sequence[0]);
}
function details(show) {
  $("form").hidden = !show;
  $("info").setAttribute("aria-expanded",String(show));
  if (show) $("form").scrollIntoView({block:"nearest"});
}
function choices(container, input, values) {
  $(container).replaceChildren(...values.map(value => {
    const btn = node("button",value); btn.type = "button";
    btn.onclick = () => { $(input).value = value; changed = true; };
    return btn;
  }));
}
function openItem(i, notice = "") {
  releaseMedia(); current = i;
  changed = false;
  try { localStorage.setItem(resumeKey,String(i.id)); } catch {}
  const index = sequence.indexOf(i);
  $("position").textContent = (index + 1) + " de " + sequence.length;
  $("prev").disabled = index === 0; $("next").disabled = index === sequence.length-1;
  $("state").textContent = i.decision;
  $("notice").textContent = notice || i.issue || "← → navegar · A aprovar · R rejeitar";
  details(false);
  $("detailType").textContent = i.format;
  $("filename").textContent = i.name;
  for (const [field,key] of Object.entries({editEra:"era",event:"event",students:"students",editDecision:"decision",editCohort:"cohort"})) {
    $(field).value = i[key];
  }
  $("feedback").textContent = i.issue;
  const video = i.format === "MP4" && i.duration > 0;
  $("clipControls").hidden = !video;
  for (const id of ["start","end"]) {
    $(id).disabled = !video;
    $(id).value = i[id] ?? ""; $(id).max = String(i.duration ?? 0);
  }
  $("keep").checked = !!i.keep_audio;
  if (!$("editor").open) $("editor").showModal();
  $("editor").scrollTop = 0;
  if (video) playPreview(i.start);
  else if (i.format === "MP4") $("stage").textContent = "Prévia indisponível.";
  else {
    const img = node("img"); img.alt = i.name; img.src = "/photo/"+i.id;
    img.onerror = () => { if (current === i && img.isConnected) $("stage").textContent = "Não foi possível abrir a fotografia."; };
    $("stage").replaceChildren(img);
  }
}
$("preview").onclick = () => playPreview(Number($("start").value));
$("advance").onclick = () => playPreview(nextOffset);
async function save(decision) {
  const i = current;
  const update = {id:i.id,revision:i.revision,decision:decision || $("editDecision").value,cohort:$("editCohort").value,
    era:$("editEra").value.trim(),event:$("event").value.trim(),students:$("students").value.trim(),
    start:Number($("start").value),end:i.duration ? Number($("end").value) : null,keep_audio:$("keep").checked};
  if (i.duration && update.start >= update.end) {
    throw Error("O fim deve vir depois do início.");
  }
    const response = await fetch("/review",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(update)});
    if (!response.ok) throw Error(response.status === 409 ? "A revisão mudou em outra aba. Recarregue a página." : "Não foi possível salvar. Confira os campos.");
    Object.assign(i, update, {revision:i.revision+1});
    changed = false;
}
async function step(delta, decision=null, close=false) {
  if (busy || !current) return;
  busy = true;
  try {
    const previous = current;
    if (decision || changed) await save(decision);
    if (close) { $("editor").close(); return; }
    const idx = sequence.indexOf(previous);
    const target = sequence[Math.min(sequence.length-1,Math.max(0,idx+delta))];
    const message = decision ? previous.name + " · " + decision + (delta && target === previous ? " · Fim do álbum." : "") : "";
    openItem(target,message);
  } catch(err) {
    $("feedback").textContent = err.message;
    $("notice").textContent = err.message;
  } finally { busy = false; }
}
$("form").oninput = () => {changed = true;};
$("form").onchange = () => {changed = true;};
$("form").onsubmit = e => {e.preventDefault();step(0);};
$("info").onclick = () => {
  const show = $("form").hidden;
  if (show) {
    updateEpochs();
    choices("epochChoices","editEra",Array.from($("epochs").options,o => o.value));
    const events = unique("event");
    $("events").replaceChildren(...events.map(s => new Option(s)));
    choices("eventChoices","event",events.slice(0,12));
  }
  details(show);
};
$("approve").onclick = () => step(1,"Aprovado");
$("reject").onclick = () => step(1,"Rejeitado");
$("prev").onclick = () => step(-1);
$("next").onclick = () => step(1);
$("close").onclick = () => step(0,null,true);
$("editor").oncancel = e => {e.preventDefault();step(0,null,true);};
$("editor").addEventListener("close", () => {releaseMedia();current = null;updateEpochs();render();});
$("reopen").onclick = () => beginAlbum();
document.addEventListener("keydown", e => {
  if (!$("editor").open || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey ||
      e.target.closest("input,select,textarea,video,[contenteditable=true]")) return;
  const action = {ArrowLeft:"prev",ArrowRight:"next",a:"approve",r:"reject"}[e.key];
  if (!action) return;
  e.preventDefault();
  if (!e.repeat && !$(action).disabled) $(action).click();
});
for (const id of ["decision","cohort","format","era","search"]) $(id).oninput = render;
$("clear").onclick = () => { for (const id of ["decision","cohort","format","era","search"]) $(id).value="";render(); };
async function init() {
  const response = await fetch("/items");
  if (!response.ok) throw Error();
  items = (await response.json()).sort((a,b) => a.name.localeCompare(b.name,"pt-BR",{numeric:true}) || a.id-b.id);
  options("format",unique("format"));options("decision",decisions);options("editDecision",decisions);
  options("cohort",cohorts);options("editCohort",cohorts);updateEpochs();beginAlbum();
  if (!current) render();
}
init().catch(() => { $("count").textContent = "Falha ao abrir catálogo"; $("message").textContent = "Verifique o servidor local e atualize a página."; });
