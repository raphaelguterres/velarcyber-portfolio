const inkBlue = '#102850';
const cobalt = '#246cdc';
const peach = '#ffd39a';

function drawLeg({ ctx, shape, oval, line }, seated, stride, near) {
  ctx.save();
  ctx.translate(near ? -3.2 : 2.6, near ? -14 : -15.5);
  const swing = seated ? 0 : (near ? 1 : -1) * stride * .48;
  ctx.rotate(swing);
  const leg = seated ? 'M0 0 Q2 2 6 2.5 L5.5 9' : 'M0 0 Q-.8 4 -.5 9';
  line(leg, inkBlue, 4);
  line(leg, near ? cobalt : '#214fa3', 2.6);
  ctx.translate(seated ? 5.5 : -.5, 9);
  ctx.rotate(-swing * .75);
  // The white band curves over the shoe and ends above its low rubber sole.
  shape('M-3 .8 Q-2.5 -1.8 .4 -1.7 Q4.7 -1.9 7.8 1.1 Q10.5 3.5 8.5 4.5 Q3.6 6 -3.8 4.7 Q-4.5 3.2 -3 .8Z',
    near ? '#ed3844' : '#bb2b41', inkBlue, 1);
  shape('M.6 -1.7 Q3 -.5 4.2 4.5 L6.9 4.4 Q5.6 .5 3.5 -1.3Z', near ? '#fff5e7' : '#c5d6df');
  line('M-3.5 4.4 Q2.2 5.6 8.6 4.2', '#b5c9db', 1.25);
  oval(-1.1, -.9, 2.8, 1.8, near ? '#edf5fa' : '#bacddd', inkBlue, .7);
  ctx.restore();
}

function drawArm({ ctx, shape, line }, { seated, greeting, stride }, near) {
  ctx.save();
  const offeringHand = greeting && near;
  const shoulderX = offeringHand ? .5 : near ? -3.8 : 3.3;
  ctx.translate(shoulderX, near ? -21 : -22);
  let angle = near ? .2 + stride * .55 : -.3 - stride * .55;
  if (seated) angle = near ? -.93 : -1.17;
  if (offeringHand) angle = -1.54;
  ctx.rotate(angle);
  const arm = 'M0 0 Q-1.8 4.1 .6 7.1';
  line(arm, inkBlue, 3.8);
  line(arm, near ? peach : '#dfa66f', 2.2);
  ctx.translate(.6, 7.4);
  shape('M-2.6 -.7 Q0 -2.1 2.4 -.9 L2.9 1 Q.4 2.3 -2.6 1.1Z', '#c5dce9', inkBlue, .65);
  const glove = offeringHand
    ? 'M-2.1 1 Q-2.4 2.5 -1.2 5.4 Q-.3 7.3 .9 6 L1.6 6.6 Q2.8 6.5 2.5 4.6 L2.1 3.2 Q4.6 4.4 4.7 2.9 Q4.7 2 2.3 1 Q.1 0 -2.1 1Z'
    : 'M-2.1 1 Q-.1 .4 1.9 .8 Q3.7 .2 3.8 2 Q3.8 3.5 2.8 4.2 Q2.3 5.9 .5 5.8 Q-2.1 6.1 -3 4.2 Q-3.8 2.3 -2.1 1Z';
  shape(glove,
    near ? '#f9fbf6' : '#d3e4eb', inkBlue, .9);
  line('M1.5 2.9 Q2.2 2.7 2.6 2', '#8faebe', .7);
  ctx.restore();
}

export function drawSonic(ink, pose) {
  const { shape, oval, line } = ink;
  drawLeg(ink, pose.seated, pose.stride, false);
  drawLeg(ink, pose.seated, pose.stride, true);
  drawArm(ink, pose, false);

  shape('M-5 -23 Q-9 -23 -11 -19 L-7 -19 Q-9 -16.5 -11 -15 Q-7 -14 -4 -16Z', '#1c50a2', inkBlue, 1);
  oval(-.5, -18.5, 6.3, 7.3, cobalt, inkBlue, 1.1);
  oval(1.7, -18.2, 3.4, 5, peach);

  // The staggered quills share one contour so their tips stay sharp at map scale.
  shape('M-7 -42.2 L-8.3 -47.5 Q-4.9 -47.1 -2.2 -44.3 Q.7 -45.2 3.3 -44.4 L7.2 -47 L7.8 -42.2 Q11.7 -39.3 12 -34 L13 -31.5 Q11.2 -25.2 5.7 -24 Q1.6 -22.4 -3.2 -24.3 Q-8.3 -22 -13.4 -23.5 Q-10.3 -25.4 -9.8 -27.4 Q-15.7 -26.5 -18.8 -29 Q-13.8 -30.6 -12.2 -33 Q-17 -33.2 -19.3 -34.6 Q-14.9 -36.2 -12.5 -39 Q-15.3 -39.6 -17.2 -39.4 Q-12.6 -43.1 -7 -42.2Z',
    cobalt, inkBlue, 1.2);
  shape('M-17.1 -34.5 Q-10.1 -34.6 -7 -37 Q-9.1 -33.4 -13 -32.9Z M-16.6 -28.9 Q-10.8 -29.4 -6.7 -32 Q-8.9 -27.9 -12.2 -27.6Z',
    '#184eae');
  shape('M-7 -45.7 L-6.3 -40.9 L-3.4 -43.3Z', peach);
  shape('M4.8 -43.8 L6.5 -45.1 L6.9 -42.6Z', '#efa972');
  line('M-4 -41.1 Q-1.7 -43 1.5 -42.6', '#5699fa', 1.1);

  // A continuous white eye patch, the black button nose and a cream double muzzle.
  shape('M-3.4 -30.6 Q-4.1 -35.6 -1.6 -38.4 Q.9 -40.8 3 -36.1 Q4.6 -34.9 4.9 -35.7 Q6.2 -40.1 8.3 -38.2 Q10.8 -35.7 10.8 -31.3 Q7.8 -28.3 2.3 -29.9Z',
    '#fffdf6', '#173e77', .8);
  oval(2.1, -33.5, 1.12, 2.68, '#12243c');
  oval(8.1, -33.5, .92, 2.4, '#12243c');
  shape('M-4.3 -31 Q-2.1 -33.3 1.8 -31.5 Q5.1 -29.5 7.7 -31.1 Q10.6 -33.4 13.2 -31.9 Q14.8 -30.5 13.2 -28.6 Q13 -26.1 9.5 -24.6 Q3 -22.3 -2 -25.3 Q-5.7 -27.1 -4.3 -31Z',
    peach, inkBlue, .8);
  oval(12.5, -32.1, 2.75, 1.8, '#142236');
  line('M11.7 -32.9 L13 -32.9', '#97b5d1', .6);
  line('M2.6 -27.7 Q4.7 -25.8 7 -27.2', '#784a39', .75);
  drawArm(ink, pose, true);
}
