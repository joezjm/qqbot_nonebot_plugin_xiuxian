#!/usr/bin/env node
// 视觉风格效果图：node 生成效果图.js && rsvg-convert -w 1640 视觉风格效果图.svg -o 视觉风格效果图.png
'use strict';
const fs = require('fs');
const path = require('path');

const W = 1640;
const H = 1190;
const SANS = "'PingFang SC','Hiragino Sans GB','Microsoft YaHei',sans-serif";
const SERIF = "'Songti SC','STSong','Noto Serif SC',serif";
const MONO = "'SF Mono','Menlo','Consolas',monospace";

const C = {
  night: '#0B1022', panel: '#161D3D', jade: '#3FD8B0', jade2: '#2BB3C8', gold: '#E8C27A',
  cinnabar: '#E5544B', violet: '#9B7BFF', moon: '#E9ECF8', mist: '#8A92B6', calm: '#5FB3C9',
  amber: '#E0A24A', blue: '#5B9BFF', white: '#C8CDE0',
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
function line(x1, y1, x2, y2, o = {}) {
  out.push(`<line ${attrs({ x1, y1, x2, y2, stroke: o.stroke || C.mist, 'stroke-width': o.sw || 1, opacity: o.op, 'stroke-linecap': o.cap || 'round', filter: o.filter })}/>`);
}
function p(d, o = {}) {
  out.push(`<path ${attrs({ d, fill: o.fill || 'none', stroke: o.stroke, 'stroke-width': o.sw, opacity: o.op, filter: o.filter })}/>`);
}
function text(x, y, s, o = {}) {
  out.push(`<text ${attrs({ x, y, 'font-size': o.size || 14, 'font-weight': o.weight || 400, fill: o.fill || C.moon, 'text-anchor': o.anchor || 'start', 'font-family': o.font || SANS, opacity: o.op, filter: o.filter, 'letter-spacing': o.ls })}>${esc(s)}</text>`);
}
function aura(cx, cy, r, color, op = 1) {
  const id = `aura${color.slice(1)}`;
  if (!auraIds.has(id)) {
    auraIds.add(id);
    defs.push(`<radialGradient id="${id}"><stop offset="0" stop-color="${color}" stop-opacity="0.55"/><stop offset="0.45" stop-color="${color}" stop-opacity="0.16"/><stop offset="1" stop-color="${color}" stop-opacity="0"/></radialGradient>`);
  }
  circle(cx, cy, r, { fill: `url(#${id})`, op });
}
function glass(x, y, w, h, o = {}) {
  rect(x, y, w, h, { r: o.r || 16, fill: '#FFFFFF', fop: o.fop || 0.035, stroke: o.stroke || '#FFFFFF', sop: o.sop || 0.09, sw: 1 });
}
function chip(x, y, s, color, o = {}) {
  const size = o.size || 12;
  const w = tw(s, size) + 22;
  rect(x, y, w, o.h || 26, { r: (o.h || 26) / 2, fill: color, fop: 0.12, stroke: color, sop: 0.45, sw: 1 });
  text(x + w / 2, y + (o.h || 26) / 2 + size * 0.36, s, { size, fill: color, anchor: 'middle', weight: 500 });
  return w;
}
function arc(cx, cy, r, pct, color, sw) {
  const c = 2 * Math.PI * r;
  circle(cx, cy, r, { stroke: '#FFFFFF', sop: 0.07, sw });
  circle(cx, cy, r, { stroke: color, sw, dash: `${(c * pct).toFixed(1)} ${c.toFixed(1)}`, transform: `rotate(-90 ${cx} ${cy})`, filter: 'url(#glow)', cap: 'round' });
}
function figure(cx, cy, scale = 1, fill = '#2B3766') {
  circle(cx, cy - 22 * scale, 12 * scale, { fill });
  p(`M ${cx - 30 * scale} ${cy + 22 * scale} Q ${cx - 26 * scale} ${cy - 6 * scale} ${cx} ${cy - 8 * scale} Q ${cx + 26 * scale} ${cy - 6 * scale} ${cx + 30 * scale} ${cy + 22 * scale} Z`, { fill });
  p(`M ${cx - 38 * scale} ${cy + 26 * scale} Q ${cx} ${cy + 12 * scale} ${cx + 38 * scale} ${cy + 26 * scale} Q ${cx} ${cy + 34 * scale} ${cx - 38 * scale} ${cy + 26 * scale} Z`, { fill, op: 0.8 });
}
function mountains(x, y, w, h, op, bottom = y + h) {
  const pts = [[0, 0.7], [0.12, 0.35], [0.22, 0.6], [0.34, 0.15], [0.48, 0.55], [0.6, 0.3], [0.72, 0.62], [0.84, 0.25], [1, 0.6]];
  const d = `M ${x} ${bottom} ` + pts.map(([a, b]) => `L ${(x + a * w).toFixed(1)} ${(y + b * h).toFixed(1)}`).join(' ') + ` L ${x + w} ${bottom} Z`;
  p(d, { fill: '#1B2552', op });
}
let seed = 7;
const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);

