'use client';
import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { gsap, ScrollTrigger } from '@/lib/gsap';
import { Mark } from './Logo';

/* SVG (viewBox 120) → world units. The ring has radius 33, so 1 unit = 33 svg px. */
const S = 33;
const v = (sx: number, sy: number, z = 0) => new THREE.Vector3((sx - 60) / S, -(sy - 60) / S, z);
const R = 6 / S; // stroke-width 12 → tube radius

function arc(fromDeg: number, toDeg: number) {
  const pts: THREE.Vector3[] = [];
  const n = 96;
  for (let i = 0; i <= n; i++) {
    const a = THREE.MathUtils.degToRad(fromDeg + ((toDeg - fromDeg) * i) / n);
    pts.push(v(60 + 33 * Math.cos(a), 60 + 33 * Math.sin(a)));
  }
  return new THREE.CatmullRomCurve3(pts);
}

/** Polyline with rounded joins, like stroke-linejoin: round. */
function rounded(points: THREE.Vector3[], r = 0.2) {
  const path = new THREE.CurvePath<THREE.Vector3>();
  let cursor = points[0].clone();
  for (let i = 1; i < points.length - 1; i++) {
    const p = points[i];
    const dIn = p.clone().sub(points[i - 1]).normalize();
    const dOut = points[i + 1].clone().sub(p).normalize();
    const a = p.clone().addScaledVector(dIn, -r);
    const b = p.clone().addScaledVector(dOut, r);
    path.add(new THREE.LineCurve3(cursor, a));
    path.add(new THREE.QuadraticBezierCurve3(a, p.clone(), b));
    cursor = b;
  }
  path.add(new THREE.LineCurve3(cursor, points[points.length - 1].clone()));
  return path;
}

const ROUTE = [v(10, 80, 0.03), v(36, 80, 0.03), v(62, 42, 0.03), v(110, 42, 0.03)];
const LANES = [
  { dy: -0.62, color: '#6FB5FC', label: 'small model', share: 0.58 },
  { dy: 0, color: '#1766C4', label: 'mid tier', share: 0.27 },
  { dy: 0.62, color: '#07080B', label: 'frontier', share: 0.15 },
];

