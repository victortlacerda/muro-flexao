const $ = s => document.querySelector(s), br = (v, n = 2) => v == null ? "∞" : v.toLocaleString("pt-BR", {minimumFractionDigits: n, maximumFractionDigits: n});
const GRUPOS = [["Geometria (Geometry)", ["H", "k1", "k2", "ponta", "talao", "hb"]], ["Água, sobrecarga e frente", ["q", "hf", "f_passivo", "gamma_w"]],
  ["Base e fatores de segurança", ["delta_base", "a_base", "FS_tomb", "FS_desl", "FS_base"]], ["Concreto (NBR 6118)", ["gamma_conc", "fck", "fyk", "gamma_c", "gamma_s", "gamma_f", "cob", "phi_barra"]]];
const EXTRA = {"Água, sobrecarga e frente": [["zw", "NA atrás (m)", "profundidade a partir do topo; em branco = sem água"], ["zwf", "NA na frente (m)", "profundidade a partir do topo; em branco = sem água"]],
  "Base e fatores de segurança": [["R_base", "Capacidade última R (kPa)", "sem dividir pelo FS; em branco = o programa calcula"]]};
const COLS = {nome: "Nome", espessura: "Esp. (m)", gamma: "γ (kN/m³)", gamma_sat: "γsat (kN/m³)", phi: "φ (°)", c: "c (kPa)", E: "E (MPa)", nu: "ν"};
let D, relogio, vez = 0;
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const mostra = v => esc(typeof v === "number" ? String(v).replace(".", ",") : v);
const campo = (k, rot, exp) => `<label><b>${esc(rot)}</b><input data-k="${k}" value="${mostra(D.exemplo[k])}"><small>${esc(exp)}</small></label>`;
const linha = c => `<tr>${Object.keys(COLS).map(k => `<td><input data-c="${k}" aria-label="${COLS[k]}" value="${mostra(c[k])}"></td>`).join("")}<td><button class="s" data-x aria-label="Remover camada">×</button></td></tr>`;
function montar() {
  $("#form").innerHTML = `<section><h2>Projeto</h2><label><b>Nome</b><input data-k="nome" value="${mostra(D.exemplo.nome)}"></label></section>` +
    `<section><h2>Solos, do topo para baixo (Soils, Profile)</h2><div class="rol"><table><thead><tr>${Object.values(COLS).map(x => `<th>${x}</th>`).join("")}<th></th></tr></thead><tbody id="cam">${D.exemplo.camadas.map(linha).join("")}</tbody></table></div><small>A última camada vai até o fundo. E e ν só servem para o GEO5 aceitar o solo.</small><p><button class="s" id="mais">Adicionar camada</button></p></section>` +
    GRUPOS.map(([t, ks]) => `<section><h2>${t}</h2><div class="g">${ks.map(k => { const [r, u, e] = D.campos[k]; return campo(k, r + (u === "-" ? "" : ` (${u})`), e); }).join("")}${(EXTRA[t] || []).map(x => campo(...x)).join("")}${t.startsWith("Concreto") ? `<label><b>Empuxo na parede</b><select data-k="empuxo_parede"><option value="repouso">em repouso (pressure at rest)</option><option value="ativo">ativo (active pressure)</option></select><small>usado só na armadura da parede</small></label>` : ""}</div></section>`).join("");
  $('[data-k="empuxo_parede"]').value = D.exemplo.empuxo_parede;
}
function ler() {
  const d = {};
  document.querySelectorAll("[data-k]").forEach(i => d[i.dataset.k] = i.value.trim());
  d.camadas = [...document.querySelectorAll("#cam tr")].map(tr => Object.fromEntries([...tr.querySelectorAll("[data-c]")].map(i => [i.dataset.c, i.value.trim()])));
  return d;
}
async function api(u, d) {
  const r = await fetch(u, {method: "POST", body: JSON.stringify(d)}), j = await r.json();
  if (!r.ok) throw Error(j.erro);
  return j;
}
async function calcular() {
  const n = ++vez;
  try {
    const {resultado: r, croqui} = await api("/api/calcular", ler());
    if (n !== vez) return;
    $("#erro").textContent = ""; $("#croqui").innerHTML = croqui; $("#mem").disabled = false;
    const s = ok => `<td class="${ok ? "ok" : "nok"}">${ok ? "atende" : "não atende"}</td>`, N = {tombamento: "Tombamento", deslizamento: "Deslizamento", base: "Capacidade de carga"}, P = {parede: "Parede", ponta: "Ponta", talao: "Talão"};
    $("#res").innerHTML = `<table><tr><th>Verificação</th><th>FS</th><th></th></tr>${Object.keys(N).map(k => `<tr><td>${N[k]}</td><td>${br(r.FS[k])}</td>${s(r.ok[k])}</tr>`).join("")}</table>
      <table><tr><th>Seção</th><th>Md (kN·m/m)</th><th>As (cm²/m)</th><th></th></tr>${Object.keys(P).map(k => { const x = r.concreto[k]; return `<tr><td>${P[k]}</td><td>${br(x.Md)}</td><td>${x.As == null ? "–" : br(x.As)}</td>${s(x.ok)}</tr>`; }).join("")}</table>`;
  } catch (e) { if (n === vez) { $("#erro").textContent = e.message; $("#res").innerHTML = ""; $("#croqui").innerHTML = ""; $("#mem").disabled = true; } }
}
const agendar = () => { clearTimeout(relogio); relogio = setTimeout(calcular, 300); };
document.addEventListener("input", agendar);
document.addEventListener("click", async e => {
  if (e.target.id === "mais") { $("#cam").insertAdjacentHTML("beforeend", linha({})); agendar(); }
  if (e.target.matches("[data-x]")) { e.target.closest("tr").remove(); agendar(); }
  if (e.target.id === "mem") { const w = open("", "_blank"); try { w.location = (await api("/api/memoria", ler())).url; } catch (x) { w.close(); $("#erro").textContent = x.message; } }
});
fetch("/api/campos").then(r => r.json()).then(d => { D = d; montar(); calcular(); });