// ---------- 背景 ----------
defs.push(`<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#060913"/><stop offset="1" stop-color="#0B1026"/></linearGradient>`);
defs.push(`<linearGradient id="app" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0B1022"/><stop offset="1" stop-color="#10173A"/></linearGradient>`);
defs.push(`<linearGradient id="jadeBtn" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${C.jade}"/><stop offset="1" stop-color="${C.jade2}"/></linearGradient>`);
defs.push(`<linearGradient id="jadeBar" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${C.jade2}"/><stop offset="1" stop-color="${C.jade}"/></linearGradient>`);
defs.push(`<linearGradient id="jadePill" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${C.jade}" stop-opacity="0.22"/><stop offset="1" stop-color="${C.jade}" stop-opacity="0.04"/></linearGradient>`);
defs.push(`<filter id="glow" filterUnits="userSpaceOnUse" x="0" y="0" width="${W}" height="${H}"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>`);
defs.push(`<filter id="soft" filterUnits="userSpaceOnUse" x="0" y="0" width="${W}" height="${H}"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>`);
defs.push(`<filter id="blur" filterUnits="userSpaceOnUse" x="0" y="0" width="${W}" height="${H}"><feGaussianBlur stdDeviation="10"/></filter>`);

rect(0, 0, W, H, { fill: 'url(#bg)' });
aura(260, 320, 440, C.jade, 0.22);
aura(1470, 280, 400, C.gold, 0.22);
aura(950, 1010, 520, C.violet, 0.12);
for (let i = 0; i < 90; i++) circle(rnd() * W, rnd() * 760, 0.6 + rnd() * 1.1, { fill: '#FFFFFF', op: (0.15 + rnd() * 0.45).toFixed(2) });
mountains(0, 690, W, 110, 0.45, H);

text(40, 58, '修仙 · 网页版  视觉风格效果图', { size: 30, font: SERIF, fill: C.gold, weight: 700, filter: 'url(#soft)' });
text(40, 88, '风格关键词：墨夜青冥 · 东方仙侠 · 玻璃质感 · 状态氛围灯', { size: 14, fill: C.mist });
text(W - 40, 58, '效果图 v0.1 · 风格示意', { size: 13, fill: C.mist, anchor: 'end' });

// ---------- 桌面端总览 ----------
const BX = 40, BY = 110, BW = 980, BH = 640;
rect(BX, BY, BW, BH, { r: 14, fill: '#0A0E1F', stroke: '#FFFFFF', sop: 0.1, sw: 1 });
rect(BX + 1, BY + 40, BW - 2, BH - 41, { fill: 'url(#app)' });
[C.cinnabar, C.amber, C.jade].forEach((c, i) => circle(BX + 22 + i * 18, BY + 20, 5, { fill: c, op: 0.7 }));
rect(BX + 90, BY + 9, 420, 22, { r: 11, fill: '#FFFFFF', fop: 0.05 });
text(BX + 106, BY + 25, 'https://<服务器域名>/play/', { size: 12, fill: C.mist });

