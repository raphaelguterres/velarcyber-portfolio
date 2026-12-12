const outline = '#172034';
const red = '#ec4149';
const redShadow = '#a3223a';
const blue = '#25579c';
const blueShadow = '#203e73';

function leg({ ctx, shape }, x, swing, far) {
  ctx.save();
  ctx.translate(x, -13);
  ctx.rotate(swing);
  shape('M-2.6 0 Q0 -1.5 2.4 0 L2 7 Q1.5 8.5 -2 8 L-2.8 4 Z',
    far ? blueShadow : blue, outline, .85);
  shape('M-2.3 6 Q0 7 2.2 5.9 L2.5 9.6 Q6 10 6.6 12 Q5.8 13.2 -2.8 12.8 L-3.1 11.2 Z',
    far ? redShadow : red, outline, .85);
  ctx.restore();
}

function arm({ ctx, shape }, x, swing, reaching, far) {
  ctx.save();
  ctx.translate(x, -28);
  ctx.rotate(swing);
  shape('M-1.9 -.4 Q.4 -1.9 2.1 0 L2.8 4.2 L.8 7.3 L-2.2 6 Z',
    far ? blueShadow : blue, outline, .85);
  if (reaching) {
    shape('M-2.1 4.8 Q.1 5.5 2.7 3.9 L4.5 4.7 L7.2 3.5 Q8.8 2.5 9.6 3.7 L10.4 5 Q10.8 6.4 8.8 7.1 L4.1 8.6 Q1.8 9.1 -.8 8.3 Z',
      far ? redShadow : red, outline, .85);
  } else {
    shape('M-2.1 4.8 Q.1 5.5 2.7 3.9 L2 8.2 Q3.5 9.4 1.9 11.6 Q1 12.9 -.7 12.3 L-2.1 10.7 Q-3 9.8 -2.3 7.8 Z',
      far ? redShadow : red, outline, .85);
  }
  ctx.restore();
}

function mask({ shape, line }) {
  shape('M-8.4 -39.1 C-8.7 -44.3 -4.1 -47.5 2.1 -47.1 C8.4 -47.2 11.8 -43.8 11.7 -38.9 C11.7 -35.5 10.1 -31.3 7 -29.9 Q4.1 -28.5 .4 -30.1 C-4.8 -31.8 -7.6 -34.7 -8.4 -39.1 Z',
    red, outline, 1.25);
  shape('M-7.7 -41.2 Q-7 -35.7 -.8 -32.6 Q3.8 -30.5 8.3 -31.4 Q4.7 -27.6 -.4 -30.8 Q-8.3 -33.9 -7.7 -41.2 Z',
    redShadow);
  // Web spokes meet just above the nose, offset towards the far lens.
  line('M5.6 -36.8 Q3.9 -42.3 1.1 -46.7 M5.6 -36.8 Q6.5 -42 7.7 -45.3 M5.6 -36.8 Q.8 -40.8 -6.5 -43.1 M5.6 -36.8 Q-.2 -35.2 -6.4 -34.9 M5.6 -36.8 Q4.7 -33.9 6 -30.5 M5.6 -36.8 L10.4 -33.9',
    '#91293a', .67);
  line('M-6.3 -43 Q-3.8 -42.8 -1 -44.8 Q2.1 -43.3 4.3 -45.3 Q6.1 -43.5 8.3 -44 M-7.7 -39.7 Q-4.3 -39.6 -2.3 -41.6 Q.5 -40.1 3.3 -42 Q5.4 -40.6 7.2 -42 Q9.5 -40.2 11 -41.8 M-.3 -31.7 Q1.8 -32.1 3.1 -33.5 Q5.5 -32.2 7.5 -33.4 Q9.3 -32.9 10.2 -34',
    '#982a3c', .65);
  shape('M-6.2 -41 C-3.7 -39.5 -.6 -38.5 3.6 -37.8 Q2.6 -33.6 -.7 -33.9 Q-4.7 -34.5 -6.2 -41 Z',
    '#fbf8ed', outline, 1.25);
  shape('M7 -37.7 Q9.5 -39.1 11.2 -41 Q11.5 -36.7 9.3 -34.7 Q7.7 -33.8 7 -37.7 Z',
    '#fbf8ed', outline, 1.05);
}

export function drawSpiderMan(ink, { seated, stride = 0, greeting }) {
  const { shape, line, oval } = ink;
  if (seated) {
    shape('M-4.5 -15 L4.4 -15 L9.1 -12.8 Q10.8 -11.9 10.1 -8.7 L9 -4.6 L5.3 -5.3 L5.4 -9 L-.5 -9 Q-5.8 -9 -4.5 -15 Z',
      blue, outline, .9);
    shape('M5.4 -6.6 L9.7 -6.1 L9.7 -4 Q13 -3.7 13.7 -2 Q12.2 -.7 5 -1.7 Z', red, outline, .9);
  } else {
    leg(ink, 3.3, -.16 - stride * .48, true);
    leg(ink, -2.8, .10 + stride * .48, false);
  }

  const reaching = seated || greeting;
  arm(ink, 5.6, reaching ? -.64 : -.14 + stride * .42, reaching, true);
  shape('M-7 -26.9 Q-6.4 -29.6 -2.9 -30 L3.7 -30 Q7.2 -29 7.8 -26.1 L6.3 -21.6 L4.7 -16.7 L5.2 -13 Q1.1 -11.4 -4.8 -13.5 L-4.8 -18.6 L-7.1 -23.4 Z',
    blue, outline, 1.05);
  shape('M-6.8 -26.7 Q-6.4 -29.4 -2.6 -29.6 L3.7 -29.6 Q6.7 -29.3 7.4 -26.4 L6.6 -23.4 L5.4 -24.4 L4.1 -19.5 L3.5 -16.8 L.8 -16.6 L-.6 -20.2 L-3.9 -23.7 L-5.9 -22.8 Z',
    red);
  shape('M-4.7 -16.5 Q.7 -15.8 4.8 -17.4 L4.9 -15.4 Q.4 -13.8 -4.7 -14.6 Z', red);
  // Keep the chest spider compact so the four pairs of legs read at map scale.
  line('M1.7 -24.8 L-.7 -26.3 L-1 -27.2 M2 -24.5 L-.6 -25 L-2.2 -26 M2 -23.9 L-.4 -23.2 L-1.5 -21.6 M2 -23.4 L.5 -22 L.3 -20.8 M2.6 -24.8 L4.4 -26.3 L4.6 -27.4 M2.7 -24.5 L5 -25 L5.6 -26.4 M2.8 -24 L4.8 -23.3 L5.4 -21.9 M2.8 -23.6 L4.1 -22.1 L4.2 -21',
    outline, .69);
  oval(2.25, -24, .9, 1.8, outline);
  arm(ink, -6.3, seated ? -.63 : greeting ? -.08 : .14 - stride * .42, seated, false);
  mask(ink);
}