export default function HeroScene() {
  const host = useRef<HTMLDivElement>(null);
  const labels = useRef<(HTMLSpanElement | null)[]>([]);
  const [fallback, setFallback] = useState(false);

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
    } catch {
      setFallback(true);
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.NeutralToneMapping;
    renderer.toneMappingExposure = 1.05;
    el.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(renderer);
    const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = envTex;

    const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 100);
    camera.position.set(0, 0, 10);

    const key = new THREE.DirectionalLight('#ffffff', 1.6);
    key.position.set(-3, 5, 6);
    scene.add(key);
    const rim = new THREE.DirectionalLight('#9fcbff', 1.2);
    rim.position.set(4, -2, -3);
    scene.add(rim);

    const root = new THREE.Group();
    const mark = new THREE.Group();
    root.add(mark);
    scene.add(root);

    const ringMat = new THREE.MeshPhysicalMaterial({ color: '#0b0d12', roughness: 0.26, metalness: 0.1, clearcoat: 1, clearcoatRoughness: 0.12 });
    const routeMat = new THREE.MeshPhysicalMaterial({ color: '#1766C4', roughness: 0.2, metalness: 0.05, clearcoat: 1, clearcoatRoughness: 0.08, emissive: '#1766C4', emissiveIntensity: 0.12 });
    const capGeo = new THREE.SphereGeometry(R, 32, 16);
    const disposables: { dispose(): void }[] = [ringMat, routeMat, capGeo, pmrem, envTex];

    type Stroke = { geo: THREE.TubeGeometry; curve: THREE.Curve<THREE.Vector3>; head: THREE.Mesh; segs: number; radial: number };
    const strokes: Stroke[] = [];
    const addStroke = (curve: THREE.Curve<THREE.Vector3>, mat: THREE.Material, segs: number) => {
      const radial = 28;
      const geo = new THREE.TubeGeometry(curve, segs, R, radial, false);
      disposables.push(geo);
      const mesh = new THREE.Mesh(geo, mat);
      const tail = new THREE.Mesh(capGeo, mat);
      tail.position.copy(curve.getPointAt(0));
      const head = new THREE.Mesh(capGeo, mat);
      head.position.copy(curve.getPointAt(1));
      mark.add(mesh, tail, head);
      const s = { geo, curve, head, segs, radial };
      strokes.push(s);
      return s;
    };
    const ringA = addStroke(arc(-7, 116.5), ringMat, 160);
    const ringB = addStroke(arc(168.6, 301), ringMat, 140);
    const route = addStroke(rounded(ROUTE, 0.22), routeMat, 220);

    const draw = (s: Stroke, p: number) => {
      const t = THREE.MathUtils.clamp(p, 0.0001, 1);
      s.geo.setDrawRange(0, Math.floor(s.segs * t) * s.radial * 6);
      s.head.position.copy(s.curve.getPointAt(t));
      s.head.visible = p > 0.001;
    };
    const intro = { ring: reduce ? 1 : 0, route: reduce ? 1 : 0 };
    const applyIntro = () => { draw(ringA, intro.ring); draw(ringB, intro.ring); draw(route, intro.route); };
    applyIntro();

    /* Request particles: enter low, follow the route, peel off onto the lane that can answer. */
    const entry = v(-160, 80, 0.03);
    const exit = v(300, 42, 0.03);
    const travel = rounded([entry, ...ROUTE.slice(0, 3), exit], 0.22);
    const exitX = ROUTE[3].x;

    const laneMat = new THREE.LineDashedMaterial({ color: '#9aa6b5', dashSize: 0.06, gapSize: 0.08, transparent: true, opacity: 0.55 });
    disposables.push(laneMat);
    const lanePts = (dy: number) => {
      const pts: THREE.Vector3[] = [];
      for (let x = exitX - 0.4; x <= 7; x += 0.05) {
        const k = THREE.MathUtils.smoothstep(x, exitX - 0.1, exitX + 1.4);
        pts.push(new THREE.Vector3(x, ROUTE[3].y + dy * k, 0));
      }
      return pts;
    };
    LANES.forEach((l) => {
      const g = new THREE.BufferGeometry().setFromPoints(lanePts(l.dy));
      disposables.push(g);
      const line = new THREE.Line(g, laneMat);
      line.computeLineDistances();
      root.add(line);
    });
    {
      const g = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(-7, ROUTE[0].y, 0), ROUTE[0]]);
      disposables.push(g);
      const line = new THREE.Line(g, laneMat);
      line.computeLineDistances();
      root.add(line);
    }

    const COUNT = 96;
    const dotGeo = new THREE.SphereGeometry(0.055, 16, 10);
    const dotMat = new THREE.MeshPhysicalMaterial({ roughness: 0.3, clearcoat: 1 });
    disposables.push(dotGeo, dotMat);
    const dots = new THREE.InstancedMesh(dotGeo, dotMat, COUNT);
    dots.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    const P = Array.from({ length: COUNT }, (_, i) => {
      const r = Math.random();
      const lane = r < LANES[0].share ? 0 : r < LANES[0].share + LANES[1].share ? 1 : 2;
      dots.setColorAt(i, new THREE.Color(LANES[lane].color));
      return { u: i / COUNT, speed: 0.032 + Math.random() * 0.018, lane, jitter: (Math.random() - 0.5) * 0.12 };
    });
    root.add(dots);
    const m4 = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const pos = new THREE.Vector3();
    const scl = new THREE.Vector3();
    const placeDots = (dt: number) => {
      for (let i = 0; i < COUNT; i++) {
        const d = P[i];
        d.u = (d.u + d.speed * dt) % 1;
        travel.getPointAt(d.u, pos);
        const k = THREE.MathUtils.smoothstep(pos.x, exitX - 0.1, exitX + 1.4);
        pos.y += (LANES[d.lane].dy + d.jitter * 0.3) * k;
        pos.z += d.jitter * (1 - k) * 0.6 + 0.05;
        const fade = Math.min(1, d.u / 0.06, (1 - d.u) / 0.08);
        scl.setScalar(Math.max(0.0001, fade));
        m4.compose(pos, q, scl);
        dots.setMatrixAt(i, m4);
      }
      dots.instanceMatrix.needsUpdate = true;
    };
    placeDots(0);

    /* Labels in place at the end of each lane, projected from 3D every frame. */
    const anchor = new THREE.Vector3();
    const placeLabels = (w: number, h: number) => {
      LANES.forEach((l, i) => {
        const node = labels.current[i];
        if (!node) return;
        anchor.set(exitX + 1.7, ROUTE[3].y + l.dy + 0.2, 0);
        root.localToWorld(anchor);
        anchor.project(camera);
        const x = (anchor.x * 0.5 + 0.5) * w;
        const y = (-anchor.y * 0.5 + 0.5) * h;
        node.style.transform = `translate3d(${x}px, ${y}px, 0) translate(-50%, -100%)`;
        node.style.opacity = String(intro.route);
      });
    };

    /* Layout */
    let W = 1, H = 1;
    const resize = () => {
      W = el.clientWidth; H = el.clientHeight;
      renderer.setSize(W, H, false);
      camera.aspect = W / H;
      const narrow = W < 620;
      camera.position.z = narrow ? 9.8 : 13.5;
      root.position.x = narrow ? -0.75 : -0.35;
      camera.updateProjectionMatrix();
    };
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    resize();

    /* Pointer parallax + scroll choreography */
    const target = { rx: 0, ry: 0 };
    const onMove = (e: PointerEvent) => {
      target.ry = (e.clientX / window.innerWidth - 0.5) * 0.5;
      target.rx = (e.clientY / window.innerHeight - 0.5) * 0.3;
    };
    window.addEventListener('pointermove', onMove, { passive: true });

    const scroll = { p: 0 };
    const st = ScrollTrigger.create({
      trigger: el.closest('section') || el,
      start: 'top top',
      end: 'bottom top',
      scrub: true,
      onUpdate: (self) => { scroll.p = self.progress; },
    });

    const tl = reduce
      ? null
      : gsap.timeline({ delay: 0.25, onUpdate: applyIntro })
          .to(intro, { ring: 1, duration: 1.6, ease: 'expo.inOut' })
          .to(intro, { route: 1, duration: 1.3, ease: 'expo.out' }, 0.75);

    let visible = true;
    const io = new IntersectionObserver(([en]) => { visible = en.isIntersecting; });
    io.observe(el);

    const clock = new THREE.Clock();
    let raf = 0;
    const frame = () => {
      raf = requestAnimationFrame(frame);
      const dt = Math.min(clock.getDelta(), 0.05);
      if (!visible || document.hidden) return;
      const t = clock.elapsedTime;
      if (!reduce) placeDots(dt);
      const p = scroll.p;
      mark.rotation.x += (target.rx + Math.sin(t * 0.6) * 0.04 - mark.rotation.x) * 0.06;
      mark.rotation.y += (target.ry + Math.sin(t * 0.4) * 0.06 + p * 1.1 - mark.rotation.y) * 0.06;
      root.rotation.x = -p * 0.35;
      root.position.y = Math.sin(t * 0.8) * 0.04 + p * 1.2;
      renderer.render(scene, camera);
      placeLabels(W, H);
    };
    if (reduce) {
      renderer.render(scene, camera);
      placeLabels(W, H);
    } else {
      frame();
    }

    return () => {
      cancelAnimationFrame(raf);
      tl?.kill();
      st.kill();
      ro.disconnect();
      io.disconnect();
      window.removeEventListener('pointermove', onMove);
      disposables.forEach((d) => d.dispose());
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, []);

  if (fallback) {
    return (
      <div className="hero-canvas" style={{ display: 'grid', placeItems: 'center' }}>
        <Mark size={360} />
      </div>
    );
  }

  return (
    <div className="hero-canvas" ref={host} aria-hidden>
      {LANES.map((l, i) => (
        <span
          key={l.label}
          ref={(n) => { labels.current[i] = n; }}
          style={{
            position: 'absolute', left: 0, top: 0, opacity: 0, pointerEvents: 'none',
            font: '500 12.5px var(--font-mono)', color: i === 2 ? '#07080B' : '#1766C4',
            background: 'rgba(255,255,255,.85)', padding: '3px 8px', borderRadius: 999,
            border: '1px solid var(--line)', whiteSpace: 'nowrap',
          }}
        >
          {l.label}
        </span>
      ))}
    </div>
  );
}