rect(BX + 1, BY + 40, 170, BH - 41, { fill: '#070B1A', fop: 0.6 });
line(BX + 171, BY + 40, BX + 171, BY + BH, { stroke: '#FFFFFF', op: 0.06 });
text(64, 192, '修仙', { size: 26, font: SERIF, fill: C.gold, weight: 700, filter: 'url(#soft)' });
text(124, 191, '网页版', { size: 12, fill: C.mist });
['总览', '修炼', '突破', '背包', '日常', '玩法指引', '消息中心', '我的'].forEach((n, i) => {
  const y = 222 + i * 46;
  if (i === 0) {
    rect(52, y, 146, 38, { r: 10, fill: 'url(#jadePill)', stroke: C.jade, sop: 0.5, sw: 1, filter: 'url(#soft)' });
    rect(52, y + 9, 3, 20, { r: 1.5, fill: C.jade, filter: 'url(#glow)' });
  }
  circle(76, y + 19, 6, { stroke: i === 0 ? C.jade : C.mist, sw: 1.5, op: i === 0 ? 1 : 0.6 });
  text(92, y + 24, n, { size: 14, fill: i === 0 ? C.jade : C.moon, op: i === 0 ? 1 : 0.8, weight: i === 0 ? 600 : 400 });
  if (n === '消息中心') {
    circle(184, y + 19, 9, { fill: C.cinnabar, filter: 'url(#soft)' });
    text(184, y + 23, '3', { size: 11, anchor: 'middle', weight: 700 });
  }
});
text(76, 724, '↩ 回到 QQ', { size: 13, fill: C.mist });

text(232, 190, '道友 青云子，今日灵气充盈', { size: 18, weight: 600 });
let cx = 1000;
const chipR = (s, color) => { const w = tw(s, 12) + 22; cx -= w; chip(cx, 170, s, color); cx -= 10; };
chipR('体力 86 / 100', C.jade);
chipR('灵石 12,480,000', C.gold);

// 角色卡
glass(232, 214, 500, 262, { stroke: C.jade, sop: 0.28 });
aura(322, 326, 120, C.jade, 0.9);
circle(322, 326, 76, { stroke: C.jade, sw: 1, op: 0.25 });
circle(322, 326, 64, { stroke: C.jade, sw: 1.5, op: 0.6, dash: '3 7' });
circle(322, 326, 50, { fill: '#121A38', stroke: C.jade, sw: 1.5, filter: 'url(#soft)' });
figure(322, 334, 0.9);
rect(262, 418, 120, 28, { r: 14, fill: C.jade, fop: 0.14, stroke: C.jade, sop: 0.4 });
circle(280, 432, 4, { fill: C.jade, filter: 'url(#glow)' });
text(330, 437, '修炼中 · 00:42', { size: 12, fill: C.jade, anchor: 'middle', weight: 600 });

text(420, 262, '青云子', { size: 28, font: SERIF, weight: 700 });
const cw = chip(420, 276, '天灵根 · 火', C.jade);
chip(420 + cw + 8, 276, '网页大厅', C.violet);
text(420, 326, '境界', { size: 12, fill: C.mist });
text(420, 352, '感气境 · 中期', { size: 22, font: SERIF, fill: C.gold, weight: 700, filter: 'url(#soft)' });
text(420, 382, '修为', { size: 12, fill: C.mist });
text(716, 382, '2,130 / 3,000', { size: 12, fill: C.moon, anchor: 'end', font: MONO });
rect(420, 392, 296, 8, { r: 4, fill: '#FFFFFF', fop: 0.08 });
rect(420, 392, 210, 8, { r: 4, fill: 'url(#jadeBar)', filter: 'url(#glow)' });
circle(630, 396, 5, { fill: '#DFFFF5', filter: 'url(#glow)' });
rect(424, 422, 136, 40, { r: 10, fill: C.jade, op: 0.45, filter: 'url(#blur)' });
rect(420, 418, 140, 40, { r: 10, fill: 'url(#jadeBtn)' });
text(490, 443, '灵石修炼', { size: 15, fill: '#05261D', anchor: 'middle', weight: 700 });
rect(576, 418, 140, 40, { r: 10, fill: C.gold, fop: 0.08, stroke: C.gold, sop: 0.7, sw: 1 });
text(646, 443, '突破', { size: 15, fill: C.gold, anchor: 'middle', weight: 700 });

// 今日待办
glass(748, 214, 256, 262);
text(768, 248, '今日待办', { size: 16, weight: 600 });
text(984, 248, '3 / 5', { size: 12, fill: C.mist, anchor: 'end', font: MONO });
[['修仙签到', 1], ['新手礼包', 1], ['仙途奇缘', 1], ['悬赏令', 0], ['宗门丹药', 0]].forEach(([n, done], i) => {
  const y = 284 + i * 38;
  if (done) {
    circle(778, y, 8, { fill: C.jade, filter: 'url(#soft)' });
    text(778, y + 4, '✓', { size: 10, fill: '#05261D', anchor: 'middle', weight: 700 });
  } else circle(778, y, 8, { stroke: C.mist, sw: 1.2, op: 0.7 });
  text(796, y + 5, n, { size: 14, op: done ? 0.55 : 1 });
  if (!done) chip(926, y - 11, '回 QQ', C.mist, { size: 11, h: 22 });
});

