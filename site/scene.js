// The Sun, the Earth and the particle stream between them.
// Everything is procedural (no textures to download), so the page stays small.
import {
  AdditiveBlending, BackSide, BufferAttribute, BufferGeometry, Color, Mesh,
  PerspectiveCamera, PlaneGeometry, Points, Scene, ShaderMaterial, SphereGeometry,
  Vector3, WebGLRenderer,
} from "three";

// Ashima Arts / Stefan Gustavson 3D simplex noise (MIT).
const NOISE = /* glsl */ `
vec3 mod289(vec3 x){return x-floor(x*(1.0/289.0))*289.0;}
vec4 mod289(vec4 x){return x-floor(x*(1.0/289.0))*289.0;}
vec4 permute(vec4 x){return mod289(((x*34.0)+10.0)*x);}
vec4 taylorInvSqrt(vec4 r){return 1.79284291400159-0.85373472095314*r;}
float snoise(vec3 v){
  const vec2 C=vec2(1.0/6.0,1.0/3.0); const vec4 D=vec4(0.0,0.5,1.0,2.0);
  vec3 i=floor(v+dot(v,C.yyy)); vec3 x0=v-i+dot(i,C.xxx);
  vec3 g=step(x0.yzx,x0.xyz); vec3 l=1.0-g; vec3 i1=min(g.xyz,l.zxy); vec3 i2=max(g.xyz,l.zxy);
  vec3 x1=x0-i1+C.xxx; vec3 x2=x0-i2+C.yyy; vec3 x3=x0-D.yyy;
  i=mod289(i);
  vec4 p=permute(permute(permute(i.z+vec4(0.0,i1.z,i2.z,1.0))+i.y+vec4(0.0,i1.y,i2.y,1.0))+i.x+vec4(0.0,i1.x,i2.x,1.0));
  float n_=0.142857142857; vec3 ns=n_*D.wyz-D.xzx;
  vec4 j=p-49.0*floor(p*ns.z*ns.z); vec4 x_=floor(j*ns.z); vec4 y_=floor(j-7.0*x_);
  vec4 x=x_*ns.x+ns.yyyy; vec4 y=y_*ns.x+ns.yyyy; vec4 h=1.0-abs(x)-abs(y);
  vec4 b0=vec4(x.xy,y.xy); vec4 b1=vec4(x.zw,y.zw);
  vec4 s0=floor(b0)*2.0+1.0; vec4 s1=floor(b1)*2.0+1.0; vec4 sh=-step(h,vec4(0.0));
  vec4 a0=b0.xzyw+s0.xzyw*sh.xxyy; vec4 a1=b1.xzyw+s1.xzyw*sh.zzww;
  vec3 p0=vec3(a0.xy,h.x); vec3 p1=vec3(a0.zw,h.y); vec3 p2=vec3(a1.xy,h.z); vec3 p3=vec3(a1.zw,h.w);
  vec4 norm=taylorInvSqrt(vec4(dot(p0,p0),dot(p1,p1),dot(p2,p2),dot(p3,p3)));
  p0*=norm.x; p1*=norm.y; p2*=norm.z; p3*=norm.w;
  vec4 m=max(0.5-vec4(dot(x0,x0),dot(x1,x1),dot(x2,x2),dot(x3,x3)),0.0); m=m*m;
  return 105.0*dot(m*m,vec4(dot(p0,x0),dot(p1,x1),dot(p2,x2),dot(p3,x3)));
}
float fbm(vec3 p){float a=0.5,s=0.0;for(int i=0;i<5;i++){s+=a*snoise(p);p*=2.03;a*=0.5;}return s;}
`;

const SUN_POS = new Vector3(7.4, 1.0, -3.0);
const SUN_R = 2.5;
const EARTH_POS = new Vector3(1.55, -0.95, 1.6);
const EARTH_R = 0.36;

