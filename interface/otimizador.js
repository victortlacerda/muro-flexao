// Aba Otimizador (opcional). Usa D, ler, api, br, esc, mostra, montar e calcular do app.js; o app funciona igual sem este arquivo.
"use strict";
const Otim = (() => {
  const PAPEL = {economica: "Econômica", equilibrada: "Equilibrada", conservadora: "Conservadora", menor_base: "Menor base"};
  const CURTO = {tombamento: "Tomb.", deslizamento: "Desl.", base: "Cap. carga", ductilidade: "x/d", cortante: "Cortante"};
  const MOTIVO = {tombamento: "tombamento", deslizamento: "deslizamento", base: "capacidade de carga", ductilidade: "ductilidade (x/d ≤ 0,45)", cortante: "cortante sem estribo",
    largura: "base maior que a largura máxima", nucleo: "resultante fora do núcleo central", folga: "folga menor que a pedida"};
  const PRECO = {concreto: ["Concreto", "R$/m³"], aco: ["Aço", "R$/kg"], forma: ["Forma", "R$/m²"]};
  let res = null, todas = false, estado = {faixas: {}, precos: {}, dente: "como"}, pronta = false;
  const $o = s => document.querySelector("#otim " + s);
  const pc = v => v == null ? "∞" : br(Math.round(v * 100) + 0, 0) + "%";
  const formas = () => { const f = D.exemplo.forma; return estado.dente === "comparar" && f < 15 ? [f, f % 2 ? f + 1 : f - 1] : [f]; };
  const medidas = () => [...new Set(formas().flatMap(f => D.muros[f].campos))].filter(k => k !== "h");
  const guardar = () => document.querySelectorAll("#otim [data-o]").forEach(i => {
    const [a, b, c] = i.dataset.o.split("."), v = i.type === "checkbox" ? i.checked : i.value.trim();
    if (c) (estado[a][b] ??= {})[c] = v; else if (b) estado[a][b] = v; else estado[a] = v;
  });
  const cx = (o, v, rot, dica) => `<input data-o="${o}" value="${mostra(v)}" aria-label="${esc(rot)}"${dica ? ` placeholder="${esc(dica)}"` : ""}>`;

  function form() {
    const at = ler().muro, un = k => D.campos_muro[k][1] === "m" ? " (m)" : "", temPar = D.exemplo.forma < 15, comDente = D.exemplo.forma % 2 === 1;
    if (!temPar) estado.dente = "como";
    $o("#o_form").innerHTML = `<section><h2>Otimizador</h2><p>Escolha as medidas que podem variar e a faixa de cada uma. A linha em branco fica com o valor atual. A altura h não varia, porque vem do desnível, e o terreno da frente fica na mesma cota.</p>
      ${temPar ? `<label class="campo"><b>Dente na sapata</b><select data-o="dente"><option value="como">${comDente ? "sempre com dente" : "sem dente"}, como na forma escolhida</option><option value="comparar"${estado.dente === "comparar" ? " selected" : ""}>comparar com e sem dente</option></select><small>${comDente ? "" : "Para comparar, informe também as faixas do dente (x1, x2 e x3)."}</small></label>` : ""}
      <div class="rol"><table><thead><tr><th>Medida</th><th>Atual</th><th>Mínimo</th><th>Máximo</th><th>Passo</th></tr></thead><tbody>${medidas().map(k => { const f = estado.faixas[k] || {}, r = D.campos_muro[k][0];
        return `<tr><td><b>${esc(r)}</b>${un(k)}<small>${esc(D.campos_muro[k][2])}</small></td><td>${mostra(at[k] ?? "–")}</td>${[["min", "mínimo"], ["max", "máximo"], ["passo", "passo"]].map(([x, n]) => `<td>${cx(`faixas.${k}.${x}`, f[x], `${r}, ${n}`)}</td>`).join("")}</tr>`; }).join("")}</tbody></table></div></section>
      <section><h2>Exigências e preços (opcionais)</h2><div class="g">
        <label class="campo"><b>Folga mínima (%)</b>${cx("folga_min", estado.folga_min, "Folga mínima")}<small>acima do FS e das resistências exigidos; em branco = basta atender</small></label>
        <label class="campo"><b>Largura máxima da base (m)</b>${cx("B_max", estado.B_max, "Largura máxima da base")}<small>para divisa ou limite de escavação; em branco = sem limite</small></label>
        ${Object.entries(PRECO).map(([k, [r, u]]) => `<label class="campo"><b>${r} (${u})</b>${cx("precos." + k, estado.precos[k], r)}<small>${k === "concreto" ? "com os três preços, a comparação é pelo custo; sem eles, pelo volume de concreto" : k === "aco" ? "só a armadura principal entra na conta" : "faces acima da base"}</small></label>`).join("")}</div>
        <p><label class="chk"><input type="checkbox" data-o="nucleo"${estado.nucleo ? " checked" : ""}> Exigir a resultante no núcleo central (base toda comprimida)</label></p>
        <p><button id="o_ir">Comparar opções</button> <button class="s" id="o_parar" hidden>Parar</button></p><div id="o_msg" aria-live="polite"></div></section>`;
    pronta = true;
  }
  const papeis = x => x.papeis.map(p => PAPEL[p]).join(" e ");
  const medidasDe = x => Object.keys(res.faixas).filter(k => k in x.muro).map(k => `${esc(D.campos_muro[k][0])} = ${mostra(x.muro[k])}`).join("; ");
  const consumo = x => (x.custo != null ? `R$ ${br(x.custo)}; ` : "") + `${br(x.concreto)} m³ de concreto; ${br(x.aco, 1)} kg de aço`;
  const usar = i => `<button class="s" data-usar="${i}">Usar</button>`;

  function grafico() {
    const L = 560, H = 250, ps = res.opcoes.filter(x => x.folga != null), v = x => x.custo ?? x.concreto, at = res.atual, tds = at.folga != null ? [...ps, at] : ps;
    if (ps.length < 2) return "";
    const lim = f => { const a = Math.min(...tds.map(f)), b = Math.max(...tds.map(f)), d = (b - a || Math.abs(a) || 1) * .08; return [a - d, b + d]; };
    const [xa, xb] = lim(v), [ya, yb] = lim(x => x.folga), X = q => 52 + (q - xa) / (xb - xa) * (L - 66), Y = q => H - 38 - (q - ya) / (yb - ya) * (H - 56);
    const COR = {economica: "#b3261e", equilibrada: "#0a7d2c", conservadora: "#1d5fa8", menor_base: "#8a5a00"};
    const pt = (x, i) => { const p = x.papeis[0]; return `<circle cx="${X(v(x))}" cy="${Y(x.folga)}" r="${p ? 6 : 3}" fill="${p ? COR[p] : "#8b96a1"}"><title>${esc(papeis(x) || "Outra opção")}: ${consumo(x)}; folga ${pc(x.folga)}</title></circle>`; };
    const leg = Object.keys(PAPEL).filter(p => ps.some(x => x.papeis[0] === p)).map(p => { const x = ps.find(x => x.papeis[0] === p); return `<span><i style="background:${COR[p]}"></i>${papeis(x)}</span>`; }).join("");
    const cs = ps.filter(x => !(x.papeis.length === 1 && x.papeis[0] === "menor_base")).sort((a, b) => v(a) - v(b));
    return `<svg viewBox="0 0 ${L} ${H}" role="img" aria-label="Folga do muro em função do consumo"><g stroke="#aab3bd" fill="none"><path d="M52 12V${H - 38}H${L - 14}"/><polyline points="${cs.map(x => X(v(x)) + "," + Y(x.folga)).join(" ")}"/></g>
      ${ps.filter(x => !x.papeis.length).map(pt).join("")}${ps.filter(x => x.papeis.length).map(pt).join("")}${at.folga != null ? `<path d="M${X(v(at)) - 6} ${Y(at.folga)}h12m-6-6v12" stroke="#1c2530" stroke-width="2"><title>Atual: folga ${pc(at.folga)}</title></path>` : ""}
      <g font-size="12" fill="#1c2530"><text x="52" y="${H - 22}">${br(xa)}</text><text x="${L - 14}" y="${H - 22}" text-anchor="end">${br(xb)}</text><text x="${L / 2}" y="${H - 6}" text-anchor="middle">${at.custo != null ? "Custo (R$ por metro)" : "Concreto (m³ por metro)"}</text>
      <text x="46" y="20" text-anchor="end">${pc(yb)}</text><text x="46" y="${H - 38}" text-anchor="end">${pc(ya)}</text><text x="58" y="20">Folga do muro</text></g></svg><p class="leg">${leg}<span><b>+</b> Atual</span></p>`;
  }
  function tabela() {
    const vs = Object.keys(CURTO), ks = Object.keys(res.faixas), ops = res.opcoes.map((x, i) => [x, i]).filter(([x]) => todas || x.papeis.length);
    const lins = f => `<tr>${f(res.atual, "Atual", null)}</tr>` + ops.map(([x, i]) => `<tr${x.papeis.length ? ' class="dest"' : ""}>${f(x, papeis(x) || "Intermediária", i)}</tr>`).join("");
    const custo = !!res.precos, dente = res.formas.length > 1;
    // duas tabelas, para a folga aparecer sem rolar para o lado
    return `<h3>Folga de cada verificação</h3><div class="rol"><table class="cmp"><thead><tr><th>Opção</th>${vs.map(k => `<th>${CURTO[k]}</th>`).join("")}<th></th></tr></thead><tbody>${lins((x, n, i) => `<td><b>${n}</b></td>${vs.map(k => `<td class="${x.folgas[k] != null && x.folgas[k] < 0 ? "nok" : k === x.governa ? "gov" : ""}">${pc(x.folgas[k])}</td>`).join("")}<td>${i == null ? "" : usar(i)}</td>`)}</tbody></table></div>
      <h3>Medidas e consumo por metro de muro</h3><div class="rol"><table class="cmp"><thead><tr><th>Opção</th>${dente ? "<th>Dente</th>" : ""}${ks.map(k => `<th>${esc(D.campos_muro[k][0])}</th>`).join("")}<th>Base<br>(m)</th><th>Concreto<br>(m³)</th><th>Aço<br>(kg)</th><th>Forma<br>(m²)</th>${custo ? "<th>Custo<br>(R$)</th>" : ""}</tr></thead><tbody>${lins((x, n) => `<td><b>${n}</b></td>${dente ? `<td>${x.forma % 2 && x.forma < 15 ? "sim" : "não"}</td>` : ""}${ks.map(k => `<td>${k in x.muro ? mostra(x.muro[k]) : "–"}</td>`).join("")}<td>${br(x.B)}</td><td>${br(x.concreto)}</td><td>${br(x.aco, 1)}</td><td>${br(x.m2_forma)}</td>${custo ? `<td>${br(x.custo)}</td>` : ""}`)}</tbody></table></div>`;
  }
  function mostrar() {
    const r = res, n = Object.entries(r.reprovas).sort((a, b) => b[1] - a[1]).map(([k, q]) => `${MOTIVO[k]} (${q})`).join(", "), inv = Object.entries(r.invalidas).sort((a, b) => b[1] - a[1]);
    const lims = r.opcoes.filter(x => x.papeis.length && x.limites.length).map(x => `${papeis(x)}: ${x.limites.map(([k, l]) => `${D.campos_muro[k][0]} no ${l}`).join(", ")}`);
    const outras = r.opcoes.filter(x => !x.papeis.length).length, um = r.opcoes.some(x => x.papeis.includes("economica") && x.papeis.includes("conservadora")), semEq = r.opcoes.length && !um && !r.opcoes.some(x => x.papeis.includes("equilibrada"));
    $o("#o_res").innerHTML = `<section><h2>Comparação das opções</h2><p>${r.combinacoes} combinações calculadas; <b>${r.passam}</b> atendem a tudo.${n ? ` Motivos das que saíram: ${n}.` : ""}</p>${inv.length ? `<p>Combinações que não formam um muro válido: ${inv.map(([t, q]) => `${esc(t)} (${q})`).join("; ")}.</p>` : ""}
      ${r.opcoes.length ? `${grafico()}${tabela()}${outras ? `<p><button class="s" id="o_todas">${todas ? "Mostrar só as opções principais" : `Mostrar também as ${outras} intermediárias`}</button></p>` : ""}
      <p><label class="chk"><input type="checkbox" id="o_mem"> Incluir este estudo na memória de cálculo</label></p>
      <h3>Como ler</h3><ul><li><b>Folga</b> é o quanto o valor obtido passa do exigido. Zero é atender no limite. A menor de cada linha, em destaque, é a que governa o muro.</li>
      <li><b>Econômica</b>: menor ${r.precos ? "custo" : "volume de concreto"}. <b>Conservadora</b>: maior folga dentro das faixas. <b>Menor base</b>: sapata mais curta.</li>
      <li><b>Equilibrada</b>: até ela, a folga cresce mais depressa que o consumo; depois, mais devagar. É o ponto da curva mais afastado da reta entre a econômica e a conservadora.${semEq ? " Nestas faixas a curva não tem esse ponto." : ""}</li>${um ? "<li>Uma só opção reúne o menor consumo e a maior folga.</li>" : ""}</ul>
      ${lims.length ? `<p><b>Medidas que pararam na ponta da faixa.</b> Uma faixa mais larga pode mudar a opção. ${lims.map(esc).join(". ")}.</p>` : ""}
      <p><small>O aço é o das armaduras principais em barras retas, sem ancoragem, emendas, armadura secundária nem perdas. Escavação e reaterro não entram. A busca não verifica fissuração, dimensionamento do dente nem estabilidade global; confira esses pontos antes de adotar uma opção.</small></p>`
      : `<p class="nok">Nenhuma combinação atende. Alargue as faixas da medida ligada ao motivo mais frequente.</p>`}</section>`;
  }
  function usarOpcao(x) {
    const d = ler(); $o("#o_msg").textContent = "";
    Object.assign(D.exemplo, d, {forma: x.forma, muro: {...x.muro}, hf: d.ff_tipo === "nao" ? d.hf : x.hf}); Object.assign(guardado.muro, x.muro);
    const inc = document.querySelector("#o_mem")?.checked;
    montar(); if (inc) document.querySelector("#o_mem").checked = true;
    calcular(); guardar(); form(); $o("#o_msg").innerHTML = `<p class="ok">Medidas da opção ${esc(papeis(x) || "intermediária")} aplicadas ao projeto.</p>`;
  }
  async function acompanhar() {
    const t = await fetch("/api/otimizador").then(r => r.json());
    if (!$o("#o_ir")) return;
    $o("#o_ir").disabled = t.rodando; $o("#o_parar").hidden = !t.rodando;
    if (t.rodando) {                                          // o tempo que falta só aparece depois de 8 s: antes, a partida dos processos distorce a conta
      const f = t.feitos && t.total && t.segundos > 8 ? t.segundos / t.feitos * (t.total - t.feitos) : null;
      $o("#o_msg").innerHTML = `<progress max="${t.total || 1}" value="${t.feitos}"></progress> ${t.feitos} de ${t.total || "…"}${f != null ? `, faltam cerca de ${f < 90 ? Math.ceil(f) + " s" : Math.ceil(f / 60) + " min"}` : ""}`;
      return setTimeout(acompanhar, 700);
    }
    $o("#o_msg").innerHTML = t.erro ? `<p class="nok">${esc(t.erro)}</p>` : "";
    if (t.fim) { res = t.fim; todas = false; mostrar(); }
  }
  async function iniciar() {
    guardar();
    try { $o("#o_res").innerHTML = ""; await api("/api/otimizar", {...ler(), otimizador: estado}); acompanhar(); } catch (e) { $o("#o_msg").innerHTML = `<p class="nok">${esc(e.message)}</p>`; }
  }
  function abrir(sim) {
    document.querySelectorAll("#abas button").forEach(b => b.setAttribute("aria-selected", (b.dataset.aba === "otim") === sim));
    if (sim) { if (pronta) guardar(); form(); }
    $("#form").hidden = sim; $("#otim").hidden = !sim; document.querySelector("main").classList.toggle("larga", sim);
  }
  document.addEventListener("click", e => {
    const a = e.target.closest("#abas button"); if (a) return abrir(a.dataset.aba === "otim");
    if (e.target.id === "o_ir") iniciar();
    if (e.target.id === "o_parar") api("/api/otimizador/parar", {});
    if (e.target.id === "o_todas") { const m = $o("#o_mem").checked; todas = !todas; mostrar(); $o("#o_mem").checked = m; }
    if (e.target.dataset?.usar) usarOpcao(res.opcoes[+e.target.dataset.usar]);
  });
  document.addEventListener("change", e => { if (e.target.dataset?.o === "dente") { guardar(); form(); } });
  return {incluir: () => !!document.querySelector("#o_mem")?.checked};
})();