// 底部三卡
glass(232, 492, 246, 246);
text(252, 524, '突破概率', { size: 16, weight: 600 });
aura(355, 622, 90, C.gold, 0.6);
arc(355, 622, 62, 0.68, C.gold, 9);
text(355, 630, '68%', { size: 28, fill: C.gold, anchor: 'middle', weight: 700, font: MONO, filter: 'url(#soft)' });
text(355, 650, '成功率', { size: 11, fill: C.mist, anchor: 'middle' });
text(355, 716, '直接突破 · 渡厄丹 ×19', { size: 12, fill: C.mist, anchor: 'middle' });

glass(495, 492, 246, 246);
text(515, 524, '最新动态', { size: 16, weight: 600 });
[[C.jade, '修炼结束，修为 +132', '10:42 · 已推送 QQ'], [C.gold, '渡厄突破成功 · 感气境中期', '10:31 · R-…0013'],
  [C.cinnabar, '灵石修炼被拒绝', '灵石不足：需要 9,000，当前 3,200'], [C.violet, '闭关结束，修为 +860', '昨天 23:10']].forEach(([c, a, b], i) => {
  const y = 546 + i * 46;
  rect(515, y, 3, 34, { r: 1.5, fill: c, filter: 'url(#soft)' });
  text(528, y + 14, a, { size: 13 });
  text(528, y + 31, b, { size: 11, fill: i === 2 ? C.cinnabar : C.mist, op: i === 2 ? 0.9 : 1 });
});

glass(758, 492, 246, 246);
text(778, 524, '背包速览', { size: 16, weight: 600 });
text(984, 524, '共 86 件', { size: 12, fill: C.mist, anchor: 'end' });
[C.gold, C.violet, C.blue, C.jade, C.white, C.gold, C.violet, C.blue].forEach((c, i) => {
  const x = 778 + (i % 4) * 54, y = 546 + Math.floor(i / 4) * 54;
  rect(x, y, 44, 44, { r: 8, fill: '#FFFFFF', fop: 0.04, stroke: c, sop: 0.75, sw: 1.2 });
  aura(x + 22, y + 22, 20, c, 0.7);
  p(`M ${x + 22} ${y + 11} L ${x + 31} ${y + 22} L ${x + 22} ${y + 33} L ${x + 13} ${y + 22} Z`, { fill: c, op: 0.8 });
  text(x + 40, y + 41, String([3, 1, 12, 20, 99, 2, 5, 8][i]), { size: 10, fill: C.moon, anchor: 'end', font: MONO });
});
text(778, 674, '描边颜色表示物品品阶', { size: 11, fill: C.mist });
text(778, 714, '打开背包 →', { size: 13, fill: C.jade, weight: 600 });

// ---------- 手机端 ----------
function phone(x, title) {
  const y = 110, w = 264, h = 580;
  rect(x, y, w, h, { r: 36, fill: '#05070F', stroke: '#FFFFFF', sop: 0.14, sw: 2 });
  rect(x + 8, y + 8, w - 16, h - 16, { r: 29, fill: 'url(#app)' });
  rect(x + w / 2 - 40, y + 16, 80, 20, { r: 10, fill: '#05070F' });
  text(x + 30, y + 31, '9:41', { size: 11, weight: 600 });
  text(x + 28, y + 70, '✕', { size: 14, fill: C.mist });
  text(x + w / 2, y + 70, title, { size: 15, weight: 600, anchor: 'middle' });
  text(x + w - 28, y + 70, '···', { size: 14, fill: C.mist, anchor: 'end' });
  line(x + 8, y + 86, x + w - 8, y + 86, { stroke: '#FFFFFF', op: 0.06 });
  return { y, w, h };
}