function sunMaterial() {
  return new ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uActivity: { value: 0 } },
    vertexShader: /* glsl */ `
      varying vec3 vN; varying vec3 vP; varying vec3 vView;
      void main(){
        vN = normalize(normalMatrix * normal); vP = position;
        vec4 mv = modelViewMatrix * vec4(position,1.0); vView = normalize(-mv.xyz);
        gl_Position = projectionMatrix * mv; }`,
    fragmentShader: NOISE + /* glsl */ `
      uniform float uTime; uniform float uActivity;
      varying vec3 vN; varying vec3 vP; varying vec3 vView;
      void main(){
        vec3 p = normalize(vP);
        float t = uTime * 0.03;
        float gran = fbm(p * 9.0 + vec3(t, -t * 0.6, t * 0.4));
        float cells = snoise(p * 38.0 + t * 3.0);
        float big = fbm(p * 1.8 + vec3(0.0, t * 0.15, 4.0));
        float spots = smoothstep(0.66, 0.74, big) * 0.6 + smoothstep(0.58, 0.66, big) * 0.15;
        float mu = clamp(dot(vN, vView), 0.0, 1.0);
        float v = 0.62 + 0.22 * gran + 0.05 * cells - spots;
        vec3 deep = vec3(0.5, 0.11, 0.01), mid = vec3(0.98, 0.43, 0.08), hot = vec3(1.0, 0.74, 0.38);
        vec3 col = mix(deep, mid, smoothstep(0.15, 0.62, v));
        col = mix(col, hot, smoothstep(0.62, 0.95, v) * (0.4 + 0.6 * mu));
        // faculae: brighter patches that show near the limb, more on active days
        float fac = smoothstep(0.25, 0.55, fbm(p * 4.0 - t * 0.2)) * pow(1.0 - mu, 1.5);
        col += vec3(1.0, 0.7, 0.4) * fac * (0.12 + 0.25 * uActivity);
        col *= 0.36 + 0.64 * pow(mu, 0.55);            // limb darkening
        col += vec3(1.0, 0.4, 0.1) * pow(1.0 - mu, 4.0) * 0.5;
        gl_FragColor = vec4(col, 1.0); }`,
  });
}

