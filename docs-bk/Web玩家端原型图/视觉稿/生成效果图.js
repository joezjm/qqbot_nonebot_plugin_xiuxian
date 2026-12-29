#!/usr/bin/env node
// 视觉风格效果图（浅色 · 云岫青瓷）：node 生成效果图.js && rsvg-convert -w 1640 视觉风格效果图.svg -o 视觉风格效果图.png
'use strict';
const fs = require('fs');
const path = require('path');

const W = 1640;
const H = 1190;
const SANS = "'PingFang SC','Hiragino Sans GB','Microsoft YaHei',sans-serif";
const SERIF = "'Songti SC','STSong','Noto Serif SC',serif";
const MONO = "'SF Mono','Menlo','Consolas',monospace";

const C = {
  paper: '#F6F5F0', cloud: '#FFFFFF', jade: '#2FA58E', jade2: '#4FB7C9', gold: '#C49A4A',
  cinnabar: '#D2493F', violet: '#8E7CC3', ink: '#2B3440', mist: '#7C8894', calm: '#8EC5D6',
  amber: '#D9973A', blue: '#4D8FE0', grey: '#AEB6C2', line: '#DCE4E5', hill: '#AFC1C5',
};

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const tw = (s, size) => [...String(s)].reduce((w, ch) => w + (/[\x00-\xff]/.test(ch) ? size * 0.6 : size), 0);

const out = [];
const defs = [];
const auraIds = new Set();

