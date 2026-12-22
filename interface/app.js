const $ = s => document.querySelector(s), br = (v, n = 2) => v == null ? "∞" : v.toLocaleString("pt-BR", {minimumFractionDigits: n, maximumFractionDigits: n});
const GRUPOS = [["Água, sobrecarga e frente", ["q", "gamma_w"]],
  ["Base e fatores de segurança", ["delta_base", "a_base", "FS_tomb", "FS_desl", "FS_base"]], ["Concreto (NBR 6118)", ["gamma_conc", "fck", "fyk", "gamma_c", "gamma_s", "gamma_f", "cob", "phi_barra"]]];
const EXTRA = {"Água, sobrecarga e frente": [["zw", "NA atrás (m)", "profundidade a partir do topo; em branco = sem água"], ["zwf", "NA na frente (m)", "profundidade a partir do topo; em branco = sem água"]],
  "Base e fatores de segurança": [["R_base", "Capacidade última R (kPa)", "sem dividir pelo FS; em branco = o programa calcula"]]};
const COLS = {nome: "Nome", espessura: "Esp. (m)", gamma: "γ (kN/m³)", gamma_sat: "γsat (kN/m³)", phi: "φ (°)", c: "c (kPa)", E: "E (MPa)", nu: "ν"};
let D, relogio, vez = 0;
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const mostra = v => esc(typeof v === "number" ? String(v).replace(".", ",") : v);
const val = k => k.split(".").reduce((o, p) => o?.[p], D.exemplo);
const campo = (k, rot, exp) => `<label class="campo"><b>${esc(rot)}</b><input id="f_${k}" data-k="${k}" value="${mostra(val(k))}"><small>${esc(exp)}</small></label>`;
const linha = c => `<tr>${Object.keys(COLS).map(k => `<td><input data-c="${k}" aria-label="${COLS[k]}" value="${mostra(c[k])}"></td>`).join("")}<td><button class="s" data-x aria-label="Remover camada">×</button></td></tr>`;
const GRUPO = {muro: ["muros", "campos_muro", "forma"], terreno: ["terrenos", "campos_terreno", "terreno_tipo"]};
const guardado = {muro: {}, terreno: {}};      // valores já digitados, para não perder ao trocar de forma
const figs = g => { const [t, , f] = GRUPO[g]; return `<div class="figs" role="group">${Object.entries(D[t]).map(([n, x]) => `<button type="button" data-g="${g}" data-n="${n}" title="${n}. ${esc(x.nome)}" aria-label="${n}. ${esc(x.nome)}" aria-pressed="${n == D.exemplo[f]}">${x.fig}</button>`).join("")}</div>`; };
const camposDe = g => { const [t, cs, f] = GRUPO[g], x = D[t][D.exemplo[f]]; return `<p><b>${D.exemplo[f]}. ${esc(x.nome)}</b></p><div class="g">${x.campos.map(k => { const [r, u, e] = D[cs][k]; return campo(g + "." + k, r + (u === "m" ? " (m)" : ""), e); }).join("")}</div>`; };
function escolher(g, n) {
  document.querySelectorAll(`[data-k^="${g}."]`).forEach(i => guardado[g][i.dataset.k.slice(g.length + 1)] = i.value);
  D.exemplo[GRUPO[g][2]] = +n; D.exemplo[g] = {...guardado[g]};
  document.querySelectorAll(`[data-g="${g}"]`).forEach(b => b.setAttribute("aria-pressed", b.dataset.n === n));
  $("#c_" + g).innerHTML = camposDe(g); agendar();
}
function solosFrente() {
  const s = $("#ff_solo"), v = s.value || D.exemplo.ff_solo, ns = [...document.querySelectorAll('#cam [data-c="nome"]')].map(i => i.value.trim());
  s.innerHTML = ns.map(n => `<option>${esc(n)}</option>`).join(""); if (ns.includes(v)) s.value = v;
}
function montar() {
  $("#form").innerHTML = `<section><h2>Projeto</h2><label><b>Nome</b><input data-k="nome" value="${mostra(D.exemplo.nome)}"></label></section>` +
    `<section><h2>Muro (Geometry)</h2>${figs("muro")}<div id="c_muro">${camposDe("muro")}</div></section>` +
    `<section><h2>Terreno atrás do muro (Terrain)</h2>${figs("terreno")}<div class="g">${campo("terreno_h", "Depth of terrain below top of wall (m)", "profundidade do terreno abaixo do topo do muro")}</div><div id="c_terreno">${camposDe("terreno")}</div></section>` +
    `<section><h2>Solo na frente (FF resistance)</h2><div class="g"><label><b>Resistência</b><select data-k="ff_tipo">${Object.entries(D.frente).map(([k, r]) => `<option value="${k}">${r}</option>`).join("")}</select><small>o quanto a terra da frente ajuda</small></label><label><b>Solo (Soil)</b><select data-k="ff_solo" id="ff_solo"></select><small>uma das camadas</small></label>${campo("hf", "Altura h (m)", "da base da sapata até o terreno da frente")}</div></section>` +
    `<section><h2>Solos, do topo para baixo (Soils, Profile)</h2><div class="rol"><table><thead><tr>${Object.values(COLS).map(x => `<th>${x}</th>`).join("")}<th></th></tr></thead><tbody id="cam">${D.exemplo.camadas.map(linha).join("")}</tbody></table></div><small>A última camada vai até o fundo. E e ν só servem para o GEO5 aceitar o solo.</small><p><button class="s" id="mais">Adicionar camada</button></p></section>` +
    GRUPOS.map(([t, ks]) => `<section><h2>${t}</h2><div class="g">${ks.map(k => { const [r, u, e] = D.campos[k]; return campo(k, r + (u === "-" ? "" : ` (${u})`), e); }).join("")}${(EXTRA[t] || []).map(x => campo(...x)).join("")}${t.startsWith("Concreto") ? `<label><b>Empuxo na parede</b><select data-k="empuxo_parede"><option value="repouso">em repouso (pressure at rest)</option><option value="ativo">ativo (active pressure)</option></select><small>usado só na armadura da parede</small></label>` : ""}</div></section>`).join("");
  ["empuxo_parede", "ff_tipo"].forEach(k => $(`[data-k="${k}"]`).value = D.exemplo[k]);
  solosFrente();
}
function ler() {
  const d = {forma: D.exemplo.forma, terreno_tipo: D.exemplo.terreno_tipo, muro: {}, terreno: {}};
  document.querySelectorAll("[data-k]").forEach(i => { const [a, b] = i.dataset.k.split("."); if (b) d[a][b] = i.value.trim(); else d[a] = i.value.trim(); });
  d.camadas = [...document.querySelectorAll("#cam tr")].map(tr => Object.fromEntries([...tr.querySelectorAll("[data-c]")].map(i => [i.dataset.c, i.value.trim()])));
  return d;
}
async function api(u, d) {
  const r = await fetch(u, {method: "POST", body: JSON.stringify(d)}), j = await r.json();
  if (!r.ok) throw Error(j.erro);
  return j;
}
function croqui(svg) {      // cada cota com campo vira uma caixa editável, na posição do texto
  const t = document.createElement("template"); t.innerHTML = svg;
  const cs = [...t.content.querySelectorAll("g.cota")].map(g => {
    g.removeAttribute("class");
    const x = g.querySelector("text"), k = g.dataset.campo, a = x.getAttribute("text-anchor"), i = k.endsWith(".s1") || k.endsWith(".s2"), n = k.split(".")[1];
    x.remove();
    return {campo: k, x: +x.getAttribute("x"), y: +x.getAttribute("y") - 4, rot: i ? "" : k === "terreno.s" ? "1:" : n === "shank" ? "Shank" : n, un: i ? ":1" : "", alinha: a === "start" ? "esq" : a === "end" ? "dir" : ""};
  });
  Cotas.desenhar($("#croqui"), t.innerHTML, cs);
}
async function calcular() {
  const n = ++vez;
  try {
    const {resultado: r, croqui: svg, cena} = await api("/api/calcular", ler());
    if (n !== vez) return;
    $("#erro").textContent = ""; croqui(svg); Vista3D.desenhar(cena); $("#mem").disabled = false;
    const s = ok => `<td class="${ok ? "ok" : "nok"}">${ok ? "atende" : "não atende"}</td>`, N = {tombamento: "Tombamento", deslizamento: "Deslizamento", base: "Capacidade de carga"};
    $("#res").innerHTML = `<table><tr><th>Verificação</th><th>FS</th><th></th></tr>${Object.keys(N).map(k => `<tr><td>${N[k]}</td><td>${br(r.FS[k])}</td>${s(r.ok[k])}</tr>`).join("")}</table>
      <table><tr><th>Seção</th><th>Md (kN·m/m)</th><th>As (cm²/m)</th><th></th></tr>${Object.values(r.concreto).map(x => { return `<tr><td>${x.nome}</td><td>${br(x.Md)}</td><td>${x.As == null ? "–" : br(x.As)}</td>${s(x.ok)}</tr>`; }).join("")}</table>`;
  } catch (e) { if (n === vez) { $("#erro").textContent = e.message; $("#res").innerHTML = ""; $("#mem").disabled = true; } }
}
async function acompanhar() {
  const t = await fetch("/api/geo5").then(r => r.json()), g = t.fim?.geo5;
  $("#geo").disabled = t.rodando;
  $("#g5").innerHTML = t.erro ? `<p class="nok">${esc(t.erro)}</p>` : g ? `<table><tr><th>Grandeza</th><th>Manual</th><th>GEO5</th></tr>${g.comparacao.map(x => `<tr><td>${esc(x.nome)}</td><td>${br(x.manual)}</td><td>${br(x.geo5)}</td></tr>`).join("")}</table><p><a href="${esc(t.fim.url)}" target="_blank">Abrir a memória com a conferência</a></p>`
    : t.rodando ? `<ul>${t.log.slice(-6).map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
  if (t.rodando) setTimeout(acompanhar, 1500);
}
const agendar = () => { clearTimeout(relogio); relogio = setTimeout(calcular, 300); };
document.addEventListener("input", e => { if (e.target.id === "solo") { Vista3D.estado.solo = e.target.checked; return Vista3D.desenhar(Vista3D.estado.cena); } if (e.target.dataset?.c === "nome") solosFrente(); agendar(); });
addEventListener("resize", () => agendar());
document.addEventListener("click", async e => {
  const f = e.target.closest("[data-g]"); if (f) escolher(f.dataset.g, f.dataset.n);
  if (e.target.id === "mais") { $("#cam").insertAdjacentHTML("beforeend", linha({})); agendar(); }
  if (e.target.matches("[data-x]")) { e.target.closest("tr").remove(); solosFrente(); agendar(); }
  if (e.target.id === "geo") { try { await api("/api/geo5", ler()); acompanhar(); } catch (x) { $("#g5").innerHTML = `<p class="nok">${esc(x.message)}</p>`; } }
  if (e.target.id === "mem") { const w = open("", "_blank"); try { w.location = (await api("/api/memoria", ler())).url; } catch (x) { w.close(); $("#erro").textContent = x.message; } }
});
fetch("/api/campos").then(r => r.json()).then(d => { D = d; Object.assign(guardado.muro, d.exemplo.muro); Object.assign(guardado.terreno, d.exemplo.terreno); montar(); Vista3D.ligar($("#v3d")); calcular(); acompanhar(); });