function coronaMaterial() {
  return new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uActivity: { value: 0 } },
    vertexShader: /* glsl */ `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
    fragmentShader: NOISE + /* glsl */ `
      uniform float uTime; uniform float uActivity; varying vec2 vUv;
      void main(){
        vec2 q = vUv * 2.0 - 1.0; float d = length(q); float a = atan(q.y, q.x);
        float r0 = 0.36;                                 // sun disc radius in this quad
        if (d < r0 * 0.98) discard;
        float x = (d - r0) / (1.0 - r0);
        float streak = 0.55 + 0.45 * snoise(vec3(cos(a) * 3.0, sin(a) * 3.0, uTime * 0.04 + x * 1.5));
        float glow = exp(-x * 7.5) * 1.15 + exp(-x * 2.2) * 0.22 * streak * (0.8 + 0.6 * uActivity);
        glow *= smoothstep(1.0, 0.7, d);
        vec3 col = mix(vec3(1.0, 0.55, 0.2), vec3(1.0, 0.82, 0.6), exp(-x * 6.0));
        gl_FragColor = vec4(col * glow, glow); }`,
  });
}

function earthMaterial() {
  return new ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uSunDir: { value: new Vector3() } },
    vertexShader: /* glsl */ `
      varying vec3 vN; varying vec3 vP; varying vec3 vView; uniform float uTime;
      void main(){
        float c = cos(uTime * 0.05), s = sin(uTime * 0.05);
        vP = mat3(c,0.0,-s, 0.0,1.0,0.0, s,0.0,c) * position;   // slow spin
        vN = normalize((modelMatrix * vec4(normal,0.0)).xyz);
        vec4 mv = modelViewMatrix * vec4(position,1.0); vView = normalize(cameraPosition - (modelMatrix*vec4(position,1.0)).xyz);
        gl_Position = projectionMatrix * mv; }`,
    fragmentShader: NOISE + /* glsl */ `
      uniform vec3 uSunDir; uniform float uTime;
      varying vec3 vN; varying vec3 vP; varying vec3 vView;
      void main(){
        vec3 p = normalize(vP);
        float h = fbm(p * 1.35 + 7.3);
        float land = smoothstep(0.06, 0.12, h);
        float ice = smoothstep(0.78, 0.9, abs(p.y));
        vec3 ocean = mix(vec3(0.02, 0.07, 0.16), vec3(0.04, 0.16, 0.3), smoothstep(-0.4, 0.1, h));
        vec3 ground = mix(vec3(0.17, 0.2, 0.12), vec3(0.36, 0.31, 0.22), smoothstep(0.15, 0.55, h));
        vec3 col = mix(ocean, ground, land);
        col = mix(col, vec3(0.85, 0.88, 0.9), ice);
        float cloud = smoothstep(0.05, 0.5, fbm(p * vec3(2.6, 5.0, 2.6) + vec3(uTime * 0.01, 0.0, 0.0)));
        col = mix(col, vec3(0.9), cloud * 0.8);
        float lit = dot(normalize(vN), uSunDir);
        float day = smoothstep(-0.12, 0.35, lit);
        col *= 0.04 + 1.05 * day;
        float spec = pow(max(dot(reflect(-uSunDir, normalize(vN)), vView), 0.0), 40.0) * (1.0 - land) * (1.0 - cloud) * day;
        col += vec3(1.0, 0.9, 0.75) * spec * 0.45;
        float rim = pow(1.0 - max(dot(normalize(vN), vView), 0.0), 3.0);
        col += vec3(0.35, 0.6, 1.0) * rim * (0.25 + 0.75 * day);
        gl_FragColor = vec4(col, 1.0); }`,
  });
}

function atmosphereMaterial() {
  return new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending, side: BackSide,
    uniforms: { uSunDir: { value: new Vector3() }, uAurora: { value: 0 }, uTime: { value: 0 } },
    vertexShader: /* glsl */ `varying vec3 vN; varying vec3 vW;
      void main(){ vN = normalize((modelMatrix*vec4(normal,0.0)).xyz); vW = (modelMatrix*vec4(position,1.0)).xyz;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uSunDir; uniform float uAurora; uniform float uTime; varying vec3 vN; varying vec3 vW;
      void main(){
        vec3 v = normalize(cameraPosition - vW);
        float f = pow(max(0.0, 0.72 - dot(vN, v)), 2.2) * 2.2;
        float day = smoothstep(-0.3, 0.4, dot(vN, uSunDir));
        vec3 col = vec3(0.3, 0.55, 1.0) * f * (0.18 + 0.82 * day);
        float band = smoothstep(0.5, 0.72, abs(vN.y)) * smoothstep(0.96, 0.8, abs(vN.y));
        float flick = 0.75 + 0.25 * sin(uTime * 2.0 + vN.x * 9.0);
        col += vec3(0.25, 1.0, 0.55) * band * f * uAurora * flick * 1.4;
        gl_FragColor = vec4(col, max(col.r, max(col.g, col.b))); }`,
  });
}

function streamGeometry(n) {
  const g = new BufferGeometry();
  const seed = new Float32Array(n * 4);
  for (let i = 0; i < n * 4; i++) seed[i] = Math.random();
  g.setAttribute("position", new BufferAttribute(new Float32Array(n * 3), 3));
  g.setAttribute("aSeed", new BufferAttribute(seed, 4));
  return g;
}

function streamMaterial(pixelRatio) {
  return new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending,
    uniforms: {
      uTime: { value: 0 }, uIntensity: { value: 0.15 }, uSpeed: { value: 1 },
      uSun: { value: SUN_POS.clone() }, uEarth: { value: EARTH_POS.clone() },
      uSunR: { value: SUN_R }, uPx: { value: pixelRatio },
    },
    vertexShader: /* glsl */ `
      attribute vec4 aSeed;
      uniform float uTime, uIntensity, uSpeed, uSunR, uPx; uniform vec3 uSun, uEarth;
      varying float vA; varying float vT;
      void main(){
        float rate = (0.035 + 0.05 * aSeed.y) * uSpeed;
        float t = fract(aSeed.x + uTime * rate);
        vec3 dir = normalize(uEarth - uSun);
        vec3 up = vec3(0.0, 1.0, 0.0);
        vec3 side = normalize(cross(dir, up)); vec3 nrm = normalize(cross(side, dir));
        // leave the Sun over a patch of its surface facing Earth
        vec3 start = uSun + normalize(dir + side * (aSeed.z - 0.5) * 1.1 + nrm * (aSeed.w - 0.5) * 1.1) * uSunR;
        // the stream bends like the Parker spiral of the solar wind
        vec3 ctrl = mix(uSun, uEarth, 0.5) + nrm * 1.4 + side * 1.2;
        float spread = 0.25 + 1.4 * sin(3.14159 * t);
        vec3 off = (side * (aSeed.z - 0.5) + nrm * (aSeed.w - 0.5)) * spread;
        // near Earth the particles fan around the magnetosphere
        vec3 end = uEarth + (side * (aSeed.z - 0.5) + nrm * (aSeed.w - 0.5)) * 0.9;
        float u = 1.0 - t;
        vec3 pos = u * u * start + 2.0 * u * t * ctrl + t * t * end + off * (1.0 - t * 0.6);
        vec4 mv = modelViewMatrix * vec4(pos, 1.0);
        float isOn = step(aSeed.y, uIntensity);
        vA = isOn * smoothstep(0.0, 0.08, t) * smoothstep(1.0, 0.85, t);
        vT = t;
        gl_PointSize = (1.2 + 2.2 * aSeed.w) * uPx * (9.0 / -mv.z);
        gl_Position = projectionMatrix * mv; }`,
    fragmentShader: /* glsl */ `
      varying float vA; varying float vT;
      void main(){
        float d = length(gl_PointCoord - 0.5);
        if (d > 0.5 || vA < 0.01) discard;
        float k = smoothstep(0.5, 0.0, d);
        vec3 col = mix(vec3(1.0, 0.7, 0.38), vec3(0.72, 0.84, 1.0), smoothstep(0.2, 0.95, vT));
        gl_FragColor = vec4(col * k * vA * 0.9, k * vA); }`,
  });
}

function stars(n) {
  const g = new BufferGeometry();
  const p = new Float32Array(n * 3), s = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const u = Math.random() * 2 - 1, th = Math.random() * Math.PI * 2, r = 70 + Math.random() * 20;
    const q = Math.sqrt(1 - u * u);
    p[i * 3] = r * q * Math.cos(th); p[i * 3 + 1] = r * u; p[i * 3 + 2] = r * q * Math.sin(th) - 20;
    s[i] = Math.pow(Math.random(), 3);
  }
  g.setAttribute("position", new BufferAttribute(p, 3));
  g.setAttribute("aMag", new BufferAttribute(s, 1));
  const m = new ShaderMaterial({
    transparent: true, depthWrite: false, uniforms: { uPx: { value: 1 } },
    vertexShader: /* glsl */ `attribute float aMag; uniform float uPx; varying float vM;
      void main(){ vM = aMag; gl_PointSize = (0.6 + 1.8 * aMag) * uPx; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
    fragmentShader: /* glsl */ `varying float vM; void main(){ float d = length(gl_PointCoord - 0.5); if (d > 0.5) discard;
      gl_FragColor = vec4(vec3(0.85, 0.88, 1.0), (0.25 + 0.6 * vM) * smoothstep(0.5, 0.1, d)); }`,
  });
  return new Points(g, m);
}

