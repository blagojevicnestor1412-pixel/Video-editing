// One continuous red line: it runs along the baseline, draws a heart and
// carries on. Hand-tuned, slightly asymmetric lobes so it reads as drawn
// rather than as a stock icon.
//   <svg class="heartline" data-w="888" data-h="120" data-x="120" data-s="78" data-stroke="3">
function heartPath(W, B, hx, s) {
  const p = (dx, dy) => `${(hx + dx * s).toFixed(2)} ${(B - dy * s).toFixed(2)}`;
  return [
    `M 0 ${B}`, `L ${p(-0.02, 0)}`,
    `C ${p(-0.25, 0.12)} ${p(-0.64, 0.42)} ${p(-0.64, 0.76)}`,
    `C ${p(-0.64, 1.04)} ${p(-0.42, 1.16)} ${p(-0.24, 1.16)}`,
    `C ${p(-0.10, 1.16)} ${p(-0.02, 1.07)} ${p(0, 0.94)}`,
    `C ${p(0.03, 1.08)} ${p(0.12, 1.18)} ${p(0.27, 1.18)}`,
    `C ${p(0.46, 1.18)} ${p(0.67, 1.04)} ${p(0.67, 0.76)}`,
    `C ${p(0.67, 0.42)} ${p(0.30, 0.14)} ${p(0.02, 0)}`,
    `L ${W} ${B}`,
  ].join(' ');
}
document.querySelectorAll('svg.heartline').forEach(svg => {
  const W = +svg.dataset.w, H = +svg.dataset.h, s = +svg.dataset.s;
  const hx = +svg.dataset.x, B = H - 2 - (+svg.dataset.stroke);
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  svg.setAttribute('width', W); svg.setAttribute('height', H);
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', heartPath(W, B, hx, s));
  path.setAttribute('stroke-width', svg.dataset.stroke);
  svg.appendChild(path);
});
