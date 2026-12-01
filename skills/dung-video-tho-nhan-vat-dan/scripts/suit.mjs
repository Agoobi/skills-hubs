// Thân doanh nhân tự vẽ: vest, sơ mi trắng, cà vạt, giày da, đứng thẳng.
// Cùng hệ toạ độ với thân đứng Open Peeps (cổ ở x≈818, y≈0; bàn chân chạm y≈2520) nên ráp được với đầu Open Peeps.
// Dùng khi presenter.outfit = "suit". Màu: suit (vest + quần), tie (cà vạt), shirt (sơ mi), shoes (giày).

const OUT = "#121826";
const SW = 14; // độ dày nét, khớp nét Open Peeps ở cỡ này
const st = `stroke="${OUT}" stroke-width="${SW}" stroke-linejoin="round" stroke-linecap="round"`;

export function suitColors(who) {
  return {
    suit: who.suit || who.pants || "#1F2A44",
    tie: who.tie || "#8E1B2B",
    shirt: who.shirt || "#FFFFFF",
    shoes: who.shoes || "#15120F",
    skin: who.skin || "#E9B993",
  };
}

function shade(hex, k) {
  const v = parseInt(hex.slice(1), 16);
  const c = [(v >> 16) & 255, (v >> 8) & 255, v & 255].map((x) => Math.max(0, Math.min(255, Math.round(x * k))));
  return "#" + c.map((x) => x.toString(16).padStart(2, "0")).join("");
}

// Cánh tay buông thẳng, bàn tay tới giữa đùi. side = -1 (bên trái người xem) hoặc 1.
function armDown(c, side) {
  const s = (x) => 818 + side * x;
  const sleeve = `M${s(250)} 210 C${s(304)} 460 ${s(322)} 900 ${s(304)} 1330 L${s(186)} 1330 C${s(198)} 900 ${s(196)} 560 ${s(170)} 330 Z`;
  const cuff = `M${s(300)} 1320 L${s(190)} 1320 L${s(192)} 1372 L${s(298)} 1372 Z`;
  const hand = `M${s(296)} 1364 C${s(306)} 1450 ${s(290)} 1520 ${s(242)} 1526 C${s(198)} 1522 ${s(186)} 1456 ${s(194)} 1364 Z`;
  return `<path d="${sleeve}" fill="${c.suit}" ${st}/><path d="${cuff}" fill="${c.shirt}" ${st}/><path d="${hand}" fill="${c.skin}" ${st}/>`;
}

// Cánh tay co, bàn tay mở ngửa sang bên (giải thích). Luôn là tay bên phải người xem.
function armExplain(c) {
  const upper = `M1060 200 C1130 440 1160 680 1156 880 L1042 884 C1036 680 1014 480 984 330 Z`;
  const fore = `M1156 880 C1250 800 1350 700 1418 610 L1336 546 C1276 630 1180 730 1042 884 Z`;
  const cuff = `M1418 610 L1336 546 L1362 510 L1446 574 Z`;
  const hand = `M1362 510 C1384 452 1442 418 1502 424 C1536 428 1538 458 1508 464 L1466 470 C1490 506 1482 550 1446 574 Z`;
  return `<path d="${upper}" fill="${c.suit}" ${st}/><path d="${fore}" fill="${c.suit}" ${st}/><path d="${cuff}" fill="${c.shirt}" ${st}/><path d="${hand}" fill="${c.skin}" ${st}/>`;
}

// Đầu ngón trỏ của tay chỉ (toạ độ khung đứng); build.mjs vẽ đường chỉ từ đây.
export const SUIT_POINT_TIP = { x: 1622, y: 120 };

// Cánh tay duỗi chỉ sang phải người xem, hơi chếch lên.
function armPoint(c) {
  const sleeve = `M1040 190 C1200 156 1360 138 1488 124 L1494 230 C1370 240 1210 268 1060 330 Z`;
  const cuff = `M1486 124 L1532 120 L1538 224 L1492 230 Z`;
  const hand = `M1530 122 C1556 118 1590 114 1616 111 C1634 110 1636 132 1618 135 L1572 141 C1588 166 1584 200 1560 214 L1536 224 Z`;
  return `<path d="${sleeve}" fill="${c.suit}" ${st}/><path d="${cuff}" fill="${c.shirt}" ${st}/><path d="${hand}" fill="${c.skin}" ${st}/>`;
}

