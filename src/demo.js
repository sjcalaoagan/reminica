// A tiny, original illustration keeps the first preview local and works offline.
export function makeDemo() {
  const canvas = document.createElement('canvas'); canvas.width = 960; canvas.height = 720;
  const ctx = canvas.getContext('2d');
  const sky = ctx.createLinearGradient(0, 0, 0, 720);
  sky.addColorStop(0, '#728e8c'); sky.addColorStop(.45, '#c7b599'); sky.addColorStop(.62, '#e9bc87'); sky.addColorStop(1, '#68776a');
  ctx.fillStyle = sky; ctx.fillRect(0, 0, 960, 720);
  ctx.fillStyle = '#f6d5a0'; ctx.beginPath(); ctx.arc(717, 270, 47, 0, Math.PI * 2); ctx.fill();
  const ridge = (color, points) => { ctx.fillStyle = color; ctx.beginPath(); ctx.moveTo(0,720); points.forEach(([x,y]) => ctx.lineTo(x,y)); ctx.lineTo(960,720); ctx.closePath(); ctx.fill(); };
  ridge('#869186', [[0,379],[110,293],[190,328],[315,208],[400,299],[462,266],[580,350],[665,306],[772,362],[856,283],[960,345]]);
  ridge('#62796c', [[0,447],[152,369],[278,404],[427,343],[580,402],[701,370],[816,423],[960,386]]);
  const water = ctx.createLinearGradient(0, 420, 0, 720); water.addColorStop(0, '#a8b1a1'); water.addColorStop(1, '#526f65');
  ctx.fillStyle = water; ctx.fillRect(0, 453, 960, 267);
  for (let i = 0; i < 80; i++) { const y = 460 + i * 3.3; const x = 680 + Math.sin(i * 8) * (i * 2 + 12); ctx.fillStyle = `rgba(240,205,151,${.16 + Math.sin(i) * .06})`; ctx.fillRect(x - i, y, i * 1.7 + 18, 1.3); }
  ridge('#3c5548', [[0,425],[80,467],[145,495],[255,512],[352,549],[257,566],[150,564],[0,592]]);
  ridge('#354f43', [[0,654],[200,639],[330,666],[500,653],[710,675],[960,631]]);
  const tree = (x, y, h, color) => { ctx.fillStyle = color; ctx.fillRect(x-2,y-h,4,h); for(let j=0;j<5;j++){ const top=y-h+j*h*.13;ctx.beginPath();ctx.moveTo(x,top);ctx.lineTo(x-h*(.09+j*.035),top+h*.4);ctx.lineTo(x+h*(.09+j*.035),top+h*.4);ctx.closePath();ctx.fill(); } };
  for (let i = 0; i < 28; i++) tree(i*13, 490+i*1.6, 80+Math.sin(i*7)*26, '#3d5748');
  ctx.fillStyle='#9a7960';ctx.fillRect(100,461,90,55);ctx.fillStyle='#3a3b33';ctx.beginPath();ctx.moveTo(88,464);ctx.lineTo(144,421);ctx.lineTo(201,464);ctx.fill();ctx.fillStyle='#e2b16e';ctx.fillRect(116,478,16,18);ctx.fillRect(155,478,16,18);
  tree(15,705,390,'#273d31'); tree(925,725,335,'#2b4435'); tree(880,737,250,'#314b3b');
  const vignette = ctx.createRadialGradient(480,360,150,480,360,600);vignette.addColorStop(0,'transparent');vignette.addColorStop(1,'#10271e99');ctx.fillStyle=vignette;ctx.fillRect(0,0,960,720);
  return canvas;
}