// 修炼中
let X = 1052;
phone(X, '修炼');
mountains(X + 8, 520, 248, 90, 0.35);
const pc = X + 132;
aura(pc, 296, 140, C.jade, 1);
arc(pc, 296, 84, 0.7, C.jade, 6);
circle(pc, 296, 70, { stroke: C.jade, sw: 1, op: 0.4, dash: '2 6' });
figure(pc, 304, 1.05, '#33427A');
text(pc, 428, '00:42', { size: 34, weight: 600, anchor: 'middle', font: MONO, filter: 'url(#soft)' });
text(pc, 452, '修炼中 · 到点自动结算', { size: 12, fill: C.jade, anchor: 'middle' });
glass(X + 20, 472, 224, 72, { r: 12 });
[['开始时间', '10:41:18'], ['结果推送', 'QQ 私聊 + 消息中心']].forEach(([k, v], i) => {
  text(X + 34, 500 + i * 28, k, { size: 12, fill: C.mist });
  text(X + 230, 500 + i * 28, v, { size: 12, anchor: 'end' });
});
rect(X + 20, 560, 224, 42, { r: 12, fill: '#FFFFFF', fop: 0.06, stroke: '#FFFFFF', sop: 0.08 });
text(pc, 586, '修炼中…', { size: 14, fill: C.mist, anchor: 'middle' });
line(X + 8, 624, X + 256, 624, { stroke: '#FFFFFF', op: 0.06 });
['总览', '修炼', '背包', '消息', '我的'].forEach((n, i) => {
  const tx = X + 8 + 248 / 10 * (2 * i + 1);
  const on = i === 1;
  if (on) circle(tx, 636, 3, { fill: C.jade, filter: 'url(#glow)' });
  circle(tx, 650, 7, { stroke: on ? C.jade : C.mist, sw: 1.4, op: on ? 1 : 0.6 });
  text(tx, 674, n, { size: 11, fill: on ? C.jade : C.mist, anchor: 'middle', weight: on ? 600 : 400 });
});

// 突破成功
X = 1340;
phone(X, '突破结果');
const gc = X + 132;
aura(gc, 262, 150, C.gold, 1);
for (let i = 0; i < 18; i++) {
  const a = (Math.PI * 2 * i) / 18;
  const r2 = i % 2 ? 98 : 118;
  line(gc + Math.cos(a) * 60, 262 + Math.sin(a) * 60, gc + Math.cos(a) * r2, 262 + Math.sin(a) * r2, { stroke: C.gold, sw: 2, op: 0.4 });
}
circle(gc, 262, 46, { fill: C.gold, fop: 0.12, stroke: C.gold, sw: 2, filter: 'url(#glow)' });
text(gc, 276, '破', { size: 40, font: SERIF, fill: C.gold, anchor: 'middle', weight: 700, filter: 'url(#soft)' });
text(gc, 366, '突破成功', { size: 30, font: SERIF, fill: C.gold, anchor: 'middle', weight: 700, filter: 'url(#glow)' });
text(gc, 394, '感气境初期 → 感气境中期', { size: 13, anchor: 'middle' });
glass(X + 20, 412, 224, 118, { r: 12, stroke: C.gold, sop: 0.25 });
[['修为', '2,130'], ['渡厄丹', '20 → 19'], ['回执号', 'R-20261229-0013']].forEach(([k, v], i) => {
  text(X + 34, 442 + i * 32, k, { size: 12, fill: C.mist });
  text(X + 230, 442 + i * 32, v, { size: 12, anchor: 'end', font: MONO });
});
rect(X + 20, 542, 224, 32, { r: 10, fill: C.jade, fop: 0.1, stroke: C.jade, sop: 0.35 });
circle(X + 38, 558, 4, { fill: C.jade, filter: 'url(#glow)' });
text(X + 50, 562, '已同步推送到 QQ 私聊', { size: 12, fill: C.jade });
rect(X + 24, 590, 216, 40, { r: 12, fill: C.jade, op: 0.4, filter: 'url(#blur)' });
rect(X + 20, 586, 224, 40, { r: 12, fill: 'url(#jadeBtn)' });
text(gc, 611, '继续修炼', { size: 14, fill: '#05261D', anchor: 'middle', weight: 700 });
rect(X + 20, 636, 224, 36, { r: 12, stroke: '#FFFFFF', sop: 0.18, sw: 1 });
text(gc, 659, '回到 QQ', { size: 13, fill: C.moon, anchor: 'middle' });