function attrs(o) {
  return Object.entries(o).filter(([, v]) => v !== undefined && v !== null).map(([k, v]) => `${k}="${v}"`).join(' ');
}
function rect(x, y, w, h, o = {}) {
  out.push(`<rect ${attrs({ x, y, width: w, height: h, rx: o.r || 0, fill: o.fill || 'none', stroke: o.stroke, 'stroke-width': o.sw, opacity: o.op, filter: o.filter, 'stroke-opacity': o.sop, 'fill-opacity': o.fop })}/>`);
}
function circle(cx, cy, r, o = {}) {
  out.push(`<circle ${attrs({ cx, cy, r, fill: o.fill || 'none', stroke: o.stroke, 'stroke-width': o.sw, opacity: o.op, filter: o.filter, 'stroke-dasharray': o.dash, 'stroke-opacity': o.sop, 'fill-opacity': o.fop, transform: o.transform, 'stroke-linecap': o.cap })}/>`);
}
function ellipse(cx, cy, rx, ry, o = {}) {
  out.push(`<ellipse ${attrs({ cx, cy, rx, ry, fill: o.fill || 'none', opacity: o.op, filter: o.filter })}/>`);
}
function line(x1, y1, x2, y2, o = {}) {
  out.push(`<line ${attrs({ x1, y1, x2, y2, stroke: o.stroke || C.mist, 'stroke-width': o.sw || 1, opacity: o.op, 'stroke-linecap': o.cap || 'round', filter: o.filter })}/>`);
}
function p(d, o = {}) {
  out.push(`<path ${attrs({ d, fill: o.fill || 'none', stroke: o.stroke, 'stroke-width': o.sw, opacity: o.op, filter: o.filter, 'stroke-linecap': o.cap })}/>`);
}
function text(x, y, s, o = {}) {
  out.push(`<text ${attrs({ x, y, 'font-size': o.size || 14, 'font-weight': o.weight || 400, fill: o.fill || C.ink, 'text-anchor': o.anchor || 'start', 'font-family': o.font || SANS, opacity: o.op, filter: o.filter, 'letter-spacing': o.ls })}>${esc(s)}</text>`);
}
// 仙光：中心偏白、外圈带颜色的柔光
function aura(cx, cy, r, color, op = 1) {
  const id = `aura${color.slice(1)}`;
  if (!auraIds.has(id)) {
    auraIds.add(id);
    defs.push(`<radialGradient id="${id}"><stop offset="0" stop-color="#FFFFFF" stop-opacity="0.95"/><stop offset="0.28" stop-color="${color}" stop-opacity="0.32"/><stop offset="0.62" stop-color="${color}" stop-opacity="0.10"/><stop offset="1" stop-color="${color}" stop-opacity="0"/></radialGradient>`);
  }
  circle(cx, cy, r, { fill: `url(#${id})`, op });
}
function card(x, y, w, h, o = {}) {
  rect(x + 4, y + 10, w - 8, h - 6, { r: o.r || 18, fill: '#7F9DA3', op: 0.16, filter: 'url(#shadow)' });
  rect(x, y, w, h, { r: o.r || 18, fill: '#FFFFFF', fop: o.fop || 0.78, stroke: o.stroke || '#FFFFFF', sop: o.sop || 1, sw: 1.2 });
}
function chip(x, y, s, color, o = {}) {
  const size = o.size || 12;
  const h = o.h || 26;
  const w = tw(s, size) + 22;
  rect(x, y, w, h, { r: h / 2, fill: color, fop: 0.1, stroke: color, sop: 0.35, sw: 1 });
  text(x + w / 2, y + h / 2 + size * 0.36, s, { size, fill: color, anchor: 'middle', weight: 500 });
  return w;
}
function arc(cx, cy, r, pct, color, sw) {
  const c = 2 * Math.PI * r;
  circle(cx, cy, r, { stroke: C.hill, sop: 0.25, sw });
  circle(cx, cy, r, { stroke: color, sw: sw + 4, op: 0.25, dash: `${(c * pct).toFixed(1)} ${c.toFixed(1)}`, transform: `rotate(-90 ${cx} ${cy})`, filter: 'url(#blur)', cap: 'round' });
  circle(cx, cy, r, { stroke: color, sw, dash: `${(c * pct).toFixed(1)} ${c.toFixed(1)}`, transform: `rotate(-90 ${cx} ${cy})`, cap: 'round' });
}
function figure(cx, cy, scale = 1, fill = '#6F8A90') {
  circle(cx, cy - 22 * scale, 11 * scale, { fill, op: 0.85 });
  p(`M ${cx - 30 * scale} ${cy + 22 * scale} Q ${cx - 26 * scale} ${cy - 6 * scale} ${cx} ${cy - 9 * scale} Q ${cx + 26 * scale} ${cy - 6 * scale} ${cx + 30 * scale} ${cy + 22 * scale} Z`, { fill, op: 0.8 });
  p(`M ${cx - 40 * scale} ${cy + 26 * scale} Q ${cx} ${cy + 12 * scale} ${cx + 40 * scale} ${cy + 26 * scale} Q ${cx} ${cy + 34 * scale} ${cx - 40 * scale} ${cy + 26 * scale} Z`, { fill, op: 0.55 });
  // 飘带
  p(`M ${cx + 18 * scale} ${cy - 2 * scale} Q ${cx + 44 * scale} ${cy - 14 * scale} ${cx + 52 * scale} ${cy + 4 * scale} Q ${cx + 60 * scale} ${cy + 18 * scale} ${cx + 74 * scale} ${cy + 8 * scale}`, { stroke: fill, sw: 2 * scale, op: 0.45, cap: 'round' });
  p(`M ${cx - 18 * scale} ${cy - 2 * scale} Q ${cx - 44 * scale} ${cy - 12 * scale} ${cx - 54 * scale} ${cy + 6 * scale} Q ${cx - 62 * scale} ${cy + 20 * scale} ${cx - 76 * scale} ${cy + 12 * scale}`, { stroke: fill, sw: 2 * scale, op: 0.35, cap: 'round' });
}
// 水墨远山：平滑曲线
function hills(x, y, w, h, color, op, peaks, bottom = y + h) {
  let d = `M ${x} ${bottom} L ${x} ${(y + peaks[0] * h).toFixed(1)}`;
  const step = w / (peaks.length - 1);
  for (let i = 1; i < peaks.length; i++) {
    const px = x + step * (i - 0.5);
    const py = y + Math.min(peaks[i - 1], peaks[i]) * h - h * 0.12;
    d += ` Q ${px.toFixed(1)} ${py.toFixed(1)} ${(x + step * i).toFixed(1)} ${(y + peaks[i] * h).toFixed(1)}`;
  }
  d += ` L ${x + w} ${bottom} Z`;
  p(d, { fill: color, op });
}
function cloud(cx, cy, s = 1, op = 0.9) {
  [[0, 0, 70, 18], [-48, 6, 44, 14], [52, 4, 52, 15], [-12, -12, 38, 17], [24, -8, 30, 13]].forEach(([dx, dy, rx, ry]) => {
    ellipse(cx + dx * s, cy + dy * s, rx * s, ry * s, { fill: '#FFFFFF', op, filter: 'url(#cloud)' });
  });
}
function crane(x, y, s = 1, op = 0.45) {
  p(`M ${x} ${y} Q ${x + 9 * s} ${y - 8 * s} ${x + 18 * s} ${y} Q ${x + 27 * s} ${y - 8 * s} ${x + 36 * s} ${y}`, { stroke: '#5B6B78', sw: 1.4, op, cap: 'round' });
}
let seed = 11;
const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
function motes(cx, cy, r, color, n) {
  for (let i = 0; i < n; i++) {
    const a = rnd() * Math.PI * 2;
    const d = r * (0.55 + rnd() * 0.5);
    circle(cx + Math.cos(a) * d, cy + Math.sin(a) * d * 0.9 - rnd() * 16, 1.2 + rnd() * 1.8, { fill: color, op: (0.35 + rnd() * 0.45).toFixed(2), filter: 'url(#soft)' });
  }
}

