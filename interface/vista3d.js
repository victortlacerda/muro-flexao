// Vista 3D do muro: extruda o corte (muro e solo por camada) e desenha em SVG. Arraste para girar, roda para aproximar.
"use strict";
window.Vista3D = (function () {
  const st = {yaw: -35, pitch: 22, zoom: 1, cena: null, solo: true};
  let div;
  function render() {
    const c = st.cena, L = c.comprimento, g = Math.PI / 180;
    const cy = Math.cos(st.yaw * g), sy = Math.sin(st.yaw * g), cp = Math.cos(st.pitch * g), sp = Math.sin(st.pitch * g);
    const pr = ([x, z, w]) => { const v = -x * sy + w * cy; return [x * cy + w * sy, -z * cp - v * sp, -z * sp + v * cp]; };
    const pecas = [[c.muro, "#b8bec6"], ...(st.solo ? c.solo : [])];
    let fs = [0, L].flatMap(w => pecas.map(([p, cor]) => ({p: p.map(q => [...q, w]), n: [0, 0, w ? 1 : -1], cor})));
    c.lados.forEach(q => { if (st.solo ? !q.oculta : q.muro) fs.push({p: [[...q.a, 0], [...q.b, 0], [...q.b, L], [...q.a, L]], n: [...q.n, 0], cor: q.cor}); });
    fs = fs.filter(f => pr(f.n)[2] > 1e-9).map(f => ({cor: f.cor, p: f.p.map(pr)}));
    fs.forEach(f => f.d = f.p.reduce((s, v) => s + v[2], 0) / f.p.length);
    fs.sort((a, b) => a.d - b.d);
    const t = fs.flatMap(f => f.p), u = t.map(v => v[0]), w = t.map(v => v[1]), W = 560, H = 380;
    const u0 = Math.min(...u), u1 = Math.max(...u), w0 = Math.min(...w), w1 = Math.max(...w), k = st.zoom * Math.min((W - 24) / (u1 - u0), (H - 24) / (w1 - w0));
    const S = v => (W / 2 + (v[0] - (u0 + u1) / 2) * k).toFixed(1) + "," + (H / 2 - (v[1] - (w0 + w1) / 2) * k).toFixed(1);
    div.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Vista 3D do muro">` + fs.map(f => `<polygon points="${f.p.map(S).join(" ")}" fill="${f.cor}" stroke="#4a4a4a" stroke-width=".7" stroke-linejoin="round"/>`).join("") + "</svg>";
  }
  function ligar(d) {
    div = d; let a = null;
    d.style.cssText = "touch-action:none;cursor:grab";
    d.addEventListener("pointerdown", e => { a = [e.clientX, e.clientY]; d.setPointerCapture(e.pointerId); });
    d.addEventListener("pointermove", e => { if (!a || !st.cena) return; st.yaw -= (e.clientX - a[0]) * .5; st.pitch = Math.max(-10, Math.min(85, st.pitch + (e.clientY - a[1]) * .4)); a = [e.clientX, e.clientY]; render(); });
    ["pointerup", "pointercancel"].forEach(n => d.addEventListener(n, () => a = null));
    d.addEventListener("wheel", e => { e.preventDefault(); st.zoom = Math.max(.5, Math.min(4, st.zoom * (e.deltaY < 0 ? 1.1 : 1 / 1.1))); if (st.cena) render(); }, {passive: false});
    d.addEventListener("dblclick", () => { Object.assign(st, {yaw: -35, pitch: 22, zoom: 1}); if (st.cena) render(); });
  }
  return {ligar, estado: st, desenhar(cena) { st.cena = cena; if (cena) render(); else div.innerHTML = ""; }};
})();