// ---------- 规范区 ----------
glass(40, 780, 600, 370);
text(64, 818, '色板', { size: 20, font: SERIF, fill: C.gold, weight: 700 });
text(116, 817, '深色为主；浅色「宣纸」主题列为 P2', { size: 12, fill: C.mist });
[['墨夜', C.night, '页面背景'], ['玄青', C.panel, '卡片 / 面板（半透明玻璃）'], ['青玉', C.jade, '主色：可操作、修炼、成功'], ['鎏金', C.gold, '境界、稀有、突破、灵石'],
  ['朱砂', C.cinnabar, '已拒绝、危险操作、扣除'], ['紫霞', C.violet, '闭关、秘境、P1 玩法'], ['月白', C.moon, '正文'], ['雾灰', C.mist, '次要文字、说明']].forEach(([n, c, u], i) => {
  const x = 64 + (i % 2) * 290, y = 846 + Math.floor(i / 2) * 72;
  if (i > 1 && i < 6) rect(x - 2, y - 2, 56, 56, { r: 12, fill: c, op: 0.35, filter: 'url(#blur)' });
  rect(x, y, 52, 52, { r: 10, fill: c, stroke: '#FFFFFF', sop: 0.15, sw: 1 });
  text(x + 68, y + 21, n, { size: 15, weight: 600 });
  text(x + 104, y + 21, c, { size: 12, fill: C.mist, font: MONO });
  text(x + 68, y + 43, u, { size: 12, fill: C.mist });
});

glass(656, 780, 600, 370);
text(680, 818, '氛围灯', { size: 20, font: SERIF, fill: C.gold, weight: 700 });
text(752, 817, '光晕颜色随角色状态变化，只表达状态，不暗示结果', { size: 12, fill: C.mist });
[['常态 · 淡青微光', C.calm, ['静止柔光，几乎不打扰']], ['修炼中 · 青玉呼吸', C.jade, ['约 4 秒一次明暗呼吸', '到点结算后熄灭']],
  ['闭关 · 紫霞流转', C.violet, ['光晕缓慢绕行', '出关后切回常态']], ['突破 · 鎏金迸发', C.gold, ['成功：迸发后化为余晖', '失败：光晕暗下，不闪红']],
  ['已拒绝 · 朱砂一闪', C.cinnabar, ['边框闪一次后恢复', '同时显示具体原因']], ['结果未知 · 琥珀静止', C.amber, ['不做动画', '提示先查看状态再重试']]].forEach(([n, c, rule], i) => {
  const ox = 756 + (i % 3) * 200, oy = 880 + Math.floor(i / 3) * 140;
  aura(ox, oy, 60, c, 1);
  circle(ox, oy, 24, { fill: c, op: 0.35, filter: 'url(#blur)' });
  circle(ox, oy, 12, { fill: c, filter: 'url(#glow)' });
  text(ox, oy + 50, n, { size: 14, weight: 600, anchor: 'middle' });
  rule.forEach((r, j) => text(ox, oy + 70 + j * 16, r, { size: 11, fill: C.mist, anchor: 'middle' }));
});

glass(1272, 780, 328, 370);
text(1296, 818, '字体与质感', { size: 20, font: SERIF, fill: C.gold, weight: 700 });
text(1296, 852, '标题 · 宋体', { size: 12, fill: C.mist });
text(1296, 890, '青云直上', { size: 30, font: SERIF, fill: C.gold, weight: 700, filter: 'url(#soft)' });
text(1296, 922, '正文 · 系统无衬线', { size: 12, fill: C.mist });
text(1296, 946, '苹方 / 系统字体，14–16px', { size: 14 });
text(1296, 978, '数字 · 等宽', { size: 12, fill: C.mist });
text(1296, 1006, '12,480,000', { size: 22, font: MONO, weight: 600 });
text(1296, 1040, '质感', { size: 12, fill: C.mist });
['· 半透明玻璃卡片，细描边，圆角 12–16', '· 主按钮青玉渐变发光，次按钮描边', '· 山影、星点底纹，透明度不超过 8%', '· 系统开启“减少动态效果”时光晕静止'].forEach((s, i) => {
  text(1296, 1064 + i * 22, s, { size: 12, fill: i === 3 ? C.jade : C.moon, op: i === 3 ? 0.9 : 0.85 });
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