// ---------- defs ----------
defs.push(`<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#E6F1F0"/><stop offset="0.45" stop-color="#F6F5F0"/><stop offset="1" stop-color="#F1ECE1"/></linearGradient>`);
defs.push(`<linearGradient id="app" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F3F8F7"/><stop offset="1" stop-color="#F8F6F0"/></linearGradient>`);
defs.push(`<linearGradient id="jadeBtn" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${C.jade}"/><stop offset="1" stop-color="${C.jade2}"/></linearGradient>`);
defs.push(`<linearGradient id="jadeBar" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${C.jade2}"/><stop offset="1" stop-color="${C.jade}"/></linearGradient>`);
defs.push(`<linearGradient id="jadePill" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${C.jade}" stop-opacity="0.16"/><stop offset="1" stop-color="${C.jade}" stop-opacity="0.02"/></linearGradient>`);
defs.push(`<linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF" stop-opacity="0.75"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient>`);
const F = (id, sd, merge) => defs.push(`<filter id="${id}" filterUnits="userSpaceOnUse" x="0" y="0" width="${W}" height="${H}"><feGaussianBlur stdDeviation="${sd}" result="b"/>${merge ? '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>' : ''}</filter>`);
F('soft', 2.5, true);
F('blur', 8, false);
F('shadow', 12, false);
F('cloud', 7, false);
F('haze', 22, false);

// ---------- 背景：天光、远山、云海、仙鹤 ----------
rect(0, 0, W, H, { fill: 'url(#bg)' });
aura(1420, 30, 520, '#F3D98F', 0.9);
aura(200, 220, 420, '#BFE3DA', 0.7);
[[1180, 260], [1290, 300], [1400, 320]].forEach(([bx, w]) => p(`M ${bx} 0 L ${bx + w * 0.18} 0 L ${bx - w * 0.9} 820 L ${bx - w * 1.2} 820 Z`, { fill: 'url(#beam)', op: 0.35, filter: 'url(#blur)' }));
hills(0, 560, W, 200, '#C9D7D9', 0.55, [0.55, 0.2, 0.45, 0.1, 0.5, 0.25, 0.6, 0.15, 0.4, 0.3, 0.55], H);
hills(0, 650, W, 150, C.hill, 0.35, [0.4, 0.6, 0.2, 0.5, 0.3, 0.65, 0.25, 0.5, 0.35, 0.6], H);
[[120, 742, 2.2], [520, 760, 2.6], [980, 748, 2.4], [1400, 756, 2.8], [1560, 720, 1.6], [300, 690, 1.4]].forEach(([x, y, s]) => cloud(x, y, s, 0.85));
ellipse(W / 2, 770, 900, 40, { fill: '#FFFFFF', op: 0.7, filter: 'url(#haze)' });
crane(1110, 70, 1.1, 0.5); crane(1160, 52, 0.8, 0.4); crane(1196, 84, 0.7, 0.35);
for (let i = 0; i < 40; i++) circle(rnd() * W, 100 + rnd() * 640, 1 + rnd() * 1.6, { fill: rnd() > 0.5 ? C.gold : C.jade, op: (0.18 + rnd() * 0.3).toFixed(2), filter: 'url(#soft)' });

