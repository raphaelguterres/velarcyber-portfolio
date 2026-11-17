(() => {
  "use strict";
  const holder = document.querySelector(".velar-3d");
  const canvas = document.getElementById("velar-3d-canvas");
  if (!holder || !canvas || !window.THREE) return;

  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const T = window.THREE;
  let renderer;
  try {
    renderer = new T.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" });
  } catch {
    return;
  }

  const scene = new T.Scene();
  const camera = new T.OrthographicCamera(-1.4, 1.4, 1.4, -1.4, 0.1, 10);
  camera.position.z = 5;
  const tilt = new T.Group();
  const globe = new T.Group();
  tilt.position.x = -1.23;
  tilt.rotation.z = -0.18;
  tilt.add(globe);
  scene.add(tilt);

  function point(lat, lon, radius = 1) {
    const phi = T.MathUtils.degToRad(lat);
    const theta = T.MathUtils.degToRad(lon);
    return new T.Vector3(radius * Math.cos(phi) * Math.sin(theta), radius * Math.sin(phi), radius * Math.cos(phi) * Math.cos(theta));
  }

  function line(points, material) {
    const mesh = new T.Line(new T.BufferGeometry().setFromPoints(points), material);
    globe.add(mesh);
    return mesh;
  }

  globe.add(new T.Mesh(
    new T.SphereGeometry(0.997, 48, 32),
    new T.MeshPhongMaterial({color: 0x25262a, emissive: 0x08090b, specular: 0x31353d, shininess: 24})
  ));
  scene.add(new T.AmbientLight(0xffffff, 0.65));
  const key = new T.DirectionalLight(0xe1e8f7, 1.1);
  key.position.set(-3, 4, 5);
  scene.add(key);
  const grid = new T.LineBasicMaterial({color: 0x424650});
  for (let lat = -60; lat <= 60; lat += 30) {
    line(Array.from({length: 73}, (_, i) => point(lat, i * 5, 1.002)), grid);
  }
  for (let lon = -180; lon < 180; lon += 45) {
    line(Array.from({length: 37}, (_, i) => point(-90 + i * 5, lon, 1.002)), grid);
  }
  const rim = new T.LineLoop(
    new T.BufferGeometry().setFromPoints(Array.from({length: 96}, (_, i) => {
      const angle = i * Math.PI / 48;
      return new T.Vector3(Math.cos(angle), Math.sin(angle), 0);
    })),
    new T.LineBasicMaterial({color: 0x989eaa})
  );
  rim.position.x = tilt.position.x;
  scene.add(rim);

  // Simplified geographic outlines for the decorative globe.
  const land = [
    [[71,-166],[70,-140],[60,-130],[55,-130],[47,-124],[32,-117],[23,-108],[16,-94],[10,-85],[19,-87],[30,-89],[27,-81],[43,-67],[49,-58],[58,-62],[69,-78],[74,-100],[70,-121],[73,-145]],
    [[12,-80],[10,-64],[4,-51],[-6,-35],[-20,-40],[-32,-52],[-55,-68],[-46,-75],[-22,-70],[-5,-81]],
    [[60,-46],[66,-54],[80,-64],[83,-35],[77,-18],[67,-24]],
    [[36,-9],[44,-9],[48,-5],[54,8],[62,6],[70,20],[68,42],[73,70],[76,103],[72,132],[65,176],[55,160],[47,143],[39,125],[29,121],[20,108],[7,104],[14,98],[24,90],[8,77],[24,67],[25,56],[13,46],[27,35],[36,28],[41,19],[38,15],[45,12],[43,4]],
    [[35,-6],[36,12],[31,32],[12,44],[10,51],[-5,40],[-23,35],[-35,19],[-28,14],[-12,13],[3,9],[5,-1],[5,-12],[16,-17],[27,-12]],
    [[-13,129],[-12,141],[-19,147],[-28,153],[-39,146],[-34,124],[-35,116],[-24,113],[-16,122]]
  ];
  const coast = new T.LineBasicMaterial({color: 0xc0c5cd});
  for (const outline of land) {
    const points = [];
    outline.forEach(([lat, lon], i) => {
      const [nextLat, nextLon] = outline[(i + 1) % outline.length];
      const steps = Math.ceil(Math.max(Math.abs(nextLat - lat), Math.abs(nextLon - lon)) / 3);
      for (let step = 0; step < steps; step++) {
        const t = step / steps;
        points.push(point(T.MathUtils.lerp(lat, nextLat, t), T.MathUtils.lerp(lon, nextLon, t), 1.006));
      }
    });
    points.push(points[0]);
    line(points, coast);
  }

  const routes = [
    [[40,-74],[51,0]], [[-23,-46],[40,-74]], [[51,0],[-23,-46]],
    [[52,13],[35,139]], [[1,104],[-34,151]], [[-26,28],[25,55]]
  ];
  const faint = new T.LineBasicMaterial({color: 0xc67c6d, transparent: true, opacity: 0.60});
  const streak = new T.LineBasicMaterial({color: 0xff9b87});
  const marker = new T.MeshBasicMaterial({color: 0xffc5b9});
  const dot = new T.SphereGeometry(0.026, 10, 8);
  const flights = routes.map(([from, to]) => {
    const start = point(...from);
    const end = point(...to);
    const arc = t => start.clone().lerp(end, t).normalize().multiplyScalar(1.012 + Math.sin(Math.PI * t) * 0.21);
    line(Array.from({length: 49}, (_, i) => arc(i / 48)), faint);
    const tail = line(Array.from({length: 11}, () => arc(0)), streak);
    tail.frustumCulled = false;
    const head = new T.Mesh(dot, marker);
    globe.add(head);
    return {arc, tail, head};
  });

  const brand = new T.Group();
  brand.position.set(1.20, 0, 0);
  scene.add(brand);
  const brandMaterials = [
    new T.MeshBasicMaterial({color: 0xeeeeeb}),
    new T.MeshBasicMaterial({color: 0x818892})
  ];
  const marks = [
    [[673,56],[584,56],[497,213],[450,310],[451,321],[486,385]],
    [[300,56],[430,285],[472,206],[389,56]]
  ];
  for (const outline of marks) {
    const shape = new T.Shape(outline.map(([x, y]) => new T.Vector2((x - 486.5) / 166, (220.5 - y) / 166)));
    shape.closePath();
    const mesh = new T.Mesh(new T.ExtrudeGeometry(shape, {
      depth: 0.18, bevelEnabled: false, steps: 1
    }), brandMaterials);
    mesh.position.z = -0.09;
    brand.add(mesh);
  }

  let elapsed = 0;
  function draw() {
    globe.rotation.y = 0.33 + elapsed * 0.095;
    globe.rotation.x = 0.18;
    brand.rotation.y = -0.12 + 0.48 * Math.sin(elapsed * Math.PI / 10);
    brand.rotation.x = -0.12;
    flights.forEach(({arc, tail, head}, i) => {
      const progress = (elapsed / (3.1 + i * 0.27) + i * 0.23) % 1;
      const positions = tail.geometry.attributes.position;
      for (let j = 0; j < positions.count; j++) {
        const p = arc(Math.max(0, progress - (1 - j / (positions.count - 1)) * 0.18));
        positions.setXYZ(j, p.x, p.y, p.z);
      }
      positions.needsUpdate = true;
      head.position.copy(arc(progress));
    });
    renderer.render(scene, camera);
  }

  function resize() {
    const width = Math.max(1, holder.clientWidth);
    const height = Math.max(1, holder.clientHeight);
    const radius = Math.max(1.28, 2.62 * height / width);
    camera.left = -radius * width / height;
    camera.right = -camera.left;
    camera.top = radius;
    camera.bottom = -radius;
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    renderer.setSize(width, height, false);
    draw();
  }

  let frame = 0;
  let last = 0;
  let visible = true;
  let contextAvailable = true;
  function update() {
    cancelAnimationFrame(frame);
    last = 0;
    if (contextAvailable && !motion.matches && visible && !document.hidden) frame = requestAnimationFrame(tick);
  }
  function tick(now) {
    if (last) elapsed += Math.min((now - last) / 1000, 0.05);
    last = now;
    draw();
    frame = requestAnimationFrame(tick);
  }

  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(holder);
  const intersection = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    update();
  });
  intersection.observe(holder);
  document.addEventListener("visibilitychange", update);
  motion.addEventListener("change", update);
  canvas.addEventListener("webglcontextlost", event => {
    event.preventDefault();
    contextAvailable = false;
    holder.classList.remove("is-3d-ready");
    cancelAnimationFrame(frame);
  });
  canvas.addEventListener("webglcontextrestored", () => {
    contextAvailable = true;
    resize();
    holder.classList.add("is-3d-ready");
    update();
  });
  resize();
  holder.classList.add("is-3d-ready");
  update();
})();
