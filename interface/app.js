const $ = s => document.querySelector(s), br = (v, n = 2) => v == null ? "∞" : v.toLocaleString("pt-BR", {minimumFractionDigits: n, maximumFractionDigits: n});
const GRUPOS = [["Água, sobrecarga e frente", ["q", "gamma_w"]],
  ["Base e fatores de segurança", ["delta_base", "a_base", "FS_tomb", "FS_desl", "FS_base"]], ["Concreto (NBR 6118)", ["gamma_conc", "fck", "fyk", "gamma_c", "gamma_s", "gamma_f", "cob", "phi_barra"]]];
const EXTRA = {"Água, sobrecarga e frente": [["zw", "NA atrás (m)", "profundidade a partir do topo; em branco = sem água"], ["zwf", "NA na frente (m)", "profundidade a partir do topo; em branco = sem água"]],
  "Base e fatores de segurança": [["R_base", "Capacidade última R (kPa)", "sem dividir pelo FS; em branco = o programa calcula"]]};
const COLS_PX = {nome: "Nome", espessura: "Esp. (m)", gamma: "gammaUnsat (kN/m³)", gamma_sat: "gammaSat (kN/m³)", phi: "phi φ (°)", c: "cRef c (kPa)", E: "ERef E (MPa)", nu: "nu ν", psi: "psi ψ (°)", Rinter: "Rinter"};
let COLS = {nome: "Nome", espessura: "Esp. (m)", gamma: "γ (kN/m³)", gamma_sat: "γsat (kN/m³)", phi: "φ (°)", c: "c (kPa)", E: "E (MPa)", nu: "ν"};
let D, relogio, vez = 0;
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const mostra = v => esc(typeof v === "number" ? String(v).replace(".", ",") : v);
const val = k => k.split(".").reduce((o, p) => o?.[p], D.exemplo);
const campo = (k, rot, exp) => `<label class="campo"><b>${esc(rot)}</b><input id="f_${k}" data-k="${k}" value="${mostra(val(k))}"><small>${esc(exp)}</small></label>`;
const linha = c => `<tr>${Object.keys(COLS).map(k => `<td><input data-c="${k}" aria-label="${COLS[k]}" value="${mostra(c[k])}"></td>`).join("")}<td><button class="s" data-x aria-label="Remover camada">×</button></td></tr>`;
// seções que só existem no programa do PLAXIS
const campoPx = k => { const [r, u, e] = D.plaxis.campos[k], o = D.plaxis.opcoes[k], id = "plaxis." + k, rot = r + (u === "-" || u === "txt" ? "" : ` (${u})`);
  return o ? `<label class="campo"><b>${esc(rot)}</b><select id="f_${id}" data-k="${id}">${Object.entries(o).map(([v, t]) => `<option value="${v}"${v === D.exemplo.plaxis[k] ? " selected" : ""}>${esc(t)}</option>`).join("")}</select><small>${esc(e)}</small></label>` : campo(id, rot, e); };