text(40, 58, '修仙 · 网页版  视觉风格效果图', { size: 30, font: SERIF, fill: C.ink, weight: 600, ls: 1 });
text(40, 88, '风格关键词：云岫青瓷 · 宣纸云海 · 水墨远山 · 仙气氛围光', { size: 14, fill: C.mist });
text(W - 40, 58, '效果图 v0.2 · 浅色 · 风格示意', { size: 13, fill: C.mist, anchor: 'end' });

// ---------- 桌面端总览 ----------
const BX = 40, BY = 110, BW = 980, BH = 640;
rect(BX + 6, BY + 14, BW - 12, BH - 8, { r: 16, fill: '#7F9DA3', op: 0.18, filter: 'url(#shadow)' });
rect(BX, BY, BW, BH, { r: 16, fill: '#FFFFFF', fop: 0.7, stroke: C.line, sw: 1 });
rect(BX + 1, BY + 40, BW - 2, BH - 41, { fill: 'url(#app)' });
[C.cinnabar, C.amber, C.jade].forEach((c, i) => circle(BX + 22 + i * 18, BY + 20, 5, { fill: c, op: 0.55 }));
rect(BX + 90, BY + 9, 420, 22, { r: 11, fill: '#EEF2F2' });
text(BX + 106, BY + 25, 'https://<服务器域名>/play/', { size: 12, fill: C.mist });
hills(BX + 172, 600, BW - 174, 150, '#DCE6E6', 0.6, [0.5, 0.2, 0.55, 0.15, 0.45, 0.3, 0.6], BY + BH - 1);
cloud(560, 742, 1.6, 0.8);

rect(BX + 1, BY + 40, 170, BH - 41, { fill: '#FFFFFF', fop: 0.55 });
line(BX + 171, BY + 40, BX + 171, BY + BH, { stroke: C.line });
text(64, 194, '修仙', { size: 28, font: SERIF, fill: C.ink, weight: 600, ls: 2 });
text(130, 193, '网页版', { size: 12, fill: C.mist });
['总览', '修炼', '突破', '背包', '日常', '玩法指引', '消息中心', '我的'].forEach((n, i) => {
  const y = 222 + i * 46;
  if (i === 0) {
    rect(52, y, 146, 38, { r: 19, fill: 'url(#jadePill)', stroke: C.jade, sop: 0.3, sw: 1 });
  }
  circle(76, y + 19, 6, { stroke: i === 0 ? C.jade : C.mist, sw: 1.5, op: i === 0 ? 1 : 0.55 });
  text(92, y + 24, n, { size: 14, fill: i === 0 ? C.jade : C.ink, op: i === 0 ? 1 : 0.78, weight: i === 0 ? 600 : 400 });
  if (n === '消息中心') {
    circle(184, y + 19, 9, { fill: C.cinnabar });
    text(184, y + 23, '3', { size: 11, anchor: 'middle', weight: 700, fill: '#FFFFFF' });
  }
});
cloud(110, 690, 0.9, 0.9);
text(76, 724, '↩ 回到 QQ', { size: 13, fill: C.mist });

text(232, 190, '道友 青云子，今日灵气充盈', { size: 18, weight: 600 });
let cx = 1000;
const chipR = (s, color) => { const w = tw(s, 12) + 22; cx -= w; chip(cx, 170, s, color); cx -= 10; };
chipR('体力 86 / 100', C.jade);
chipR('灵石 12,480,000', C.gold);

