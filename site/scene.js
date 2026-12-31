// A Sun-to-Earth fly-through driven by page scroll.
// Textures: Solar System Scope (CC BY 4.0). Everything else is drawn in shaders.
import {
  AdditiveBlending, BackSide, BufferAttribute, CylinderGeometry, DoubleSide, Group, BufferGeometry, CatmullRomCurve3, Color, LinearSRGBColorSpace,
  LineBasicMaterial, LineSegments, MathUtils, Mesh, MeshBasicMaterial, PerspectiveCamera, PlaneGeometry, Points,
  Scene, ShaderMaterial, SphereGeometry, SRGBColorSpace, TextureLoader, TubeGeometry, Vector3, WebGLRenderer,
} from "three";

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
float fbm(vec3 p){float a=0.5,s=0.0;for(int i=0;i<4;i++){s+=a*snoise(p);p*=2.07;a*=0.5;}return s;}
`;

export const SUN_R = 10;
export const SUN = new Vector3(0, 0, 0);
export const EARTH_R = 1;
export const EARTH = new Vector3(78, -4, 30);

// ---------- Sun ----------
function sunMesh(tex, seg) {
  const m = new ShaderMaterial({
    uniforms: { uMap: { value: tex }, uTime: { value: 0 }, uActivity: { value: 0 } },
    vertexShader: /* glsl */ `varying vec2 vUv; varying vec3 vN; varying vec3 vP; varying vec3 vV;
      void main(){ vUv = uv; vP = position; vN = normalize(normalMatrix*normal);
        vec4 mv = modelViewMatrix*vec4(position,1.0); vV = normalize(-mv.xyz); gl_Position = projectionMatrix*mv; }`,
    fragmentShader: NOISE + /* glsl */ `
      uniform sampler2D uMap; uniform float uTime; uniform float uActivity;
      varying vec2 vUv; varying vec3 vN; varying vec3 vP; varying vec3 vV;
      void main(){
        vec3 p = normalize(vP);
        float t = uTime * 0.02;
        // the photograph-based map, gently boiling
        vec2 w = vec2(fbm(p*6.0 + t), fbm(p*6.0 - t + 3.1)) * 0.006;
        vec3 tex = texture2D(uMap, vUv + w).rgb;
        float lum = dot(tex, vec3(0.3, 0.55, 0.15));
        float gran = snoise(p * 60.0 + t * 6.0) * 0.06;
        vec3 deep = vec3(0.55, 0.12, 0.01), mid = vec3(1.0, 0.45, 0.07), hot = vec3(1.0, 0.86, 0.55);
        float v = clamp(lum * 1.05 + gran, 0.0, 1.0);
        vec3 col = mix(deep, mid, smoothstep(0.15, 0.55, v));
        col = mix(col, hot, smoothstep(0.55, 0.95, v) * (0.6 + 0.4 * uActivity));
        float mu = clamp(dot(vN, vV), 0.0, 1.0);
        col *= 0.38 + 0.62 * pow(mu, 0.5);
        col += vec3(1.0, 0.42, 0.1) * pow(1.0 - mu, 5.0) * 0.6;
        gl_FragColor = vec4(col * 1.08, 1.0); }`,
  });
  const s = new Mesh(new SphereGeometry(SUN_R, seg, seg / 2), m);
  s.position.copy(SUN);
  return s;
}

function coronaMesh() {
  const size = SUN_R * 2 / 0.3;
  const m = new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uActivity: { value: 0 } },
    vertexShader: /* glsl */ `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0); }`,
    fragmentShader: NOISE + /* glsl */ `
      uniform float uTime; uniform float uActivity; varying vec2 vUv;
      void main(){
        vec2 q = vUv*2.0-1.0; float d = length(q); float a = atan(q.y, q.x);
        float r0 = 0.3;
        if (d < r0*0.985) discard;
        float x = (d - r0) / (1.0 - r0);
        float rays = 0.5 + 0.5 * snoise(vec3(cos(a)*4.0, sin(a)*4.0, uTime*0.03 + x*0.8));
        rays = pow(rays, 2.0);
        float glow = exp(-x*14.0)*1.3 + exp(-x*4.0)*0.35 + exp(-x*1.6)*0.14*rays*(0.7 + 0.8*uActivity);
        glow *= smoothstep(1.0, 0.75, d);
        vec3 col = mix(vec3(1.0, 0.5, 0.16), vec3(1.0, 0.86, 0.68), exp(-x*9.0));
        gl_FragColor = vec4(col*glow, glow); }`,
  });
  const c = new Mesh(new PlaneGeometry(size, size), m);
  c.position.copy(SUN);
  return c;
}

// magnetic loops standing on the limb that faces Earth
function flareLoops() {
  const dir = EARTH.clone().sub(SUN).normalize();
  const up = new Vector3(0, 1, 0), side = new Vector3().crossVectors(dir, up).normalize();
  const nrm = new Vector3().crossVectors(side, dir).normalize();
  const group = [];
  const mat = new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uActivity: { value: 0 } },
    vertexShader: /* glsl */ `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0); }`,
    fragmentShader: /* glsl */ `uniform float uTime; uniform float uActivity; varying vec2 vUv;
      void main(){
        float along = vUv.x; float across = abs(vUv.y - 0.5) * 2.0;
        float pulse = 0.6 + 0.4 * sin(uTime * 1.3 - along * 12.0);
        float a = (1.0 - across) * smoothstep(0.0, 0.08, along) * smoothstep(1.0, 0.92, along) * pulse;
        a *= 0.18 + 0.82 * uActivity;
        gl_FragColor = vec4(vec3(1.0, 0.62, 0.3) * a, a); }`,
  });
  const base = SUN.clone().add(dir.clone().multiplyScalar(SUN_R * 0.82)).add(nrm.clone().multiplyScalar(SUN_R * 0.55));
  for (let k = 0; k < 7; k++) {
    const ang = (k / 7) * Math.PI * 0.9 - 0.4;
    const span = 1.2 + (k % 3) * 0.6, h = 1.0 + (k % 4) * 0.55;
    const axis = side.clone().multiplyScalar(Math.cos(ang)).add(nrm.clone().multiplyScalar(Math.sin(ang) * 0.4));
    const foot = base.clone().add(side.clone().multiplyScalar((k - 3) * 0.35));
    const a = foot.clone().add(axis.clone().multiplyScalar(-span)), b = foot.clone().add(axis.clone().multiplyScalar(span));
    const out = foot.clone().sub(SUN).normalize();
    const pts = [];
    for (let i = 0; i <= 24; i++) {
      const u = i / 24;
      const p = a.clone().lerp(b, u);
      p.sub(SUN).setLength(SUN_R * 0.995 + Math.sin(Math.PI * u) * h).add(SUN);
      pts.push(p.add(out.clone().multiplyScalar(0)));
    }
    const tube = new Mesh(new TubeGeometry(new CatmullRomCurve3(pts), 48, 0.06 + 0.03 * (k % 2), 6, false), mat);
    group.push(tube);
  }
  return { meshes: group, mat };
}

// ---------- Earth ----------
function earthMesh(tx, seg) {
  const m = new ShaderMaterial({
    uniforms: {
      uDay: { value: tx.day }, uSpec: { value: tx.spec }, uNormal: { value: tx.normal }, uClouds: { value: tx.clouds },
      uSunDir: { value: new Vector3() }, uTime: { value: 0 }, uAurora: { value: 0 }, uAxis: { value: new Vector3(0, 1, 0) },
    },
    vertexShader: /* glsl */ `varying vec2 vUv; varying vec3 vN; varying vec3 vW; varying vec3 vT; varying vec3 vB;
      void main(){ vUv = uv; vN = normalize((modelMatrix*vec4(normal,0.0)).xyz);
        vec3 t = normalize(vec3(-sin(uv.x*6.2831853), 0.0, cos(uv.x*6.2831853)));
        vT = normalize((modelMatrix*vec4(t,0.0)).xyz); vB = cross(vN, vT);
        vW = (modelMatrix*vec4(position,1.0)).xyz; gl_Position = projectionMatrix*viewMatrix*vec4(vW,1.0); }`,
    fragmentShader: NOISE + /* glsl */ `
      uniform sampler2D uDay, uSpec, uNormal, uClouds; uniform vec3 uSunDir, uAxis; uniform float uTime, uAurora;
      varying vec2 vUv; varying vec3 vN; varying vec3 vW; varying vec3 vT; varying vec3 vB;
      void main(){
        vec3 nm = texture2D(uNormal, vUv).xyz * 2.0 - 1.0;
        vec3 n = normalize(vN + (vT * nm.x + vB * nm.y) * 0.35);
        vec3 v = normalize(cameraPosition - vW);
        vec3 day = texture2D(uDay, vUv).rgb;
        float ocean = texture2D(uSpec, vUv).r;
        float cl = texture2D(uClouds, vUv + vec2(uTime * 0.0008, 0.0)).r;
        cl = smoothstep(0.18, 0.85, cl);
        float lit = dot(n, uSunDir);
        float d = smoothstep(-0.08, 0.3, lit);
        vec3 col = day * (0.03 + 1.1 * d);
        vec3 h = normalize(uSunDir + v);
        col += vec3(1.0, 0.85, 0.65) * pow(max(dot(n, h), 0.0), 60.0) * ocean * 0.6 * d * (1.0 - cl);
        // clouds, with a soft shadow on the ground
        col = mix(col, vec3(0.96) * (0.04 + 1.05 * d), cl * 0.92);
        // twilight band
        col += vec3(0.9, 0.45, 0.2) * smoothstep(0.18, 0.0, abs(lit)) * 0.025 * (1.0 - cl);
        float rim = pow(1.0 - max(dot(vN, v), 0.0), 2.5);
        col += vec3(0.35, 0.6, 1.0) * rim * (0.15 + 0.85 * d) * 0.9;
        // auroral oval: glows where field lines dip into the atmosphere, mostly seen on the night side
        float ml = abs(dot(vN, uAxis));
        float oval = smoothstep(0.80, 0.87, ml) * smoothstep(0.97, 0.9, ml);
        float cur = 0.4 + 0.6 * smoothstep(-0.3, 0.6, snoise(vec3(vN * 9.0) + vec3(0.0, uTime * 0.3, 0.0)));
        vec3 aur = mix(vec3(0.2, 1.0, 0.5), vec3(0.8, 0.25, 0.7), smoothstep(0.92, 0.97, ml));
        col += aur * oval * cur * min(uAurora, 1.0) * 0.6 * (0.15 + 1.4 * (1.0 - smoothstep(-0.1, 0.4, d))) * (0.7 + 1.2 * rim);
        gl_FragColor = vec4(col, 1.0); }`,
  });
  const e = new Mesh(new SphereGeometry(EARTH_R, seg, seg / 2), m);
  e.position.copy(EARTH);
  e.rotation.z = 0.41;
  return e;
}

function atmosphereMesh(seg) {
  const m = new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending, side: BackSide,
    uniforms: { uSunDir: { value: new Vector3() }, uAurora: { value: 0 }, uTime: { value: 0 }, uAxis: { value: new Vector3() } },
    vertexShader: /* glsl */ `varying vec3 vN; varying vec3 vW; void main(){ vN = normalize((modelMatrix*vec4(normal,0.0)).xyz);
      vW = (modelMatrix*vec4(position,1.0)).xyz; gl_Position = projectionMatrix*viewMatrix*vec4(vW,1.0); }`,
    fragmentShader: NOISE + /* glsl */ `
      uniform vec3 uSunDir, uAxis; uniform float uAurora, uTime; varying vec3 vN; varying vec3 vW;
      void main(){
        vec3 v = normalize(cameraPosition - vW);
        float f = pow(max(0.0, 0.66 - dot(vN, v)), 1.6) * 3.2;
        float day = smoothstep(-0.35, 0.5, dot(vN, uSunDir));
        vec3 col = vec3(0.32, 0.58, 1.0) * f * (0.1 + 0.9 * day);
        // auroral ovals around the magnetic poles, brighter with storm risk
        float lat = abs(dot(vN, uAxis));
        float oval = smoothstep(0.78, 0.86, lat) * smoothstep(0.97, 0.89, lat);
        float curtain = 0.55 + 0.45 * snoise(vec3(vN * 7.0 + uTime * 0.25));
        col += (vec3(0.3, 1.0, 0.6) * 0.9 + vec3(0.6, 0.2, 0.8) * 0.25 * curtain) * oval * curtain * f * uAurora * 2.4;
        gl_FragColor = vec4(col, max(col.r, max(col.g, col.b))); }`,
  });
  const a = new Mesh(new SphereGeometry(EARTH_R * 1.06, seg, seg / 2), m);
  a.position.copy(EARTH);
  return a;
}

// auroral curtains: open rings at about 67 degrees magnetic latitude
function auroraRings() {
  const m = new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending, side: DoubleSide,
    uniforms: { uTime: { value: 0 }, uAurora: { value: 0 } },
    vertexShader: /* glsl */ `varying vec2 vUv; varying vec3 vP; void main(){ vUv = uv; vP = position;
      gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0); }`,
    fragmentShader: NOISE + /* glsl */ `uniform float uTime, uAurora; varying vec2 vUv; varying vec3 vP;
      void main(){
        float a = atan(vP.z, vP.x);
        float curtain = 0.35 + 0.65 * smoothstep(-0.2, 0.7, snoise(vec3(cos(a)*3.0, sin(a)*3.0, uTime*0.35)));
        float rays = 0.7 + 0.3 * sin(a * 90.0 + uTime * 2.0 + snoise(vec3(a*4.0, uTime*0.5, 0.0)) * 6.0);
        float h = vUv.y;
        float g = smoothstep(0.0, 0.12, h) * pow(1.0 - h, 1.6);
        vec3 col = mix(vec3(0.25, 1.0, 0.55), vec3(0.75, 0.3, 0.85), smoothstep(0.45, 1.0, h));
        float k = g * curtain * rays * uAurora;
        gl_FragColor = vec4(col * k * 2.6, k); }`,
  });
  const g = new Group();
  const lat = (67 * Math.PI) / 180;
  for (const sgn of [1, -1]) {
    const r = EARTH_R * 1.01 * Math.cos(lat);
    const ring = new Mesh(new CylinderGeometry(r * 1.12, r, EARTH_R * 0.28, 128, 1, true), m);
    ring.position.y = sgn * (EARTH_R * 1.01 * Math.sin(lat) + EARTH_R * 0.12);
    if (sgn < 0) ring.rotation.x = Math.PI;
    g.add(ring);
  }
  g.position.copy(EARTH);
  g.rotation.z = 0.41 + 0.18;   // magnetic axis is tilted from the spin axis
  return { group: g, mat: m };
}

// dipole field lines, squeezed on the day side and stretched into a tail
function magnetosphere(sunDir) {
  const pos = [];
  const toSun = sunDir.clone();
  const up = new Vector3(0, 1, 0);
  const lines = 14, shells = [2.2, 3.4, 5.0];
  for (const L of shells) {
    for (let k = 0; k < lines; k++) {
      const phi = (k / lines) * Math.PI * 2;
      const pts = [];
      for (let i = 0; i <= 60; i++) {
        const lam = -Math.PI / 2 + 0.25 + (Math.PI - 0.5) * (i / 60);
        const r = L * Math.cos(lam) ** 2;
        const horiz = new Vector3(Math.cos(phi), 0, Math.sin(phi));
        let p = horiz.clone().multiplyScalar(r * Math.cos(lam)).add(up.clone().multiplyScalar(r * Math.sin(lam)));
        const facing = p.clone().setY(0).normalize().dot(toSun);
        p.multiplyScalar(facing > 0 ? 1 - 0.38 * facing : 1 + 1.6 * -facing); // squash toward the Sun, tail away
        if (p.length() < EARTH_R * 1.02) continue;
        pts.push(p);
      }
      for (let i = 0; i + 1 < pts.length; i++) pos.push(...pts[i].toArray(), ...pts[i + 1].toArray());
    }
  }
  const g = new BufferGeometry();
  g.setAttribute("position", new BufferAttribute(new Float32Array(pos), 3));
  const m = new LineBasicMaterial({ color: new Color(0.45, 0.75, 1.0), transparent: true, opacity: 0.12, blending: AdditiveBlending, depthWrite: false });
  const ls = new LineSegments(g, m);
  ls.position.copy(EARTH);
  return ls;
}

// ---------- particle stream ----------
function stream(n, px) {
  const g = new BufferGeometry();
  const seed = new Float32Array(n * 4);
  for (let i = 0; i < n * 4; i++) seed[i] = Math.random();
  g.setAttribute("position", new BufferAttribute(new Float32Array(n * 3), 3));
  g.setAttribute("aSeed", new BufferAttribute(seed, 4));
  const m = new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uIntensity: { value: 0.15 }, uSun: { value: SUN }, uEarth: { value: EARTH }, uPx: { value: px } },
    vertexShader: /* glsl */ `
      attribute vec4 aSeed; uniform float uTime, uIntensity, uPx; uniform vec3 uSun, uEarth;
      varying float vA; varying float vT;
      void main(){
        float t = fract(aSeed.x + uTime * (0.015 + 0.03 * aSeed.y) * (0.7 + 1.6 * uIntensity));
        vec3 dir = normalize(uEarth - uSun);
        vec3 side = normalize(cross(dir, vec3(0.0,1.0,0.0))); vec3 nrm = normalize(cross(side, dir));
        vec2 o = (aSeed.zw - 0.5);
        vec3 start = uSun + normalize(dir + side*o.x*0.9 + nrm*o.y*0.9) * ${SUN_R.toFixed(1)};
        vec3 ctrl = mix(uSun, uEarth, 0.45) + side * 10.0 + nrm * 4.0;
        // past Earth the stream parts around the magnetosphere
        vec3 end = uEarth + dir * 9.0 + (side * o.x + nrm * o.y) * 7.0 + normalize(side*o.x + nrm*o.y + 1e-4) * 3.2;
        float u = 1.0 - t;
        vec3 p = u*u*start + 2.0*u*t*ctrl + t*t*end + (side*o.x + nrm*o.y) * 6.0 * sin(3.14159*t) * (1.0 - t);
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        float isOn = step(aSeed.y, uIntensity);
        vA = isOn * smoothstep(0.0, 0.05, t) * smoothstep(1.0, 0.9, t);
        vT = t;
        gl_PointSize = clamp((1.0 + 2.0 * aSeed.w) * uPx * (40.0 / -mv.z), 0.0, 6.0 * uPx);
        gl_Position = projectionMatrix * mv; }`,
    fragmentShader: /* glsl */ `varying float vA; varying float vT; uniform float uIntensity;
      void main(){ float d = length(gl_PointCoord - 0.5); if (d > 0.5 || vA < 0.01) discard;
        float k = smoothstep(0.5, 0.0, d);
        vec3 col = mix(vec3(1.0, 0.72, 0.42), vec3(0.75, 0.86, 1.0), smoothstep(0.15, 0.9, vT));
        float b = 0.55 + 1.6 * uIntensity * uIntensity;
        gl_FragColor = vec4(col * k * vA * b, k * vA); }`,
  });
  const p = new Points(g, m);
  p.frustumCulled = false;
  return p;
}

// a coronal mass ejection: a faint shell that leaves the Sun and sweeps past Earth
function cmeMesh() {
  const m = new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending,
    uniforms: { uAlpha: { value: 0 } },
    vertexShader: /* glsl */ `varying vec3 vN; varying vec3 vW; void main(){ vN = normalize((modelMatrix*vec4(normal,0.0)).xyz);
      vW = (modelMatrix*vec4(position,1.0)).xyz; gl_Position = projectionMatrix*viewMatrix*vec4(vW,1.0); }`,
    fragmentShader: /* glsl */ `uniform float uAlpha; varying vec3 vN; varying vec3 vW;
      void main(){ vec3 v = normalize(cameraPosition - vW); float f = pow(1.0 - abs(dot(vN, v)), 3.0);
        vec3 col = vec3(1.0, 0.75, 0.5) * f * uAlpha; gl_FragColor = vec4(col, f * uAlpha); }`,
  });
  return new Mesh(new SphereGeometry(1, 48, 24), m);
}

function flashMesh() {
  const m = new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending, uniforms: { uAlpha: { value: 0 } },
    vertexShader: /* glsl */ `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0); }`,
    fragmentShader: /* glsl */ `uniform float uAlpha; varying vec2 vUv;
      void main(){ vec2 q = vUv*2.0-1.0; float d = length(q); float a = atan(q.y, q.x);
        float g = exp(-d*7.0) + 0.25*exp(-d*2.5)*(0.6+0.4*cos(a*6.0));
        gl_FragColor = vec4(vec3(1.0, 0.92, 0.8)*g*uAlpha, g*uAlpha); }`,
  });
  return new Mesh(new PlaneGeometry(14, 14), m);
}

function starfield(tex) {
  tex.colorSpace = SRGBColorSpace;
  const m = new MeshBasicMaterial({ map: tex, side: BackSide, color: new Color(0.55, 0.55, 0.6), depthWrite: false });
  const s = new Mesh(new SphereGeometry(900, 48, 24), m);
  return s;
}

export function webglAvailable() {
  try {
    const c = document.createElement("canvas");
    return !!(window.WebGLRenderingContext && (c.getContext("webgl2") || c.getContext("webgl")));
  } catch { return false; }
}

function loadTextures(base) {
  const L = new TextureLoader();
  const get = (f) => new Promise((ok, bad) => L.load(base + f, ok, undefined, bad));
  return Promise.all(["sun.jpg", "earth_day.jpg", "earth_spec.jpg", "earth_normal.jpg", "earth_clouds.jpg", "stars.jpg"].map(get))
    .then(([sun, day, spec, normal, clouds, stars]) => {
      sun.colorSpace = SRGBColorSpace; day.colorSpace = SRGBColorSpace;
      for (const t of [spec, normal, clouds]) t.colorSpace = LinearSRGBColorSpace;
      for (const t of [sun, day, spec, normal, clouds]) t.anisotropy = 4;
      return { sun, day, spec, normal, clouds, stars };
    });
}

// camera shots, one per chapter; the page scroll moves between them.
// `at` is what the shot is about, placed at screen fraction (fx, fy) so it
// sits beside the text column (desktop) or above it (phone).
const SHOTS = {
  intro:   { pos: [6, 4, 30], at: [0, 0, 0], fov: 42, fx: 0.7 },
  sun:     { pos: [-16, 9, 40], at: [0, 0, 0], fov: 40, fx: 0.72 },
  storm:   { pos: [20, 49, 179], at: [42, -2, 16], fov: 40, fx: 0.72 },
  earth:   { pos: [74.6, 0.6, 36.0], at: [78, -4, 30], fov: 34, fx: 0.7 },
  week:    { pos: [62, 10, 60], at: [78, -4, 30], fov: 36, fx: 0.86 },
  replay:  { pos: [68, 4, 44], at: [78, -4, 30], fov: 36, fx: 0.83 },
  results: { pos: [24, 40, 150], at: [42, -2, 16], fov: 40, fx: 0.62 },
};
const PORTRAIT = {
  intro:   { pos: [4, 6, 54], at: [0, 0, 0], fov: 60, fy: 0.2 },
  sun:     { pos: [-18, 12, 50], at: [0, 0, 0], fov: 58, fy: 0.28 },
  storm:   { pos: [30, 34, 120], at: [42, -2, 16], fov: 58, fy: 0.3 },
  earth:   { pos: [75.4, -1.0, 40.0], at: [78, -4, 30], fov: 52, fy: 0.17 },
  week:    { pos: [60, 12, 62], at: [72, -3, 28], fov: 58, fy: 0.3 },
  replay:  { pos: [50, 10, 56], at: [70, -4, 28], fov: 58, fy: 0.3 },
  results: { pos: [30, 46, 130], at: [40, -2, 14], fov: 54, fy: 0.3 },
};
const UP = new Vector3(0, 1, 0);
function frame(sh, aspect) {
  const pos = new Vector3(...sh.pos), at = new Vector3(...sh.at);
  const dir = at.clone().sub(pos), d = dir.length();
  dir.normalize();
  const right = new Vector3().crossVectors(dir, UP).normalize();
  const up = new Vector3().crossVectors(right, dir).normalize();
  const tanV = Math.tan((sh.fov * Math.PI) / 360);
  const look = at.clone()
    .sub(right.multiplyScalar(((sh.fx ?? 0.5) - 0.5) * 2 * d * tanV * aspect))
    .add(up.multiplyScalar(((sh.fy ?? 0.5) - 0.5) * 2 * d * tanV));
  return { pos, look, fov: sh.fov };
}

export async function createScene(canvas, { texBase = "assets/tex/", onReady } = {}) {
  const small = Math.min(window.innerWidth, window.innerHeight) < 700;
  const px = Math.min(window.devicePixelRatio || 1, small ? 1.5 : 1.75);
  const renderer = new WebGLRenderer({ canvas, antialias: !small, powerPreference: "high-performance" });
  renderer.setPixelRatio(px);
  renderer.setClearColor(0x030407, 1);
  renderer.outputColorSpace = SRGBColorSpace;

  const tx = await loadTextures(texBase);
  const scene = new Scene();
  const camera = new PerspectiveCamera(40, 1, 0.1, 2000);
  const seg = small ? 64 : 128;

  const sun = sunMesh(tx.sun, seg), corona = coronaMesh(), loops = flareLoops();
  const earth = earthMesh(tx, seg), atmo = atmosphereMesh(seg);
  const sunDir = SUN.clone().sub(EARTH).normalize();
  const mag = magnetosphere(sunDir);
  const parts = stream(small ? 5000 : 14000, px);
  const cme = cmeMesh(), flash = flashMesh();
  const toEarth = EARTH.clone().sub(SUN).normalize();
  const flarePos = SUN.clone().add(toEarth.clone().multiplyScalar(SUN_R * 0.9)).add(new Vector3(0, SUN_R * 0.42, 0));
  flash.position.copy(flarePos);
  scene.add(starfield(tx.stars), corona, sun, ...loops.meshes, parts, mag, earth, atmo, cme, flash);
  earth.material.uniforms.uSunDir.value.copy(sunDir);
  atmo.material.uniforms.uSunDir.value.copy(sunDir);
  atmo.material.uniforms.uAxis.value.set(0, 1, 0).applyAxisAngle(new Vector3(0, 0, 1), 0.41 + 0.18).normalize();
  earth.material.uniforms.uAxis.value.copy(atmo.material.uniforms.uAxis.value);

  const state = { intensity: 0.15, aurora: 0.1, activity: 0.2, urgency: 0 };
  const target = { ...state };
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let anchors = []; // [{y, shot}]
  const cur = { pos: new Vector3(), look: new Vector3(), fov: 40 };
  let ptr = { x: 0, y: 0 };
  window.addEventListener("pointermove", (e) => { ptr = { x: e.clientX / innerWidth - 0.5, y: e.clientY / innerHeight - 0.5 }; }, { passive: true });

  function resize() {
    renderer.setSize(innerWidth, innerHeight, false);
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
  }
  addEventListener("resize", resize);
  resize();

  const ease = (u) => u * u * (3 - 2 * u);
  function shotAt(y) {
    const set = camera.aspect < 0.9 ? PORTRAIT : SHOTS;
    const asp = camera.aspect;
    if (!anchors.length) return frame(set.intro, asp);
    let i = 0;
    while (i < anchors.length - 1 && y > anchors[i + 1].y) i++;
    const a = anchors[i], b = anchors[Math.min(i + 1, anchors.length - 1)];
    const u = b.y === a.y ? 0 : ease(MathUtils.clamp((y - a.y) / (b.y - a.y), 0, 1));
    const A = frame(set[a.shot], asp), B = frame(set[b.shot], asp);
    return { pos: A.pos.lerp(B.pos, u), look: A.look.lerp(B.look, u), fov: A.fov + (B.fov - A.fov) * u };
  }

  // a small second view of the Sun-to-Earth line, copied into a 2D canvas on the page
  // (used beside the 2017 replay, so the Sun can be watched without scrolling back up)
  const insetCam = new PerspectiveCamera(22, 2.6, 0.1, 2000);
  {
    const mid = SUN.clone().add(EARTH).multiplyScalar(0.5);
    const along = EARTH.clone().sub(SUN); along.y = 0; along.normalize();
    const side = new Vector3(-along.z, 0, along.x);
    insetCam.position.copy(mid).add(side.multiplyScalar(140)).add(new Vector3(0, 18, 0));
    insetCam.lookAt(mid.clone().add(new Vector3(0, -1, 0)));
  }
  let inset = null; // { canvas, ctx, on }
  function renderInset() {
    const el = inset.canvas, r = el.getBoundingClientRect();
    if (r.width < 2 || r.bottom < 0 || r.top > innerHeight) return;
    const pr = renderer.getPixelRatio();
    const w = Math.round(r.width), h = Math.round(r.height);
    const bw = Math.round(w * pr), bh = Math.round(h * pr);
    if (el.width !== bw || el.height !== bh) { el.width = bw; el.height = bh; }
    insetCam.aspect = w / h; insetCam.updateProjectionMatrix();
    corona.quaternion.copy(insetCam.quaternion);
    flash.quaternion.copy(insetCam.quaternion);
    renderer.setScissorTest(true);
    renderer.setViewport(0, 0, w, h); renderer.setScissor(0, 0, w, h);
    renderer.render(scene, insetCam);
    inset.ctx.drawImage(canvas, 0, canvas.height - bh, bw, bh, 0, 0, bw, bh);
    renderer.setScissorTest(false);
    renderer.setViewport(0, 0, innerWidth, innerHeight);
    corona.quaternion.copy(camera.quaternion);
    flash.quaternion.copy(camera.quaternion);
  }

  let t = 0, prev = performance.now(), running = true, first = true;
  document.addEventListener("visibilitychange", () => { running = !document.hidden; prev = performance.now(); });
  function tick() {
    requestAnimationFrame(tick);
    if (!running) return;
    const now = performance.now(), dt = Math.min((now - prev) / 1000, 0.05);
    prev = now;
    t += dt * (reduced ? 0.2 : 1);
    const k = 1 - Math.exp(-dt * 2.2);
    for (const key in state) state[key] += (target[key] - state[key]) * k;

    const s = shotAt(scrollY + innerHeight * 0.5);
    const kc = first ? 1 : 1 - Math.exp(-dt * 5);
    first = false;
    cur.pos.lerp(s.pos, kc); cur.look.lerp(s.look, kc); cur.fov += (s.fov - cur.fov) * kc;
    const drift = reduced ? 0 : 1;
    camera.position.set(cur.pos.x + ptr.x * 0.8 * drift, cur.pos.y - ptr.y * 0.5 * drift, cur.pos.z);
    camera.fov = cur.fov; camera.updateProjectionMatrix();
    camera.lookAt(cur.look);

    sun.material.uniforms.uTime.value = t;
    sun.material.uniforms.uActivity.value = state.activity;
    sun.rotation.y = t * 0.004;
    corona.material.uniforms.uTime.value = t;
    corona.material.uniforms.uActivity.value = state.activity;
    corona.quaternion.copy(camera.quaternion);
    loops.mat.uniforms.uTime.value = t;
    loops.mat.uniforms.uActivity.value = state.activity;
    earth.material.uniforms.uTime.value = t;
    earth.rotation.y = t * 0.012;
    atmo.material.uniforms.uTime.value = t;
    atmo.material.uniforms.uAurora.value = state.aurora;
    earth.material.uniforms.uAurora.value = state.aurora;
    mag.material.opacity = 0.035 + 0.05 * state.intensity + 0.22 * state.urgency;
    // urgent state: repeated flares and a CME crossing every 9 seconds
    const ph = (t % 9) / 9;
    flash.quaternion.copy(camera.quaternion);
    flash.material.uniforms.uAlpha.value = state.urgency * (Math.exp(-ph * 14) * 1.6 + 0.12) + state.activity * 0.06;
    const dist = SUN_R + ph * (EARTH.distanceTo(SUN) + 20);
    cme.position.copy(SUN).add(toEarth.clone().multiplyScalar(dist));
    cme.scale.setScalar(4 + ph * 26);
    cme.material.uniforms.uAlpha.value = state.urgency * 0.55 * Math.sin(Math.PI * Math.min(1, ph * 1.05));
    parts.material.uniforms.uTime.value += dt * (0.8 + 1.4 * state.intensity) * (reduced ? 0.2 : 1);
    parts.material.uniforms.uIntensity.value = state.intensity;
    if (inset?.on) renderInset();
    renderer.render(scene, camera);
  }
  tick();
  onReady?.();

  return {
    setAnchors(a) { anchors = a; },
    // show the small Sun-to-Earth view in `el` (a 2D canvas) while `on` is true
    inset(el, on) {
      if (!inset || inset.canvas !== el) inset = { canvas: el, ctx: el.getContext("2d"), on: false };
      inset.on = on;
    },
    // level: 0 calm, 1 storm possible, 2 storm warning, 3 storm under way
    set({ level = 0, risk = 0, flare = 0 }) {
      const r = Math.max(0, Math.min(risk, 2));
      const L = [
        { intensity: 0.14 + 0.08 * r, activity: 0.12, aurora: 0.08, urgency: 0 },
        { intensity: 0.3 + 0.15 * r, activity: 0.55, aurora: 0.4, urgency: 0.12 },
        { intensity: 0.62 + 0.12 * Math.min(r - 1, 1), activity: 0.9, aurora: 0.95, urgency: 0.75 },
        { intensity: 1.0, activity: 1.0, aurora: 1.35, urgency: 1.0 },
      ][Math.max(0, Math.min(3, level))];
      Object.assign(target, L);
      target.activity = Math.min(1, Math.max(target.activity, flare));
    },
  };
}