export function webglAvailable() {
  try {
    const c = document.createElement("canvas");
    return !!(window.WebGLRenderingContext && (c.getContext("webgl2") || c.getContext("webgl")));
  } catch { return false; }
}

export function createScene(canvas, labels) {
  const small = Math.min(window.innerWidth, window.innerHeight) < 700;
  const px = Math.min(window.devicePixelRatio || 1, small ? 1.5 : 1.75);
  const renderer = new WebGLRenderer({ canvas, antialias: !small, alpha: false, powerPreference: "high-performance" });
  renderer.setPixelRatio(px);
  renderer.setClearColor(new Color(0x05060a), 1);

  const scene = new Scene();
  const camera = new PerspectiveCamera(36, 1, 0.1, 200);

  const sun = new Mesh(new SphereGeometry(SUN_R, 96, 64), sunMaterial());
  sun.position.copy(SUN_POS);
  const corona = new Mesh(new PlaneGeometry(SUN_R * 2 / 0.36, SUN_R * 2 / 0.36), coronaMaterial());
  corona.position.copy(SUN_POS);
  const earth = new Mesh(new SphereGeometry(EARTH_R, 64, 48), earthMaterial());
  earth.position.copy(EARTH_POS);
  earth.rotation.z = 0.41;
  const atmo = new Mesh(new SphereGeometry(EARTH_R * 1.12, 64, 48), atmosphereMaterial());
  atmo.position.copy(EARTH_POS);
  const nStream = small ? 2600 : 7000;
  const stream = new Points(streamGeometry(nStream), streamMaterial(px));
  stream.frustumCulled = false;
  const sky = stars(small ? 900 : 1800);
  sky.material.uniforms.uPx.value = px;
  scene.add(sky, corona, sun, stream, atmo, earth);

  const sunDir = SUN_POS.clone().sub(EARTH_POS).normalize();
  // light Earth a little from the viewer's side too, so it reads as a lit
  // gibbous globe rather than a dark disc (the true geometry would hide it)
  const lightDir = sunDir.clone().add(new Vector3(0, 0, 1.1)).normalize();
  earth.material.uniforms.uSunDir.value.copy(lightDir);
  atmo.material.uniforms.uSunDir.value.copy(lightDir);

  // state eases toward its target so changes never jump
  const state = { intensity: 0.15, speed: 1, aurora: 0, activity: 0 };
  const target = { ...state };
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let pointer = { x: 0, y: 0 };
  window.addEventListener("pointermove", (e) => {
    pointer = { x: e.clientX / window.innerWidth - 0.5, y: e.clientY / window.innerHeight - 0.5 };
  }, { passive: true });

  function frame(aspect) {
    // landscape: Sun upper right, Earth left of centre, text on the left
    // portrait: pull back and lift so both sit in the top part of the screen
    if (aspect >= 1) {
      camera.fov = 36;
      // put Earth just right of the text column, whatever the window width
      const textRight = Math.min(window.innerWidth * 0.06, 72) + Math.min(480, window.innerWidth * 0.88);
      const f = Math.min(0.64, Math.max(0.45, (textRight + 110) / window.innerWidth));
      const dist = 11.5 - EARTH_POS.z;
      const halfW = Math.tan((camera.fov * Math.PI) / 360) * aspect * dist;
      const cx = EARTH_POS.x - (f - 0.5) * 2 * halfW;
      camera.position.set(cx, 0.3, 11.5);
      camera.userData.base = camera.position.clone();
      camera.userData.look = new Vector3(cx + 0.4, 0.05, 0);
      camera.lookAt(camera.userData.look);
    } else {
      camera.fov = 52;
      camera.position.set(2.2, -2.9, 15.5);
      camera.userData.base = camera.position.clone();
      camera.userData.look = new Vector3(2.4, -4.9, 0);
      camera.lookAt(camera.userData.look);
    }
  }

  function resize() {
    const w = window.innerWidth, h = window.innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    frame(camera.aspect);
    camera.updateProjectionMatrix();
  }
  window.addEventListener("resize", resize);
  resize();

  const tmp = new Vector3();
  function place(el, pos, dy) {
    if (!el) return;
    tmp.copy(pos).project(camera);
    const x = (tmp.x * 0.5 + 0.5) * window.innerWidth, y = (-tmp.y * 0.5 + 0.5) * window.innerHeight + dy;
    const vis = tmp.z < 1 && x > 8 && x < window.innerWidth - 8 && y > 8 && y < window.innerHeight - 8;
    el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
    el.style.opacity = vis ? "" : "0";
  }

  let running = true, t = 0, prev = performance.now();
  document.addEventListener("visibilitychange", () => { running = !document.hidden; prev = performance.now(); });

  function tick() {
    requestAnimationFrame(tick);
    if (!running) return;
    const now = performance.now();
    const dt = Math.min((now - prev) / 1000, 0.05);
    prev = now;
    t += dt * (reduced ? 0.25 : 1);
    const k = 1 - Math.exp(-dt * 2.5);
    for (const key in state) state[key] += (target[key] - state[key]) * k;

    sun.material.uniforms.uTime.value = t;
    sun.material.uniforms.uActivity.value = state.activity;
    corona.material.uniforms.uTime.value = t;
    corona.material.uniforms.uActivity.value = state.activity;
    corona.quaternion.copy(camera.quaternion);
    earth.material.uniforms.uTime.value = t;
    atmo.material.uniforms.uTime.value = t;
    atmo.material.uniforms.uAurora.value = state.aurora;
    const su = stream.material.uniforms;
    su.uTime.value += dt * state.speed * (reduced ? 0.25 : 1);
    su.uIntensity.value = state.intensity;

    if (!reduced && camera.userData.base) {
      const b = camera.userData.base;
      camera.position.set(b.x + pointer.x * 0.5 + Math.sin(t * 0.05) * 0.25, b.y - pointer.y * 0.3, b.z);
      camera.lookAt(camera.userData.look);
    }
    place(labels.sun, SUN_POS.clone().add(new Vector3(-SUN_R * 0.55, -SUN_R * 1.05, 0)), 0);
    place(labels.earth, EARTH_POS.clone().add(new Vector3(0, -EARTH_R * 1.9, 0)), 0);
    renderer.render(scene, camera);
  }
  tick();

  return {
    // risk: forecast chance relative to the warning threshold (1 = at threshold)
    set({ risk = 0, storm = false, flare = 0 }) {
      const r = Math.max(0, Math.min(risk, 2));
      target.intensity = storm ? 1.0 : 0.1 + 0.42 * Math.min(r, 1) + 0.25 * Math.max(0, r - 1);
      target.speed = storm ? 2.4 : 0.9 + 0.6 * Math.min(r, 1.5);
      target.aurora = storm ? 1 : Math.max(0, r - 0.6) * 0.8;
      target.activity = Math.min(1, Math.max(flare, r * 0.6));
    },
  };
}