// 角色卡
card(232, 214, 500, 262);
aura(322, 326, 128, C.jade, 1);
circle(322, 326, 80, { stroke: C.jade, sw: 1, op: 0.2 });
circle(322, 326, 66, { stroke: C.jade, sw: 1.2, op: 0.45, dash: '2 8', cap: 'round' });
circle(322, 326, 50, { fill: '#F4FAF8', stroke: C.jade, sw: 1.2, sop: 0.6 });
figure(322, 334, 0.82);
cloud(300, 378, 0.55, 0.95);
motes(322, 316, 92, C.jade, 10);
rect(262, 418, 120, 28, { r: 14, fill: '#FFFFFF', stroke: C.jade, sop: 0.4 });
circle(280, 432, 4, { fill: C.jade, filter: 'url(#soft)' });
text(330, 437, '修炼中 · 00:42', { size: 12, fill: C.jade, anchor: 'middle', weight: 600 });

text(420, 264, '青云子', { size: 30, font: SERIF, weight: 600, ls: 2 });
const cw = chip(420, 278, '天灵根 · 火', C.jade);
chip(420 + cw + 8, 278, '网页大厅', C.violet);
text(420, 328, '境界', { size: 12, fill: C.mist });
text(420, 354, '感气境 · 中期', { size: 22, font: SERIF, fill: C.gold, weight: 600, ls: 1 });
text(420, 384, '修为', { size: 12, fill: C.mist });
text(716, 384, '2,130 / 3,000', { size: 12, fill: C.ink, anchor: 'end', font: MONO });
rect(420, 394, 296, 8, { r: 4, fill: '#E4EBEA' });
rect(420, 392, 210, 12, { r: 6, fill: C.jade, op: 0.3, filter: 'url(#blur)' });
rect(420, 394, 210, 8, { r: 4, fill: 'url(#jadeBar)' });
circle(630, 398, 5, { fill: '#FFFFFF', stroke: C.jade, sw: 2 });
rect(426, 426, 128, 36, { r: 18, fill: C.jade, op: 0.35, filter: 'url(#blur)' });
rect(420, 418, 140, 40, { r: 20, fill: 'url(#jadeBtn)' });
text(490, 443, '灵石修炼', { size: 15, fill: '#FFFFFF', anchor: 'middle', weight: 600 });
rect(576, 418, 140, 40, { r: 20, fill: '#FFFDF7', stroke: C.gold, sop: 0.7, sw: 1 });
text(646, 443, '突破', { size: 15, fill: C.gold, anchor: 'middle', weight: 600 });

// 今日待办
card(748, 214, 256, 262);
text(768, 248, '今日待办', { size: 16, weight: 600 });
text(984, 248, '3 / 5', { size: 12, fill: C.mist, anchor: 'end', font: MONO });
[['修仙签到', 1], ['新手礼包', 1], ['仙途奇缘', 1], ['悬赏令', 0], ['宗门丹药', 0]].forEach(([n, done], i) => {
  const y = 284 + i * 38;
  if (done) {
    circle(778, y, 8, { fill: C.jade });
    text(778, y + 4, '✓', { size: 10, fill: '#FFFFFF', anchor: 'middle', weight: 700 });
  } else circle(778, y, 8, { stroke: C.mist, sw: 1.2, op: 0.6 });
  text(796, y + 5, n, { size: 14, op: done ? 0.45 : 0.9 });
  if (!done) chip(926, y - 11, '回 QQ', C.mist, { size: 11, h: 22 });
});

// 底部三卡
card(232, 492, 246, 246);
text(252, 524, '突破概率', { size: 16, weight: 600 });
aura(355, 622, 96, C.gold, 0.9);
arc(355, 622, 62, 0.68, C.gold, 8);
text(355, 630, '68%', { size: 28, fill: C.gold, anchor: 'middle', weight: 600, font: MONO });
text(355, 650, '成功率', { size: 11, fill: C.mist, anchor: 'middle' });
text(355, 716, '直接突破 · 渡厄丹 ×19', { size: 12, fill: C.mist, anchor: 'middle' });

card(495, 492, 246, 246);
text(515, 524, '最新动态', { size: 16, weight: 600 });
[[C.jade, '修炼结束，修为 +132', '10:42 · 已推送 QQ'], [C.gold, '渡厄突破成功 · 感气境中期', '10:31 · R-…0013'],
  [C.cinnabar, '灵石修炼被拒绝', '灵石不足：需要 9,000，当前 3,200'], [C.violet, '闭关结束，修为 +860', '昨天 23:10']].forEach(([c, a, b], i) => {
  const y = 546 + i * 46;
  rect(515, y, 3, 34, { r: 1.5, fill: c });
  text(528, y + 14, a, { size: 13 });
  text(528, y + 31, b, { size: 11, fill: i === 2 ? C.cinnabar : C.mist });
});

