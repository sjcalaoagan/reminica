// Original, offline artwork for the live camera preview.
export function makeDemo() {
  const canvas = document.createElement('canvas'); canvas.width = 960; canvas.height = 720;
  const ctx = canvas.getContext('2d');
  const sky = ctx.createLinearGradient(0, 0, 0, 520);
  sky.addColorStop(0, '#168acd'); sky.addColorStop(.55, '#73d5f1'); sky.addColorStop(1, '#e2f8e8');
  ctx.fillStyle = sky; ctx.fillRect(0, 0, 960, 720);

  const sunlight = ctx.createRadialGradient(725, 135, 5, 725, 135, 230);
  sunlight.addColorStop(0, '#fffffff0'); sunlight.addColorStop(.2, '#ffffffa0'); sunlight.addColorStop(1, '#ffffff00');
  ctx.fillStyle = sunlight; ctx.fillRect(0, 0, 960, 500);
  ctx.fillStyle = '#ffffffe0';
  for (const [x, y, scale] of [[145,130,1], [485,85,.65], [855,230,.75]]) {
    ctx.beginPath(); ctx.ellipse(x,y,90*scale,18*scale,0,0,Math.PI*2);
    ctx.ellipse(x-30*scale,y-11*scale,43*scale,25*scale,0,0,Math.PI*2);
    ctx.ellipse(x+25*scale,y-20*scale,46*scale,32*scale,0,0,Math.PI*2); ctx.fill();
  }
  ctx.fillStyle = '#73b8b5'; ctx.beginPath(); ctx.moveTo(0,420);
  ctx.bezierCurveTo(130,200,210,330,340,285); ctx.bezierCurveTo(480,190,570,350,710,290);
  ctx.bezierCurveTo(820,220,880,270,960,330); ctx.lineTo(960,520); ctx.lineTo(0,520); ctx.fill();
  const hills = ctx.createLinearGradient(0, 320, 0, 580); hills.addColorStop(0, '#b5db72'); hills.addColorStop(1, '#379b61');
  ctx.fillStyle = hills; ctx.beginPath(); ctx.moveTo(0,400);
  ctx.bezierCurveTo(180,295,255,355,430,415); ctx.bezierCurveTo(650,500,745,310,960,355);
  ctx.lineTo(960,580); ctx.lineTo(0,580); ctx.fill();

  const water = ctx.createLinearGradient(0, 435, 0, 720);
  water.addColorStop(0, '#a3e2db'); water.addColorStop(.4, '#51c7d6'); water.addColorStop(1, '#158db7');
  ctx.fillStyle = water; ctx.beginPath(); ctx.moveTo(0,500);
  ctx.bezierCurveTo(220,425,440,445,960,465); ctx.lineTo(960,720); ctx.lineTo(0,720); ctx.fill();
  for (let i = 0; i < 65; i++) {
    const y = 465 + i * 4;
    ctx.fillStyle = `rgba(238,255,240,${.12 + Math.sin(i) * .06})`;
    ctx.fillRect(600 + Math.sin(i*9)*(i*3+35), y, 25 + i*2, 1.5);
  }
  const bank = ctx.createLinearGradient(0, 480, 0, 720); bank.addColorStop(0, '#b2d946'); bank.addColorStop(1, '#3e9946');
  ctx.fillStyle = bank; ctx.beginPath(); ctx.moveTo(0,458);
  ctx.bezierCurveTo(100,450,165,490,235,511); ctx.bezierCurveTo(365,545,290,575,165,582);
  ctx.bezierCurveTo(105,589,70,610,0,635); ctx.fill();
  ctx.beginPath(); ctx.moveTo(960,590); ctx.bezierCurveTo(820,616,765,670,580,720); ctx.lineTo(960,720); ctx.fill();

  const tree = (x, y, size) => {
    ctx.fillStyle = '#5d7f38'; ctx.fillRect(x-3,y-size*.55,6,size*.55);
    const leaves = ctx.createRadialGradient(x-size*.15,y-size*.7,3,x,y-size*.7,size*.5);
    leaves.addColorStop(0,'#b8df52'); leaves.addColorStop(.55,'#6eb948'); leaves.addColorStop(1,'#34864c');
    ctx.fillStyle = leaves; ctx.beginPath(); ctx.ellipse(x,y-size*.7,size*.36,size*.42,0,0,Math.PI*2); ctx.fill();
  };
  tree(75,505,130); tree(143,521,100); tree(918,676,185); tree(850,694,120);
  return canvas;
}
