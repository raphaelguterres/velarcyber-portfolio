(() => {
  "use strict";
  const holder = document.querySelector(".velar-3d");
  const canvas = document.getElementById("velar-3d-canvas");
  if (!holder || !canvas) return;
  const prefersReducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (prefersReducedMotion || !window.THREE || !window.WebGLRenderingContext) return;

  try {
    const THREE = window.THREE;
    const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power" });
    renderer.setClearColor(0x000000, 0);
    renderer.outputEncoding = THREE.sRGBEncoding;
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
    camera.position.set(0, 0, 16);
    const group = new THREE.Group();
    scene.add(group);

    // Traçados normalizados da marca VELAR aprovada; duas peças extrudadas em profundidade.
    // Coordenadas obtidas do SVG do símbolo usado no site.
    const marks = [
      [[673,56],[584,56],[497,213],[450,310],[451,321],[486,385]],
      [[300,56],[430,285],[472,206],[389,56]]
    ];
    const shapeMaterials = [
      new THREE.MeshStandardMaterial({ color:0xeeeeeb, metalness:0.33, roughness:0.48, side:THREE.DoubleSide }),
      new THREE.MeshStandardMaterial({ color:0x696969, metalness:0.48, roughness:0.5 })
    ];
    marks.forEach(points => {
      const shape = new THREE.Shape();
      points.forEach(([x,y], i) => {
        const px = (x - 486.5) / 65;
        const py = (218 - y) / 65;
        if (!i) shape.moveTo(px, py);
        else shape.lineTo(px, py);
      });
      shape.closePath();
      const geometry = new THREE.ExtrudeGeometry(shape, {
        depth: 0.65, bevelEnabled: true, bevelThickness: 0.06, bevelSize: 0.045, bevelSegments: 2, curveSegments: 1, steps: 1
      });
      geometry.computeVertexNormals();
      const mesh = new THREE.Mesh(geometry, shapeMaterials);
      mesh.position.z = -0.325;
      group.add(mesh);
    });

    scene.add(new THREE.AmbientLight(0xffffff, 0.72));
    const key = new THREE.DirectionalLight(0xffffff, 2.1);
    key.position.set(-4, 6, 8); scene.add(key);
    const fill = new THREE.DirectionalLight(0xb6b6b6, 1.1);
    fill.position.set(5, -3, 4); scene.add(fill);
    const rim = new THREE.DirectionalLight(0xf6f6f6, 1.2);
    rim.position.set(2, 5, -5); scene.add(rim);

    function resize() {
      const width = Math.max(1, holder.clientWidth);
      const height = Math.max(1, holder.clientHeight);
      const pixelRatioLimit = matchMedia("(max-width: 720px)").matches ? 1.35 : 1.7;
      const pixelRatio = Math.min(window.devicePixelRatio || 1, pixelRatioLimit);
      if (renderer.getPixelRatio() !== pixelRatio) renderer.setPixelRatio(pixelRatio);
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    }
    resize();
    const resizeObserver = "ResizeObserver" in window ? new ResizeObserver(resize) : null;
    resizeObserver?.observe(holder);
    window.addEventListener("resize", resize, {passive:true});

    group.rotation.y = -0.32;
    group.rotation.x = -0.10;
    renderer.render(scene, camera);
    holder.classList.add("is-3d-ready");
    canvas.addEventListener("webglcontextlost", () => holder.classList.remove("is-3d-ready"));

    // Aproximadamente 32 segundos por volta, rotação suave sem mudanças bruscas.
    let requestId = 0;
    let lastTime = 0;
    let visible = true;
    function tick(t) {
      requestId = requestAnimationFrame(tick);
      if (document.hidden || !visible) { lastTime = t; return; }
      if (lastTime) group.rotation.y += Math.min((t-lastTime)/1000, .08) * (Math.PI*2/32);
      lastTime = t;
      renderer.render(scene, camera);
    }
    const intersection = "IntersectionObserver" in window
      ? new IntersectionObserver(entries => { visible = entries[0]?.isIntersecting ?? true; }, {threshold:0.01})
      : null;
    intersection?.observe(holder);
    requestId = requestAnimationFrame(tick);
    window.addEventListener("pagehide", () => {
      cancelAnimationFrame(requestId);
      intersection?.disconnect();
      resizeObserver?.disconnect();
      renderer.dispose();
      group.traverse(obj => { if (obj.geometry) obj.geometry.dispose(); });
      shapeMaterials.forEach(material => material.dispose());
    }, {once:true});
  } catch (error) {
    // O SVG original permanece visível quando WebGL não está disponível.
    console.warn("VELAR 3D indisponível; utilizando marca estática.", error);
  }
})();