card(758, 492, 246, 246);
text(778, 524, '背包速览', { size: 16, weight: 600 });
text(984, 524, '共 86 件', { size: 12, fill: C.mist, anchor: 'end' });
[C.gold, C.violet, C.blue, C.jade, C.grey, C.gold, C.violet, C.blue].forEach((c, i) => {
  const x = 778 + (i % 4) * 54, y = 546 + Math.floor(i / 4) * 54;
  rect(x, y, 44, 44, { r: 10, fill: '#FFFFFF', stroke: c, sop: 0.6, sw: 1.2 });
  aura(x + 22, y + 22, 21, c, 0.9);
  p(`M ${x + 22} ${y + 11} L ${x + 31} ${y + 22} L ${x + 22} ${y + 33} L ${x + 13} ${y + 22} Z`, { fill: c, op: 0.75 });
  text(x + 40, y + 41, String([3, 1, 12, 20, 99, 2, 5, 8][i]), { size: 10, fill: C.ink, anchor: 'end', font: MONO });
});
text(778, 674, '描边颜色表示物品品阶', { size: 11, fill: C.mist });
text(778, 714, '打开背包 →', { size: 13, fill: C.jade, weight: 600 });

// ---------- 手机端 ----------
function phone(x, title) {
  const y = 110, w = 264, h = 580;
  rect(x + 6, y + 14, w - 12, h - 8, { r: 38, fill: '#7F9DA3', op: 0.22, filter: 'url(#shadow)' });
  rect(x, y, w, h, { r: 38, fill: '#FFFFFF', stroke: '#D3DCDE', sw: 1.5 });
  rect(x + 7, y + 7, w - 14, h - 14, { r: 32, fill: 'url(#app)' });
  rect(x + w / 2 - 40, y + 16, 80, 20, { r: 10, fill: '#2B3440', op: 0.9 });
  text(x + 30, y + 31, '9:41', { size: 11, weight: 600 });
  text(x + 28, y + 70, '✕', { size: 14, fill: C.mist });
  text(x + w / 2, y + 70, title, { size: 15, weight: 600, anchor: 'middle' });
  text(x + w - 28, y + 70, '···', { size: 14, fill: C.mist, anchor: 'end' });
  line(x + 8, y + 86, x + w - 8, y + 86, { stroke: C.line });
}

// 修炼中
let X = 1052;
phone(X, '修炼');
hills(X + 7, 500, 250, 110, '#DCE7E7', 0.45, [0.6, 0.25, 0.5, 0.1, 0.45, 0.3, 0.6], 620);
const pc = X + 132;
aura(pc, 296, 150, C.jade, 1);
arc(pc, 296, 84, 0.7, C.jade, 5);
circle(pc, 296, 70, { stroke: C.jade, sw: 1, op: 0.4, dash: '2 7', cap: 'round' });
figure(pc, 304, 1.0);
cloud(pc - 30, 350, 0.75, 0.95);
cloud(pc + 40, 356, 0.6, 0.9);
motes(pc, 276, 100, C.jade, 14);
text(pc, 428, '00:42', { size: 34, weight: 500, anchor: 'middle', font: MONO });
text(pc, 452, '修炼中 · 到点自动结算', { size: 12, fill: C.jade, anchor: 'middle' });
card(X + 20, 472, 224, 72, { r: 14 });
[['开始时间', '10:41:18'], ['结果推送', 'QQ 私聊 + 消息中心']].forEach(([k, v], i) => {
  text(X + 34, 500 + i * 28, k, { size: 12, fill: C.mist });
  text(X + 230, 500 + i * 28, v, { size: 12, anchor: 'end' });
});
rect(X + 20, 560, 224, 42, { r: 21, fill: '#EDF2F2', stroke: C.line });
text(pc, 586, '修炼中…', { size: 14, fill: C.mist, anchor: 'middle' });
rect(X + 7, 620, 250, 63, { r: 0, fill: '#FFFFFF', fop: 0.8 });
line(X + 8, 620, X + 256, 620, { stroke: C.line });
['总览', '修炼', '背包', '消息', '我的'].forEach((n, i) => {
  const tx = X + 8 + 248 / 10 * (2 * i + 1);
  const on = i === 1;
  circle(tx, 642, 7, { stroke: on ? C.jade : C.mist, sw: 1.4, op: on ? 1 : 0.55, fill: on ? C.jade : 'none', fop: on ? 0.12 : 0 });
  text(tx, 668, n, { size: 11, fill: on ? C.jade : C.mist, anchor: 'middle', weight: on ? 600 : 400 });
});

