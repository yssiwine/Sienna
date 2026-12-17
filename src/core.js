"use strict";
/* Sienna solver core: meshing, FEM and BEM for linear acoustics.
   Time convention e^{+iωt}. Runs both in the page and in the solver worker. */
var Core = (function () {
  const TAU = 2 * Math.PI;

  /* ---------------- Bessel functions (Numerical Recipes approximations) ---------------- */
  function J0(x) {
    const ax = Math.abs(x);
    if (ax < 8) {
      const y = x * x;
      return (57568490574.0 + y * (-13362590354.0 + y * (651619640.7 + y * (-11214424.18 + y * (77392.33017 + y * -184.9052456))))) /
        (57568490411.0 + y * (1029532985.0 + y * (9494680.718 + y * (59272.64853 + y * (267.8532712 + y)))));
    }
    const z = 8 / ax, y = z * z, xx = ax - 0.785398164;
    const a1 = 1 + y * (-0.1098628627e-2 + y * (0.2734510407e-4 + y * (-0.2073370639e-5 + y * 0.2093887211e-6)));
    const a2 = -0.1562499995e-1 + y * (0.1430488765e-3 + y * (-0.6911147651e-5 + y * (0.7621095161e-6 - y * 0.934935152e-7)));
    return Math.sqrt(0.636619772 / ax) * (Math.cos(xx) * a1 - z * Math.sin(xx) * a2);
  }
  function J1(x) {
    const ax = Math.abs(x);
    if (ax < 8) {
      const y = x * x;
      return x * (72362614232.0 + y * (-7895059235.0 + y * (242396853.1 + y * (-2972611.439 + y * (15704.48260 + y * -30.16036606))))) /
        (144725228442.0 + y * (2300535178.0 + y * (18583304.74 + y * (99447.43394 + y * (376.9991397 + y)))));
    }
    const z = 8 / ax, y = z * z, xx = ax - 2.356194491;
    const a1 = 1 + y * (0.183105e-2 + y * (-0.3516396496e-4 + y * (0.2457520174e-5 + y * -0.240337019e-6)));
    const a2 = 0.04687499995 + y * (-0.2002690873e-3 + y * (0.8449199096e-5 + y * (-0.88228987e-6 + y * 0.105787412e-6)));
    const r = Math.sqrt(0.636619772 / ax) * (Math.cos(xx) * a1 - z * Math.sin(xx) * a2);
    return x < 0 ? -r : r;
  }
  function Y0(x) {
    if (x < 8) {
      const y = x * x;
      return (-2957821389.0 + y * (7062834065.0 + y * (-512359803.6 + y * (10879881.29 + y * (-86327.92757 + y * 228.4622733))))) /
        (40076544269.0 + y * (745249964.8 + y * (7189466.438 + y * (47447.26470 + y * (226.1030244 + y))))) + 0.636619772 * J0(x) * Math.log(x);
    }
    const z = 8 / x, y = z * z, xx = x - 0.785398164;
    const a1 = 1 + y * (-0.1098628627e-2 + y * (0.2734510407e-4 + y * (-0.2073370639e-5 + y * 0.2093887211e-6)));
    const a2 = -0.1562499995e-1 + y * (0.1430488765e-3 + y * (-0.6911147651e-5 + y * (0.7621095161e-6 + y * -0.934945152e-7)));
    return Math.sqrt(0.636619772 / x) * (Math.sin(xx) * a1 + z * Math.cos(xx) * a2);
  }
  function Y1(x) {
    if (x < 8) {
      const y = x * x;
      return x * (-0.4900604943e13 + y * (0.1275274390e13 + y * (-0.5153438139e11 + y * (0.7349264551e9 + y * (-0.4237922726e7 + y * 0.8511937935e4))))) /
        (0.2499580570e14 + y * (0.4244419664e12 + y * (0.3733650367e10 + y * (0.2245904002e8 + y * (0.1020426050e6 + y * (0.3549632885e3 + y)))))) +
        0.636619772 * (J1(x) * Math.log(x) - 1 / x);
    }
    const z = 8 / x, y = z * z, xx = x - 2.356194491;
    const a1 = 1 + y * (0.183105e-2 + y * (-0.3516396496e-4 + y * (0.2457520174e-5 + y * -0.240337019e-6)));
    const a2 = 0.04687499995 + y * (-0.2002690873e-3 + y * (0.8449199096e-5 + y * (-0.88228987e-6 + y * 0.105787412e-6)));
    return Math.sqrt(0.636619772 / x) * (Math.sin(xx) * a1 + z * Math.cos(xx) * a2);
  }

  /* ---------------- complex helpers ---------------- */
  const C = {
    mul: (a, b) => [a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]],
    div: (a, b) => { const d = b[0] * b[0] + b[1] * b[1]; return [(a[0] * b[0] + a[1] * b[1]) / d, (a[1] * b[0] - a[0] * b[1]) / d]; },
    sqrt: (a) => { const r = Math.hypot(a[0], a[1]); let x = Math.sqrt((r + a[0]) / 2), y = Math.sqrt(Math.max(0, (r - a[0]) / 2)); if (a[1] < 0) y = -y; return [x, y]; },
    abs: (a) => Math.hypot(a[0], a[1]),
  };

  /* ---------------- materials ---------------- */
  // returns complex density and speed of sound at frequency f
  function airProps(T, p0) {
    const Tk = 273.15 + T;
    return { rho: p0 / (287.058 * Tk), c: 331.3 * Math.sqrt(Tk / 273.15) };
  }
  function material(mat, f) {
    let rho0, c0;
    if (mat.type === "air" || mat.type === "porous") { const a = airProps(mat.T, mat.p0); rho0 = a.rho; c0 = a.c; }
    else { rho0 = mat.rho; c0 = mat.c; }
    if (mat.type === "porous") {
      const X = Math.max(f, 1e-3) / mat.sigma; // Miki (1990) model, e^{+jωt}
      const A = Math.pow(X, -0.632), B = Math.pow(X, -0.618);
      const Zc = [rho0 * c0 * (1 + 0.0699 * A), -rho0 * c0 * 0.107 * A];
      const w = TAU * Math.max(f, 1e-3);
      const kc = [(w / c0) * (1 + 0.109 * B), -(w / c0) * 0.160 * B];
      return { rho: C.div(C.mul(Zc, kc), [w, 0]), c: C.div([w, 0], kc), rho0, c0 };
    }
    const eta = mat.type === "air" ? 0 : (mat.eta || 0);
    return { rho: [rho0, 0], c: C.mul([c0, 0], C.sqrt([1, eta])), rho0, c0 };
  }
  function refProps(mat) { const m = material(mat, 1000); return { rho: m.rho0, c: m.c0 }; }

  /* ---------------- geometry outlines ---------------- */
  function parsePoly(s) {
    const pts = [];
    String(s || "").split(/[;\n]+/).forEach((t) => {
      const v = t.trim().split(/[\s,]+/).map(Number);
      if (v.length >= 2 && isFinite(v[0]) && isFinite(v[1])) pts.push([v[0], v[1]]);
    });
    return pts;
  }
  function polyArea(p) { let a = 0; for (let i = 0; i < p.length; i++) { const q = p[(i + 1) % p.length]; a += p[i][0] * q[1] - q[0] * p[i][1]; } return a / 2; }
  function inPoly(x, y, p) {
    let c = false;
    for (let i = 0, j = p.length - 1; i < p.length; j = i++) {
      const xi = p[i][0], yi = p[i][1], xj = p[j][0], yj = p[j][1];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
    }
    return c;
  }
  function segDist(px, py, ax, ay, bx, by) {
    const dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy;
    let t = L > 0 ? ((px - ax) * dx + (py - ay) * dy) / L : 0;
    t = t < 0 ? 0 : t > 1 ? 1 : t;
    return Math.hypot(ax + t * dx - px, ay + t * dy - py);
  }
  // Outline: loops of geometric edges, each edge with a boundary group name
  function outline(geo) {
    const d3 = geo.dim === 3, loops = [];
    const ring = (pts, names) => { if (polyArea(pts) < 0) { pts = pts.slice().reverse(); names = names.slice(0, -1).reverse().concat(names.slice(-1)); } return { pts, names, curved: false }; };
    if (geo.shape === "rect") {
      const a = +geo.Lx, b = +geo.Ly;
      loops.push({ pts: [[0, 0], [a, 0], [a, b], [0, b]], names: ["y = 0", "x = Lx", "y = Ly", "x = 0"], curved: false });
    } else if (geo.shape === "circle") {
      const R = +geo.R, n = Math.max(12, Math.ceil((TAU * R) / geo.h)), pts = [];
      for (let i = 0; i < n; i++) pts.push([R * Math.cos((TAU * i) / n), R * Math.sin((TAU * i) / n)]);
      loops.push({ pts, names: pts.map(() => (d3 ? "Mantle" : "Circle")), curved: true });
    } else if (geo.shape === "lshape") {
      const a = +geo.Lx, b = +geo.Ly, ca = +geo.cx, cb = +geo.cy;
      const pts = [[0, 0], [a, 0], [a, b - cb], [a - ca, b - cb], [a - ca, b], [0, b]];
      loops.push({ pts, names: pts.map((_, i) => "Edge " + (i + 1)), curved: false });
    } else {
      let pts = parsePoly(geo.poly);
      if (pts.length < 3) pts = [[0, 0], [1, 0], [1, 1], [0, 1]];
      const names = pts.map((_, i) => "Edge " + (i + 1));
      loops.push(ring(pts, names));
    }
    if (geo.hole && geo.hole.on && geo.domain !== "exterior") {
      const R = +geo.hole.r, n = Math.max(10, Math.ceil((TAU * R) / geo.h)), pts = [];
      for (let i = 0; i < n; i++) pts.push([+geo.hole.cx + R * Math.cos((-TAU * i) / n), +geo.hole.cy + R * Math.sin((-TAU * i) / n)]);
      loops.push({ pts, names: pts.map(() => "Hole"), curved: true, hole: true });
    }
    return loops;
  }

  /* ---------------- 2D Delaunay (Bowyer-Watson) ---------------- */
  function delaunay(X, Y) {
    const n = X.length;
    let minx = Infinity, miny = Infinity, maxx = -Infinity, maxy = -Infinity;
    for (let i = 0; i < n; i++) { minx = Math.min(minx, X[i]); maxx = Math.max(maxx, X[i]); miny = Math.min(miny, Y[i]); maxy = Math.max(maxy, Y[i]); }
    const dm = Math.max(maxx - minx, maxy - miny) * 20, mx = (minx + maxx) / 2, my = (miny + maxy) / 2;
    const PX = new Float64Array(n + 3), PY = new Float64Array(n + 3);
    PX.set(X); PY.set(Y);
    PX[n] = mx - dm; PY[n] = my - dm; PX[n + 1] = mx + dm; PY[n + 1] = my - dm; PX[n + 2] = mx; PY[n + 2] = my + dm;
    let T = []; // {a,b,c,x,y,r}
    const mk = (a, b, c) => {
      const ax = PX[a], ay = PY[a], bx = PX[b], by = PY[b], cx = PX[c], cy = PY[c];
      const d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by));
      const a2 = ax * ax + ay * ay, b2 = bx * bx + by * by, c2 = cx * cx + cy * cy;
      const ux = (a2 * (by - cy) + b2 * (cy - ay) + c2 * (ay - by)) / d, uy = (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / d;
      return { a, b, c, x: ux, y: uy, r: (ax - ux) ** 2 + (ay - uy) ** 2, ok: true };
    };
    T.push(mk(n, n + 1, n + 2));
    // insert in a spatially coherent order (by grid cells, serpentine)
    const order = Array.from({ length: n }, (_, i) => i);
    const cell = Math.max(maxx - minx, maxy - miny) / Math.max(1, Math.sqrt(n) / 2);
    order.sort((i, j) => {
      const ri = Math.floor((Y[i] - miny) / cell), rj = Math.floor((Y[j] - miny) / cell);
      if (ri !== rj) return ri - rj;
      return ri % 2 ? X[j] - X[i] : X[i] - X[j];
    });
    for (let s = 0; s < n; s++) {
      const p = order[s], x = PX[p], y = PY[p];
      const edges = new Map();
      const addE = (u, v) => { const k = u < v ? u * (n + 3) + v : v * (n + 3) + u; if (edges.has(k)) edges.delete(k); else edges.set(k, [u, v]); };
      for (let t = 0; t < T.length; t++) {
        const tr = T[t];
        if (!tr.ok) continue;
        const dx = x - tr.x, dy = y - tr.y;
        if (dx * dx + dy * dy < tr.r * (1 + 1e-12)) { tr.ok = false; addE(tr.a, tr.b); addE(tr.b, tr.c); addE(tr.c, tr.a); }
      }
      for (const [u, v] of edges.values()) {
        // orient CCW
        const cr = (PX[v] - PX[u]) * (y - PY[u]) - (PY[v] - PY[u]) * (x - PX[u]);
        if (Math.abs(cr) < 1e-300) continue;
        T.push(cr > 0 ? mk(u, v, p) : mk(v, u, p));
      }
      if (s % 64 === 0) T = T.filter((t) => t.ok);
    }
    T = T.filter((t) => t.ok && t.a < n && t.b < n && t.c < n);
    return T.map((t) => [t.a, t.b, t.c]);
  }

  /* ---------------- 2D mesher ---------------- */
  function mesh2D(geo) {
    const h = Math.max(1e-6, +geo.h);
    const loops = outline(geo);
    const groups = [];
    const gid = (name) => { let i = groups.indexOf(name); if (i < 0) { groups.push(name); i = groups.length - 1; } return i; };
    const X = [], Y = [], bseg = []; // discrete boundary segments [i,j,g,loop]
    loops.forEach((L, li) => {
      const start = X.length, P = L.pts;
      for (let e = 0; e < P.length; e++) {
        const a = P[e], b = P[(e + 1) % P.length], g = gid(L.names[e]);
        const n = L.curved ? 1 : Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / h));
        for (let k = 0; k < n; k++) {
          X.push(a[0] + ((b[0] - a[0]) * k) / n); Y.push(a[1] + ((b[1] - a[1]) * k) / n);
          bseg.push([X.length - 1, -1, g, li]);
        }
      }
      for (let s = start; s < X.length; s++) bseg[s][1] = s + 1 < X.length ? s + 1 : start;
    });
    const nb = X.length;
    const outer = loops[0].pts, holes = loops.filter((l) => l.hole).map((l) => l.pts);
    const inside = (x, y) => inPoly(x, y, outer) && !holes.some((hp) => inPoly(x, y, hp));
    let minx = Infinity, maxx = -Infinity, miny = Infinity, maxy = -Infinity;
    outer.forEach((p) => { minx = Math.min(minx, p[0]); maxx = Math.max(maxx, p[0]); miny = Math.min(miny, p[1]); maxy = Math.max(maxy, p[1]); });
    // interior hex lattice; bucket boundary segments for distance checks
    const cs = h * 2, gx = Math.ceil((maxx - minx) / cs) + 1, gy = Math.ceil((maxy - miny) / cs) + 1;
    const buckets = new Map();
    bseg.forEach((s, k) => {
      const x0 = Math.min(X[s[0]], X[s[1]]), x1 = Math.max(X[s[0]], X[s[1]]), y0 = Math.min(Y[s[0]], Y[s[1]]), y1 = Math.max(Y[s[0]], Y[s[1]]);
      for (let i = Math.floor((x0 - minx) / cs) - 1; i <= Math.floor((x1 - minx) / cs) + 1; i++)
        for (let j = Math.floor((y0 - miny) / cs) - 1; j <= Math.floor((y1 - miny) / cs) + 1; j++) {
          const key = i * 100003 + j; if (!buckets.has(key)) buckets.set(key, []); buckets.get(key).push(k);
        }
    });
    const dy = (h * Math.sqrt(3)) / 2;
    let row = 0;
    for (let y = miny + dy * 0.5; y < maxy; y += dy, row++) {
      for (let x = minx + (row % 2 ? h * 0.5 : 0) + h * 0.25; x < maxx; x += h) {
        if (!inside(x, y)) continue;
        const list = buckets.get(Math.floor((x - minx) / cs) * 100003 + Math.floor((y - miny) / cs)) || [];
        let ok = true;
        for (const k of list) { const s = bseg[k]; if (segDist(x, y, X[s[0]], Y[s[0]], X[s[1]], Y[s[1]]) < 0.55 * h) { ok = false; break; } }
        if (ok) { X.push(x); Y.push(y); }
      }
    }
    let tris = delaunay(X, Y).filter((t) => {
      const cx = (X[t[0]] + X[t[1]] + X[t[2]]) / 3, cy = (Y[t[0]] + Y[t[1]] + Y[t[2]]) / 3;
      const ar = (X[t[1]] - X[t[0]]) * (Y[t[2]] - Y[t[0]]) - (X[t[2]] - X[t[0]]) * (Y[t[1]] - Y[t[0]]);
      return ar > 1e-12 * h * h && inside(cx, cy);
    });
    // drop unused nodes
    const used = new Int32Array(X.length).fill(-1);
    let nn = 0;
    tris.forEach((t) => t.forEach((v) => { if (used[v] < 0) used[v] = nn++; }));
    const nodes = new Float64Array(2 * nn);
    for (let i = 0; i < X.length; i++) if (used[i] >= 0) { nodes[2 * used[i]] = X[i]; nodes[2 * used[i] + 1] = Y[i]; }
    const T = new Int32Array(tris.length * 3);
    tris.forEach((t, k) => { T[3 * k] = used[t[0]]; T[3 * k + 1] = used[t[1]]; T[3 * k + 2] = used[t[2]]; });
    // boundary edges = edges with one triangle
    const em = new Map();
    for (let k = 0; k < tris.length; k++)
      for (let e = 0; e < 3; e++) {
        const a = T[3 * k + e], b = T[3 * k + ((e + 1) % 3)], key = a < b ? a * nn + b : b * nn + a;
        if (em.has(key)) em.delete(key); else em.set(key, [a, b, T[3 * k + ((e + 2) % 3)]]);
      }
    const bedges = [], bgroup = [];
    for (const [a, b] of em.values()) {
      const mx = (nodes[2 * a] + nodes[2 * b]) / 2, my = (nodes[2 * a + 1] + nodes[2 * b + 1]) / 2;
      let best = 0, bd = Infinity;
      bseg.forEach((s, k) => { const d = segDist(mx, my, X[s[0]], Y[s[0]], X[s[1]], Y[s[1]]); if (d < bd) { bd = d; best = k; } });
      bedges.push(a, b); bgroup.push(bseg[best][2]); // a->b is CCW for the owning triangle: outward normal (dy,-dx)
    }
    // discrete BEM segments of the outer loop (constant elements), oriented CCW => outward normal (dy,-dx)
    const bem = [];
    bseg.forEach((s) => { if (s[3] === 0) bem.push([X[s[0]], Y[s[0]], X[s[1]], Y[s[1]], s[2]]); });
    return { dim: 2, nodes, nn, tris: T, ne: tris.length, bedges: Int32Array.from(bedges), bgroup: Int32Array.from(bgroup), groups, outer, holes, bem, h, nbBoundary: nb };
  }

  /* ---------------- 3D mesher: extrusion of the 2D mesh into prisms -> tets ---------------- */
  function mesh3D(geo) {
    const m2 = mesh2D(Object.assign({}, geo, { dim: 3 }));
    const H = +geo.H, nz = Math.max(1, Math.ceil(H / geo.h)), nb = m2.nn, nn = nb * (nz + 1);
    const nodes = new Float64Array(3 * nn), zl = new Float64Array(nz + 1);
    for (let l = 0; l <= nz; l++) {
      zl[l] = (H * l) / nz;
      for (let i = 0; i < nb; i++) { const g = l * nb + i; nodes[3 * g] = m2.nodes[2 * i]; nodes[3 * g + 1] = m2.nodes[2 * i + 1]; nodes[3 * g + 2] = zl[l]; }
    }
    const ne2 = m2.ne, tets = new Int32Array(ne2 * nz * 3 * 4);
    let q = 0;
    for (let l = 0; l < nz; l++)
      for (let k = 0; k < ne2; k++) {
        const t = [m2.tris[3 * k], m2.tris[3 * k + 1], m2.tris[3 * k + 2]].sort((a, b) => a - b);
        const b0 = l * nb + t[0], b1 = l * nb + t[1], b2 = l * nb + t[2], t0 = b0 + nb, t1 = b1 + nb, t2 = b2 + nb;
        tets.set([b0, b1, b2, t2, b0, b1, t2, t1, b0, t1, t2, t0], q); q += 12;
      }
    const groups = m2.groups.slice(), gB = groups.push("z = 0") - 1, gT = groups.push("z = H") - 1;
    const faces = [], fgroup = [];
    const addF = (a, b, c, nx, ny, nzv, g) => {
      const ax = nodes[3 * a], ay = nodes[3 * a + 1], az = nodes[3 * a + 2];
      const ux = nodes[3 * b] - ax, uy = nodes[3 * b + 1] - ay, uz = nodes[3 * b + 2] - az, vx = nodes[3 * c] - ax, vy = nodes[3 * c + 1] - ay, vz = nodes[3 * c + 2] - az;
      const cx = uy * vz - uz * vy, cy = uz * vx - ux * vz, cz = ux * vy - uy * vx;
      if (cx * nx + cy * ny + cz * nzv < 0) faces.push(a, c, b); else faces.push(a, b, c);
      fgroup.push(g);
    };
    for (let k = 0; k < ne2; k++) {
      const a = m2.tris[3 * k], b = m2.tris[3 * k + 1], c = m2.tris[3 * k + 2];
      addF(a, b, c, 0, 0, -1, gB);
      addF(nz * nb + a, nz * nb + b, nz * nb + c, 0, 0, 1, gT);
    }
    for (let e = 0; e < m2.bgroup.length; e++) {
      const a = m2.bedges[2 * e], b = m2.bedges[2 * e + 1], g = m2.bgroup[e];
      const nx = m2.nodes[2 * b + 1] - m2.nodes[2 * a + 1], ny = -(m2.nodes[2 * b] - m2.nodes[2 * a]);
      const lo = Math.min(a, b), hi = Math.max(a, b);
      for (let l = 0; l < nz; l++) {
        const L0 = l * nb, L1 = L0 + nb;
        // quad (lo,hi) bottom/top; diagonal from bottom(lo) to top(hi)
        addF(L0 + lo, L0 + hi, L1 + hi, nx, ny, 0, g);
        addF(L0 + lo, L1 + hi, L1 + lo, nx, ny, 0, g);
      }
    }
    return { dim: 3, nodes, nn, tets, ne: tets.length / 4, bfaces: Int32Array.from(faces), bgroup: Int32Array.from(fgroup), groups, base: m2, nb, nz, zl, H, h: geo.h, outer: m2.outer, holes: m2.holes };
  }
  function makeMesh(geo) { return geo.dim === 3 ? mesh3D(geo) : mesh2D(geo); }

  /* ---------------- sparse skyline storage with RCM ordering ---------------- */
  function rcm(n, adj) {
    const deg = adj.map((a) => a.length), visited = new Uint8Array(n), order = [];
    const bfs = (s, mark) => {
      const lev = new Int32Array(n).fill(-1), q = [s]; lev[s] = 0;
      for (let h = 0; h < q.length; h++) { const u = q[h]; for (const v of adj[u]) if (lev[v] < 0 && !visited[v]) { lev[v] = lev[u] + 1; q.push(v); } }
      return { q, lev };
    };
    for (let s0 = 0; s0 < n; s0++) {
      if (visited[s0]) continue;
      // pseudo-peripheral start
      let s = s0;
      for (let it = 0; it < 3; it++) {
        const { q, lev } = bfs(s);
        const ml = lev[q[q.length - 1]];
        let best = s, bd = Infinity;
        for (const u of q) if (lev[u] === ml && deg[u] < bd) { bd = deg[u]; best = u; }
        if (best === s) break; s = best;
      }
      const q = [s]; visited[s] = 1;
      for (let h = 0; h < q.length; h++) {
        const u = q[h], nb = adj[u].filter((v) => !visited[v]).sort((a, b) => deg[a] - deg[b]);
        for (const v of nb) { visited[v] = 1; q.push(v); }
      }
      order.push(...q);
    }
    order.reverse();
    const perm = Int32Array.from(order), iperm = new Int32Array(n);
    for (let i = 0; i < n; i++) iperm[perm[i]] = i;
    return { perm, iperm };
  }
  function skyline(n, elems, nen, iperm) {
    const first = new Int32Array(n);
    for (let j = 0; j < n; j++) first[j] = j;
    const ne = elems.length / nen;
    for (let e = 0; e < ne; e++) {
      let mn = n;
      for (let a = 0; a < nen; a++) mn = Math.min(mn, iperm[elems[e * nen + a]]);
      for (let a = 0; a < nen; a++) { const J = iperm[elems[e * nen + a]]; if (mn < first[J]) first[J] = mn; }
    }
    const ptr = new Int32Array(n + 1);
    for (let j = 0; j < n; j++) ptr[j + 1] = ptr[j] + (j - first[j] + 1);
    return { n, first, ptr, len: ptr[n] };
  }
  function idx(S, I, J) { if (I > J) { const t = I; I = J; J = t; } return S.ptr[J] + (I - S.first[J]); }
  function diagIdx(S, j) { return S.ptr[j + 1] - 1; }

  // complex symmetric LDL^T in place
  function ldlC(S, ar, ai) {
    const { n, first, ptr } = S;
    for (let j = 0; j < n; j++) {
      const fj = first[j], pj = ptr[j] - fj;
      for (let i = fj + 1; i < j; i++) {
        const fi = first[i], pi = ptr[i] - fi, m = fi > fj ? fi : fj;
        let sr = 0, si = 0;
        for (let k = m; k < i; k++) { const lr = ar[pi + k], li = ai[pi + k], gr = ar[pj + k], gi = ai[pj + k]; sr += lr * gr - li * gi; si += lr * gi + li * gr; }
        ar[pj + i] -= sr; ai[pj + i] -= si;
      }
      let dr = ar[pj + j], di = ai[pj + j];
      for (let i = fj; i < j; i++) {
        const gr = ar[pj + i], gi = ai[pj + i], d = ptr[i + 1] - 1, er = ar[d], ei = ai[d], den = er * er + ei * ei;
        const lr = (gr * er + gi * ei) / den, li = (gi * er - gr * ei) / den;
        ar[pj + i] = lr; ai[pj + i] = li; dr -= lr * gr - li * gi; di -= lr * gi + li * gr;
      }
      ar[pj + j] = dr; ai[pj + j] = di;
    }
  }
  function solveC(S, ar, ai, br, bi) {
    const { n, first, ptr } = S;
    for (let j = 0; j < n; j++) {
      const pj = ptr[j] - first[j];
      let sr = br[j], si = bi[j];
      for (let k = first[j]; k < j; k++) { const lr = ar[pj + k], li = ai[pj + k]; sr -= lr * br[k] - li * bi[k]; si -= lr * bi[k] + li * br[k]; }
      br[j] = sr; bi[j] = si;
    }
    for (let j = 0; j < n; j++) {
      const d = ptr[j + 1] - 1, er = ar[d], ei = ai[d], den = er * er + ei * ei, r = br[j], i = bi[j];
      br[j] = (r * er + i * ei) / den; bi[j] = (i * er - r * ei) / den;
    }
    for (let j = n - 1; j > 0; j--) {
      const pj = ptr[j] - first[j], yr = br[j], yi = bi[j];
      for (let k = first[j]; k < j; k++) { const lr = ar[pj + k], li = ai[pj + k]; br[k] -= lr * yr - li * yi; bi[k] -= lr * yi + li * yr; }
    }
  }
  function ldlR(S, a) {
    const { n, first, ptr } = S;
    for (let j = 0; j < n; j++) {
      const fj = first[j], pj = ptr[j] - fj;
      for (let i = fj + 1; i < j; i++) {
        const fi = first[i], pi = ptr[i] - fi, m = fi > fj ? fi : fj;
        let s = 0;
        for (let k = m; k < i; k++) s += a[pi + k] * a[pj + k];
        a[pj + i] -= s;
      }
      let d = a[pj + j];
      for (let i = fj; i < j; i++) { const g = a[pj + i], l = g / a[ptr[i + 1] - 1]; a[pj + i] = l; d -= l * g; }
      a[pj + j] = d;
    }
  }
  function solveR(S, a, b) {
    const { n, first, ptr } = S;
    for (let j = 0; j < n; j++) { const pj = ptr[j] - first[j]; let s = b[j]; for (let k = first[j]; k < j; k++) s -= a[pj + k] * b[k]; b[j] = s; }
    for (let j = 0; j < n; j++) b[j] /= a[ptr[j + 1] - 1];
    for (let j = n - 1; j > 0; j--) { const pj = ptr[j] - first[j], y = b[j]; for (let k = first[j]; k < j; k++) b[k] -= a[pj + k] * y; }
  }
  function symMul(S, A, x, y) {
    const { n, first, ptr } = S;
    y.fill(0);
    for (let j = 0; j < n; j++) {
      const pj = ptr[j] - first[j], xj = x[j];
      let s = A[pj + j] * xj;
      for (let i = first[j]; i < j; i++) { const a = A[pj + i]; y[i] += a * xj; s += a * x[i]; }
      y[j] += s;
    }
  }

  /* ---------------- FEM assembly ---------------- */
  function buildFEM(mesh) {
    const n = mesh.nn, dim = mesh.dim, nen = dim === 2 ? 3 : 4, E = dim === 2 ? mesh.tris : mesh.tets, ne = E.length / nen;
    const adjS = Array.from({ length: n }, () => new Set());
    for (let e = 0; e < ne; e++) for (let a = 0; a < nen; a++) for (let b = 0; b < nen; b++) if (a !== b) adjS[E[e * nen + a]].add(E[e * nen + b]);
    const { perm, iperm } = rcm(n, adjS.map((s) => Array.from(s)));
    const S = skyline(n, E, nen, iperm);
    const K = new Float64Array(S.len), M = new Float64Array(S.len), X = mesh.nodes;
    const add = (A, a, b, v) => { A[idx(S, iperm[a], iperm[b])] += a === b ? v : v / 2; }; // off-diagonals visited twice
    for (let e = 0; e < ne; e++) {
      const v = [];
      for (let a = 0; a < nen; a++) v.push(E[e * nen + a]);
      if (dim === 2) {
        const x = v.map((i) => X[2 * i]), y = v.map((i) => X[2 * i + 1]);
        const A2 = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]), A = Math.abs(A2) / 2;
        const b = [y[1] - y[2], y[2] - y[0], y[0] - y[1]].map((t) => t / A2), c = [x[2] - x[1], x[0] - x[2], x[1] - x[0]].map((t) => t / A2);
        for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) { add(K, v[i], v[j], A * (b[i] * b[j] + c[i] * c[j])); add(M, v[i], v[j], (A / 12) * (i === j ? 2 : 1)); }
      } else {
        const p = v.map((i) => [X[3 * i], X[3 * i + 1], X[3 * i + 2]]);
        const J = [0, 1, 2].map((r) => [p[1][r] - p[0][r], p[2][r] - p[0][r], p[3][r] - p[0][r]]); // columns = edges
        const det = J[0][0] * (J[1][1] * J[2][2] - J[1][2] * J[2][1]) - J[0][1] * (J[1][0] * J[2][2] - J[1][2] * J[2][0]) + J[0][2] * (J[1][0] * J[2][1] - J[1][1] * J[2][0]);
        const V = Math.abs(det) / 6;
        // inverse of J (rows of inv give gradients of N1..N3 wrt x)
        const inv = [
          [(J[1][1] * J[2][2] - J[1][2] * J[2][1]) / det, (J[0][2] * J[2][1] - J[0][1] * J[2][2]) / det, (J[0][1] * J[1][2] - J[0][2] * J[1][1]) / det],
          [(J[1][2] * J[2][0] - J[1][0] * J[2][2]) / det, (J[0][0] * J[2][2] - J[0][2] * J[2][0]) / det, (J[0][2] * J[1][0] - J[0][0] * J[1][2]) / det],
          [(J[1][0] * J[2][1] - J[1][1] * J[2][0]) / det, (J[0][1] * J[2][0] - J[0][0] * J[2][1]) / det, (J[0][0] * J[1][1] - J[0][1] * J[1][0]) / det],
        ];
        const g = [[-inv[0][0] - inv[1][0] - inv[2][0], -inv[0][1] - inv[1][1] - inv[2][1], -inv[0][2] - inv[1][2] - inv[2][2]], inv[0], inv[1], inv[2]];
        for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) {
          add(K, v[i], v[j], V * (g[i][0] * g[j][0] + g[i][1] * g[j][1] + g[i][2] * g[j][2]));
          add(M, v[i], v[j], (V / 20) * (i === j ? 2 : 1));
        }
      }
    }
    // boundary operators per group: C (mass on boundary) entries and load vector
    const ng = mesh.groups.length, bnd = Array.from({ length: ng }, () => ({ cI: [], cV: [], load: new Map(), nodes: new Set(), area: 0 }));
    if (dim === 2) {
      for (let e = 0; e < mesh.bgroup.length; e++) {
        const a = mesh.bedges[2 * e], b = mesh.bedges[2 * e + 1], G = bnd[mesh.bgroup[e]];
        const L = Math.hypot(X[2 * b] - X[2 * a], X[2 * b + 1] - X[2 * a + 1]);
        const vv = [a, b];
        for (let i = 0; i < 2; i++) { for (let j = 0; j < 2; j++) if (i <= j) { G.cI.push(idx(S, iperm[vv[i]], iperm[vv[j]])); G.cV.push((L / 6) * (i === j ? 2 : 1)); } G.load.set(vv[i], (G.load.get(vv[i]) || 0) + L / 2); G.nodes.add(vv[i]); }
        G.area += L;
      }
    } else {
      for (let e = 0; e < mesh.bgroup.length; e++) {
        const vv = [mesh.bfaces[3 * e], mesh.bfaces[3 * e + 1], mesh.bfaces[3 * e + 2]], G = bnd[mesh.bgroup[e]];
        const p = vv.map((i) => [X[3 * i], X[3 * i + 1], X[3 * i + 2]]);
        const u = [0, 1, 2].map((r) => p[1][r] - p[0][r]), w = [0, 1, 2].map((r) => p[2][r] - p[0][r]);
        const A = Math.hypot(u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]) / 2;
        for (let i = 0; i < 3; i++) { for (let j = 0; j < 3; j++) if (i <= j) { G.cI.push(idx(S, iperm[vv[i]], iperm[vv[j]])); G.cV.push((A / 12) * (i === j ? 2 : 1)); } G.load.set(vv[i], (G.load.get(vv[i]) || 0) + A / 3); G.nodes.add(vv[i]); }
        G.area += A;
      }
    }
    return { S, K, M, perm, iperm, bnd, mesh };
  }

  /* ---------------- point location ---------------- */
  function locate(mesh, p) {
    const X = mesh.nodes;
    if (mesh.dim === 2) {
      let best = null, bd = Infinity;
      for (let e = 0; e < mesh.ne; e++) {
        const a = mesh.tris[3 * e], b = mesh.tris[3 * e + 1], c = mesh.tris[3 * e + 2];
        const x1 = X[2 * a], y1 = X[2 * a + 1], x2 = X[2 * b], y2 = X[2 * b + 1], x3 = X[2 * c], y3 = X[2 * c + 1];
        const d = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3);
        const l1 = ((y2 - y3) * (p[0] - x3) + (x3 - x2) * (p[1] - y3)) / d, l2 = ((y3 - y1) * (p[0] - x3) + (x1 - x3) * (p[1] - y3)) / d, l3 = 1 - l1 - l2;
        const out = Math.max(-l1, -l2, -l3);
        if (out < bd) { bd = out; best = { nodes: [a, b, c], w: [l1, l2, l3] }; }
        if (out <= 1e-12) break;
      }
      if (bd > 1e-9) { best.w = best.w.map((t) => Math.max(0, t)); const s = best.w.reduce((u, v) => u + v, 0); best.w = best.w.map((t) => t / s); best.outside = bd > 0.05; }
      return best;
    }
    // 3D: locate in base triangle and layer, then in tets of that prism
    const b2 = locate(mesh.base, p);
    let l = 0;
    while (l < mesh.nz - 1 && p[2] > mesh.zl[l + 1]) l++;
    const z0 = mesh.zl[l], z1 = mesh.zl[l + 1], t = Math.max(0, Math.min(1, (p[2] - z0) / (z1 - z0)));
    // linear prism interpolation (exact enough for probes)
    const nodes = [], w = [];
    b2.nodes.forEach((v, i) => { nodes.push(l * mesh.nb + v, (l + 1) * mesh.nb + v); w.push(b2.w[i] * (1 - t), b2.w[i] * t); });
    return { nodes, w, outside: b2.outside || p[2] < -1e-9 || p[2] > mesh.H + 1e-9 };
  }

  /* ---------------- shared helpers for studies ---------------- */
  function freqList(fr) {
    const f0 = Math.max(+fr.f0, 0.1), f1 = Math.max(+fr.f1, f0), n = Math.max(1, Math.round(+fr.n));
    const out = [];
    if (fr.spacing === "third") {
      for (let b = -20; b < 50; b++) { const f = 1000 * Math.pow(2, b / 3); if (f >= f0 * 0.999 && f <= f1 * 1.001) out.push(f); }
      return out.length ? out : [f0];
    }
    for (let i = 0; i < n; i++) out.push(n === 1 ? f0 : fr.spacing === "log" ? f0 * Math.pow(f1 / f0, i / (n - 1)) : f0 + ((f1 - f0) * i) / (n - 1));
    return out;
  }
  function bcZ(bc, mat, f) {
    // returns complex specific impedance or null
    if (bc.type === "impedance") return [+bc.zr, +bc.zi];
    if (bc.type === "absorption") { const a = Math.min(Math.max(+bc.alpha, 1e-6), 0.999999), R = Math.sqrt(1 - a), m = material(mat, f); return [m.rho0 * m.c0 * (1 + R) / (1 - R), 0]; }
    if (bc.type === "radiation") { const m = material(mat, f); return C.mul(m.rho, m.c); }
    return null;
  }
  function signal(sig, t) {
    const f0 = +sig.f0;
    if (sig.type === "burst") { const T = +sig.cycles / f0; return t < 0 || t > T ? 0 : Math.sin(TAU * f0 * t) * 0.5 * (1 - Math.cos((TAU * t) / T)); }
    if (sig.type === "gauss") { const tau = 1 / (Math.PI * f0), t0 = 4 * tau; return Math.exp(-(((t - t0) / tau) ** 2)); }
    if (sig.type === "ricker") { const t0 = 1.5 / f0, a = (Math.PI * f0 * (t - t0)) ** 2; return (1 - 2 * a) * Math.exp(-a); }
    const ramp = 2 / f0; return Math.sin(TAU * f0 * t) * (t < ramp ? 0.5 * (1 - Math.cos((Math.PI * t) / ramp)) : 1);
  }
  function dsignal(sig, t) { const d = 1e-4 / +sig.f0; return (signal(sig, t + d) - signal(sig, t - d)) / (2 * d); }

  function fieldOf(mesh) {
    if (mesh.dim === 2) {
      const pos = new Float32Array(3 * mesh.nn);
      for (let i = 0; i < mesh.nn; i++) { pos[3 * i] = mesh.nodes[2 * i]; pos[3 * i + 1] = mesh.nodes[2 * i + 1]; }
      return { dim: 2, pos, tris: Uint32Array.from(mesh.tris) };
    }
    return { dim: 3, pos: Float32Array.from(mesh.nodes), tris: Uint32Array.from(mesh.bfaces), section: { nb: mesh.nb, nz: mesh.nz, base: Uint32Array.from(mesh.base.tris), z: Float64Array.from(mesh.zl) } };
  }
  function probeVals(probes, re, im) {
    return probes.map((pr) => { let r = 0, i = 0; pr.loc.nodes.forEach((v, k) => { r += pr.loc.w[k] * re[v]; i += pr.loc.w[k] * (im ? im[v] : 0); }); return [r, i]; });
  }

  /* ---------------- FEM studies ---------------- */
  function femSetup(P) {
    const mesh = makeMesh(P.geo);
    const sys = buildFEM(mesh);
    const probes = P.probes.map((p) => ({ name: p.name, x: +p.x, y: +p.y, z: +p.z || 0, loc: locate(mesh, [+p.x, +p.y, +p.z || 0]) }));
    const srcs = (P.sources || []).filter((s) => s.on !== false).map((s) => ({ Q: +s.Q, loc: locate(mesh, [+s.x, +s.y, +s.z || 0]) }));
    const bcs = mesh.groups.map((g) => (P.bcs && P.bcs[g]) || { type: "rigid" });
    return { mesh, sys, probes, srcs, bcs };
  }
  function femFRF(P, setup, progress) {
    const { mesh, sys, probes, srcs, bcs } = setup, { S, K, M, iperm, bnd } = sys, n = S.n;
    const freqs = freqList(P.frf), keep = P.frf.field !== false;
    const ar = new Float64Array(S.len), ai = new Float64Array(S.len), br = new Float64Array(n), bi = new Float64Array(n);
    let dmax = 0; for (let j = 0; j < n; j++) dmax = Math.max(dmax, Math.abs(K[diagIdx(S, j)]));
    const out = { freqs: Float64Array.from(freqs), probe: probes.map(() => ({ re: new Float64Array(freqs.length), im: new Float64Array(freqs.length) })), values: [] };
    freqs.forEach((f, fi) => {
      const w = TAU * f, m = material(P.mat, f);
      const a = C.div([1, 0], m.rho), b = C.div([w * w, 0], C.mul(m.rho, C.mul(m.c, m.c)));
      for (let k = 0; k < S.len; k++) { ar[k] = a[0] * K[k] - b[0] * M[k]; ai[k] = a[1] * K[k] - b[1] * M[k]; }
      br.fill(0); bi.fill(0);
      let pen = 0;
      for (let j = 0; j < n; j++) pen = Math.max(pen, Math.hypot(ar[diagIdx(S, j)], ai[diagIdx(S, j)]));
      pen = Math.max(pen, dmax) * 1e8;
      bcs.forEach((bc, g) => {
        const G = bnd[g];
        if (bc.type === "velocity") {
          const ph = ((+bc.phase || 0) * Math.PI) / 180, vr = +bc.vn * Math.cos(ph), vi = +bc.vn * Math.sin(ph);
          for (const [node, l] of G.load) { const I = iperm[node]; br[I] += -w * vi * l; bi[I] += w * vr * l; }
        }
        const Z = bcZ(bc, P.mat, f);
        if (Z) { const y = C.div([1, 0], Z); for (let k = 0; k < G.cI.length; k++) { ar[G.cI[k]] += -w * y[1] * G.cV[k]; ai[G.cI[k]] += w * y[0] * G.cV[k]; } }
      });
      srcs.forEach((s) => s.loc.nodes.forEach((v, k) => { bi[iperm[v]] += w * s.Q * s.loc.w[k]; }));
      bcs.forEach((bc, g) => {
        if (bc.type !== "pressure") return;
        const ph = ((+bc.phase || 0) * Math.PI) / 180;
        for (const node of bnd[g].nodes) { const I = iperm[node], d = diagIdx(S, I); ar[d] += pen; br[I] = pen * +bc.p * Math.cos(ph); bi[I] = pen * +bc.p * Math.sin(ph); }
      });
      ldlC(S, ar, ai);
      solveC(S, ar, ai, br, bi);
      const re = new Float64Array(n), im = new Float64Array(n);
      for (let i = 0; i < n; i++) { re[i] = br[iperm[i]]; im[i] = bi[iperm[i]]; }
      probeVals(probes, re, im).forEach((v, k) => { out.probe[k].re[fi] = v[0]; out.probe[k].im[fi] = v[1]; });
      if (keep) out.values.push({ re: Float32Array.from(re), im: Float32Array.from(im) });
      progress && progress((fi + 1) / freqs.length, "f = " + f.toFixed(1) + " Hz", { f, fi, probe: out.probe.map((p) => [p.re[fi], p.im[fi]]) });
    });
    return out;
  }
  function jacobiEig(A, m) {
    // A: array of rows (symmetric), returns {vals, vecs (columns)}
    const V = Array.from({ length: m }, (_, i) => { const r = new Float64Array(m); r[i] = 1; return r; });
    for (let sweep = 0; sweep < 60; sweep++) {
      let off = 0;
      for (let p = 0; p < m; p++) for (let q = p + 1; q < m; q++) off += A[p][q] * A[p][q];
      if (off < 1e-30) break;
      for (let p = 0; p < m; p++) for (let q = p + 1; q < m; q++) {
        if (Math.abs(A[p][q]) < 1e-300) continue;
        const th = (A[q][q] - A[p][p]) / (2 * A[p][q]), t = Math.sign(th || 1) / (Math.abs(th) + Math.sqrt(th * th + 1)), c = 1 / Math.sqrt(t * t + 1), s = t * c;
        for (let k = 0; k < m; k++) { const akp = A[k][p], akq = A[k][q]; A[k][p] = c * akp - s * akq; A[k][q] = s * akp + c * akq; }
        for (let k = 0; k < m; k++) { const apk = A[p][k], aqk = A[q][k]; A[p][k] = c * apk - s * aqk; A[q][k] = s * apk + c * aqk; }
        for (let k = 0; k < m; k++) { const vkp = V[k][p], vkq = V[k][q]; V[k][p] = c * vkp - s * vkq; V[k][q] = s * vkp + c * vkq; }
      }
    }
    return { vals: A.map((r, i) => r[i]), V };
  }
  function femEig(P, setup, progress) {
    const { mesh, sys, bcs } = setup, { S, K, M, iperm, bnd } = sys, n = S.n;
    const ref = refProps(P.mat), c0 = ref.c, nev = Math.min(Math.max(1, Math.round(+P.eig.n)), n - 2);
    const ks = (TAU * Math.max(0, +P.eig.fs || 0)) / c0, kd = (TAU * 2) / c0;
    const sigma = ks * ks - kd * kd;
    const A = new Float64Array(S.len);
    for (let k = 0; k < S.len; k++) A[k] = K[k] - sigma * M[k];
    let dmax = 0; for (let j = 0; j < n; j++) dmax = Math.max(dmax, Math.abs(A[diagIdx(S, j)]));
    bcs.forEach((bc, g) => { if (bc.type === "pressure") for (const node of bnd[g].nodes) A[diagIdx(S, iperm[node])] += dmax * 1e8; });
    progress && progress(0.05, "Factorising");
    ldlR(S, A);
    const m = Math.min(n - 1, Math.max(2 * nev + 20, 40));
    const Q = [], MQ = [], al = [], be = [];
    let q = new Float64Array(n);
    let seed = 12345; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647) - 0.5;
    for (let i = 0; i < n; i++) q[i] = rnd();
    bcs.forEach((bc, g) => { if (bc.type === "pressure") for (const node of bnd[g].nodes) q[iperm[node]] = 0; });
    let Mq = new Float64Array(n); symMul(S, M, q, Mq);
    let nrm = Math.sqrt(dot(q, Mq)); for (let i = 0; i < n; i++) { q[i] /= nrm; Mq[i] /= nrm; }
    const w = new Float64Array(n), Mw = new Float64Array(n);
    for (let j = 0; j < m; j++) {
      Q.push(q); MQ.push(Mq);
      w.set(Mq); solveR(S, A, w);
      const a = dot(w, Mq); al.push(a);
      for (let i = 0; i < n; i++) w[i] -= a * q[i] + (j > 0 ? be[j - 1] * Q[j - 1][i] : 0);
      for (let pass = 0; pass < 2; pass++) for (let r = 0; r < Q.length; r++) { const cf = dot(w, MQ[r]); if (cf) for (let i = 0; i < n; i++) w[i] -= cf * Q[r][i]; }
      symMul(S, M, w, Mw);
      const b = Math.sqrt(Math.max(0, dot(w, Mw)));
      if (j === m - 1 || b < 1e-12) break;
      be.push(b);
      q = new Float64Array(n); Mq = new Float64Array(n);
      for (let i = 0; i < n; i++) { q[i] = w[i] / b; Mq[i] = Mw[i] / b; }
      progress && progress(0.05 + (0.8 * (j + 1)) / m, "Lanczos step " + (j + 1) + " / " + m);
    }
    const mm = al.length, T = Array.from({ length: mm }, (_, i) => { const r = new Float64Array(mm); r[i] = al[i]; if (i > 0) r[i - 1] = be[i - 1]; if (i < mm - 1) r[i + 1] = be[i]; return r; });
    const { vals, V } = jacobiEig(T, mm);
    const cand = vals.map((th, i) => ({ th, i })).filter((o) => Math.abs(o.th) > 1e-300).sort((u, v) => Math.abs(v.th) - Math.abs(u.th)).slice(0, nev);
    const modes = cand.map((o) => ({ lam: sigma + 1 / o.th, i: o.i })).sort((u, v) => u.lam - v.lam);
    const out = { freqs: new Float64Array(modes.length), values: [] };
    modes.forEach((md, k) => {
      out.freqs[k] = (c0 * Math.sqrt(Math.max(0, md.lam))) / TAU; if (out.freqs[k] < 1e-3) out.freqs[k] = 0;
      const x = new Float64Array(n);
      for (let r = 0; r < mm; r++) { const s = V[r][md.i]; if (s) for (let i = 0; i < n; i++) x[i] += s * Q[r][i]; }
      const v = new Float32Array(n); let mx = 0;
      for (let i = 0; i < n; i++) { v[i] = x[iperm[i]]; if (Math.abs(v[i]) > Math.abs(mx)) mx = v[i]; }
      for (let i = 0; i < n; i++) v[i] /= mx || 1;
      out.values.push({ re: v, im: null });
    });
    progress && progress(1, nev + " modes found");
    return out;
  }
  function dot(a, b) { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s; }

  function femTime(P, setup, progress) {
    const { mesh, sys, probes, srcs, bcs } = setup, { S, K, M, iperm, bnd } = sys, n = S.n;
    const ref = refProps(P.mat), rho = ref.rho, c0 = ref.c, td = P.time, sig = td.signal;
    const fmax = +sig.f0 * (sig.type === "gauss" ? 1.5 : 2);
    const dt = +td.dt > 0 ? +td.dt : 1 / (20 * fmax), nt = Math.min(200000, Math.ceil(+td.tend / dt));
    const beta = 0.25, gam = 0.5, a0 = 1 / (beta * dt * dt), a1 = gam / (beta * dt), a2 = 1 / (beta * dt), a3 = 1 / (2 * beta) - 1, a4 = gam / beta - 1, a5 = (dt / 2) * (gam / beta - 2);
    const Mm = new Float64Array(S.len); for (let k = 0; k < S.len; k++) Mm[k] = M[k] / (c0 * c0);
    // damping matrix (sparse, from impedance groups), stored on profile
    const Cd = new Float64Array(S.len);
    bcs.forEach((bc, g) => { const Z = bcZ(bc, P.mat, +sig.f0); if (Z) { const zr = Math.max(Math.abs(Z[0]), 1e-9); for (let k = 0; k < bnd[g].cI.length; k++) Cd[bnd[g].cI[k]] += (rho / zr) * bnd[g].cV[k]; } });
    const Ke = new Float64Array(S.len); for (let k = 0; k < S.len; k++) Ke[k] = K[k] + a0 * Mm[k] + a1 * Cd[k];
    let dmax = 0; for (let j = 0; j < n; j++) dmax = Math.max(dmax, Math.abs(Ke[diagIdx(S, j)]));
    const pen = dmax * 1e8, dir = [];
    bcs.forEach((bc, g) => { if (bc.type === "pressure") for (const node of bnd[g].nodes) { const I = iperm[node]; Ke[diagIdx(S, I)] += pen; dir.push([I, +bc.p]); } });
    ldlR(S, Ke);
    // static load shapes
    const vload = new Float64Array(n), qload = new Float64Array(n);
    bcs.forEach((bc, g) => { if (bc.type === "velocity") for (const [node, l] of bnd[g].load) vload[iperm[node]] += rho * +bc.vn * l; });
    srcs.forEach((s) => s.loc.nodes.forEach((v, k) => { qload[iperm[v]] += rho * s.Q * s.loc.w[k]; }));
    let u = new Float64Array(n), v = new Float64Array(n), a = new Float64Array(n);
    const r = new Float64Array(n), t1 = new Float64Array(n), t2 = new Float64Array(n), un = new Float64Array(n);
    const nsnap = Math.max(2, Math.min(+td.snaps || 100, 400)), every = Math.max(1, Math.round(nt / nsnap));
    const out = { t: new Float64Array(nt + 1), probe: probes.map(() => new Float64Array(nt + 1)), snapT: [], values: [], dt };
    const snap = (k) => { const x = new Float32Array(n); for (let i = 0; i < n; i++) x[i] = u[iperm[i]]; out.values.push({ re: x, im: null }); out.snapT.push(k * dt); };
    snap(0);
    const nat = new Float64Array(n);
    for (let k = 1; k <= nt; k++) {
      const t = k * dt, ds = dsignal(sig, t), s = signal(sig, t);
      for (let i = 0; i < n; i++) { t1[i] = a0 * u[i] + a2 * v[i] + a3 * a[i]; t2[i] = a1 * u[i] + a4 * v[i] + a5 * a[i]; }
      symMul(S, Mm, t1, r); symMul(S, Cd, t2, nat);
      for (let i = 0; i < n; i++) r[i] += nat[i] + ds * (vload[i] + qload[i]);
      for (const [I, p] of dir) r[I] = pen * p * s;
      solveR(S, Ke, r);
      for (let i = 0; i < n; i++) { const an = a0 * (r[i] - u[i]) - a2 * v[i] - a3 * a[i]; v[i] += dt * ((1 - gam) * a[i] + gam * an); a[i] = an; u[i] = r[i]; }
      out.t[k] = t;
      for (let p = 0; p < probes.length; p++) { let sum = 0; probes[p].loc.nodes.forEach((nd, j) => { sum += probes[p].loc.w[j] * u[iperm[nd]]; }); out.probe[p][k] = sum; }
      if (k % every === 0) snap(k);
      if (progress && k % 25 === 0) progress(k / nt, "t = " + (t * 1000).toFixed(2) + " ms");
    }
    out.snapT = Float64Array.from(out.snapT);
    return out;
  }

  /* ---------------- dense complex linear algebra ---------------- */
  function luSolveC(N, Ar, Ai, br, bi) {
    // in place Gaussian elimination with partial pivoting, row-major N x N
    for (let k = 0; k < N; k++) {
      let p = k, mx = -1;
      for (let i = k; i < N; i++) { const v = Ar[i * N + k] ** 2 + Ai[i * N + k] ** 2; if (v > mx) { mx = v; p = i; } }
      if (p !== k) {
        for (let j = 0; j < N; j++) { let t = Ar[k * N + j]; Ar[k * N + j] = Ar[p * N + j]; Ar[p * N + j] = t; t = Ai[k * N + j]; Ai[k * N + j] = Ai[p * N + j]; Ai[p * N + j] = t; }
        let t = br[k]; br[k] = br[p]; br[p] = t; t = bi[k]; bi[k] = bi[p]; bi[p] = t;
      }
      const dr = Ar[k * N + k], di = Ai[k * N + k], den = dr * dr + di * di;
      for (let i = k + 1; i < N; i++) {
        const xr = Ar[i * N + k], xi = Ai[i * N + k];
        if (xr === 0 && xi === 0) continue;
        const fr = (xr * dr + xi * di) / den, fi = (xi * dr - xr * di) / den;
        const ri = i * N, rk = k * N;
        for (let j = k + 1; j < N; j++) { const ur = Ar[rk + j], ui = Ai[rk + j]; Ar[ri + j] -= fr * ur - fi * ui; Ai[ri + j] -= fr * ui + fi * ur; }
        br[i] -= fr * br[k] - fi * bi[k]; bi[i] -= fr * bi[k] + fi * br[k];
      }
    }
    for (let k = N - 1; k >= 0; k--) {
      let sr = br[k], si = bi[k];
      for (let j = k + 1; j < N; j++) { const ar = Ar[k * N + j], ai = Ai[k * N + j]; sr -= ar * br[j] - ai * bi[j]; si -= ar * bi[j] + ai * br[j]; }
      const dr = Ar[k * N + k], di = Ai[k * N + k], den = dr * dr + di * di;
      br[k] = (sr * dr + si * di) / den; bi[k] = (si * dr - sr * di) / den;
    }
  }
  // least squares via normal equations: A (Mr x N)
  function lsqC(Mr, N, Ar, Ai, br, bi) {
    if (Mr === N) { luSolveC(N, Ar, Ai, br, bi); return [br, bi]; }
    const Nr = new Float64Array(N * N), Ni = new Float64Array(N * N), cr = new Float64Array(N), ci = new Float64Array(N);
    for (let r = 0; r < Mr; r++) {
      const o = r * N;
      for (let i = 0; i < N; i++) {
        const xr = Ar[o + i], xi = -Ai[o + i]; // conj
        cr[i] += xr * br[r] - xi * bi[r]; ci[i] += xr * bi[r] + xi * br[r];
        const oi = i * N;
        for (let j = 0; j < N; j++) { const yr = Ar[o + j], yi = Ai[o + j]; Nr[oi + j] += xr * yr - xi * yi; Ni[oi + j] += xr * yi + xi * yr; }
      }
    }
    luSolveC(N, Nr, Ni, cr, ci);
    return [cr, ci];
  }

  /* ---------------- BEM (exterior, constant elements, collocation, CHIEF) ---------------- */
  const GL = {
    1: [[0], [2]],
    2: [[-0.5773502691896257, 0.5773502691896257], [1, 1]],
    4: [[-0.8611363115940526, -0.3399810435848563, 0.3399810435848563, 0.8611363115940526], [0.3478548451374538, 0.6521451548625461, 0.6521451548625461, 0.3478548451374538]],
    8: [[-0.9602898564975363, -0.7966664774136267, -0.5255324099163290, -0.1834346424956498, 0.1834346424956498, 0.5255324099163290, 0.7966664774136267, 0.9602898564975363],
      [0.1012285362903763, 0.2223810344533745, 0.3137066458778873, 0.3626837833783620, 0.3626837833783620, 0.3137066458778873, 0.2223810344533745, 0.1012285362903763]],
  };
  const TRI7 = (() => {
    const a = 0.0597158717, b = 0.4701420641, c = 0.7974269853, d = 0.1012865073;
    return { p: [[1 / 3, 1 / 3], [a, b], [b, a], [b, b], [c, d], [d, c], [d, d]], w: [0.225, 0.1323941527, 0.1323941527, 0.1323941527, 0.1259391805, 0.1259391805, 0.1259391805] };
  })();
  const TRI3 = { p: [[1 / 6, 1 / 6], [2 / 3, 1 / 6], [1 / 6, 2 / 3]], w: [1 / 3, 1 / 3, 1 / 3] };
  const TRI1 = { p: [[1 / 3, 1 / 3]], w: [1] };

  function bemElements(mesh) {
    if (mesh.dim === 2) {
      return mesh.bem.map((s) => {
        const dx = s[2] - s[0], dy = s[3] - s[1], L = Math.hypot(dx, dy);
        return { a: [s[0], s[1], 0], b: [s[2], s[3], 0], c: [(s[0] + s[2]) / 2, (s[1] + s[3]) / 2, 0], n: [dy / L, -dx / L, 0], L, g: s[4] };
      });
    }
    const X = mesh.nodes, els = [];
    for (let e = 0; e < mesh.bgroup.length; e++) {
      const v = [mesh.bfaces[3 * e], mesh.bfaces[3 * e + 1], mesh.bfaces[3 * e + 2]].map((i) => [X[3 * i], X[3 * i + 1], X[3 * i + 2]]);
      const u = [0, 1, 2].map((r) => v[1][r] - v[0][r]), w = [0, 1, 2].map((r) => v[2][r] - v[0][r]);
      const cr = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]], A2 = Math.hypot(...cr);
      els.push({ v, c: [0, 1, 2].map((r) => (v[0][r] + v[1][r] + v[2][r]) / 3), n: cr.map((t) => t / A2), A: A2 / 2, L: Math.sqrt(A2 / 2), g: mesh.bgroup[e], nodes: [mesh.bfaces[3 * e], mesh.bfaces[3 * e + 1], mesh.bfaces[3 * e + 2]] });
    }
    return els;
  }
  // integrals of G and dG/dn_y over element el for observation point x; out=[Gr,Gi,Hr,Hi]
  function integ2D(el, x, k, self, out) {
    let Gr = 0, Gi = 0, Hr = 0, Hi = 0;
    if (self) {
      const L = el.L, [gp, gw] = GL[8];
      for (let q = 0; q < 8; q++) {
        const s = (L / 4) * (gp[q] + 1), w = gw[q] * (L / 4) * 2; // both halves
        Gr += w * (-Y0(k * s) / 4 + Math.log(s) / TAU); Gi += w * (-J0(k * s) / 4);
      }
      Gr += -(1 / Math.PI) * ((L / 2) * Math.log(L / 2) - L / 2);
      out[0] = Gr; out[1] = Gi; out[2] = 0; out[3] = 0; return;
    }
    const d = Math.hypot(x[0] - el.c[0], x[1] - el.c[1]), ng = d < 1.5 * el.L ? 8 : d < 5 * el.L ? 4 : 2, [gp, gw] = GL[ng];
    const ns = d < 0.8 * el.L ? 8 : 1;
    for (let q = 0; q < ng * ns; q++) {
      const t = (Math.floor(q / ng) + (gp[q % ng] + 1) / 2) / ns, yx = el.a[0] + t * (el.b[0] - el.a[0]), yy = el.a[1] + t * (el.b[1] - el.a[1]);
      const rx = yx - x[0], ry = yy - x[1], r = Math.hypot(rx, ry), kr = k * r, w = (gw[q % ng] * el.L) / 2 / ns;
      Gr += w * (-Y0(kr) / 4); Gi += w * (-J0(kr) / 4);
      const rn = (rx * el.n[0] + ry * el.n[1]) / r;
      Hr += w * (k / 4) * Y1(kr) * rn; Hi += w * (k / 4) * J1(kr) * rn;
    }
    out[0] = Gr; out[1] = Gi; out[2] = Hr; out[3] = Hi;
  }
  function integ3D(el, x, k, self, out) {
    let Gr = 0, Gi = 0, Hr = 0, Hi = 0;
    const F = 1 / (4 * Math.PI);
    if (self) {
      // Duffy transform on 3 sub-triangles around the collocation point
      const [gp, gw] = GL[4];
      for (let s = 0; s < 3; s++) {
        const A = el.v[s], B = el.v[(s + 1) % 3], P = el.c;
        const e1 = [0, 1, 2].map((r) => A[r] - P[r]), e2 = [0, 1, 2].map((r) => B[r] - A[r]);
        const cr = Math.hypot(e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]);
        for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) {
          const u = (gp[i] + 1) / 2, v = (gp[j] + 1) / 2, w = (gw[i] * gw[j]) / 4;
          const dvec = [0, 1, 2].map((r) => e1[r] + v * e2[r]), dl = Math.hypot(...dvec), r = u * dl;
          const fac = (w * cr) / dl; // u*cr / (u*dl)
          Gr += fac * F * Math.cos(k * r); Gi += -fac * F * Math.sin(k * r);
        }
      }
      out[0] = Gr; out[1] = Gi; out[2] = 0; out[3] = 0; return;
    }
    const d = Math.hypot(x[0] - el.c[0], x[1] - el.c[1], x[2] - el.c[2]), rule = d < 2 * el.L ? TRI7 : d < 5 * el.L ? TRI3 : TRI1;
    const depth = el.sub || 0;
    if (d < 1.2 * el.L && depth < (d < 0.4 * el.L ? 4 : 1)) {
      // split into 4 sub-triangles and integrate each
      const m = (a, b) => [0, 1, 2].map((r) => (a[r] + b[r]) / 2), V = el.v, m01 = m(V[0], V[1]), m12 = m(V[1], V[2]), m20 = m(V[2], V[0]);
      const subs = [[V[0], m01, m20], [m01, V[1], m12], [m20, m12, V[2]], [m01, m12, m20]], o = [0, 0, 0, 0];
      for (const sv of subs) { integ3D({ v: sv, c: [0, 1, 2].map((r) => (sv[0][r] + sv[1][r] + sv[2][r]) / 3), n: el.n, A: el.A / 4, L: el.L / 2, sub: depth + 1 }, x, k, false, o); Gr += o[0]; Gi += o[1]; Hr += o[2]; Hi += o[3]; }
      out[0] = Gr; out[1] = Gi; out[2] = Hr; out[3] = Hi; return;
    }
    const v0 = el.v[0], v1 = el.v[1], v2 = el.v[2];
    for (let q = 0; q < rule.w.length; q++) {
      const s = rule.p[q][0], t = rule.p[q][1], w = rule.w[q] * el.A;
      const rx = v0[0] + s * (v1[0] - v0[0]) + t * (v2[0] - v0[0]) - x[0], ry = v0[1] + s * (v1[1] - v0[1]) + t * (v2[1] - v0[1]) - x[1], rz = v0[2] + s * (v1[2] - v0[2]) + t * (v2[2] - v0[2]) - x[2];
      const r = Math.hypot(rx, ry, rz), kr = k * r, cs = Math.cos(kr), sn = Math.sin(kr);
      Gr += (w * F * cs) / r; Gi += (-w * F * sn) / r;
      const rn = rx * el.n[0] + ry * el.n[1] + rz * el.n[2], f = (w * F * rn) / (r * r * r);
      // (-1 - i kr) * (cs - i sn)
      Hr += f * (-cs - kr * sn); Hi += f * (sn - kr * cs);
    }
    out[0] = Gr; out[1] = Gi; out[2] = Hr; out[3] = Hi;
  }
  function bemSetup(P) {
    const mesh = makeMesh(Object.assign({}, P.geo, { hole: { on: false } }));
    const els = bemElements(mesh), dim = mesh.dim;
    const bcs = mesh.groups.map((g) => (P.bcs && P.bcs[g]) || { type: "rigid" });
    // CHIEF points: centroids of interior elements spread over the body
    const chief = [];
    const nC = Math.max(4, Math.ceil(els.length / 25));
    const X = mesh.nodes;
    if (dim === 2) { const st = Math.max(1, Math.floor(mesh.ne / nC)); for (let e = Math.floor(st / 2); e < mesh.ne && chief.length < nC; e += st) { const t = [mesh.tris[3 * e], mesh.tris[3 * e + 1], mesh.tris[3 * e + 2]]; chief.push([(X[2 * t[0]] + X[2 * t[1]] + X[2 * t[2]]) / 3, (X[2 * t[0] + 1] + X[2 * t[1] + 1] + X[2 * t[2] + 1]) / 3, 0]); } }
    else { const st = Math.max(1, Math.floor(mesh.ne / nC)); for (let e = Math.floor(st / 3); e < mesh.ne && chief.length < nC; e += st) { const c = [0, 0, 0]; for (let a = 0; a < 4; a++) for (let r = 0; r < 3; r++) c[r] += X[3 * mesh.tets[4 * e + a] + r] / 4; chief.push(c); } }
    // field grid
    let minx = Infinity, maxx = -Infinity, miny = Infinity, maxy = -Infinity;
    mesh.outer.forEach((p) => { minx = Math.min(minx, p[0]); maxx = Math.max(maxx, p[0]); miny = Math.min(miny, p[1]); maxy = Math.max(maxy, p[1]); });
    const ext = Math.max(maxx - minx, maxy - miny) * (+P.bem?.extent || 1.5);
    const x0 = minx - ext, x1 = maxx + ext, y0 = miny - ext, y1 = maxy + ext;
    const nx = dim === 2 ? 81 : 51, ny = Math.max(11, Math.round((nx * (y1 - y0)) / (x1 - x0)));
    const zf = dim === 3 ? mesh.H / 2 : 0;
    const gpts = [], gin = [];
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const x = x0 + ((x1 - x0) * i) / (nx - 1), y = y0 + ((y1 - y0) * j) / (ny - 1);
      gpts.push([x, y, zf]); gin.push(inPoly(x, y, mesh.outer) ? 1 : 0);
    }
    const gt = [];
    for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
      const a = j * nx + i, b = a + 1, c = a + nx + 1, d = a + nx;
      if (!(gin[a] && gin[b] && gin[c])) gt.push(a, b, c);
      if (!(gin[a] && gin[c] && gin[d])) gt.push(a, c, d);
    }
    // field object: grid plane (+ body surface in 3D)
    const nG = gpts.length, nS = dim === 3 ? mesh.nn : 0;
    const pos = new Float32Array(3 * (nG + nS));
    gpts.forEach((p, i) => { pos[3 * i] = p[0]; pos[3 * i + 1] = p[1]; pos[3 * i + 2] = p[2]; });
    let tris = gt;
    if (dim === 3) { for (let i = 0; i < nS; i++) for (let r = 0; r < 3; r++) pos[3 * (nG + i) + r] = mesh.nodes[3 * i + r]; tris = gt.concat(Array.from(mesh.bfaces, (v) => v + nG)); }
    const nearEl = new Int32Array(gpts.length).fill(-1);
    gpts.forEach((p, g) => { if (!gin[g]) return; let b = 0, bd = Infinity; els.forEach((el, j) => { const dd = (el.c[0] - p[0]) ** 2 + (el.c[1] - p[1]) ** 2 + (el.c[2] - p[2]) ** 2; if (dd < bd) { bd = dd; b = j; } }); nearEl[g] = b; });
    const field = { dim, pos, tris: Uint32Array.from(tris), body: mesh.outer, grid: { nG, inside: Uint8Array.from(gin) }, surfStart: dim === 3 ? gt.length / 3 : -1 };
    const probes = P.probes.map((p) => ({ name: p.name, x: [+p.x, +p.y, dim === 3 ? +p.z || 0 : 0] }));
    const srcs = (P.sources || []).filter((s) => s.on !== false).map((s) => ({ Q: +s.Q, x: [+s.x, +s.y, dim === 3 ? +s.z || 0 : 0] }));
    return { mesh, els, bcs, chief, gpts, gin, nearEl, field, probes, srcs, dim };
  }
  function greens(dim, k, r) { // returns [re, im]
    if (dim === 2) { const kr = k * Math.max(r, 1e-12); return [-Y0(kr) / 4, -J0(kr) / 4]; }
    return [Math.cos(k * r) / (4 * Math.PI * r), -Math.sin(k * r) / (4 * Math.PI * r)];
  }
  function bemFRF(P, B, progress) {
    const { els, bcs, chief, gpts, gin, nearEl, probes, srcs, dim, mesh } = B, N = els.length;
    const freqs = freqList(P.frf), keep = P.frf.field !== false;
    const integ = dim === 2 ? integ2D : integ3D, tmp = [0, 0, 0, 0];
    const inc = P.inc || { on: false };
    const out = { freqs: Float64Array.from(freqs), probe: probes.map(() => ({ re: new Float64Array(freqs.length), im: new Float64Array(freqs.length) })), values: [] };
    const nG = gpts.length, nS = dim === 3 ? mesh.nn : 0;
    freqs.forEach((f, fi) => {
      const w = TAU * f, m = material(P.mat, f), rho = m.rho0, c0 = m.c0, k = w / c0;
      const pinc = (x) => {
        let re = 0, im = 0;
        if (inc.on) {
          const th = (+inc.phi * Math.PI) / 180, el = ((+inc.theta || 0) * Math.PI) / 180;
          const d = dim === 2 ? [Math.cos(th), Math.sin(th), 0] : [Math.cos(th) * Math.cos(el), Math.sin(th) * Math.cos(el), Math.sin(el)];
          const ph = -k * (d[0] * x[0] + d[1] * x[1] + d[2] * x[2]);
          re += +inc.A * Math.cos(ph); im += +inc.A * Math.sin(ph);
        }
        srcs.forEach((s) => { const g = greens(dim, k, Math.hypot(x[0] - s.x[0], x[1] - s.x[1], x[2] - s.x[2])); re += -w * rho * s.Q * g[1]; im += w * rho * s.Q * g[0]; });
        return [re, im];
      };
      // boundary data q = a + b p
      const aR = new Float64Array(N), aI = new Float64Array(N), bR = new Float64Array(N), bI = new Float64Array(N);
      els.forEach((el, j) => {
        const bc = bcs[el.g];
        if (bc.type === "velocity") { const ph = ((+bc.phase || 0) * Math.PI) / 180, vr = +bc.vn * Math.cos(ph), vi = +bc.vn * Math.sin(ph); aR[j] = w * rho * vi; aI[j] = -w * rho * vr; }
        const Z = bcZ(bc, P.mat, f);
        if (Z) { const y = C.div([1, 0], Z); bR[j] = -w * rho * y[1]; bI[j] = w * rho * y[0]; }
      });
      const rows = N + chief.length, Ar = new Float64Array(rows * N), Ai = new Float64Array(rows * N), rr = new Float64Array(rows), ri = new Float64Array(rows);
      const pts = els.map((e) => e.c).concat(chief);
      for (let i = 0; i < rows; i++) {
        const x = pts[i], pi = pinc(x);
        let sr = pi[0], si = pi[1];
        for (let j = 0; j < N; j++) {
          integ(els[j], x, k, i === j, tmp);
          const [Gr, Gi, Hr, Hi] = tmp, o = i * N + j;
          Ar[o] = (i === j ? 0.5 : 0) - Hr + (Gr * bR[j] - Gi * bI[j]);
          Ai[o] = -Hi + (Gr * bI[j] + Gi * bR[j]);
          sr -= Gr * aR[j] - Gi * aI[j]; si -= Gr * aI[j] + Gi * aR[j];
        }
        rr[i] = sr; ri[i] = si;
      }
      const [pR, pI] = lsqC(rows, N, Ar, Ai, rr, ri);
      const qR = new Float64Array(N), qI = new Float64Array(N);
      for (let j = 0; j < N; j++) { qR[j] = aR[j] + bR[j] * pR[j] - bI[j] * pI[j]; qI[j] = aI[j] + bR[j] * pI[j] + bI[j] * pR[j]; }
      const evalP = (x) => {
        const pi = pinc(x); let sr = pi[0], si = pi[1];
        for (let j = 0; j < N; j++) {
          integ(els[j], x, k, false, tmp);
          const [Gr, Gi, Hr, Hi] = tmp;
          sr += Hr * pR[j] - Hi * pI[j] - (Gr * qR[j] - Gi * qI[j]);
          si += Hr * pI[j] + Hi * pR[j] - (Gr * qI[j] + Gi * qR[j]);
        }
        return [sr, si];
      };
      probes.forEach((p, k2) => { const v = evalP(p.x); out.probe[k2].re[fi] = v[0]; out.probe[k2].im[fi] = v[1]; });
      if (keep) {
        const re = new Float32Array(nG + nS), im = new Float32Array(nG + nS);
        for (let g = 0; g < nG; g++) { if (gin[g]) { re[g] = pR[nearEl[g]]; im[g] = pI[nearEl[g]]; continue; } const v = evalP(gpts[g]); re[g] = v[0]; im[g] = v[1]; }
        if (dim === 2) {
          // body nodes inside: leave 0 (masked in view)
        } else {
          const cnt = new Float32Array(nS);
          els.forEach((el, j) => el.nodes.forEach((nd) => { re[nG + nd] += pR[j]; im[nG + nd] += pI[j]; cnt[nd]++; }));
          for (let i = 0; i < nS; i++) if (cnt[i]) { re[nG + i] /= cnt[i]; im[nG + i] /= cnt[i]; }
        }
        out.values.push({ re, im });
      }
      progress && progress((fi + 1) / freqs.length, "f = " + f.toFixed(1) + " Hz", { f, fi, probe: out.probe.map((p) => [p.re[fi], p.im[fi]]) });
    });
    return out;
  }

  /* ---------------- run all requested studies ---------------- */
  function run(P, progress) {
    const studies = [], stamp = P.stamp || Date.now();
    const meta = (kind, method) => ({ kind, method, dim: P.geo.dim, created: stamp, probes: P.probes.map((p) => ({ name: p.name, x: +p.x, y: +p.y, z: +p.z || 0 })), mat: P.mat.name || P.mat.type });
    const want = P.run;
    if (P.geo.domain === "exterior") {
      if (want.frf) {
        const B = bemSetup(P);
        const r = bemFRF(P, B, (fr, msg, live) => progress("frf", fr, msg, live));
        studies.push(Object.assign(meta("frf", "BEM"), { frf: { freqs: r.freqs, probe: r.probe }, field: Object.assign(B.field, { values: r.values }), nel: B.els.length }));
      }
      return studies;
    }
    const setup = femSetup(P);
    const fld = () => fieldOf(setup.mesh);
    if (want.frf) { const r = femFRF(P, setup, (fr, msg, live) => progress("frf", fr, msg, live)); studies.push(Object.assign(meta("frf", "FEM"), { frf: { freqs: r.freqs, probe: r.probe }, field: Object.assign(fld(), { values: r.values }) })); }
    if (want.eig) { const r = femEig(P, setup, (fr, msg) => progress("eig", fr, msg)); studies.push(Object.assign(meta("eig", "FEM"), { eig: { freqs: r.freqs }, field: Object.assign(fld(), { values: r.values }) })); }
    if (want.time) { const r = femTime(P, setup, (fr, msg) => progress("time", fr, msg)); studies.push(Object.assign(meta("time", "FEM"), { time: { t: r.t, probe: r.probe, snapT: r.snapT, dt: r.dt, signal: P.time.signal }, field: Object.assign(fld(), { values: r.values }) })); }
    return studies;
  }

  return { J0, J1, Y0, Y1, material, airProps, refProps, makeMesh, mesh2D, mesh3D, outline, parsePoly, inPoly, buildFEM, femSetup, femFRF, femEig, femTime, bemSetup, bemFRF, run, freqList, signal, locate, TAU };
})();
if (typeof module !== "undefined") module.exports = Core;