function torso(c) {
  const dark = shade(c.suit, 0.78);
  const neck = `<path d="M756 -40 L880 -40 L884 170 L752 170 Z" fill="${c.skin}" ${st}/>`;
  const legs =
    `<path d="M588 1230 L812 1230 L792 2440 L646 2440 Z" fill="${c.suit}" ${st}/>` +
    `<path d="M824 1230 L1048 1230 L990 2440 L844 2440 Z" fill="${c.suit}" ${st}/>` +
    `<path d="M712 1300 L716 2420 M930 1300 L918 2420" stroke="${dark}" stroke-width="8" fill="none"/>`;
  const shoes =
    `<path d="M640 2430 L796 2430 C800 2470 800 2500 796 2522 L566 2522 C560 2480 600 2448 640 2430 Z" fill="${c.shoes}" ${st}/>` +
    `<path d="M844 2430 L996 2430 C1040 2448 1078 2480 1072 2522 L842 2522 C838 2500 838 2470 844 2430 Z" fill="${c.shoes}" ${st}/>`;
  const jacket = `M600 166 C690 132 946 132 1036 166 L1092 232 C1100 560 1084 900 1066 1262 L570 1262 C552 900 536 560 544 232 Z`;
  const shirt = `M740 150 L896 150 L818 600 Z`;
  const collar = `M752 140 L818 214 L790 252 L728 170 Z M884 140 L818 214 L846 252 L908 170 Z`;
  const knot = `M796 206 L840 206 L832 262 L804 262 Z`;
  const blade = `M804 262 L832 262 L858 560 L818 612 L778 560 Z`;
  const lapelL = `M736 148 L818 600 L716 470 L748 360 L676 250 Z`;
  const lapelR = `M900 148 L818 600 L920 470 L888 360 L960 250 Z`;
  const pocket = `M920 470 L1010 470 L1006 482 L924 482 Z`;
  const square = `M948 470 L966 438 L982 452 L996 440 L1000 470 Z`;
  const flapL = `M620 900 L742 900 L742 930 L622 930 Z`;
  const flapR = `M894 900 L1016 900 L1014 930 L894 930 Z`;
  const buttons = `<circle cx="818" cy="700" r="14" fill="${OUT}"/><circle cx="818" cy="860" r="14" fill="${OUT}"/>`;
  return {
    back: neck + legs + shoes,
    front:
      `<path d="${jacket}" fill="${c.suit}" ${st}/>` +
      `<path d="${shirt}" fill="${c.shirt}" ${st}/>` +
      `<path d="${blade}" fill="${c.tie}" ${st}/><path d="${knot}" fill="${shade(c.tie, 0.85)}" ${st}/>` +
      `<path d="${collar}" fill="${c.shirt}" ${st}/>` +
      `<path d="${lapelL}" fill="${dark}" ${st}/><path d="${lapelR}" fill="${dark}" ${st}/>` +
      `<path d="M818 600 L818 1258" stroke="${OUT}" stroke-width="10"/>` +
      `<path d="${square}" fill="${c.shirt}" ${st}/><path d="${pocket}" fill="${dark}" ${st}/>` +
      `<path d="${flapL}" fill="${dark}" ${st}/><path d="${flapR}" fill="${dark}" ${st}/>` +
      buttons,
  };
}

export function suitStanding(pose, who) {
  const c = suitColors(who);
  const t = torso(c);
  const left = armDown(c, -1);
  let right;
  if (pose === "point") right = armPoint(c);
  else if (pose === "explain") right = armExplain(c);
  else right = armDown(c, 1);
  // Tay chỉ và tay giải thích nằm trước thân; tay buông nằm sau mép vest.
  const behind = pose === "point" || pose === "explain" ? left : left + right;
  const front = pose === "point" || pose === "explain" ? right : "";
  return t.back + behind + t.front + front;
}

// Tượng bán thân cho khung tròn góc màn hình (hệ toạ độ BUST: x 285..885, y 175..775).
export function suitBust(who) {
  const c = suitColors(who);
  const dark = shade(c.suit, 0.78);
  const cx = 588, y = 600; // vai cao hơn để khung tròn thấy rõ vest và cà vạt
  const g = (d, fill) => `<path d="${d}" fill="${fill}" ${st}/>`;
  return (
    g(`M${cx - 50} ${y - 60} L${cx + 50} ${y - 60} L${cx + 54} ${y + 50} L${cx - 54} ${y + 50} Z`, c.skin) +
    g(`M${cx - 300} 800 C${cx - 300} ${y + 70} ${cx - 250} ${y + 36} ${cx - 140} ${y + 22} C${cx - 70} ${y + 12} ${cx + 70} ${y + 12} ${cx + 140} ${y + 22} C${cx + 250} ${y + 36} ${cx + 300} ${y + 70} ${cx + 300} 800 Z`, c.suit) +
    g(`M${cx - 78} ${y + 14} L${cx + 78} ${y + 14} L${cx} 800 Z`, c.shirt) +
    g(`M${cx - 20} ${y + 44} L${cx + 20} ${y + 44} L${cx + 15} ${y + 76} L${cx - 15} ${y + 76} Z`, shade(c.tie, 0.85)) +
    g(`M${cx - 15} ${y + 76} L${cx + 15} ${y + 76} L${cx + 30} 800 L${cx - 30} 800 Z`, c.tie) +
    g(`M${cx - 72} ${y + 4} L${cx} ${y + 46} L${cx - 22} ${y + 72} L${cx - 88} ${y + 22} Z M${cx + 72} ${y + 4} L${cx} ${y + 46} L${cx + 22} ${y + 72} L${cx + 88} ${y + 22} Z`, c.shirt) +
    g(`M${cx - 88} ${y + 18} L${cx - 14} 800 L${cx - 130} 800 L${cx - 146} ${y + 44} Z`, dark) +
    g(`M${cx + 88} ${y + 18} L${cx + 14} 800 L${cx + 130} 800 L${cx + 146} ${y + 44} Z`, dark)
  );
}