// 突破成功
X = 1340;
phone(X, '突破结果');
const gc = X + 132;
aura(gc, 262, 160, '#E6C46F', 1);
for (let i = 0; i < 18; i++) {
  const a = (Math.PI * 2 * i) / 18;
  const r2 = i % 2 ? 96 : 116;
  line(gc + Math.cos(a) * 58, 262 + Math.sin(a) * 58, gc + Math.cos(a) * r2, 262 + Math.sin(a) * r2, { stroke: C.gold, sw: 1.6, op: 0.35 });
}
cloud(gc - 64, 312, 0.7, 0.95);
cloud(gc + 70, 306, 0.6, 0.95);
circle(gc, 262, 46, { fill: '#FFFDF6', stroke: C.gold, sw: 1.6 });
circle(gc, 262, 38, { stroke: C.gold, sw: 1, op: 0.4, dash: '2 5' });
text(gc, 276, '破', { size: 40, font: SERIF, fill: C.gold, anchor: 'middle', weight: 600 });
motes(gc, 250, 110, C.gold, 12);
text(gc, 366, '突破成功', { size: 30, font: SERIF, fill: C.gold, anchor: 'middle', weight: 600, ls: 4, filter: 'url(#soft)' });
text(gc, 394, '感气境初期 → 感气境中期', { size: 13, anchor: 'middle' });
card(X + 20, 412, 224, 118, { r: 14 });
[['修为', '2,130'], ['渡厄丹', '20 → 19'], ['回执号', 'R-20261229-0013']].forEach(([k, v], i) => {
  text(X + 34, 442 + i * 32, k, { size: 12, fill: C.mist });
  text(X + 230, 442 + i * 32, v, { size: 12, anchor: 'end', font: MONO });
});
rect(X + 20, 542, 224, 32, { r: 16, fill: C.jade, fop: 0.08, stroke: C.jade, sop: 0.3 });
circle(X + 38, 558, 4, { fill: C.jade });
text(X + 50, 562, '已同步推送到 QQ 私聊', { size: 12, fill: C.jade });
rect(X + 26, 592, 212, 36, { r: 18, fill: C.jade, op: 0.3, filter: 'url(#blur)' });
rect(X + 20, 586, 224, 40, { r: 20, fill: 'url(#jadeBtn)' });
text(gc, 611, '继续修炼', { size: 14, fill: '#FFFFFF', anchor: 'middle', weight: 600 });
rect(X + 20, 636, 224, 36, { r: 18, fill: '#FFFFFF', stroke: C.line, sw: 1 });
text(gc, 659, '回到 QQ', { size: 13, anchor: 'middle' });

// ---------- 规范区 ----------
card(40, 790, 600, 360);
text(64, 828, '色板', { size: 20, font: SERIF, weight: 600, ls: 2 });
text(120, 827, '浅色为主；深色「墨夜」主题列为 P2', { size: 12, fill: C.mist });
[['宣纸', C.paper, '页面背景（带天青晨雾渐变）'], ['云白', C.cloud, '卡片 / 面板（半透明 + 柔影）'], ['青瓷', C.jade, '主色：可操作、修炼、成功'], ['淡金', C.gold, '境界、稀有、突破、灵石'],
  ['朱砂', C.cinnabar, '已拒绝、危险操作、扣除'], ['紫藤', C.violet, '闭关、秘境、P1 玩法'], ['墨色', C.ink, '正文'], ['远山灰', C.mist, '次要文字、说明']].forEach(([n, c, u], i) => {
  const x = 64 + (i % 2) * 290, y = 852 + Math.floor(i / 2) * 70;
  rect(x + 3, y + 7, 48, 48, { r: 12, fill: '#7F9DA3', op: 0.18, filter: 'url(#blur)' });
  rect(x, y, 52, 52, { r: 12, fill: c, stroke: '#D3DCDE', sw: 1 });
  text(x + 68, y + 21, n, { size: 15, weight: 600 });
  text(x + 68 + tw(n, 15) + 8, y + 21, c, { size: 12, fill: C.mist, font: MONO });
  text(x + 68, y + 43, u, { size: 12, fill: C.mist });
});