const secoesPx = () => D.plaxis ? D.plaxis.grupos.map(([t, ks]) => `<section><h2>${esc(t)}</h2><div class="g">${ks.map(campoPx).join("")}</div></section>`).join("") : "";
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
    `<section><h2>Muro${D.plaxis ? "" : " (Geometry)"}</h2>${figs("muro")}<div id="c_muro">${camposDe("muro")}</div></section>` +
    `<section><h2>Terreno atrás do muro${D.plaxis ? "" : " (Terrain)"}</h2>${figs("terreno")}<div class="g">${campo("terreno_h", D.plaxis ? "Profundidade do terreno (m)" : "Depth of terrain below top of wall (m)", "profundidade do terreno abaixo do topo do muro")}</div><div id="c_terreno">${camposDe("terreno")}</div></section>` +
    `<section><h2>Solo na frente${D.plaxis ? "" : " (FF resistance)"}</h2><div class="g"><label><b>Resistência</b><select data-k="ff_tipo">${Object.entries(D.frente).map(([k, r]) => `<option value="${k}">${r}</option>`).join("")}</select><small>o quanto a terra da frente ajuda${D.plaxis ? "; só no cálculo manual. Com \"não considerar\", o solo da frente fica na cota da base também no PLAXIS" : ""}</small></label><label><b>Solo (Soil)</b><select data-k="ff_solo" id="ff_solo"></select><small>uma das camadas</small></label>${campo("hf", "Altura h (m)", "da base da sapata até o terreno da frente")}</div></section>` +
    `<section><h2>Solos, do topo para baixo (${D.plaxis ? "Material sets" : "Soils, Profile"})</h2><div class="rol"><table><thead><tr>${Object.values(COLS).map(x => `<th>${x}</th>`).join("")}<th></th></tr></thead><tbody id="cam">${D.exemplo.camadas.map(linha).join("")}</tbody></table></div><small>A última camada vai até o fundo. ${D.plaxis ? "psi em branco = φ − 30° (Bolton). Rinter é a redução de resistência entre o solo e o concreto; 1 = sem redução." : "E e ν só servem para o GEO5 aceitar o solo."}</small><p><button class="s" id="mais">Adicionar camada</button></p></section>` +
    GRUPOS.map(([t, ks]) => `<section><h2>${t}</h2><div class="g">${ks.map(k => { const [r, u, e] = D.campos[k]; return campo(k, r + (u === "-" ? "" : ` (${u})`), e); }).join("")}${(EXTRA[t] || []).map(x => campo(...x)).join("")}${t.startsWith("Concreto") ? `<label><b>Empuxo na parede</b><select data-k="empuxo_parede"><option value="repouso">em repouso${D.plaxis ? "" : " (pressure at rest)"}</option><option value="ativo">ativo${D.plaxis ? "" : " (active pressure)"}</option></select><small>usado só na armadura da parede${D.plaxis ? " do cálculo manual; no PLAXIS, o empuxo é resultado" : ""}</small></label>` : ""}</div></section>`).join("") + secoesPx();
  ["empuxo_parede", "ff_tipo"].forEach(k => $(`[data-k="${k}"]`).value = D.exemplo[k]);
  solosFrente();
}
function ler() {
  const d = {forma: D.exemplo.forma, terreno_tipo: D.exemplo.terreno_tipo, muro: {}, terreno: {}, plaxis: {}};
  document.querySelectorAll("[data-k]").forEach(i => { const [a, b] = i.dataset.k.split("."); if (b) d[a][b] = i.value.trim(); else d[a] = i.value.trim(); });
  d.camadas = [...document.querySelectorAll("#cam tr")].map(tr => Object.fromEntries([...tr.querySelectorAll("[data-c]")].map(i => [i.dataset.c, i.value.trim()])));
  return d;
}
const completo = () => ({...ler(), incluir_estudo: typeof Otim !== "undefined" && Otim.incluir()});   // o estudo do otimizador só entra se for pedido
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
function telaPx(x) {
  const s = ok => ok == null ? "<td>–</td>" : `<td class="${ok ? "ok" : "nok"}">${ok ? "atende" : "não atende"}</td>`, mm = v => v == null ? "–" : br(Math.abs(v), 1) + " mm";
  return (x.ok_calculo ? "" : `<p class="nok">${esc(x.erro)}</p>`) +
    `<table><tr><th>PLAXIS</th><th></th><th></th></tr><tr><td>FS global (ΣMsf)</td><td>${x.FS == null ? "–" : br(x.FS, 3)}</td>${s(x.ok_FS)}</tr><tr><td>Deslocamento do topo</td><td>${mm(x.u_topo)}</td>${s(x.ok_u)}</tr>${Object.values(x.concreto).map(c => `<tr><td>${esc(c.nome)}</td><td>${c.As == null ? "–" : br(c.As) + " cm²/m"}</td>${s(c.ok)}</tr>`).join("")}</table>` +
    (x.comparacao.length ? `<table><tr><th>Grandeza</th><th>Manual</th><th>PLAXIS</th></tr>${x.comparacao.map(c => `<tr><td>${esc(c.nome)}</td><td>${c.manual == null ? "–" : br(c.manual)}</td><td>${c.plaxis == null ? "–" : br(c.plaxis)}</td></tr>`).join("")}</table>` : "") +
    (x.faltou.length ? `<p class="nok">${x.faltou.length} resultado(s) não lido(s); veja a memória.</p>` : "") + `<p><a href="${esc(D.memoria)}" target="_blank">Abrir a memória</a></p><small>Modelo salvo em ${esc(x.projeto)}</small>`;
}
async function acompanhar() {
  const t = await fetch("/api/rodada").then(r => r.json()), g = t.fim?.geo5;
  $("#geo").disabled = t.rodando;
  if (t.fim?.plaxis) D.memoria = t.fim.url;
  $("#g5").innerHTML = t.fim?.plaxis ? telaPx(t.fim.plaxis) : t.erro ? `<p class="nok">${esc(t.erro)}</p>` : g ? `<table><tr><th>Grandeza</th><th>Manual</th><th>GEO5</th></tr>${g.comparacao.map(x => `<tr><td>${esc(x.nome)}</td><td>${br(x.manual)}</td><td>${br(x.geo5)}</td></tr>`).join("")}</table><p><a href="${esc(t.fim.url)}" target="_blank">Abrir a memória com a conferência</a></p>`
    : t.rodando ? `<ul>${t.log.slice(-6).map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
  if (t.rodando) setTimeout(acompanhar, 1500);
}
const agendar = () => { clearTimeout(relogio); relogio = setTimeout(calcular, 300); };
document.addEventListener("input", e => { if (e.target.id === "solo") { Vista3D.estado.solo = e.target.checked; return Vista3D.desenhar(Vista3D.estado.cena); } if (e.target.dataset?.c === "nome") solosFrente(); agendar(); });
document.addEventListener("click", async e => {
  const f = e.target.closest("[data-g][data-n]"); if (f) escolher(f.dataset.g, f.dataset.n);
  if (e.target.id === "mais") { $("#cam").insertAdjacentHTML("beforeend", linha({})); agendar(); }
  if (e.target.matches("#cam [data-x]")) { e.target.closest("tr").remove(); solosFrente(); agendar(); }
  if (e.target.id === "geo") { try { await api("/api/rodar", completo()); acompanhar(); } catch (x) { $("#g5").innerHTML = `<p class="nok">${esc(x.message)}</p>`; } }
  if (e.target.id === "mem") { const w = open("", "_blank"); try { w.location = (await api("/api/memoria", completo())).url; } catch (x) { w.close(); $("#erro").textContent = x.message; } }
});
fetch("/api/campos").then(r => r.json()).then(d => { D = d; if (D.plaxis) COLS = COLS_PX; Object.assign(guardado.muro, d.exemplo.muro); Object.assign(guardado.terreno, d.exemplo.terreno); montar(); Vista3D.ligar($("#v3d")); calcular(); acompanhar();
  if (typeof SlideGlobal !== "undefined") SlideGlobal.iniciar({botao: $("#slide-global"), caso: () => ({...ler(), slide: D.exemplo.slide}),
    gravar: (c, mudou) => { if (mudou) { Object.assign(D.exemplo, c); montar(); calcular(); } else D.exemplo.slide = c.slide; }}); });
