const steps = [1, 1.25, 1.5, 1.75, 2, 2.25];

export function createCamera(viewport, canvas, { minus, plus, reset, level }, onChange) {
  const markers = new Map();
  let step = 0;
  let x = 0;
  let y = 0;
  let pointer;
  let width = 0;
  let height = 0;

  function draw() {
    if (!viewport.clientWidth || !viewport.clientHeight) return;
    width = viewport.clientWidth;
    height = viewport.clientHeight;
    const zoom = steps[step];
    const limitX = width * (zoom - 1) / 2;
    const limitY = height * (zoom - 1) / 2;
    x = Math.min(limitX, Math.max(-limitX, x));
    y = Math.min(limitY, Math.max(-limitY, y));
    canvas.style.transform = `translate(${x}px, ${y}px) scale(${zoom})`;
    for (const [button, [left, top]] of markers) {
      button.style.left = `calc(${50 + (left - .5) * 100 * zoom}% + ${x}px)`;
      button.style.top = `calc(${50 + (top - .5) * 100 * zoom}% + ${y}px)`;
    }
    viewport.toggleAttribute('data-zoomed', step > 0);
    const percent = `${zoom * 100}%`;
    if (level.value !== percent) level.value = percent;
    minus.disabled = step === 0;
    reset.disabled = step === 0;
    plus.disabled = step === steps.length - 1;
    onChange(zoom);
  }

  function zoomBy(amount) {
    const previous = steps[step];
    step = Math.min(steps.length - 1, Math.max(0, step + amount));
    x *= steps[step] / previous;
    y *= steps[step] / previous;
    draw();
  }

  function resetView() {
    step = 0;
    x = 0;
    y = 0;
    draw();
  }

  function center(button, zoomIn = true) {
    const [left, top] = markers.get(button);
    if (zoomIn) step = Math.max(step, 2);
    x = (.5 - left) * viewport.clientWidth * steps[step];
    y = (.5 - top) * viewport.clientHeight * steps[step];
    draw();
  }

  minus.addEventListener('click', () => zoomBy(-1));
  plus.addEventListener('click', () => zoomBy(1));
  reset.addEventListener('click', resetView);
  viewport.addEventListener('keydown', event => {
    if (event.target !== viewport || event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.key === '+' || event.key === '=') zoomBy(1);
    else if (event.key === '-') zoomBy(-1);
    else if (event.key === 'Home') resetView();
    else if (step && event.key.startsWith('Arrow')) {
      const directions = { ArrowLeft: [45, 0], ArrowRight: [-45, 0], ArrowUp: [0, 45], ArrowDown: [0, -45] };
      const [dx, dy] = directions[event.key];
      x += dx;
      y += dy;
      draw();
    } else return;
    event.preventDefault();
  });
  viewport.addEventListener('pointerdown', event => {
    if (!step || pointer || event.button !== 0 || event.target.closest('button')) return;
    pointer = { id: event.pointerId, x: event.clientX, y: event.clientY };
    viewport.setPointerCapture(event.pointerId);
    viewport.setAttribute('data-dragging', '');
  });
  viewport.addEventListener('pointermove', event => {
    if (pointer?.id !== event.pointerId) return;
    x += event.clientX - pointer.x;
    y += event.clientY - pointer.y;
    pointer.x = event.clientX;
    pointer.y = event.clientY;
    draw();
  });
  viewport.addEventListener('lostpointercapture', event => {
    if (pointer?.id !== event.pointerId) return;
    pointer = null;
    viewport.removeAttribute('data-dragging');
  });
  new ResizeObserver(draw).observe(viewport);

  return {
    register(button, left, top) {
      markers.set(button, [left, top]);
      button.addEventListener('focus', () => {
        if (!step) return;
        const range = viewport.getBoundingClientRect();
        const marker = button.getBoundingClientRect();
        if (marker.left < range.left || marker.right > range.right
          || marker.top < range.top || marker.bottom > range.bottom) center(button, false);
      });
    },
    center,
    point(left, top) {
      return [
        width * (.5 + (left - .5) * steps[step]) + x,
        height * (.5 + (top - .5) * steps[step]) + y,
      ];
    },
    reset: resetView,
    isZoomed: () => step > 0,
  };
}