card(656, 790, 600, 360);
text(680, 828, '仙气氛围光', { size: 20, font: SERIF, weight: 600, ls: 2 });
text(804, 827, '光晕与云气随角色状态变化，只表达状态，不暗示结果', { size: 12, fill: C.mist });
[['常态 · 天青薄雾', C.calm, ['静止柔光，像晨雾']], ['修炼中 · 青瓷灵息', C.jade, ['约 4 秒一次呼吸', '灵气光点缓缓上升']],
  ['闭关 · 紫藤云绕', C.violet, ['云气缓慢环绕', '出关后散去']], ['突破 · 金光破云', C.gold, ['成功：金光穿云化为祥云', '失败：光晕淡去，不闪红']],
  ['已拒绝 · 朱砂一闪', C.cinnabar, ['边框闪一次后恢复', '同时显示具体原因']], ['结果未知 · 暖金静止', C.amber, ['不做动画', '提示先查看状态再重试']]].forEach(([n, c, rule], i) => {
  const ox = 756 + (i % 3) * 200, oy = 886 + Math.floor(i / 3) * 136;
  aura(ox, oy, 62, c, 1);
  cloud(ox - 6, oy + 18, 0.42, 0.95);
  circle(ox, oy, 10, { fill: c, op: 0.85 });
  circle(ox - 3, oy - 3, 3.5, { fill: '#FFFFFF', op: 0.85 });
  if (i === 1 || i === 3) motes(ox, oy - 6, 34, c, 6);
  text(ox, oy + 48, n, { size: 14, weight: 600, anchor: 'middle' });
  rule.forEach((r, j) => text(ox, oy + 67 + j * 16, r, { size: 11, fill: C.mist, anchor: 'middle' }));
});

card(1272, 790, 328, 360);
text(1296, 828, '字体与质感', { size: 20, font: SERIF, weight: 600, ls: 2 });
text(1296, 860, '标题 · 宋体（细字重、略加字距）', { size: 12, fill: C.mist });
text(1296, 898, '青云直上', { size: 32, font: SERIF, fill: C.ink, weight: 400, ls: 6 });
text(1296, 928, '正文 · 系统无衬线', { size: 12, fill: C.mist });
text(1296, 952, '苹方 / 系统字体，14–16px', { size: 14 });
text(1296, 982, '数字 · 等宽', { size: 12, fill: C.mist });
text(1296, 1010, '12,480,000', { size: 22, font: MONO, weight: 500 });
text(1296, 1044, '质感', { size: 12, fill: C.mist });
['· 云白卡片，柔和投影，圆角 16–20', '· 主按钮青瓷渐变，胶囊形；次按钮描边', '· 云海、远山、仙鹤点缀，不压内容', '· “减少动态效果”时云气与光晕静止'].forEach((s, i) => {
  text(1296, 1068 + i * 22, s, { size: 12, fill: i === 3 ? C.jade : C.ink, op: i === 3 ? 1 : 0.85 });
});

text(40, 1176, '说明：效果图只示意风格（颜色、光效、字体、质感），页面布局以线稿原型为准；色值与动效参数在设计稿阶段微调，需保证文字对比度满足可读性。', { size: 12, fill: C.mist });

const svg = [
  `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" font-family="${SANS}">`,
  `<defs>${defs.join('')}</defs>`,
  ...out,
  '</svg>',
].join('\n');
const file = path.join(__dirname, '视觉风格效果图.svg');
fs.writeFileSync(file, svg);
console.log(file);
