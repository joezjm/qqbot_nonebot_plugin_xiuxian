#!/usr/bin/env node
'use strict';
// Web 玩家端线稿原型图生成脚本：仅依赖 Node 内置模块，输出 SVG 到本目录。
// 用法：node 生成原型图.js
// 预览 PNG：for f in *.svg; do rsvg-convert -w 1640 "$f" -o "${f%.svg}.png"; done

const fs = require('fs');
const path = require('path');

const FONT = "'PingFang SC','Hiragino Sans GB','Microsoft YaHei',sans-serif";
const INK = '#333333';
const SOFT = '#8a8a8a';
const LINE = '#bdbdbd';
const FILL = '#f2f2f2';
const NOTE = '#d0453a';
const W = 1640;
const H = 900;
const B = { x: 30, y: 70, w: 1200, h: 800 };
const NAV = [
  ['总览', 'P0'], ['修炼', 'P0'], ['突破', 'P0'], ['背包', 'P0'], ['日常', 'P0'],
  ['功法', 'P1'], ['宗门', 'P1'], ['历练', 'P1'], ['坊市', 'P1'], ['排行榜', 'P1'],
  ['消息', 'P0'], ['设置', 'P0'],
];

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const tw = (s, size) => [...String(s)].reduce((a, c) => a + (c.codePointAt(0) > 0x2e80 ? size : size * 0.6), 0);

function wrap(s, max, size) {
  const out = [];
  let cur = '';
  for (const c of String(s)) {
    if (tw(cur + c, size) > max && !'，。；：、）」』！？,.;:)'.includes(c)) {
      out.push(cur);
      cur = c;
    } else {
      cur += c;
    }
  }
  if (cur) out.push(cur);
  return out;
}

class Sheet {
  constructor(file, title) {
    this.file = file;
    this.title = title;
    this.el = [];
  }

  push(s) {
    this.el.push(s);
  }

  rect(x, y, w, h, o = {}) {
    const { r = 6, fill = '#fff', stroke = INK, sw = 1.5, dash } = o;
    this.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"${dash ? ` stroke-dasharray="${dash}"` : ''}/>`);
  }

  line(x1, y1, x2, y2, o = {}) {
    const { stroke = INK, sw = 1.5, dash } = o;
    this.push(`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${stroke}" stroke-width="${sw}"${dash ? ` stroke-dasharray="${dash}"` : ''}/>`);
  }

  circle(cx, cy, r, o = {}) {
    const { fill = '#fff', stroke = INK, sw = 1.5, dash } = o;
    this.push(`<circle cx="${cx}" cy="${cy}" r="${r}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"${dash ? ` stroke-dasharray="${dash}"` : ''}/>`);
  }

  text(x, y, s, o = {}) {
    const { size = 14, weight = 400, anchor = 'start', color = INK, lh = size * 1.5 } = o;
    const lines = Array.isArray(s) ? s : [s];
    lines.forEach((t, i) => {
      this.push(`<text x="${x}" y="${y + i * lh}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}" fill="${color}">${esc(t)}</text>`);
    });
    return lines.length * lh;
  }

  para(x, y, s, max, o = {}) {
    return this.text(x, y, wrap(s, max, o.size || 14), o);
  }

  btn(x, y, w, h, label, o = {}) {
    const { kind = 'default', size = 14 } = o;
    const fill = kind === 'primary' ? '#444' : '#fff';
    const color = kind === 'primary' ? '#fff' : kind === 'disabled' ? SOFT : INK;
    this.rect(x, y, w, h, { r: 6, fill, stroke: kind === 'disabled' ? LINE : INK, dash: kind === 'disabled' ? '4 3' : undefined });
    this.text(x + w / 2, y + h / 2 + size * 0.36, label, { size, anchor: 'middle', color, weight: kind === 'primary' ? 600 : 400 });
  }

  chip(x, y, label, o = {}) {
    const size = o.size || 12;
    const w = tw(label, size) + 18;
    const h = size + 12;
    this.rect(x, y, w, h, { r: h / 2, fill: o.fill || FILL, stroke: o.stroke || LINE, dash: o.dash });
    this.text(x + w / 2, y + h / 2 + size * 0.36, label, { size, anchor: 'middle', color: o.color || INK });
    return w;
  }

  input(x, y, w, h, ph, o = {}) {
    this.rect(x, y, w, h, { r: 4, stroke: '#777' });
    this.text(x + 12, y + h / 2 + 5, o.value || ph, { size: 14, color: o.value ? INK : SOFT });
  }

  img(x, y, w, h) {
    this.rect(x, y, w, h, { r: 4, fill: FILL, stroke: LINE });
    this.line(x, y, x + w, y + h, { stroke: LINE, sw: 1 });
    this.line(x + w, y, x, y + h, { stroke: LINE, sw: 1 });
  }

  avatar(cx, cy, r) {
    this.circle(cx, cy, r, { fill: FILL, stroke: LINE });
    this.circle(cx, cy - r * 0.25, r * 0.32, { fill: '#fff', stroke: LINE });
    this.push(`<path d="M ${cx - r * 0.6} ${cy + r * 0.62} Q ${cx} ${cy + r * 0.05} ${cx + r * 0.6} ${cy + r * 0.62}" fill="none" stroke="${LINE}" stroke-width="1.5"/>`);
  }

  progress(x, y, w, h, ratio) {
    this.rect(x, y, w, h, { r: h / 2, fill: FILL, stroke: INK, sw: 1.2 });
    this.rect(x, y, Math.max(h, w * ratio), h, { r: h / 2, fill: '#888', stroke: 'none' });
  }

  checkbox(x, y, checked, label, o = {}) {
    this.rect(x, y, 16, 16, { r: 3 });
    if (checked) {
      this.push(`<path d="M ${x + 3} ${y + 8} L ${x + 7} ${y + 12} L ${x + 13} ${y + 4}" fill="none" stroke="${INK}" stroke-width="2"/>`);
    }
    if (label) this.text(x + 26, y + 13, label, { size: o.size || 14, color: o.color || INK });
  }

  card(x, y, w, h, title, o = {}) {
    this.rect(x, y, w, h, { r: 10, dash: o.dash, stroke: o.stroke || INK });
    if (title) {
      this.text(x + 18, y + 32, title, { size: 16, weight: 600 });
      this.line(x + 18, y + 46, x + w - 18, y + 46, { stroke: LINE, sw: 1 });
    }
  }

  note(n, x, y) {
    this.circle(x, y, 11, { fill: NOTE, stroke: 'none' });
    this.text(x, y + 4.5, String(n), { size: 13, weight: 700, anchor: 'middle', color: '#fff' });
  }

  notes(items) {
    this.rect(1260, 70, 350, 800, { r: 10, stroke: LINE });
    this.text(1280, 106, '标注说明', { size: 18, weight: 700 });
    let y = 146;
    items.forEach((t, i) => {
      this.note(i + 1, 1290, y - 5);
      const used = this.para(1310, y, t, 280, { size: 14, lh: 22 });
      y += used + 16;
    });
  }

  browser(url) {
    const { x, y, w, h } = B;
    this.rect(x, y, w, h, { r: 10, sw: 2 });
    this.line(x, y + 40, x + w, y + 40);
    [0, 1, 2].forEach((i) => this.circle(x + 20 + i * 18, y + 20, 5));
    this.rect(x + 90, y + 9, w - 180, 22, { r: 11, fill: FILL, stroke: LINE });
    this.text(x + 106, y + 25, url, { size: 12, color: SOFT });
  }

  shell(active, o = {}) {
    this.browser(o.url || 'https://<服务器域名>/play/');
    this.line(30, 166, 1230, 166);
    this.text(50, 145, '修仙 · 网页版', { size: 18, weight: 700 });
    if (o.noChar) {
      this.text(240, 145, '尚未踏入仙途', { size: 15, color: SOFT });
    } else {
      this.text(230, 145, '青云子', { size: 15, weight: 700 });
      this.chip(290, 127, '感气境初期');
      this.text(420, 145, '灵石', { size: 14, color: SOFT });
      this.text(456, 145, '12,345,678', { size: 15, weight: 700 });
      this.text(590, 145, '体力', { size: 14, color: SOFT });
      this.text(626, 145, '80 / 100', { size: 15, weight: 700 });
    }
    this.chip(1070, 126, '消息');
    this.circle(1112, 128, 8, { fill: INK, stroke: 'none' });
    this.text(1112, 132, '3', { size: 10, weight: 700, anchor: 'middle', color: '#fff' });
    this.avatar(1180, 138, 15);
    this.text(1204, 143, '▾', { size: 12, color: SOFT });
    this.line(200, 166, 200, 870);
    NAV.forEach(([label, level], i) => {
      const y = 186 + i * 48;
      const on = label === active;
      if (on) this.rect(38, y, 154, 40, { r: 6, fill: '#e6e6e6', stroke: 'none' });
      this.text(60, y + 26, label, { size: 15, weight: on ? 700 : 400, color: o.noChar && !on ? SOFT : INK });
      if (level !== 'P0') this.chip(146, y + 11, level, { size: 10, color: SOFT, fill: '#fff' });
    });
  }

  svg() {
    return [
      `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" font-family="${FONT}">`,
      `<rect width="${W}" height="${H}" fill="#fafafa"/>`,
      `<text x="30" y="46" font-size="22" font-weight="700" fill="${INK}">${esc(this.title)}</text>`,
      `<text x="${W - 30}" y="46" font-size="13" text-anchor="end" fill="${SOFT}">Web 玩家端原型 · 线稿 v0.9 · 2026-12-29</text>`,
      ...this.el,
      '</svg>',
      '',
    ].join('\n');
  }
}

function stepNo(s, x, y, n, t, size = 15) {
  s.circle(x + 10, y - 5, 10, { fill: INK, stroke: 'none' });
  s.text(x + 10, y, String(n), { size: 12, weight: 700, anchor: 'middle', color: '#fff' });
  s.text(x + 28, y, t, { size, weight: 600 });
}

function sheetEntry() {
  const s = new Sheet('01-进入与登录态校验.svg', '01 进入与登录态校验（仅手机 QQ · QQ 互联，无账号密码）');
  let x = 40;
  phoneFrame(s, x);
  s.rect(x + 16, 112, 328, 30, { r: 15, fill: FILL, stroke: LINE });
  s.text(x + 32, 132, '<服务器域名>/play（普通浏览器）', { size: 12, color: SOFT });
  s.line(x, 152, x + 360, 152, { stroke: LINE, sw: 1 });
  s.circle(x + 180, 232, 40, { sw: 3 });
  s.text(x + 180, 246, 'Q', { size: 36, weight: 700, anchor: 'middle' });
  s.text(x + 180, 314, '请在手机 QQ 中打开', { size: 20, weight: 700, anchor: 'middle' });
  s.para(x + 180, 346, '修仙网页版只支持从手机 QQ 进入：在 QQ 里向修仙机器人发送「网页」，点击回复中的链接。', 300, { size: 13, color: SOFT, anchor: 'middle', lh: 22 });
  s.btn(x + 24, 424, 312, 46, '打开手机 QQ', { kind: 'primary' });
  s.btn(x + 24, 482, 312, 46, '复制指令「网页」');
  s.text(x + 180, 566, '在电脑上看到此页？用手机 QQ 扫码打开', { size: 12, color: SOFT, anchor: 'middle' });
  s.img(x + 120, 582, 120, 120);
  s.text(x + 180, 740, '没有账号密码登录，也没有网页注册', { size: 12, color: SOFT, anchor: 'middle' });

  x = 450;
  qqBrowser(s, x, 'QQ 授权登录');
  s.chip(x + 16, 164, '示意 · 以 QQ 实际授权页为准', { dash: '4 3', fill: '#fff', color: SOFT });
  s.avatar(x + 120, 252, 32);
  s.text(x + 180, 260, '⇄', { size: 22, anchor: 'middle', color: SOFT });
  s.img(x + 208, 220, 64, 64);
  s.text(x + 180, 330, '修仙网页版', { size: 20, weight: 700, anchor: 'middle' });
  s.text(x + 180, 356, '申请使用你的 QQ 身份登录', { size: 13, color: SOFT, anchor: 'middle' });
  s.rect(x + 16, 380, 328, 128, { r: 10 });
  ['获取你的 QQ 头像、昵称', '确认你与游戏角色是同一 QQ 账号', '不获取 QQ 密码和聊天记录'].forEach((t, i) => {
    s.text(x + 34, 418 + i * 34, '✓', { size: 14, weight: 700 });
    s.text(x + 58, 418 + i * 34, t, { size: 13 });
  });
  s.btn(x + 24, 536, 312, 48, 'QQ 授权登录', { kind: 'primary', size: 16 });
  s.btn(x + 24, 596, 312, 44, '取消');
  s.para(x + 180, 676, '手 Q 已登录，不输入任何账号密码；能否免确认（静默授权）以平台实测为准。', 296, { size: 12, color: SOFT, anchor: 'middle', lh: 20 });
  arrow(s, 402, 560, 446, 560);
  arrow(s, 812, 560, 856, 560);

  x = 860;
  qqBrowser(s, x, '修仙 · 网页版');
  s.text(x + 16, 182, '服务端向 QQ 互联校验登录态后：', { size: 13, weight: 600 });
  [
    ['✓', '校验通过，与链接角色一致', '进入「以 QQ 角色进入」确认页（见 11）。'],
    ['!', 'QQ 身份与链接角色不一致', '该链接属于其他 QQ 账号的角色，无法进入。请用自己的 QQ 向机器人发送「网页」。'],
    ['?', '这个 QQ 还没有修仙角色', '进入新玩家引导：添加机器人好友、私聊「我要修仙」（见 02）。'],
    ['×', '授权已取消 / 登录态校验未通过', '可重新授权；仍失败时回 QQ 发送「网页」重新获取，并显示定位号。'],
  ].forEach(([icon, title, desc], i) => {
    const y = 198 + i * 138;
    s.rect(x + 16, y, 328, 124, { r: 10, sw: i === 0 ? 3 : 1.5 });
    s.circle(x + 42, y + 30, 13);
    s.text(x + 42, y + 35, icon, { size: 14, weight: 700, anchor: 'middle' });
    s.text(x + 66, y + 35, title, { size: 14, weight: 700 });
    s.para(x + 32, y + 66, desc, 296, { size: 12, color: SOFT, lh: 20 });
  });
  s.text(x + 180, 770, '逐项给出原因和下一步，不笼统写“登录失败”', { size: 12, color: SOFT, anchor: 'middle' });

  s.note(1, 70, 308);
  s.note(2, 70, 447);
  s.note(3, 470, 560);
  s.note(4, 878, 232);
  s.note(5, 878, 370);
  s.note(6, 878, 646);
  s.notes([
    '一期只做 H5，只认手机 QQ 内打开；电脑和普通手机浏览器打开时显示本页，不建立会话。环境识别只用于引导，合法性以服务端校验为准。',
    '「打开手机 QQ」尝试拉起手 Q（方式待验证），失败时扫码或回 QQ 发「网页」。',
    '在手 Q 内打开时发起 QQ 互联授权取得登录态；服务端向 QQ 互联校验合法后才认定身份，不信任页面传入的 openid、QQ 号或玩家 ID。',
    '互联身份必须与链接所属角色是同一 QQ 账号（QQ 官方机器人按 Union_openid 比对）；Union_openid 开通前使用临时票据查阅模式（见 17）。',
    '身份不一致时拒绝并说明原因；他人打开转发的链接也会在这一步被拒绝。',
    '授权取消、校验失败、未建角色、网页登录被停用分别给出具体原因；未知异常给安全定位号。',
  ]);
  return s;
}

function sheetOnboard() {
  const s = new Sheet('02-新玩家引导.svg', '02 新玩家引导（手Q 内 H5 → 加机器人好友 → 创建角色 → 回到 H5）');
  let x = 40;
  qqBrowser(s, x, '修仙 · 网页版');
  s.img(x + 100, 176, 160, 110);
  s.text(x + 180, 320, '这个 QQ 还没有修仙角色', { size: 20, weight: 700, anchor: 'middle' });
  s.text(x + 180, 348, 'QQ 互联已校验 · 角色需要先在 QQ 中创建', { size: 12, color: SOFT, anchor: 'middle' });
  s.rect(x + 16, 370, 328, 150, { r: 10 });
  ['添加修仙机器人为 QQ 好友', '私聊发送「我要修仙」', '发送「网页」，点链接回来'].forEach((t, i) => stepNo(s, x + 32, 406 + i * 42, i + 1, t, 14));
  s.btn(x + 16, 540, 328, 50, '打开机器人资料页添加好友', { kind: 'primary', size: 16 });
  s.text(x + 180, 616, '没有跳转？长按识别二维码添加', { size: 12, color: SOFT, anchor: 'middle' });
  s.img(x + 130, 632, 100, 100);
  s.text(x + 180, 762, '无需注册、无需账号密码', { size: 13, color: SOFT, anchor: 'middle' });
  arrow(s, 402, 565, 446, 565);

  x = 450;
  qqChat(s, x, '机器人资料');
  s.avatar(x + 180, 236, 46);
  s.text(x + 180, 318, '修仙机器人', { size: 20, weight: 700, anchor: 'middle' });
  s.chip(x + 152, 330, '机器人');
  s.text(x + 180, 378, '修仙文字游戏 · 群聊与私聊可用', { size: 12, color: SOFT, anchor: 'middle' });
  s.rect(x + 16, 400, 328, 112, { r: 10 });
  [['简介', '在 QQ 里修仙，网页查看更多'], ['可用场景', '群聊 @ 机器人 / 私聊'], ['说明', '样式以 QQ 实际页面为准（示意）']].forEach(([k, v], i) => {
    s.text(x + 32, 430 + i * 30, k, { size: 12, color: SOFT });
    s.text(x + 110, 430 + i * 30, v, { size: 13 });
  });
  s.btn(x + 16, 540, 328, 50, '添加好友', { kind: 'primary', size: 16 });
  s.btn(x + 16, 602, 328, 44, '发消息');
  arrow(s, 812, 565, 856, 565);

  x = 860;
  qqChat(s, x, '修仙机器人');
  const ub = (y, t) => {
    const w = tw(t, 13) + 24;
    s.rect(x + 306 - w, y, w, 34, { r: 10, fill: '#e6e6e6', stroke: 'none' });
    s.text(x + 306 - w / 2, y + 22, t, { size: 13, anchor: 'middle' });
    s.avatar(x + 332, y + 17, 14);
  };
  ub(172, '我要修仙');
  s.avatar(x + 30, 236, 14);
  s.rect(x + 52, 222, 292, 150, { r: 10 });
  ['恭喜踏入仙途！', '道号：青云子', '灵根：天灵根 · 火', '境界：江湖好手 · 修为 100', '发送「网页」打开修仙网页版'].forEach((t, i) => {
    s.text(x + 68, 248 + i * 26, t, { size: 13, weight: i === 0 ? 700 : 400, color: i === 4 ? SOFT : INK });
  });
  ub(392, '网页');
  s.avatar(x + 30, 452, 14);
  s.rect(x + 52, 438, 292, 106, { r: 10 });
  s.text(x + 68, 466, '你的修仙网页入口（5 分钟内有效）', { size: 13 });
  s.btn(x + 68, 484, 260, 40, '进入修仙网页版 ↗', { kind: 'primary' });
  s.text(x + 180, 580, '→ 进入 H5 并确认角色（见 11）', { size: 12, color: SOFT, anchor: 'middle' });
  s.input(x + 16, 790, 280, 40, '发消息…');

  s.note(1, 424, 320);
  s.note(2, 424, 530);
  s.note(3, 1240, 190);
  s.note(4, 1240, 504);
  s.note(5, 424, 770);
  s.notes([
    '在手 Q 内打开 H5、QQ 互联校验通过但该 QQ 没有角色时进入引导页（见 01）；一期不提供网页注册。',
    '点击按钮在手 Q 内打开机器人资料页；打不开时展示二维码。跳转方式与机器人添加链接以平台实测为准。',
    '添加好友后在私聊发送「我要修仙」创建角色，建档规则不变。',
    '发送「网页」获得一次性入口链接，点击进入 H5（见 11）；网页只查看状态，所有操作仍在这个对话框中发指令完成（见 14）。',
    '电脑或普通手机浏览器打开时不进入本页，只显示「请在手机 QQ 中打开」（见 01）。',
  ]);
  return s;
}

function sheetWebPush() {
  const s = new Sheet('二期/16-网页操作结果推送QQ.svg', '16（一期不做）网页操作结果同步推送 QQ');
  let x = 40;
  qqBrowser(s, x, '突破结果');
  s.circle(x + 180, 220, 36, { sw: 3 });
  s.text(x + 180, 232, '✓', { size: 30, weight: 700, anchor: 'middle' });
  s.text(x + 180, 292, '突破成功', { size: 22, weight: 700, anchor: 'middle' });
  s.text(x + 180, 320, '感气境初期 → 感气境中期', { size: 14, anchor: 'middle' });
  s.rect(x + 16, 344, 328, 130, { r: 10 });
  [['修为', '2,130 → 2,130'], ['渡厄丹', '20 → 19'], ['回执号', 'R-20261229-0013']].forEach(([k, v], i) => {
    s.text(x + 32, 380 + i * 34, k, { size: 13, color: SOFT });
    s.text(x + 328, 380 + i * 34, v, { size: 13, weight: 600, anchor: 'end' });
  });
  s.rect(x + 16, 490, 328, 60, { r: 10, fill: FILL, stroke: LINE });
  s.text(x + 32, 526, '已同步推送到 QQ 私聊', { size: 14 });
  s.chip(x + 270, 508, '已推送');
  s.btn(x + 16, 572, 328, 46, '继续修炼', { kind: 'primary' });
  s.btn(x + 16, 630, 328, 46, '回到 QQ');
  arrow(s, 402, 520, 446, 520);

  x = 450;
  qqChat(s, x, '修仙机器人');
  const push = (y, h, lines, btn) => {
    s.avatar(x + 30, y + 14, 14);
    s.rect(x + 52, y, 292, h, { r: 10 });
    lines.forEach((t, i) => s.text(x + 68, y + 26 + i * 24, t, { size: 13, weight: i === 0 ? 700 : 400, color: i === 0 ? INK : (i === lines.length - 1 && !btn ? SOFT : INK) }));
    if (btn) s.btn(x + 68, y + h - 40, 120, 30, btn, { size: 12 });
  };
  push(170, 128, ['【网页操作】渡厄突破成功', '感气境初期 → 感气境中期', '渡厄丹 20 → 19 · R-…0013'], '查看详情 ↗');
  s.text(x + 180, 322, '10:31', { size: 11, color: SOFT, anchor: 'middle' });
  push(334, 104, ['【网页操作】灵石修炼', '消耗 9,000 灵石，修为 +900'], '查看详情 ↗');
  push(452, 80, ['【网页操作】灵石修炼被拒绝', '灵石不足：需要 9,000，当前 3,200']);
  push(546, 80, ['【定时结算】修炼结束', '获得修为 132（原有推送，不重复发送）']);
  s.input(x + 16, 790, 280, 40, '发消息…');

  x = 860;
  qqBrowser(s, x, '突破结果');
  s.text(x + 180, 196, '突破成功 · 感气境中期', { size: 16, weight: 700, anchor: 'middle' });
  s.text(x + 180, 220, '回执号 R-20261229-0013', { size: 12, color: SOFT, anchor: 'middle' });
  s.text(x + 16, 262, '推送异常的两种提示（示意）', { size: 12, color: SOFT });
  s.rect(x + 16, 276, 328, 160, { r: 10, dash: '6 4' });
  s.text(x + 32, 306, '未添加机器人好友，无法推送', { size: 14, weight: 700 });
  s.para(x + 32, 332, '本次结果已保存在消息中心；添加好友后，后续网页操作结果会推送到 QQ。', 296, { size: 12, color: SOFT, lh: 20 });
  s.btn(x + 32, 384, 140, 36, '去添加好友', { size: 13 });
  s.rect(x + 16, 452, 328, 140, { r: 10, dash: '6 4' });
  s.text(x + 32, 482, 'QQ 推送未送达', { size: 14, weight: 700 });
  s.para(x + 32, 508, '推送失败不影响本次结算，结果以本页和消息中心为准；系统不会因此重新执行操作。', 296, { size: 12, color: SOFT, lh: 20 });
  s.btn(x + 16, 620, 328, 46, '查看消息中心');

  s.note(1, 424, 470);
  s.note(2, 424, 232);
  s.note(3, 834, 600);
  s.note(4, 1240, 470);
  s.note(5, 1240, 300);
  s.notes([
    '网页里每次写操作得到最终结果后，同步推送一条摘要到该玩家的 QQ 私聊，并带“查看详情”链接回到网页。',
    '推送注明【网页操作】，包含结果、关键数值变化和回执号；业务拒绝也推送，并带具体原因。',
    '原有定时结算 / 提醒推送保持不变；同一结果只推送一次，不因网页和 QQ 两端重复发送。',
    '推送只是附加通知：推送失败不改变业务结果，也不重新执行操作；结果页标明推送状态。',
    '未加机器人好友，或平台不允许主动推送时，结果只保存在消息中心并提示添加好友（QQ 官方机器人主动消息能力待验证）。',
  ]);
  return s;
}

function sheetTicketView() {
  const s = new Sheet('17-H5-临时票据查阅模式.svg', '17 H5 · 一期 MVP：总览 / 日常 / 排行榜（主稿）');
  const MVP_TABS = ['总览', '日常', '排行榜', '背包'];
  const BADGE = { 日常: 7 };
  const banner = (x) => {
    s.rect(x + 12, 158, 336, 26, { r: 6, dash: '5 4', fill: FILL });
    s.text(x + 22, 175, '只能查看，操作请回 QQ', { size: 11, weight: 700 });
    s.text(x + 338, 175, '剩余 23:41', { size: 11, color: SOFT, anchor: 'end' });
  };
  const secTitle = (x, y, t, more) => {
    s.text(x + 22, y, t, { size: 12, weight: 700 });
    if (more) s.text(x + 338, y, more, { size: 10, color: SOFT, anchor: 'end' });
  };
  const cell = (cx, cy, k, v) => {
    s.text(cx, cy, k, { size: 9.5, color: SOFT });
    s.text(cx, cy + 15, v, { size: 11.5, weight: 600 });
  };

  // 屏 1：总览（角色档案）首屏 ①–⑤
  let x = 40;
  qqBrowser(s, x, '角色档案');
  banner(x);
  s.avatar(x + 36, 214, 20);
  s.text(x + 64, 208, '青云子', { size: 16, weight: 700 });
  const cw = s.chip(x + 120, 194, '问道者', { size: 10 });
  s.chip(x + 126 + cw, 194, '感气境初期', { size: 10 });
  s.text(x + 64, 228, '天灵根 · 火 +150%　青云宗 · 外门弟子　第 128 位', { size: 10, color: SOFT });

  s.rect(x + 12, 242, 336, 74, { r: 8 });
  secTitle(x, 260, '② 修为与突破', '修为与突破 ›');
  s.text(x + 22, 282, '1,250 / 2,000', { size: 15, weight: 700 });
  s.text(x + 140, 282, '→ 感气境中期', { size: 10, color: SOFT });
  s.progress(x + 22, 290, 316, 8, 0.625);
  s.text(x + 22, 310, '还需750修为可突破！　突破概率 52%', { size: 10 });

  s.rect(x + 12, 322, 336, 46, { r: 8 });
  [['灵石', '12,345,678'], ['战力', '1,520'], ['体力', '80 · +1/分'], ['修为 / 灵石排行', '#32 / #15']].forEach(([k, v], i) => {
    cell(x + 22 + [0, 84, 150, 240][i], 338, k, v);
  });

  s.rect(x + 12, 374, 336, 34, { r: 8 });
  s.text(x + 22, 396, '④ 当前状态：修炼中 · 剩余 00:42', { size: 11.5, weight: 600 });
  s.text(x + 338, 396, '修炼状态 ›', { size: 10, color: SOFT, anchor: 'end' });

  s.rect(x + 12, 414, 336, 206, { r: 8 });
  secTitle(x, 432, '⑤ 战斗属性');
  [
    ['气血', '9,000/10,000'], ['真元', '7,000/10,000'], ['攻击', '1,200'],
    ['会心率', '12.00%'], ['会心伤害', '150.00%'], ['减伤率', '8.00%'],
    ['抗暴率', '3.00%'], ['减会伤', '0.00%'], ['护甲穿透', '5.00%'],
    ['速度', '120'], ['BOSS 增伤', '10.00%'], ['修炼效率', '180%'],
  ].forEach(([k, v], i) => cell(x + 22 + (i % 3) * 110, 450 + Math.floor(i / 3) * 34, k, v));
  s.line(x + 22, 584, x + 338, 584, { stroke: LINE, sw: 1 });
  s.text(x + 22, 604, '修炼等级　攻修 12 级 +48%　元血 8 级 +40%　灵海 5 级 +25%', { size: 10 });

  s.rect(x + 12, 628, 336, 120, { r: 8, stroke: LINE });
  secTitle(x, 646, '⑥ 功法与装备');
  s.text(x + 22, 666, '主修 青木诀(人阶上品)　法器 新手长剑(凡品)', { size: 10, color: SOFT });
  s.push(`<rect x="${x}" y="672" width="360" height="80" fill="#fff" fill-opacity="0.75"/>`);
  s.text(x + 180, 766, '↓ 下滑：⑥ 功法与装备 · ⑦ 关系与开关', { size: 10, color: SOFT, anchor: 'middle' });
  h5Tabs(s, x, '总览', MVP_TABS, BADGE);

  // 屏 2：日常标签
  x = 450;
  qqBrowser(s, x, '今日日常');
  banner(x);
  s.rect(x + 12, 192, 336, 40, { r: 8, fill: FILL });
  s.text(x + 22, 217, '今日待办 7 项', { size: 15, weight: 700 });
  s.text(x + 338, 217, '点待办项可复制指令回 QQ', { size: 10, color: SOFT, anchor: 'end' });
  const row = (y, name, state, tag) => {
    s.rect(x + 12, y, 336, 36, { r: 6, stroke: LINE, sw: 1 });
    s.text(x + 24, y + 23, name, { size: 12, weight: 600 });
    s.text(x + 120, y + 23, state, { size: 11, color: tag ? INK : SOFT });
    if (tag) s.text(x + 336, y + 23, tag, { size: 11, weight: 600, anchor: 'end' });
  };
  s.text(x + 16, 252, '待办', { size: 11, weight: 700, color: SOFT });
  [
    ['灵田', '● 可收取', '去 QQ ›'], ['秘境', '● 可探索', '去 QQ ›'], ['宗门任务', '● 可接取 3/5', '去 QQ ›'],
    ['悬赏令', '● 2/3', '去 QQ ›'], ['双修次数', '● 3/5', '去 QQ ›'], ['讨伐次数', '● 2/3', ''], ['幻境寻心', '● 可参与', ''],
  ].forEach(([n, st, tag], i) => row(260 + i * 40, n, st, tag));
  s.text(x + 16, 554, '其他', { size: 11, weight: 700, color: SOFT });
  [
    ['副本', '↻ 进行中 2/5'], ['历练', '◔ 已历练(35分后)'], ['虚神界探索', '● 10/10'],
  ].forEach(([n, st], i) => row(562 + i * 40, n, st, ''));
  s.text(x + 180, 700, '…… 修仙签到、宗门丹药、虚神界对决（已完成）', { size: 10, color: SOFT, anchor: 'middle' });
  s.text(x + 180, 724, '✓ 已完成　● 可做　◔ 冷却　↻ 进行中（与 QQ「日常」一一对应）', { size: 9.5, color: SOFT, anchor: 'middle' });
  h5Tabs(s, x, '日常', MVP_TABS, BADGE);

  // 屏 3：排行榜标签
  x = 860;
  qqBrowser(s, x, '排行榜');
  banner(x);
  const boards = ['境界', '灵石', '战力', '宗门', '轮回'];
  boards.forEach((t, i) => {
    const bx = x + 12 + i * 67.2;
    s.rect(bx, 192, 63, 28, { r: 14, fill: i === 0 ? INK : '#fff', stroke: i === 0 ? INK : LINE });
    s.text(bx + 31.5, 211, t, { size: 11.5, weight: i === 0 ? 700 : 400, anchor: 'middle', color: i === 0 ? '#fff' : INK });
  });
  s.rect(x + 12, 230, 336, 44, { r: 8, fill: FILL });
  s.text(x + 22, 249, '我的名次', { size: 10, color: SOFT });
  s.text(x + 22, 266, '修为第 32 位　灵石第 15 位', { size: 12.5, weight: 700 });
  s.text(x + 338, 266, '1 分钟内更新', { size: 9.5, color: SOFT, anchor: 'end' });
  s.text(x + 16, 296, '位面境界排行榜 · 前五十', { size: 11, weight: 700 });
  [
    ['1', '玄天上人', '化神境圆满', '9.8亿'], ['2', '紫霄', '化神境后期', '7.1亿'], ['3', '慕容雪', '化神境中期', '5.6亿'],
    ['4', '剑无痕', '元婴境圆满', '3.2亿'], ['5', '白芷', '元婴境后期', '2.9亿'],
  ].forEach(([no, n, lv, v], i) => {
    const y = 306 + i * 40;
    s.rect(x + 12, y, 336, 36, { r: 6, stroke: LINE, sw: 1 });
    s.text(x + 30, y + 23, no, { size: 13, weight: 700, anchor: 'middle' });
    s.text(x + 50, y + 23, n, { size: 12, weight: 600 });
    s.text(x + 150, y + 23, lv, { size: 10.5, color: SOFT });
    s.text(x + 336, y + 23, '修为 ' + v, { size: 10.5, anchor: 'end' });
  });
  s.text(x + 180, 526, '⋮', { size: 14, color: SOFT, anchor: 'middle' });
  s.rect(x + 12, 538, 336, 36, { r: 6, sw: 2.5 });
  s.text(x + 30, 561, '32', { size: 13, weight: 700, anchor: 'middle' });
  s.text(x + 50, 561, '青云子（我）', { size: 12, weight: 700 });
  s.text(x + 150, 561, '感气境初期', { size: 10.5, color: SOFT });
  s.text(x + 336, 561, '修为 1,250', { size: 10.5, anchor: 'end' });
  s.text(x + 180, 600, '只显示道号 / 宗门名；与 QQ「排行榜」同一份榜单，每小时更新', { size: 10, color: SOFT, anchor: 'middle' });
  h5Tabs(s, x, '排行榜', MVP_TABS, BADGE);

  s.note(1, 30, 171);
  s.note(2, 30, 520);
  s.note(3, 30, 391);
  s.note(4, 440, 212);
  s.note(5, 850, 206);
  s.note(6, 30, 805);
  s.notes([
    '总览 = 角色档案一屏全状态：汇总「我的修仙信息」「我的状态」「我的体力」，取值与文字一致，只改排版；不显示玩家 ID。',
    '首屏（360×640）不滚动可见 ① 身份 ② 修为与突破 ③ 资源与排名 ④ 当前状态 ⑤ 战斗属性；下滑是 ⑥ 功法与装备 ⑦ 关系与开关，整页约 1.5 屏。',
    '修炼、突破不再占底部标签：点 ② 进“修为与突破”、点 ④ 进“修炼状态”二级页（内容见 12、14），顶部“‹ 总览”返回。',
    '日常标签：「日常」13 项，待办在前；点有指令的待办项弹出“在 QQ 中完成”（见 14），指令须为已注册指令。',
    '排行榜标签：现有「排行榜」的 5 个榜单（境界、灵石、战力、宗门建设、轮回）各前 50 + 我的名次，本人高亮；其他排行在二期。',
    '底部标签：总览 / 日常 / 排行榜 / 背包；“日常”角标 = 待办数（0 时不显示）。链接失效页沿用 15 左屏。',
  ]);
  return s;
}

function sheetHelpButton() {
  const s = new Sheet('18-QQ-帮助页按钮.svg', '18 QQ · 帮助页末尾按钮“修仙状态查看”（一期 MVP）');
  const helpCard = (x, top) => {
    s.avatar(x + 30, top - 2, 14);
    s.text(x + 52, top - 8, '修仙机器人', { size: 11, color: SOFT });
    s.rect(x + 52, top, 292, 252, { r: 10 });
    const lines = [
      ['修仙帮助', 700, INK],
      ['发送「修仙帮助 关键词」可检索命令', 400, SOFT],
      ['基础指令', 700, INK],
      ['· 我要修仙　创建角色', 400, INK],
      ['· 我的修仙信息　查看存档', 400, INK],
      ['· 修仙签到　每日签到', 400, INK],
      ['· 修炼 / 闭关 / 出关', 400, INK],
      ['· 突破 / 直接突破', 400, INK],
      ['……', 400, SOFT],
      ['更多：关系帮助 / 背包帮助 / 地图帮助', 400, SOFT],
    ];
    lines.forEach(([t, w, c], i) => s.text(x + 68, top + 26 + i * 22, t, { size: 12, weight: w, color: c }));
    ['存档', '关系', '背包'].forEach((t, i) => s.btn(x + 52 + i * 99, top + 262, 94, 32, t, { size: 13 }));
    s.btn(x + 52, top + 300, 94, 32, '地图', { size: 13 });
  };

  let x = 40;
  qqChat(s, x, '修仙机器人');
  s.text(x + 180, 176, '10:20', { size: 11, color: SOFT, anchor: 'middle' });
  const ut = '帮助';
  const uw = tw(ut, 13) + 24;
  s.rect(x + 306 - uw, 190, uw, 34, { r: 10, fill: '#e6e6e6', stroke: 'none' });
  s.text(x + 306 - uw / 2, 212, ut, { size: 13, anchor: 'middle' });
  s.avatar(x + 332, 207, 14);
  helpCard(x, 258);
  s.rect(x + 46, 596, 304, 54, { r: 10, dash: '5 4', stroke: NOTE });
  s.btn(x + 52, 603, 292, 40, '修仙状态查看 ↗', { kind: 'primary', size: 15 });
  s.text(x + 52, 672, '私聊中显示；群聊消息不出现网页链接按钮', { size: 11, color: SOFT });
  s.text(x + 52, 692, '链接 24 小时内有效，有效期内重复打开帮助得到同一链接', { size: 11, color: SOFT });
  s.input(x + 16, 790, 280, 40, '发消息…');
  s.circle(x + 322, 810, 16);
  s.text(x + 322, 816, '+', { size: 18, anchor: 'middle' });
  arrow(s, x + 350, 623, 446, 623);

  x = 450;
  qqBrowser(s, x, '角色档案');
  s.rect(x + 16, 162, 328, 50, { r: 8, dash: '5 4', fill: FILL });
  s.text(x + 30, 183, '只能查看，操作请回 QQ', { size: 13, weight: 700 });
  s.text(x + 30, 202, '链接有效期内可重复打开 · 剩余 23:59', { size: 11, color: SOFT });
  s.avatar(x + 50, 256, 30);
  s.text(x + 92, 250, '青云子', { size: 18, weight: 700 });
  s.chip(x + 152, 234, '感气境初期');
  s.text(x + 92, 276, '天灵根 · 火　战力 1,520　无宗门', { size: 12, color: SOFT });
  s.rect(x + 16, 300, 328, 112, { r: 10 });
  s.text(x + 32, 326, '修为', { size: 14, weight: 600 });
  s.text(x + 32, 356, '1,250 / 2,000', { size: 20, weight: 700 });
  s.progress(x + 32, 368, 296, 12, 0.625);
  s.text(x + 32, 400, '下一境界 感气境中期 · 本境上限 3,000', { size: 11, color: SOFT });
  s.rect(x + 16, 424, 328, 44, { r: 10 });
  s.text(x + 32, 451, '当前状态：空闲', { size: 13, weight: 600 });
  s.btn(x + 228, 431, 104, 30, '去 QQ 修炼', { size: 12 });
  s.text(x + 180, 510, '与发送「网页」进入的是同一个总览（见 17）', { size: 12, color: SOFT, anchor: 'middle' });
  h5Tabs(s, x, '总览', ['总览', '日常', '排行榜', '背包'], { 日常: 7 });

  x = 860;
  qqChat(s, x, '修仙交流群（128）');
  const pt = '@修仙机器人 帮助';
  const pw = tw(pt, 13) + 24;
  s.rect(x + 306 - pw, 190, pw, 34, { r: 10, fill: '#e6e6e6', stroke: 'none' });
  s.text(x + 306 - pw / 2, 212, pt, { size: 13, anchor: 'middle' });
  s.avatar(x + 332, 207, 14);
  helpCard(x, 258);
  s.text(x + 52, 606, '群聊：末尾不显示“修仙状态查看”，其余与原来一致', { size: 11, color: SOFT });
  s.rect(x + 16, 624, 328, 154, { r: 10, dash: '6 4' });
  s.text(x + 42, 653, '以下情况不显示按钮', { size: 13, weight: 600 });
  [
    '群聊消息（网页按钮只在私聊出现）',
    '玩家端关闭 / 未配置访问地址',
    '未建角色（发「网页」可看到具体原因）',
    '机器人不能发按钮 / 配置了模板按钮',
    '管理员伪装中；按钮生成出错（记日志）',
  ].forEach((t, i) => s.text(x + 32, 676 + i * 22, '· ' + t, { size: 12, color: SOFT }));
  s.input(x + 16, 790, 280, 40, '发消息…');
  s.circle(x + 322, 810, 16);
  s.text(x + 322, 816, '+', { size: 18, anchor: 'middle' });

  s.note(1, 70, 623);
  s.note(2, 70, 672);
  s.note(3, 512, 133);
  s.note(4, 878, 602);
  s.note(5, 878, 648);
  s.note(6, 70, 290);
  s.notes([
    '「帮助」「修仙帮助」「菜单」「修仙菜单」不带关键词时，在整页菜单键盘的最末尾单独一行显示“修仙状态查看”，点击直接用 QQ 内置浏览器打开 H5，不用再发「网页」。',
    '只在私聊中显示；群聊消息一律不出现网页链接按钮。背后与「网页」是同一种临时票据，有效期内重复打开帮助复用同一链接。',
    '落地页固定为总览；顶部常驻“只能查看”和剩余时间，其余规则同 17。',
    '群聊中、或不满足条件时只是不显示按钮，帮助正文、现有 4 个快捷按钮与改动前逐字一致，不额外回复原因。群里发「网页」只回复“请私聊机器人发送「网页」”，不带链接。',
    '帮助退回纯文本时不附链接；「帮助 关键词」的检索结果不加按钮。',
    '帮助正文与快捷按钮（存档 / 关系 / 背包 / 地图）沿用现有内容，此处为节选示意。',
  ]);
  return s;
}

function sheetRegisterP2() {
  const s = new Sheet('二期/01-网页注册登录.svg', '（二期）网页注册 / 登录');
  s.browser('https://<服务器域名>/play/login');
  s.img(110, 210, 480, 300);
  s.text(110, 570, '修仙 · 网页版', { size: 34, weight: 700 });
  s.text(110, 612, '无需 QQ，打开浏览器即可修仙', { size: 18, color: SOFT });
  s.text(110, 644, '与 QQ 端共用同一个修仙世界，数据互通', { size: 14, color: SOFT });
  s.text(110, 800, '公告：本服开放注册中 · 规则与 QQ 端一致', { size: 13, color: SOFT });
  s.rect(700, 160, 440, 680, { r: 12 });
  s.text(790, 212, '登录', { size: 18, color: SOFT, anchor: 'middle' });
  s.text(1050, 212, '注册', { size: 18, weight: 700, anchor: 'middle' });
  s.line(720, 228, 1120, 228, { stroke: LINE, sw: 1 });
  s.line(1010, 227, 1090, 227, { sw: 3 });
  const field = (label, y, ph, w = 360) => {
    s.text(740, y, label, { size: 14 });
    s.input(740, y + 10, w, 42, ph);
  };
  field('账号', 270, '4-20 位字母、数字或下划线');
  field('密码', 345, '至少 8 位，区分大小写');
  field('确认密码', 420, '再次输入密码');
  field('邀请码（按服主配置，可选）', 495, '选填');
  field('人机校验', 570, '输入右侧字符', 230);
  s.img(985, 580, 115, 42);
  s.checkbox(740, 648, false, '我已阅读并同意《用户协议》');
  s.btn(740, 688, 360, 48, '注册并进入', { kind: 'primary', size: 16 });
  s.text(920, 772, '已有账号？去登录', { size: 13, color: SOFT, anchor: 'middle' });
  s.text(920, 802, '已在 QQ 玩过？注册后到「设置」绑定原角色', { size: 13, color: SOFT, anchor: 'middle' });
  s.note(1, 1158, 300);
  s.note(2, 1158, 526);
  s.note(3, 1158, 601);
  s.note(4, 1158, 798);
  s.note(5, 1158, 180);
  s.notes([
    '账号体系独立于 QQ：网页账号 = 用户名 + 密码，不要求手机号、邮箱或 QQ。',
    '是否开放注册、是否需要邀请码，由服主在管理面板配置；可随时关闭注册。',
    '登录 / 注册有频率限制与人机校验，连续失败临时锁定。',
    '已有 QQ 角色的玩家：先注册网页账号，再到「设置 → 绑定 QQ 角色」接管原角色（见 09）。',
    '玩家端登录态只作用于玩家端，与管理面板会话、权限完全隔离。',
  ]);
  return s;
}

function sheetCreateP2() {
  const s = new Sheet('二期/02-网页创建角色与新手引导.svg', '（二期）网页创建角色 / 新手引导');
  s.shell('总览', { noChar: true });
  s.card(220, 186, 480, 664, '踏入仙途');
  s.avatar(460, 300, 50);
  s.text(460, 385, '你还没有角色', { size: 18, weight: 600, anchor: 'middle' });
  s.para(250, 418, '点击后随机生成道号与灵根；初始为江湖好手、修为 100、灵石 0，规则与 QQ 端「我要修仙」一致。', 420, { size: 13, color: SOFT, lh: 22 });
  s.btn(320, 478, 280, 48, '我要修仙', { kind: 'primary', size: 16 });
  s.line(240, 556, 680, 556, { stroke: LINE, dash: '4 4' });
  s.text(240, 584, '创建结果（示意）', { size: 13, color: SOFT });
  [['道号', '青云子'], ['灵根', '天灵根 · 火'], ['境界', '江湖好手'], ['修为', '100'], ['灵石', '0']].forEach(([k, v], i) => {
    const y = 624 + i * 42;
    s.text(250, y, k, { size: 14, color: SOFT });
    s.text(320, y, v, { size: 15, weight: 600 });
  });
  s.btn(590, 604, 90, 30, '改道号');
  s.chip(470, 650, '伪灵根时提示「重入仙途」', { dash: '4 3', fill: '#fff', color: SOFT });
  s.card(720, 186, 490, 664, '新手引导');
  s.text(740, 264, '跟着做，几分钟完成第一次突破', { size: 13, color: SOFT });
  s.progress(740, 280, 400, 12, 1 / 6);
  s.text(1190, 291, '1 / 6', { size: 13, anchor: 'end' });
  const steps = [
    ['创建角色', '已完成', null],
    ['领取新手礼包', '注册 7 天内可领一次', '领取'],
    ['仙途奇缘', '新手期每日一次', '领取'],
    ['修仙签到', '每日一次', '签到'],
    ['灵石修炼 9000', '修为补到 1,000，达到感气境门槛', '去修炼'],
    ['直接突破', '升到感气境初期', '去突破'],
  ];
  steps.forEach(([t, d, b], i) => {
    const y = 320 + i * 80;
    s.checkbox(742, y + 8, i === 0);
    s.text(772, y + 22, t, { size: 15, weight: 600, color: i === 0 ? SOFT : INK });
    s.text(772, y + 46, d, { size: 13, color: SOFT });
    if (b) s.btn(1090, y + 8, 100, 34, b, { kind: i === 1 ? 'primary' : 'default' });
    else s.chip(1110, y + 12, '已完成', { color: SOFT });
    if (i < steps.length - 1) s.line(740, y + 68, 1190, y + 68, { stroke: LINE, sw: 1 });
  });
  s.text(965, 830, '跳过引导', { size: 13, color: SOFT, anchor: 'middle' });
  s.note(1, 618, 502);
  s.note(2, 710, 619);
  s.note(3, 710, 664);
  s.note(4, 1196, 206);
  s.note(5, 360, 140);
  s.notes([
    '创建角色等同 QQ 端「我要修仙」，沿用同一套建档规则与默认值，网页端不另设规则。',
    '道号随机生成，之后可改道号（沿用现有改名规则与费用）。',
    '伪灵根时给出说明与「重入仙途」入口。',
    '新手引导把首次升级路径做成任务清单；每步直接执行对应操作，完成状态以角色真实数据为准。',
    '一个网页账号只对应一个角色；未建角色时其他页面置灰。',
  ]);
  return s;
}

function sheetHome() {
  const s = new Sheet('03-总览.svg', '03 总览（登录后首页）');
  s.shell('总览');
  s.card(220, 186, 480, 230, '角色');
  s.avatar(285, 290, 42);
  s.text(345, 270, '青云子', { size: 20, weight: 700 });
  s.chip(418, 253, '感气境初期');
  s.text(345, 302, '灵根　天灵根 · 火', { size: 13 });
  s.text(345, 326, '战力　1,520', { size: 13 });
  s.text(345, 350, '宗门　未加入', { size: 13 });
  s.btn(345, 368, 96, 32, '详细信息');
  s.btn(451, 368, 96, 32, '去 QQ 改名', { size: 13 });
  s.text(570, 270, '气血', { size: 12, color: SOFT });
  s.progress(570, 280, 110, 10, 0.9);
  s.text(570, 314, '真元', { size: 12, color: SOFT });
  s.progress(570, 324, 110, 10, 0.7);
  s.card(720, 186, 490, 230, '修为');
  s.chip(1100, 198, '状态：空闲');
  s.text(740, 266, '1,250', { size: 28, weight: 700 });
  s.text(822, 266, '/ 2,000', { size: 16, color: SOFT });
  s.text(1190, 266, '下一境界：感气境中期', { size: 13, color: SOFT, anchor: 'end' });
  s.progress(740, 280, 450, 16, 0.625);
  s.text(740, 322, '本境上限 3,000 · 每分钟约 120 修为', { size: 13, color: SOFT });
  s.btn(740, 352, 140, 40, '查看修炼', { kind: 'primary' });
  s.btn(892, 352, 140, 40, '查看突破');
  s.btn(1044, 352, 146, 40, '去 QQ 闭关');
  s.card(220, 436, 480, 200, '今日');
  [['修仙签到', '每日一次 · 未签到', '去 QQ', 'default'], ['仙途奇缘', '新手期每日一次 · 未领取', '去 QQ', 'default'], ['新手礼包', '注册 7 天内一次', '已领取', 'disabled']].forEach(([t, d, b, k], i) => {
    const y = 506 + i * 44;
    s.text(240, y, t, { size: 15, weight: 600 });
    s.text(330, y, d, { size: 13, color: SOFT });
    s.btn(600, y - 21, 80, 30, b, { kind: k, size: 13 });
  });
  s.card(720, 436, 490, 200, '最新动态');
  s.text(1170, 468, '全部消息 →', { size: 13, color: SOFT, anchor: 'end' });
  [['刚刚', '修炼结束：获得修为 132'], ['09:40', '悬赏令「清剿山贼」可以结算了'], ['09:00', '世界BOSS「赤炎蛟」已出现'], ['08:40', '修炼结束：获得修为 128']].forEach(([t, m], i) => {
    const y = 506 + i * 32;
    s.text(740, y, t, { size: 12, color: SOFT });
    s.text(800, y, m, { size: 14 });
  });
  s.card(220, 656, 990, 194, '玩法入口');
  s.text(1190, 688, '标「QQ 中操作」的玩法一期打开玩法指引，回 QQ 使用', { size: 12, color: SOFT, anchor: 'end' });
  const entries = [['背包', 'P0'], ['日常', 'P0'], ['功法', 'P1'], ['宗门', 'P1'], ['历练', 'P1'], ['悬赏令', 'QQ 中操作'], ['坊市', 'P1'], ['地图探索', 'QQ 中操作'], ['炼体', 'QQ 中操作'], ['更多玩法', 'QQ 中操作']];
  entries.forEach(([t, tag], i) => {
    const x = 238 + (i % 5) * 194;
    const y = 718 + Math.floor(i / 5) * 64;
    s.rect(x, y, 178, 52, { r: 8, dash: tag === 'QQ 中操作' ? '5 4' : undefined });
    s.text(x + 16, y + 32, t, { size: 15, weight: 600 });
    const label = tag;
    s.chip(x + 178 - tw(label, 11) - 30, y + 15, label, { size: 11, color: SOFT, fill: '#fff' });
  });
  s.note(1, 720, 140);
  s.note(2, 1201, 288);
  s.note(3, 1086, 212);
  s.note(4, 1196, 462);
  s.note(5, 320, 682);
  s.notes([
    '顶栏常驻道号、境界、灵石、体力；灵石等大数按服务端字符串原样展示，不做浮点换算。',
    '修为进度直接对应下一境界门槛，给出本境上限与当前效率。',
    '一期网页只读：“查看”类按钮进入状态页；“去 QQ”类按钮弹出“在 QQ 中完成”引导层（见 14），复制指令回 QQ 操作。',
    '最新动态取自消息中心，即机器人在 QQ 中发给本人的结算、提醒和公告。',
    '尚未图形化的玩法以虚线标识，点击进入玩法指引页（见 07），复制指令回 QQ 使用；网页一期不提供对话能力。',
  ]);
  return s;
}

function sheetCultivate() {
  const s = new Sheet('04-修炼.svg', '04 修炼（状态查看 · 操作回 QQ 完成）');
  s.shell('修炼');
  s.card(220, 186, 990, 120);
  s.text(240, 222, '修为', { size: 16, weight: 600 });
  s.chip(1076, 204, '当前状态：闭关中');
  s.progress(240, 240, 950, 20, 1250 / 3000);
  const gate = 240 + 950 * (2000 / 3000);
  s.line(gate, 232, gate, 268, { sw: 2, dash: '3 2' });
  s.text(240, 290, '1,250', { size: 15, weight: 700 });
  s.text(gate, 290, '突破门槛 2,000（感气境中期）', { size: 13, anchor: 'middle' });
  s.text(1190, 290, '本境上限 3,000', { size: 13, color: SOFT, anchor: 'end' });

  s.card(220, 326, 316, 320, '修炼');
  s.para(238, 402, '约 60 秒自动结算，正常灵根获得修为。', 280, { size: 13, color: SOFT, lh: 20 });
  s.text(238, 444, '预计 +108 ~ +156 修为', { size: 15, weight: 600 });
  s.btn(238, 462, 280, 40, '闭关中，需先在 QQ 出关', { kind: 'disabled' });
  s.rect(238, 518, 280, 112, { r: 8, dash: '5 4', stroke: SOFT });
  s.text(250, 538, '状态示意：修炼进行中（QQ 发起）', { size: 12, color: SOFT });
  s.circle(296, 590, 32, { sw: 3 });
  s.text(296, 595, '00:42', { size: 14, weight: 700, anchor: 'middle' });
  s.text(342, 582, '修炼中，只读展示', { size: 13 });
  s.text(342, 604, '由机器人在 QQ 中结算', { size: 12, color: SOFT });

  s.card(557, 326, 316, 320, '闭关');
  s.text(575, 404, '已闭关 37 分钟', { size: 20, weight: 700 });
  s.text(575, 430, '按整分钟结算，出关时一次性计入', { size: 12, color: SOFT });
  s.text(575, 462, '预计修为　+4,440', { size: 14 });
  s.text(575, 488, '预计恢复　气血 / 真元', { size: 14 });
  s.btn(575, 504, 280, 40, '去 QQ 出关', { kind: 'primary' });
  s.btn(575, 552, 280, 40, '去 QQ 灵石出关');
  s.para(575, 614, '灵石出关：额外消耗至多 4,440 灵石（1:1），基础收益最多翻倍', 280, { size: 12, color: SOFT, lh: 18 });

  s.card(894, 326, 316, 320, '灵石修炼');
  s.text(912, 398, '兑换数量（灵石，用于生成指令）', { size: 13, color: SOFT });
  s.input(912, 408, 280, 40, '', { value: '9000' });
  let cx = 912;
  ['1,000', '10,000', '补到门槛'].forEach((t) => {
    cx += s.chip(cx, 458, t) + 8;
  });
  s.rect(912, 494, 280, 84, { r: 6, fill: FILL, stroke: LINE });
  s.text(926, 520, '预估：9,000 灵石 → 修为 +900', { size: 14, weight: 600 });
  s.text(926, 544, '比例 10:1，以 QQ 中的结算为准', { size: 12, color: SOFT });
  s.text(926, 566, '余额 12,345,678', { size: 12, color: SOFT });
  s.btn(912, 590, 280, 42, '复制「灵石修炼 9000」回 QQ', { kind: 'primary', size: 13 });

  s.rect(220, 666, 990, 64, { r: 8, dash: '6 4' });
  s.text(240, 690, '条件显示 · 伪灵根提示', { size: 12, color: SOFT });
  s.text(240, 714, '当前为伪灵根：修炼将获得灵石而非修为，普通闭关不可用。', { size: 14 });
  s.btn(1050, 680, 140, 36, '去 QQ 重入仙途', { size: 13 });

  s.card(220, 750, 990, 100, '最近结算（来自消息中心）');
  s.text(240, 826, '刚刚  修炼结束  修为 +132　　　08:40  修炼结束  修为 +128　　　昨天  修炼结束  修为 +140', { size: 13, color: SOFT });

  s.note(1, 292, 217);
  s.note(2, 1062, 216);
  s.note(3, 527, 526);
  s.note(4, 865, 572);
  s.note(5, 1201, 536);
  s.note(6, 386, 686);
  s.notes([
    '进度条同时标出突破门槛和本境上限；到达上限时提示「先突破」。',
    '当前状态只读展示（闭关 / 修炼 / 历练等）；按钮只生成对应 QQ 指令，状态冲突时置灰并说明原因（如需先出关）。',
    '倒计时只是展示 QQ 端的真实记录；结算由机器人在 QQ 中完成，网页刷新后看到最新修为。',
    '灵石出关的扣费规则写在按钮旁，避免与 10:1 即时兑换混淆。',
    '兑换数量只用于预估收益并生成指令「灵石修炼 数量」；实际消耗与收益以 QQ 中的结算为准。',
    '伪灵根等特殊情况以条件提示条展示，并提供对应入口。',
  ]);
  return s;
}

function sheetBreak() {
  const s = new Sheet('05-突破.svg', '05 突破（状态与方式对比 · 回 QQ 完成）');
  s.shell('突破');
  s.card(220, 186, 480, 330, '下一境界：感气境中期');
  [['需求修为', '2,000'], ['突破参数', '42 + 失败加成 8 + 功法 0 = 50'], ['实际成功率', '50 / 101 ≈ 49.5%'], ['冷却', '无'], ['连续模式体力', '预扣 15（当前 80）']].forEach(([k, v], i) => {
    const y = 266 + i * 40;
    s.text(240, y, k, { size: 14, color: SOFT });
    s.text(360, y, v, { size: 15, weight: 600 });
  });
  s.chip(420, 250, '已达标 · 当前 2,130');
  s.text(240, 488, '我的突破统计 →', { size: 13, color: SOFT });

  s.rect(720, 186, 490, 330, { r: 10, dash: '6 4', stroke: SOFT });
  s.text(736, 208, '引导层示意', { size: 12, color: SOFT });
  s.rect(760, 222, 410, 276, { r: 12, sw: 2 });
  s.text(965, 258, '在 QQ 中完成「渡厄突破」', { size: 18, weight: 700, anchor: 'middle' });
  [['消耗', '渡厄丹 ×1（持有 20）'], ['当前成功率', '50 / 101 ≈ 49.5%'], ['失败后果', '不扣修为，失败加成 +8']].forEach(([k, v], i) => {
    const y = 292 + i * 26;
    s.text(790, y, k, { size: 13, color: SOFT });
    s.text(1140, y, v, { size: 13, anchor: 'end' });
  });
  s.rect(790, 360, 350, 40, { r: 8, dash: '4 3' });
  s.text(806, 386, '渡厄突破', { size: 15, weight: 600 });
  s.btn(1072, 365, 58, 30, '复制', { size: 12 });
  s.btn(790, 412, 350, 38, '复制指令并回到 QQ', { kind: 'primary' });
  s.text(965, 476, '以上仅供参考，以 QQ 中的结算为准', { size: 11, color: SOFT, anchor: 'middle' });

  const opts = [
    [220, '直接突破', ['无需丹药', '失败：扣当前修为 10%~20%，', '并损失部分气血、真元'], '去 QQ 突破', 'default'],
    [557, '渡厄突破', ['消耗 渡厄丹 ×1（持有 20）', '失败：不扣修为，失败加成 +8'], '去 QQ 突破', 'primary'],
    [894, '渡厄金丹突破', ['消耗 渡厄金丹 ×1（持有 0）', '成功或失败均 +10% 修为'], '丹药不足', 'disabled'],
  ];
  opts.forEach(([x, t, lines, b, k]) => {
    s.card(x, 536, 316, 220, t);
    lines.forEach((l, i) => s.text(x + 18, 612 + i * 24, l, { size: 13, color: i === 0 ? INK : SOFT }));
    s.btn(x + 18, 700, 280, 40, b, { kind: k });
  });

  s.rect(220, 776, 480, 74, { r: 10 });
  s.text(240, 806, '连续模式：QQ 指令「连续渡厄突破」', { size: 14, weight: 600 });
  s.btn(600, 788, 84, 30, '复制', { size: 12 });
  s.text(240, 834, '同一门槛最多 5 次，成功即停；预扣 15 体力', { size: 12, color: SOFT });
  s.rect(720, 776, 490, 74, { r: 10, dash: '6 4' });
  s.text(740, 806, '高境界圆满需渡劫时，本页切换为「渡劫面板」', { size: 14 });
  s.text(740, 832, '渡劫 · 开始渡劫 · 天命渡劫 · 渡心魔劫', { size: 12, color: SOFT });

  s.note(1, 688, 346);
  s.note(2, 1201, 720);
  s.note(3, 546, 560);
  s.note(4, 710, 790);
  s.note(5, 1196, 236);
  s.note(6, 1196, 800);
  s.notes([
    '概率按真实判定展示（0~100 共 101 个结果），不把参数直接说成百分比。',
    '修为未达标、冷却中、丹药不足时按钮置灰，并显示具体原因。',
    '三种方式的消耗与失败后果并排对比，引导用「渡厄突破」而不是「使用 渡厄丹」。',
    '连续模式只说明规则「最多 5 次、成功即停、预扣体力」并给出对应 QQ 指令。',
    '点击后弹出“在 QQ 中完成”引导层：参考数值 + 对应指令，复制后回 QQ；结果由机器人在 QQ 回复，网页刷新查看。',
    '进入渡劫阶段时同一入口切换为渡劫面板（同样只读，操作回 QQ）。',
  ]);
  return s;
}

function sheetBag() {
  const s = new Sheet('06-背包.svg', '06 背包（列表 / 详情 / 去 QQ 使用）');
  s.shell('背包');
  ['全部', '丹药', '装备', '功法', '材料', '其他'].forEach((t, i) => {
    const x = 240 + i * 76;
    s.text(x, 214, t, { size: 15, weight: i === 0 ? 700 : 400, color: i === 0 ? INK : SOFT });
  });
  s.line(220, 228, 880, 228, { stroke: LINE, sw: 1 });
  s.line(236, 227, 276, 227, { sw: 3 });
  s.input(900, 190, 310, 38, '搜索物品');
  const items = [['渡厄丹', '×20'], ['回元丹', '×5'], ['新手长剑', '已装备'], ['青木诀', '功法'], ['灵草', '×36'], ['筑基丹', '×1'], ['布衣', '已装备'], ['玄铁', '×12'], ['聚灵符', '×3'], ['洗髓丹', '×2'], ['功法残页', '×4'], ['天命丹', '×1'], ['兽皮', '×8'], ['灵石袋', '×2'], ['储物戒', '装备']];
  items.forEach(([n, q], i) => {
    const x = 220 + (i % 5) * 132;
    const y = 246 + Math.floor(i / 5) * 152;
    s.rect(x, y, 120, 140, { r: 8, sw: i === 0 ? 3 : 1.5 });
    s.img(x + 20, y + 12, 80, 70);
    s.text(x + 60, y + 106, n, { size: 14, anchor: 'middle' });
    s.text(x + 60, y + 127, q, { size: 12, anchor: 'middle', color: SOFT });
  });
  s.text(550, 730, '‹　　1　　2　　3　　›', { size: 14, anchor: 'middle', color: SOFT });
  s.text(220, 770, '容量 46 / 200 · 绑定物品不可交易', { size: 12, color: SOFT });

  s.card(900, 246, 310, 604, '物品详情');
  s.img(975, 308, 160, 110);
  s.text(1055, 450, '渡厄丹', { size: 20, weight: 700, anchor: 'middle' });
  s.text(1055, 474, '丹药 · 突破辅助', { size: 12, color: SOFT, anchor: 'middle' });
  s.para(918, 508, '突破失败时不扣修为并增加失败加成。请在「突破 → 渡厄突破」中消耗，直接使用不会触发保护。', 262, { size: 13, lh: 20 });
  s.text(918, 606, '持有 20', { size: 14 });
  s.btn(918, 620, 36, 34, '−');
  s.input(960, 620, 60, 34, '', { value: '1' });
  s.btn(1026, 620, 36, 34, '+');
  s.btn(918, 670, 274, 40, '查看突破（推荐渡厄突破）', { kind: 'primary', size: 13 });
  s.btn(918, 720, 274, 40, '去 QQ 使用（复制指令）', { size: 13 });
  s.para(918, 788, '装备、功法同样只生成 QQ 指令；坊市上架、赠送等后续也走 QQ', 256, { size: 12, color: SOFT, lh: 18 });

  s.rect(380, 560, 400, 190, { r: 12, sw: 2 });
  s.text(400, 588, '引导层示意', { size: 12, color: SOFT });
  s.text(400, 620, '在 QQ 中完成「使用」', { size: 16, weight: 700 });
  s.para(400, 648, '需要二次确认的物品（如功法）在 QQ 中按提示发送「确认使用」。', 360, { size: 12, color: SOFT, lh: 18 });
  s.rect(400, 674, 360, 36, { r: 8, dash: '4 3' });
  s.text(414, 698, '使用 渡厄丹 1', { size: 14, weight: 600 });
  s.btn(696, 678, 56, 28, '复制', { size: 12 });
  s.btn(400, 716, 360, 28, '复制指令并回到 QQ', { kind: 'primary', size: 12 });

  s.note(1, 704, 209);
  s.note(2, 1201, 520);
  s.note(3, 792, 572);
  s.note(4, 1080, 637);
  s.note(5, 1201, 790);
  s.notes([
    '按类型分栏并可搜索；数量、已装备、绑定等状态直接标在格子上。',
    '详情给出作用与正确用法，突破类丹药引导到突破页。',
    '使用 / 装备 / 学习都在 QQ 中完成：网页按选中物品和数量生成指令「使用 物品名 [数量]」，复制后回 QQ；二次确认沿用 QQ 现有流程。',
    '数量只用于生成指令，最多不超过持有数；能否使用以 QQ 中的判定为准。',
    '网页不提供出售、赠送等交易操作；后续图形化也只生成 QQ 指令。',
  ]);
  return s;
}

function sheetGuide() {
  const s = new Sheet('07-玩法指引.svg', '07 玩法指引（一期未图形化的玩法，回 QQ 操作）');
  s.shell('总览');
  s.card(220, 186, 690, 664, '悬赏令');
  s.chip(780, 198, '一期在 QQ 中操作', { dash: '4 3', fill: '#fff' });
  s.rect(240, 250, 650, 112, { r: 8, fill: FILL, stroke: LINE });
  s.text(256, 276, '当前状态（只读）', { size: 12, color: SOFT });
  s.text(256, 306, '进行中：清剿山贼', { size: 16, weight: 700 });
  s.text(256, 334, '剩余 59:12 · 完成后修为 +2,000 · 今日剩余刷新 2 次', { size: 13, color: SOFT });
  s.text(240, 396, '在 QQ 中向机器人发送以下指令', { size: 14, weight: 600 });
  [['悬赏令刷新', '刷新可接取的任务'], ['悬赏令接取 [编号]', '接取指定任务，例：悬赏令接取 2'], ['悬赏令结算', '任务完成后结算奖励'], ['悬赏令帮助', '查看完整规则']].forEach(([c, d], i) => {
    const y = 412 + i * 64;
    s.rect(240, y, 650, 54, { r: 8 });
    s.text(258, y + 33, c, { size: 15, weight: 600 });
    s.text(440, y + 33, d, { size: 13, color: SOFT });
    s.btn(806, y + 12, 68, 30, '复制', { size: 13 });
  });
  s.btn(240, 690, 320, 48, '复制「悬赏令刷新」并回到 QQ', { kind: 'primary' });
  s.btn(576, 690, 314, 48, '返回总览');
  s.text(240, 772, '群聊中请先 @机器人 再发送。', { size: 12, color: SOFT });

  s.card(930, 186, 280, 664, '一期网页能做什么');
  ['✓ 查看档案、修为、背包', '✓ 查看修炼、突破、日常状态', '✓ 查看消息与结算记录', '✓ 生成指令，一键回 QQ', '— 所有操作都在 QQ 中完成'].forEach((t, i) => {
    s.text(948, 270 + i * 32, t, { size: 14, color: i === 4 ? SOFT : INK });
  });
  s.line(948, 440, 1192, 440, { stroke: LINE, sw: 1 });
  s.text(948, 470, '一期还没有状态页的玩法', { size: 13, color: SOFT });
  let x = 948;
  let y = 484;
  ['悬赏令', '历练', '地图探索', '炼体', '秘境', '副本组队', '竞技场', '世界BOSS', '虚神界', '宠物', '活动战令', '双修'].forEach((t) => {
    const w = tw(t, 12) + 18;
    if (x + w > 1192) {
      x = 948;
      y += 34;
    }
    s.chip(x, y, t, { fill: '#fff' });
    x += w + 8;
  });
  s.para(948, 700, '网页不提供对话或指令输入；这些玩法后续按优先级逐个做成只读状态页。', 244, { size: 12, color: SOFT, lh: 18 });

  s.note(1, 766, 210);
  s.note(2, 900, 262);
  s.note(3, 900, 439);
  s.note(4, 570, 682);
  s.note(5, 1196, 206);
  s.notes([
    '一期网页不提供对话 / 指令输入。尚未图形化的玩法统一进入“玩法指引”页，引导玩家回 QQ 操作。',
    '状态区只读展示服务端数据，帮玩家看清进度；没有现成查询能力的玩法只显示指令。',
    '每条指令可一键复制；带参数的指令给出示例。',
    '“回到 QQ”关闭 H5 返回 QQ 会话（QQ 内置浏览器行为待验证）。',
    '明确列出一期网页的能力边界（只看不改），避免玩家把“没有按钮”当成故障。',
  ]);
  return s;
}

function sheetMessages() {
  const s = new Sheet('08-消息中心.svg', '08 消息中心（只读收录 QQ 结算 / 提醒 / 公告）');
  s.shell('消息');
  s.card(220, 186, 560, 664);
  let x = 240;
  ['全部', '结算', '提醒', '公告'].forEach((t, i) => {
    s.text(x, 218, t, { size: 15, weight: i === 0 ? 700 : 400, color: i === 0 ? INK : SOFT });
    if (i === 0) s.line(x - 2, 233, x + tw(t, 15) + 2, 233, { sw: 3 });
    x += tw(t, 15) + 32;
  });
  s.text(760, 218, '全部已读', { size: 13, color: SOFT, anchor: 'end' });
  s.line(220, 234, 780, 234, { stroke: LINE, sw: 1 });
  const rows = [
    [1, '结算', '修炼结束：获得修为 132', '刚刚'],
    [1, '提醒', '悬赏令「清剿山贼」可以结算了', '2 分钟前'],
    [0, '公告', '世界BOSS「赤炎蛟」已出现', '09:00'],
    [0, '结算', '修炼结束：获得修为 128', '08:40'],
    [0, '提醒', '闭关已较久，可在 QQ 出关结算', '昨天'],
    [0, '结算', '修炼结束：获得修为 140', '昨天'],
    [0, '公告', '本服将于 02:00 维护 10 分钟', '昨天'],
  ];
  rows.forEach(([u, tag, t, time], i) => {
    const y0 = 234 + i * 62;
    if (u) s.circle(236, y0 + 31, 4, { fill: INK, stroke: 'none' });
    s.chip(248, y0 + 19, tag, { size: 11, fill: '#fff' });
    s.text(306, y0 + 36, t, { size: 14, weight: u ? 600 : 400 });
    s.text(760, y0 + 36, time, { size: 12, color: SOFT, anchor: 'end' });
    s.line(236, y0 + 62, 764, y0 + 62, { stroke: '#e3e3e3', sw: 1 });
  });
  s.text(500, 826, '加载更多', { size: 13, color: SOFT, anchor: 'middle' });

  s.text(800, 212, '消息详情 · 只读（含加载失败态）', { size: 15, weight: 600 });
  const receipt = (y, icon, title, lines, b) => {
    s.rect(800, y, 410, 128, { r: 10 });
    s.circle(828, y + 30, 14);
    s.text(828, y + 35, icon, { size: 14, weight: 700, anchor: 'middle' });
    s.text(852, y + 35, title, { size: 15, weight: 600 });
    lines.forEach((l, i) => s.text(852, y + 64 + i * 22, l, { size: 13, color: i === 0 ? INK : SOFT }));
    if (b) s.btn(1094, y + 86, 100, 30, b, { size: 13 });
  };
  receipt(230, '✓', '结算 · 修炼结束', ['修为 1,118 → 1,250（+132）', '机器人已在 QQ 私聊发送 · 刚刚'], '查看修为');
  receipt(372, '!', '提醒 · 悬赏令可结算', ['「清剿山贼」已完成', '在 QQ 发「悬赏令结算」领取奖励'], '去 QQ');
  receipt(514, 'i', '公告 · 维护通知', ['本服将于 02:00 维护 10 分钟', '维护期间网页可能暂时无法打开']);
  receipt(656, '✕', '加载失败 · 定位号 E-7Q2M9', ['消息暂时无法加载，不影响 QQ 中的游戏', '请稍后刷新；问题持续请反馈定位号'], '刷新');
  s.rect(800, 800, 410, 50, { r: 25, fill: '#444', stroke: 'none' });
  s.text(826, 830, '[通知] 修炼结束：获得修为 132', { size: 14, color: '#fff' });
  s.text(1186, 830, '查看', { size: 13, weight: 700, color: '#fff', anchor: 'end' });

  s.note(1, 790, 266);
  s.note(2, 1056, 138);
  s.note(3, 1200, 207);
  s.note(4, 1200, 530);
  s.note(5, 790, 825);
  s.notes([
    '消息中心只读收录机器人在 QQ 中主动发给本人的消息：定时结算、可结算提醒、公告；网页本身不产生操作，也不另发推送。',
    '未读数显示在顶栏「消息」角标；“已读”只记在网页侧，不影响游戏数据。',
    '详情照搬 QQ 消息中的结论和数值；“查看”进入对应状态页。',
    '提醒类消息带“去 QQ”，复制对应指令回 QQ 完成；加载失败显示安全定位号，不静默。',
    '在线时新消息以页面提示条弹出，点击进入对应状态页。',
  ]);
  return s;
}

function sheetMine() {
  const s = new Sheet('09-我的与设置.svg', '09 H5 · 我的（身份校验状态 / 分享名片 / 退出，无账号密码）');
  let x = 40;
  qqBrowser(s, x, '我的');
  s.avatar(x + 50, 200, 30);
  s.text(x + 92, 194, '青云子', { size: 18, weight: 700 });
  s.chip(x + 152, 178, '感气境初期');
  s.text(x + 92, 220, '天灵根 · 火　无宗门', { size: 12, color: SOFT });
  s.rect(x + 16, 248, 328, 144, { r: 10 });
  s.text(x + 32, 274, '身份', { size: 14, weight: 600 });
  [['身份', 'QQ 玩家 · QQ 互联已校验'], ['进入方式', '仅手机 QQ'], ['本次进入', '今天 10:20 · 修仙交流群链接']].forEach(([k, v], i) => {
    s.text(x + 32, 306 + i * 28, k, { size: 13, color: SOFT });
    s.text(x + 328, 306 + i * 28, v, { size: 13, anchor: 'end' });
  });
  s.rect(x + 16, 404, 328, 144, { r: 10 });
  s.text(x + 32, 430, '分享名片', { size: 14, weight: 600 });
  s.text(x + 32, 462, '状态', { size: 13, color: SOFT });
  s.text(x + 328, 462, '已开启 · 被查看 36 次', { size: 13, anchor: 'end' });
  s.text(x + 32, 490, '邀请码', { size: 13, color: SOFT });
  s.text(x + 328, 490, 'QY7K2M', { size: 13, weight: 600, anchor: 'end' });
  s.text(x + 32, 518, '打开我的名片 ↗', { size: 13 });
  s.text(x + 328, 518, '开关 / 重置：回 QQ 操作 ›', { size: 12, color: SOFT, anchor: 'end' });
  ['全部玩法', '玩法指引', '帮助与反馈'].forEach((t, i) => {
    const y = 562 + i * 46;
    s.text(x + 32, y + 26, t, { size: 14 });
    s.text(x + 328, y + 26, '›', { size: 18, color: SOFT, anchor: 'end' });
    s.line(x + 16, y + 44, x + 344, y + 44, { stroke: '#e3e3e3', sw: 1 });
  });
  s.btn(x + 16, 714, 328, 44, '退出登录');
  h5Tabs(s, x, '我的');

  x = 450;
  qqBrowser(s, x, '修仙 · 网页版');
  s.circle(x + 180, 262, 42, { sw: 3 });
  s.text(x + 180, 276, '↩', { size: 34, weight: 700, anchor: 'middle' });
  s.text(x + 180, 346, '已退出 / 登录已过期', { size: 20, weight: 700, anchor: 'middle' });
  s.para(x + 180, 380, '网页版没有账号密码，只能从手机 QQ 进入。请回到 QQ，向机器人发送「网页」重新进入。', 290, { size: 13, color: SOFT, anchor: 'middle', lh: 22 });
  s.btn(x + 24, 466, 312, 46, '复制指令「网页」', { kind: 'primary' });
  s.btn(x + 24, 524, 312, 46, '回到 QQ');

  x = 860;
  qqBrowser(s, x, '修仙 · 网页版');
  s.circle(x + 180, 262, 42, { sw: 3 });
  s.text(x + 180, 276, '!', { size: 38, weight: 700, anchor: 'middle' });
  s.text(x + 180, 346, '网页登录已被停用', { size: 20, weight: 700, anchor: 'middle' });
  s.rect(x + 24, 372, 312, 96, { r: 10 });
  s.text(x + 40, 402, '原因', { size: 13, color: SOFT });
  s.para(x + 40, 428, '服主已停用你的网页登录（例：账号存在异常操作）', 280, { size: 13, lh: 20 });
  s.para(x + 180, 500, '在 QQ 中仍可正常游戏，如有疑问请联系服主。', 290, { size: 12, color: SOFT, anchor: 'middle', lh: 20 });
  s.btn(x + 24, 540, 312, 46, '回到 QQ');

  s.note(1, 250, 128);
  s.note(2, 58, 262);
  s.note(3, 58, 418);
  s.note(4, 58, 736);
  s.note(5, 470, 346);
  s.note(6, 878, 346);
  s.notes([
    '一期没有账号密码：「我的」不提供设置密码、登录账号或登录设备管理；身份只来自手机 QQ 的互联登录态。',
    '身份栏只显示校验状态，不展示完整 QQ 号、openid 或 unionid。',
    '分享名片只展示状态、访问次数和邀请码，可打开本人名片（见 15）；开启、关闭、重置都在 QQ 中发指令完成，网页不提供写操作。',
    '退出登录只结束本次网页会话，不影响 QQ 内的游戏。',
    '退出或会话过期后，网页内不能重新登录，只能回 QQ 发「网页」获取新链接进入。',
    '服主在管理面板停用某玩家网页登录时，显示具体原因；QQ 内游戏不受影响。',
  ]);
  return s;
}

function sheetBindP2() {
  const s = new Sheet('二期/09-设置与绑定QQ角色.svg', '（二期）设置 / 绑定已有 QQ 角色');
  s.shell('设置');
  s.card(220, 186, 480, 664, '账号');
  [['账号', 'qingyun_01'], ['注册时间', '2026-12-20 21:14'], ['角色', '青云子 · 感气境初期'], ['密码', '••••••••']].forEach(([k, v], i) => {
    const y = 266 + i * 40;
    s.text(240, y, k, { size: 14, color: SOFT });
    s.text(330, y, v, { size: 15 });
  });
  s.btn(600, 368, 80, 32, '修改', { size: 13 });
  s.text(240, 448, '登录设备', { size: 15, weight: 600 });
  [['Chrome · macOS', '当前设备 · 刚刚活跃', true], ['Safari · iPhone', '2 小时前', false], ['Edge · Windows', '3 天前', false]].forEach(([n, m, cur], i) => {
    const y = 464 + i * 62;
    s.rect(240, y, 440, 50, { r: 6, stroke: LINE });
    s.text(256, y + 22, n, { size: 14 });
    s.text(256, y + 40, m, { size: 12, color: SOFT });
    if (cur) s.chip(610, y + 13, '当前', { color: SOFT });
    else s.btn(606, y + 10, 64, 30, '下线', { size: 13 });
  });
  s.btn(240, 780, 440, 44, '退出登录');

  s.card(720, 186, 490, 664, '绑定已有 QQ 角色（可选）');
  s.para(740, 262, '适用于已在 QQ 群里玩过、想在网页继续的玩家；需要 QQ 机器人在线。', 450, { size: 13, color: SOFT, lh: 20 });
  const step = (n, y, t) => {
    s.circle(750, y - 5, 10, { fill: INK, stroke: 'none' });
    s.text(750, y, String(n), { size: 12, weight: 700, anchor: 'middle', color: '#fff' });
    s.text(768, y, t, { size: 15, weight: 600 });
  };
  step(1, 322, '生成绑定码');
  s.rect(740, 338, 450, 84, { r: 8, fill: FILL, stroke: LINE });
  s.text(760, 394, '482 913', { size: 34, weight: 700 });
  s.text(1000, 370, '10 分钟内有效，一次性', { size: 12, color: SOFT });
  s.btn(1000, 380, 110, 30, '重新生成', { size: 13 });
  step(2, 452, '在 QQ 中向机器人发送');
  s.rect(740, 468, 450, 48, { r: 8, dash: '4 3' });
  s.text(760, 498, '绑定网页 482913', { size: 16, weight: 600 });
  s.btn(1100, 477, 76, 30, '复制', { size: 13 });
  step(3, 548, '确认要接管的角色');
  s.rect(740, 564, 450, 90, { r: 8 });
  s.avatar(790, 609, 28);
  s.text(832, 602, '玄霄真人', { size: 16, weight: 700 });
  s.text(832, 628, '元神境中期 · QQ 尾号 ****6521', { size: 12, color: SOFT });
  s.btn(740, 668, 220, 42, '确认绑定', { kind: 'primary' });
  s.btn(970, 668, 220, 42, '取消');
  s.rect(740, 726, 450, 106, { r: 8, dash: '6 4' });
  s.para(756, 752, '待确认规则：网页账号已有角色时是否允许绑定；QQ 角色已被其他网页账号绑定时如何处理；绑定后能否解绑。', 418, { size: 12, color: SOFT, lh: 20 });

  s.note(1, 1196, 206);
  s.note(2, 1201, 360);
  s.note(3, 1201, 492);
  s.note(4, 1201, 744);
  s.note(5, 690, 470);
  s.notes([
    '网页账号独立可用；绑定 QQ 角色是可选能力，不影响无 QQ 的玩家。',
    '绑定码一次性、短时有效、限频；网页端不收集任何 QQ 密码。',
    '由 QQ 端发送绑定码，证明操作者是该 QQ 角色的主人；绑定 / 解绑写审计。',
    '冲突规则待确认（见方案第 12 节）。',
    '可查看登录设备并下线其他会话；修改密码后其他会话全部失效。',
  ]);
  return s;
}

function sheetMobile() {
  const s = new Sheet('10-移动端.svg', '10 H5 布局（总览 / 灵石修炼指令生成 / 消息）');
  const phone = (x, title, active) => {
    s.rect(x, 70, 360, 780, { r: 36, sw: 2 });
    s.rect(x + 130, 82, 100, 18, { r: 9, fill: INK, stroke: 'none' });
    s.text(x + 30, 96, '9:41', { size: 12, weight: 600 });
    s.text(x + 180, 136, title, { size: 16, weight: 600, anchor: 'middle' });
    s.line(x, 152, x + 360, 152, { stroke: LINE, sw: 1 });
    s.line(x, 780, x + 360, 780, { stroke: LINE, sw: 1 });
    ['总览', '修炼', '背包', '消息', '我的'].forEach((t, i) => {
      const cx = x + 36 + i * 72;
      const on = t === active;
      s.rect(cx - 10, 794, 20, 20, { r: 5, fill: on ? INK : '#fff' });
      s.text(cx, 832, t, { size: 11, weight: on ? 700 : 400, anchor: 'middle', color: on ? INK : SOFT });
    });
  };

  phone(40, '修仙 · 网页版', '总览');
  s.text(56, 188, '青云子', { size: 18, weight: 700 });
  s.chip(116, 172, '感气境初期');
  s.text(56, 214, '灵石 12,345,678　·　体力 80/100', { size: 12, color: SOFT });
  s.card(56, 230, 328, 190, '修为');
  s.text(74, 312, '1,250 / 2,000', { size: 22, weight: 700 });
  s.progress(74, 326, 292, 12, 0.625);
  s.text(74, 358, '下一境界 感气境中期 · 状态 空闲', { size: 12, color: SOFT });
  s.btn(74, 370, 140, 38, '去 QQ 修炼', { kind: 'primary' });
  s.btn(226, 370, 140, 38, '查看突破');
  s.card(56, 436, 328, 170, '今日');
  [['修仙签到', '去 QQ', '未签到'], ['仙途奇缘', '去 QQ', '可领取'], ['新手礼包', '已领取', '']].forEach(([t, b, st], i) => {
    const y = 506 + i * 36;
    s.text(74, y, t, { size: 14 });
    if (st) s.text(180, y, st, { size: 12, color: SOFT });
    s.btn(300, y - 20, 66, 28, b, { size: 12, kind: b === '已领取' ? 'disabled' : 'default' });
  });
  s.card(56, 622, 328, 146, '最新动态');
  ['刚刚　修炼结束：获得修为 132', '09:40　悬赏令可以结算了', '09:00　世界BOSS 已出现'].forEach((t, i) => s.text(74, 696 + i * 26, t, { size: 12 }));

  phone(450, '灵石修炼', '修炼');
  s.text(466, 188, '修为 1,250 / 2,000', { size: 14, weight: 600 });
  s.progress(466, 200, 328, 12, 0.625);
  s.text(466, 232, '本境上限 3,000', { size: 12, color: SOFT });
  s.rect(466, 248, 328, 38, { r: 19 });
  ['修炼', '闭关', '灵石修炼'].forEach((t, i) => {
    const x = 466 + i * 109;
    if (i === 2) s.rect(x + 2, 250, 107, 34, { r: 17, fill: INK, stroke: 'none' });
    s.text(x + 55, 272, t, { size: 13, anchor: 'middle', color: i === 2 ? '#fff' : INK, weight: i === 2 ? 700 : 400 });
  });
  s.text(466, 322, '兑换数量（灵石，用于生成指令）', { size: 13, color: SOFT });
  s.input(466, 332, 328, 46, '', { value: '9000' });
  let cx = 466;
  ['1,000', '10,000', '补到门槛'].forEach((t) => {
    cx += s.chip(cx, 392, t) + 8;
  });
  s.rect(466, 432, 328, 92, { r: 8, fill: FILL, stroke: LINE });
  s.text(482, 462, '预计消耗 9,000 灵石', { size: 15, weight: 700 });
  s.text(482, 488, '预计修为 +900（10:1）', { size: 14 });
  s.text(482, 512, '仅供参考，以 QQ 中的结算为准', { size: 12, color: SOFT });
  s.text(466, 560, '将要在 QQ 中发送的指令', { size: 13, color: SOFT });
  s.rect(466, 574, 328, 48, { r: 8, dash: '4 3' });
  s.text(482, 604, '灵石修炼 9000', { size: 16, weight: 600 });
  s.btn(466, 708, 328, 50, '复制指令并回到 QQ', { kind: 'primary', size: 16 });

  phone(860, '消息', '消息');
  s.rect(876, 166, 328, 56, { r: 12, fill: '#444', stroke: 'none' });
  s.text(894, 200, '[通知] 修炼结束：获得修为 132', { size: 13, color: '#fff' });
  let mx = 876;
  ['全部', '结算', '提醒', '公告'].forEach((t, i) => {
    mx += s.chip(mx, 236, t, { size: 12, fill: i === 0 ? '#e6e6e6' : '#fff' }) + 8;
  });
  [[1, '结算', '修炼结束：获得修为 132', '刚刚'], [1, '提醒', '悬赏令可以结算了', '2 分钟前'], [0, '公告', '世界BOSS「赤炎蛟」出现', '09:00'], [0, '结算', '修炼结束：获得修为 120', '昨天'], [0, '提醒', '闭关已较久，可出关结算', '昨天'], [0, '公告', '本周宗门活动开启', '周一']].forEach(([u, tag, t, time], i) => {
    const y0 = 272 + i * 64;
    if (u) s.circle(880, y0 + 32, 4, { fill: INK, stroke: 'none' });
    s.chip(890, y0 + 10, tag, { size: 11, fill: '#fff' });
    s.text(1204, y0 + 26, time, { size: 11, color: SOFT, anchor: 'end' });
    s.text(890, y0 + 52, t, { size: 13, weight: u ? 600 : 400 });
    s.line(876, y0 + 64, 1204, y0 + 64, { stroke: '#e3e3e3', sw: 1 });
  });

  s.note(1, 420, 815);
  s.note(2, 420, 320);
  s.note(3, 830, 733);
  s.note(4, 1240, 194);
  s.notes([
    '手机 QQ 内置浏览器单列布局（宽度 ≥ 360px），底部 5 个标签；其余玩法收在「我的 → 全部玩法」。',
    '关键数值大字号，可点击区域高度 ≥ 44px。',
    '操作按钮统一是“去 QQ 操作”：网页按输入生成指令（如「灵石修炼 9000」），复制后回 QQ 发送；预估数值只供参考（见 14）。',
    '消息中心只收录机器人在 QQ 发出的结算与提醒（修炼、闭关、悬赏）和公告，只读。',
    '不做原生 App 和桌面版；一期只在手机 QQ 内使用。',
  ]);
  return s;
}

// ---------- H5（QQ 内置浏览器）原型 ----------

function arrow(s, x1, y1, x2, y2) {
  s.line(x1, y1, x2 - 8, y2, { sw: 2 });
  s.push(`<polygon points="${x2},${y2} ${x2 - 10},${y2 - 6} ${x2 - 10},${y2 + 6}" fill="${INK}"/>`);
}

function phoneFrame(s, x) {
  s.rect(x, 70, 360, 780, { r: 36, sw: 2 });
  s.rect(x + 130, 82, 100, 18, { r: 9, fill: INK, stroke: 'none' });
  s.text(x + 30, 96, '9:41', { size: 12, weight: 600 });
}

function qqBrowser(s, x, title) {
  phoneFrame(s, x);
  s.text(x + 24, 140, '✕', { size: 17 });
  s.text(x + 180, 138, title, { size: 16, weight: 600, anchor: 'middle' });
  s.text(x + 336, 138, '···', { size: 18, weight: 700, anchor: 'end' });
  s.line(x, 152, x + 360, 152, { stroke: LINE, sw: 1 });
}

function qqChat(s, x, title) {
  phoneFrame(s, x);
  s.text(x + 22, 140, '‹', { size: 24 });
  s.text(x + 180, 138, title, { size: 16, weight: 600, anchor: 'middle' });
  s.text(x + 336, 138, '≡', { size: 20, anchor: 'end' });
  s.line(x, 152, x + 360, 152, { stroke: LINE, sw: 1 });
}

function miniFrame(s, x, title) {
  phoneFrame(s, x);
  s.text(x + 120, 138, title, { size: 16, weight: 600, anchor: 'middle' });
  s.rect(x + 252, 116, 92, 30, { r: 15 });
  s.line(x + 298, 122, x + 298, 140, { stroke: LINE, sw: 1 });
  s.text(x + 275, 136, '···', { size: 14, weight: 700, anchor: 'middle' });
  s.circle(x + 321, 131, 7);
  s.line(x, 152, x + 360, 152, { stroke: LINE, sw: 1 });
}

function h5Tabs(s, x, active, tabs = ['总览', '修炼', '背包', '排行', '我的'], badges = {}) {
  s.line(x, 780, x + 360, 780, { stroke: LINE, sw: 1 });
  const step = 360 / tabs.length;
  tabs.forEach((t, i) => {
    const cx = x + step / 2 + i * step;
    const on = t === active;
    s.rect(cx - 10, 794, 20, 20, { r: 5, fill: on ? INK : '#fff' });
    s.text(cx, 832, t, { size: 11, weight: on ? 700 : 400, anchor: 'middle', color: on ? INK : SOFT });
    if (badges[t]) {
      s.circle(cx + 12, 792, 8, { fill: NOTE, stroke: 'none' });
      s.text(cx + 12, 795.5, String(badges[t]), { size: 9.5, weight: 700, anchor: 'middle', color: '#fff' });
    }
  });
}

function dim(s, x, y1, y2) {
  s.push(`<rect x="${x}" y="${y1}" width="360" height="${y2 - y1}" fill="#000" fill-opacity="0.32"/>`);
}

function bottomSheet(s, x, top) {
  s.rect(x + 2, top, 356, 848 - top, { r: 30, sw: 2 });
  s.rect(x + 160, top + 12, 40, 5, { r: 2.5, fill: LINE, stroke: 'none' });
}

function bagGrid(s, x) {
  s.input(x + 16, 166, 328, 34, '搜索物品');
  ['全部', '丹药', '装备', '功法', '材料'].forEach((t, i) => {
    s.text(x + 24 + i * 62, 228, t, { size: 14, weight: i === 0 ? 700 : 400, color: i === 0 ? INK : SOFT });
  });
  s.line(x + 22, 238, x + 54, 238, { sw: 3 });
  const items = [['渡厄丹', '×20'], ['回元丹', '×5'], ['新手长剑', '已装备'], ['青木诀', '功法'], ['灵草', '×36'], ['筑基丹', '×1'], ['布衣', '已装备'], ['玄铁', '×12'], ['聚灵符', '×3'], ['洗髓丹', '×2'], ['天命丹', '×1'], ['兽皮', '×8']];
  items.forEach(([n, q], i) => {
    const cx = x + 16 + (i % 3) * 114;
    const cy = 252 + Math.floor(i / 3) * 128;
    s.rect(cx, cy, 100, 116, { r: 8, sw: i === 0 ? 3 : 1.5 });
    s.img(cx + 18, cy + 10, 64, 54);
    s.text(cx + 50, cy + 86, n, { size: 13, anchor: 'middle' });
    s.text(cx + 50, cy + 106, q, { size: 11, anchor: 'middle', color: SOFT });
  });
}

function sheetH5Entry() {
  const s = new Sheet('11-H5-QQ跳转入口.svg', '11 H5 · 从 QQ 消息跳转进入（免注册 · QQ 互联校验）');
  let x = 40;
  qqChat(s, x, '修仙交流群（128）');
  s.text(x + 180, 176, '10:20', { size: 11, color: SOFT, anchor: 'middle' });
  const ut = '@修仙机器人 我的修仙信息';
  const uw = tw(ut, 13) + 24;
  s.rect(x + 306 - uw, 190, uw, 34, { r: 10, fill: '#e6e6e6', stroke: 'none' });
  s.text(x + 306 - uw / 2, 212, ut, { size: 13, anchor: 'middle' });
  s.avatar(x + 332, 207, 14);
  s.avatar(x + 30, 256, 14);
  s.text(x + 52, 250, '修仙机器人', { size: 11, color: SOFT });
  s.rect(x + 52, 258, 292, 192, { r: 10 });
  s.text(x + 68, 284, '【青云子】的修仙信息', { size: 14, weight: 700 });
  ['境界：感气境初期', '修为：1,250 / 2,000', '灵石：12,345,678', '灵根：天灵根 · 火', '属性、装备、功法请在网页查看'].forEach((t, i) => {
    s.text(x + 68, 312 + i * 26, t, { size: 13, color: i === 4 ? SOFT : INK });
  });
  ['修炼', '突破', '背包'].forEach((t, i) => s.btn(x + 52 + i * 99, 460, 94, 32, t, { size: 13 }));
  s.btn(x + 52, 500, 292, 38, '在网页查看完整档案 ↗', { kind: 'primary' });
  s.text(x + 52, 558, '按钮仅「青云子」可点击', { size: 11, color: SOFT });
  s.avatar(x + 30, 602, 14);
  s.rect(x + 52, 590, 292, 50, { r: 10 });
  s.text(x + 68, 620, '修炼结束：获得修为 132', { size: 13 });
  s.btn(x + 52, 648, 140, 32, '查看详情 ↗', { size: 13 });
  s.input(x + 16, 790, 280, 40, '发消息…');
  s.circle(x + 322, 810, 16);
  s.text(x + 322, 816, '+', { size: 18, anchor: 'middle' });
  arrow(s, x + 350, 519, 446, 519);

  x = 450;
  qqBrowser(s, x, '修仙 · 网页版');
  s.avatar(x + 180, 240, 44);
  s.text(x + 180, 322, '以 QQ 角色进入', { size: 18, weight: 700, anchor: 'middle' });
  s.text(x + 180, 348, '已通过 QQ 互联校验，无需注册和密码', { size: 12, color: SOFT, anchor: 'middle' });
  s.rect(x + 24, 372, 312, 124, { r: 10 });
  s.avatar(x + 66, 434, 26);
  s.text(x + 104, 418, '青云子', { size: 16, weight: 700 });
  s.chip(x + 160, 402, '感气境初期');
  s.text(x + 104, 448, '来源：修仙交流群 · 刚刚生成', { size: 12, color: SOFT });
  s.text(x + 104, 472, '身份：QQ 互联已校验 · 与本角色一致', { size: 12, color: SOFT });
  s.btn(x + 24, 516, 312, 48, '进入修仙', { kind: 'primary', size: 16 });
  s.text(x + 180, 592, '链接 5 分钟内有效，仅可使用一次', { size: 12, color: SOFT, anchor: 'middle' });
  s.text(x + 180, 614, '不是你本人？请直接关闭页面', { size: 12, color: SOFT, anchor: 'middle' });
  s.rect(x + 24, 648, 312, 104, { r: 10, dash: '6 4' });
  s.text(x + 40, 674, '登录态校验', { size: 14, weight: 600 });
  ['在手机 QQ 内打开', 'QQ 互联登录态有效（服务端已校验）', 'QQ 身份与链接角色一致'].forEach((t, i) => {
    s.text(x + 40, 700 + i * 22, '✓', { size: 12, weight: 700 });
    s.text(x + 60, 700 + i * 22, t, { size: 12, color: SOFT });
  });
  arrow(s, x + 350, 540, 856, 540);

  x = 860;
  qqBrowser(s, x, '角色档案');
  s.avatar(x + 50, 204, 30);
  s.text(x + 92, 198, '青云子', { size: 18, weight: 700 });
  s.chip(x + 152, 182, '感气境初期');
  s.text(x + 92, 224, '天灵根 · 火　战力 1,520　无宗门', { size: 12, color: SOFT });
  s.rect(x + 16, 250, 328, 112, { r: 10 });
  s.text(x + 32, 276, '修为', { size: 14, weight: 600 });
  s.text(x + 32, 306, '1,250 / 2,000', { size: 20, weight: 700 });
  s.progress(x + 32, 318, 296, 12, 0.625);
  s.text(x + 32, 350, '下一境界 感气境中期 · 本境上限 3,000', { size: 11, color: SOFT });
  s.rect(x + 16, 374, 328, 136, { r: 10 });
  s.text(x + 32, 400, '属性', { size: 14, weight: 600 });
  [['气血', '9,000 / 10,000'], ['真元', '7,000 / 10,000'], ['攻击', '1,200'], ['会心率', '12%']].forEach(([k, v], i) => {
    const cx = x + 32 + (i % 2) * 152;
    const cy = 428 + Math.floor(i / 2) * 42;
    s.text(cx, cy, k, { size: 12, color: SOFT });
    s.text(cx, cy + 20, v, { size: 14, weight: 600 });
  });
  s.rect(x + 16, 522, 328, 118, { r: 10 });
  s.text(x + 32, 548, '装备与功法', { size: 14, weight: 600 });
  ['武器　新手长剑', '防具　布衣', '主功法　青木诀'].forEach((t, i) => s.text(x + 32, 576 + i * 24, t, { size: 13 }));
  s.btn(x + 16, 656, 156, 44, '去 QQ 修炼', { kind: 'primary' });
  s.btn(x + 188, 656, 156, 44, '查看背包');
  s.text(x + 16, 740, '最近：修炼结束 +132 修为 · 刚刚', { size: 12, color: SOFT });
  h5Tabs(s, x, '总览');

  s.note(1, 70, 519);
  s.note(2, 70, 553);
  s.note(3, 474, 384);
  s.note(4, 474, 660);
  s.note(5, 878, 262);
  s.note(6, 70, 300);
  s.notes([
    'QQ 回复附加“在网页查看”链接按钮。QQ 官方机器人用键盘链接按钮（项目已支持 http/https 类型按钮）；OneBot 端发送纯文本链接。',
    '群聊中按钮限定只有发指令的玩家可点；链接被转发时，他人的互联身份与角色不一致即被拒绝，一次性票据再兜底（见 01、15）。',
    '在 QQ 内置浏览器打开后先完成 QQ 互联授权（见 01）；服务端校验通过且身份与角色一致，才显示本确认页。链接内含一次性票据，5 分钟有效，用后作废。',
    '无需注册、没有账号密码：手机 QQ 的登录态就是网页身份；不在手 Q 内打开无法进入。',
    '深链直达：按钮决定落地页（档案、背包、修为、悬赏、排行等），底部标签仍可切换到其他功能。',
    'QQ 内的文字回复保持简短，完整信息放到 H5，减少群内刷屏。',
  ]);
  return s;
}

function sheetH5Detail() {
  const s = new Sheet('12-H5-信息详情.svg', '12 H5 · 信息详情（背包 / 物品详情 / 修为与突破）');
  let x = 40;
  qqBrowser(s, x, '我的背包');
  bagGrid(s, x);
  h5Tabs(s, x, '背包');

  x = 450;
  qqBrowser(s, x, '我的背包');
  bagGrid(s, x);
  dim(s, x, 152, 420);
  bottomSheet(s, x, 390);
  s.text(x + 334, 426, '✕', { size: 16, anchor: 'end' });
  s.img(x + 24, 414, 80, 80);
  s.text(x + 120, 442, '渡厄丹', { size: 18, weight: 700 });
  s.text(x + 120, 468, '丹药 · 持有 20 · 可交易', { size: 12, color: SOFT });
  s.para(x + 24, 528, '突破失败时不扣修为，并增加失败加成。请在「突破 → 渡厄突破」中消耗，直接使用不会触发保护。', 312, { size: 13, lh: 20 });
  s.text(x + 24, 612, '获取途径：新手礼包、坊市、秘境', { size: 12, color: SOFT });
  s.btn(x + 24, 636, 312, 44, '去 QQ 渡厄突破（复制指令）', { kind: 'primary' });
  s.btn(x + 24, 692, 312, 44, '查看修为与突破');
  s.text(x + 180, 776, '网页只能查看，使用物品请回 QQ 发送指令', { size: 12, color: SOFT, anchor: 'middle' });

  x = 860;
  qqBrowser(s, x, '修为与突破');
  s.rect(x + 16, 166, 328, 148, { r: 10 });
  s.text(x + 32, 190, '当前修为', { size: 13, color: SOFT });
  s.text(x + 32, 224, '1,250', { size: 26, weight: 700 });
  s.text(x + 116, 224, '/ 2,000', { size: 15, color: SOFT });
  s.progress(x + 32, 238, 296, 12, 0.625);
  s.text(x + 32, 276, '每分钟修为　约 120', { size: 13 });
  s.text(x + 32, 300, '本境上限　3,000', { size: 12, color: SOFT });
  s.card(x + 16, 328, 328, 164, '突破条件');
  [['下一境界', '感气境中期'], ['基础参数', '42'], ['失败加成', '+8'], ['实际成功率', '50 / 101 ≈ 49.5%']].forEach(([k, v], i) => {
    s.text(x + 34, 400 + i * 24, k, { size: 13, color: SOFT });
    s.text(x + 326, 400 + i * 24, v, { size: 13, weight: 600, anchor: 'end' });
  });
  s.card(x + 16, 504, 328, 206, '突破记录');
  s.line(x + 40, 566, x + 40, 676, { stroke: LINE });
  [['12-29 10:18', '渡厄突破 · 失败，加成 +8'], ['12-28 21:02', '直接突破 · 成功 → 感气境初期'], ['12-28 20:55', '灵石修炼 · 修为 +900'], ['12-28 20:40', '创建角色 · 江湖好手']].forEach(([t, m], i) => {
    const cy = 566 + i * 36;
    s.circle(x + 40, cy, 5, { fill: i === 0 ? INK : '#fff' });
    s.text(x + 54, cy + 5, t, { size: 11, color: SOFT });
    s.text(x + 134, cy + 5, m, { size: 12 });
  });
  s.btn(x + 16, 724, 328, 44, '去 QQ 突破（复制指令）', { kind: 'primary' });
  h5Tabs(s, x, '修炼');

  s.note(1, 58, 238);
  s.note(2, 470, 402);
  s.note(3, 470, 658);
  s.note(4, 878, 178);
  s.note(5, 878, 340);
  s.notes([
    '背包按类型分栏、可搜索，三列网格适配手机屏宽。',
    '物品详情用底部弹层，不跳页；关闭后保留列表滚动位置。',
    '按钮给出该物品在 QQ 中的指令（如「使用 回元丹」；突破类丹药给出「渡厄突破」），复制后回 QQ 发送，网页不直接使用。',
    '修为页把“我的修为”“突破概率”“我的突破统计”三条指令的信息合到一页。',
    '概率按真实判定展示（0~100 共 101 个结果）。',
  ]);
  return s;
}

function sheetH5World() {
  const s = new Sheet('13-H5-世界信息.svg', '13 H5 · 世界信息（排行榜 / 宗门 / 坊市，P1）');
  let x = 40;
  qqBrowser(s, x, '排行榜');
  s.rect(x + 16, 166, 328, 34, { r: 17 });
  ['境界', '战力', '灵石', '竞技场'].forEach((t, i) => {
    const cx = x + 16 + i * 82;
    if (i === 0) s.rect(cx + 2, 168, 78, 30, { r: 15, fill: INK, stroke: 'none' });
    s.text(cx + 41, 188, t, { size: 13, anchor: 'middle', color: i === 0 ? '#fff' : INK, weight: i === 0 ? 700 : 400 });
  });
  const ranks = [['玄霄真人', '至尊境圆满'], ['紫阳子', '至尊境中期'], ['云中鹤', '至尊境初期'], ['清虚', '遁一境圆满'], ['落霞', '遁一境中期'], ['白石', '遁一境初期'], ['无尘', '斩我境圆满'], ['寒江', '斩我境中期'], ['问道', '斩我境初期']];
  ranks.forEach(([n, r], i) => {
    const cy = 214 + i * 52;
    s.text(x + 32, cy + 30, String(i + 1), { size: 15, weight: i < 3 ? 700 : 400, anchor: 'middle', color: i < 3 ? INK : SOFT });
    s.avatar(x + 70, cy + 25, 15);
    s.text(x + 96, cy + 22, n, { size: 14, weight: 600 });
    s.text(x + 96, cy + 40, r, { size: 11, color: SOFT });
    s.text(x + 334, cy + 30, `战力 ${(98 - i * 7)}万`, { size: 12, color: SOFT, anchor: 'end' });
    s.line(x + 16, cy + 52, x + 344, cy + 52, { stroke: '#e3e3e3', sw: 1 });
  });
  s.rect(x + 16, 700, 328, 64, { r: 10, fill: FILL });
  s.text(x + 32, 728, '我的排名　第 1,024 名', { size: 14, weight: 700 });
  s.text(x + 32, 750, '青云子 · 感气境初期', { size: 12, color: SOFT });
  h5Tabs(s, x, '排行');

  x = 450;
  qqBrowser(s, x, '宗门详情');
  s.rect(x + 16, 166, 328, 132, { r: 10 });
  s.img(x + 32, 182, 60, 60);
  s.text(x + 106, 200, '太虚宗', { size: 18, weight: 700 });
  s.text(x + 106, 224, '宗主 玄霄真人 · 成员 48 / 50', { size: 12, color: SOFT });
  s.text(x + 106, 246, '建设度 12,000 · 宗门排名 第 3', { size: 12, color: SOFT });
  s.btn(x + 106, 258, 120, 30, '去 QQ 加入', { kind: 'primary', size: 13 });
  s.rect(x + 16, 312, 328, 34, { r: 17 });
  ['成员', '宗门任务', '宗门商店'].forEach((t, i) => {
    const cx = x + 16 + i * 109;
    if (i === 0) s.rect(cx + 2, 314, 105, 30, { r: 15, fill: INK, stroke: 'none' });
    s.text(cx + 54, 334, t, { size: 13, anchor: 'middle', color: i === 0 ? '#fff' : INK, weight: i === 0 ? 700 : 400 });
  });
  [['玄霄真人', '宗主', '至尊境圆满'], ['紫阳子', '长老', '至尊境中期'], ['落霞', '长老', '遁一境中期'], ['白石', '亲传', '遁一境初期'], ['寒江', '内门', '斩我境中期'], ['问道', '外门', '斩我境初期'], ['松风', '外门', '大乘境圆满']].forEach(([n, p, r], i) => {
    const cy = 360 + i * 54;
    s.avatar(x + 38, cy + 24, 15);
    s.text(x + 64, cy + 30, n, { size: 14, weight: 600 });
    s.chip(x + 64 + tw(n, 14) + 10, cy + 13, p, { size: 11, fill: '#fff' });
    s.text(x + 334, cy + 30, r, { size: 12, color: SOFT, anchor: 'end' });
    s.line(x + 16, cy + 54, x + 344, cy + 54, { stroke: '#e3e3e3', sw: 1 });
  });
  h5Tabs(s, x, null);

  x = 860;
  qqBrowser(s, x, '坊市');
  s.input(x + 16, 166, 328, 34, '搜索物品或卖家');
  let cx = x + 16;
  ['全部', '丹药', '装备', '功法', '材料'].forEach((t, i) => {
    cx += s.chip(cx, 210, t, { fill: i === 0 ? '#e6e6e6' : '#fff', size: 12 }) + 8;
  });
  [['渡厄丹', '紫阳子', '1,200,000'], ['玄铁剑', '寒江', '8,800,000'], ['青木诀', '落霞', '3,000,000'], ['筑基丹', '白石', '560,000'], ['灵草 ×10', '松风', '90,000'], ['聚灵符', '问道', '150,000']].forEach(([n, seller, price], i) => {
    const cy = 250 + i * 84;
    s.img(x + 16, cy + 10, 56, 56);
    s.text(x + 84, cy + 30, n, { size: 14, weight: 600 });
    s.text(x + 84, cy + 52, `卖家 ${seller} · 剩余 3`, { size: 11, color: SOFT });
    s.text(x + 344, cy + 30, `${price} 灵石`, { size: 13, weight: 700, anchor: 'end' });
    s.btn(x + 284, cy + 42, 60, 28, '去 QQ', { size: 12 });
    s.line(x + 16, cy + 80, x + 344, cy + 80, { stroke: '#e3e3e3', sw: 1 });
  });
  h5Tabs(s, x, null);

  s.note(1, 58, 178);
  s.note(2, 58, 712);
  s.note(3, 708, 273);
  s.note(4, 1214, 306);
  s.note(5, 1212, 166);
  s.notes([
    '查看类页面对所有登录玩家开放，替代 QQ 里刷屏的排行榜、宗门信息、坊市列表长文本。',
    '排行榜底部固定显示“我的排名”。',
    '宗门页按身份给出对应的 QQ 指令入口（如加入宗门），点击后复制指令回 QQ。',
    '坊市只读展示；购买、上架在 QQ 中完成，网页给出带编号的购买指令。',
    '本页为 P1，只读。',
  ]);
  return s;
}

function sheetH5Action() {
  const s = new Sheet('二期/14-H5-网页写操作与回执.svg', '14（一期不做）H5 · 网页写操作（修炼计时 / 突破确认 / 结果页）');
  let x = 40;
  qqBrowser(s, x, '修炼');
  s.text(x + 16, 186, '修为 1,250 / 2,000', { size: 14, weight: 600 });
  s.progress(x + 16, 198, 328, 12, 0.625);
  s.text(x + 16, 232, '本境上限 3,000 · 状态 修炼中', { size: 12, color: SOFT });
  s.rect(x + 16, 248, 328, 38, { r: 19 });
  ['修炼', '闭关', '灵石修炼'].forEach((t, i) => {
    const cx = x + 16 + i * 109;
    if (i === 0) s.rect(cx + 2, 250, 105, 34, { r: 17, fill: INK, stroke: 'none' });
    s.text(cx + 54, 272, t, { size: 13, anchor: 'middle', color: i === 0 ? '#fff' : INK, weight: i === 0 ? 700 : 400 });
  });
  s.circle(x + 180, 412, 84, { sw: 2, stroke: LINE });
  s.push(`<path d="M ${x + 180} 328 A 84 84 0 1 1 ${x + 180 - 84 * Math.sin(Math.PI * 0.6)} ${412 - 84 * Math.cos(Math.PI * 0.6)}" fill="none" stroke="${INK}" stroke-width="6"/>`);
  s.text(x + 180, 418, '00:42', { size: 32, weight: 700, anchor: 'middle' });
  s.text(x + 180, 446, '修炼中', { size: 13, color: SOFT, anchor: 'middle' });
  s.text(x + 180, 540, '预计 +108 ~ +156 修为', { size: 16, weight: 700, anchor: 'middle' });
  s.text(x + 180, 568, '约 60 秒后自动结算，可以离开页面', { size: 12, color: SOFT, anchor: 'middle' });
  s.text(x + 180, 590, '结果写入消息中心', { size: 12, color: SOFT, anchor: 'middle' });
  s.btn(x + 16, 712, 328, 50, '修炼中…', { kind: 'disabled', size: 15 });
  h5Tabs(s, x, '修炼');

  x = 450;
  qqBrowser(s, x, '突破');
  s.rect(x + 16, 166, 328, 96, { r: 10 });
  s.text(x + 32, 194, '下一境界：感气境中期', { size: 15, weight: 600 });
  s.text(x + 32, 222, '需求修为 2,000 · 当前 2,130 · 已达标', { size: 12, color: SOFT });
  s.text(x + 32, 246, '成功率 50 / 101 ≈ 49.5%', { size: 12, color: SOFT });
  ['直接突破', '渡厄突破', '渡厄金丹突破'].forEach((t, i) => {
    s.rect(x + 16, 276 + i * 70, 328, 58, { r: 10, sw: i === 1 ? 3 : 1.5 });
    s.text(x + 32, 310 + i * 70, t, { size: 15, weight: 600 });
  });
  dim(s, x, 152, 520);
  bottomSheet(s, x, 490);
  s.text(x + 24, 536, '确认渡厄突破', { size: 18, weight: 700 });
  [['消耗', '渡厄丹 ×1（持有 20）'], ['成功率', '50 / 101 ≈ 49.5%'], ['失败后果', '不扣修为，失败加成 +8']].forEach(([k, v], i) => {
    s.text(x + 24, 572 + i * 28, k, { size: 13, color: SOFT });
    s.text(x + 336, 572 + i * 28, v, { size: 13, weight: 600, anchor: 'end' });
  });
  s.checkbox(x + 24, 646, false, '连续尝试', { size: 13 });
  s.text(x + 24, 684, '最多 5 次，成功即停；预扣 15 体力（当前 80）', { size: 11, color: SOFT });
  s.btn(x + 24, 712, 120, 48, '取消');
  s.btn(x + 156, 712, 180, 48, '确认突破', { kind: 'primary', size: 15 });

  x = 860;
  qqBrowser(s, x, '突破结果');
  s.circle(x + 180, 240, 40, { sw: 3 });
  s.text(x + 180, 252, '✓', { size: 34, weight: 700, anchor: 'middle' });
  s.text(x + 180, 318, '突破成功', { size: 24, weight: 700, anchor: 'middle' });
  s.text(x + 180, 350, '感气境初期 → 感气境中期', { size: 15, anchor: 'middle' });
  s.rect(x + 16, 378, 328, 160, { r: 10 });
  [['修为', '2,130 → 2,130'], ['渡厄丹', '20 → 19'], ['尝试次数', '第 2 次成功'], ['回执号', 'R-20261229-0013']].forEach(([k, v], i) => {
    s.text(x + 32, 414 + i * 34, k, { size: 13, color: SOFT });
    s.text(x + 328, 414 + i * 34, v, { size: 13, weight: 600, anchor: 'end' });
  });
  s.btn(x + 16, 566, 328, 46, '继续修炼', { kind: 'primary' });
  s.btn(x + 16, 624, 328, 46, '回到 QQ');
  s.text(x + 180, 700, '结果已写入消息中心，并同步推送到 QQ', { size: 12, color: SOFT, anchor: 'middle' });
  s.rect(x + 16, 724, 328, 44, { r: 10, dash: '5 4' });
  s.text(x + 180, 752, '失败 / 已拒绝 / 异常 / 未知 均用同一结果页', { size: 12, color: SOFT, anchor: 'middle' });

  s.note(1, 70, 330);
  s.note(2, 470, 502);
  s.note(3, 470, 654);
  s.note(4, 878, 390);
  s.note(5, 878, 636);
  s.notes([
    '计时只做展示，结算以服务端为准；关闭页面不影响结算。',
    '写操作统一用底部确认层：列出消耗、成功率和失败后果，再确认。',
    '连续模式在确认层勾选，写明“最多 5 次、成功即停、预扣体力”。',
    '结果页给出前后数值和回执号；拒绝、异常、未知三种状态沿用 08 的回执规则。',
    '“回到 QQ”关闭 H5 回到 QQ 会话，具体行为以 QQ 内置浏览器为准（待验证）。',
  ]);
  return s;
}

function sheetH5Guide() {
  const s = new Sheet('14-H5-去QQ操作引导.svg', '14 H5 · 去 QQ 操作（状态查看 / 操作引导层 / 回 QQ 完成）');
  let x = 40;
  qqBrowser(s, x, '修炼');
  s.text(x + 16, 186, '修为 1,250 / 2,000', { size: 14, weight: 600 });
  s.progress(x + 16, 198, 328, 12, 0.625);
  s.text(x + 16, 232, '本境上限 3,000 · 状态 修炼中（QQ 发起）', { size: 12, color: SOFT });
  s.circle(x + 180, 360, 84, { sw: 2, stroke: LINE });
  s.push(`<path d="M ${x + 180} 276 A 84 84 0 1 1 ${x + 180 - 84 * Math.sin(Math.PI * 0.6)} ${360 - 84 * Math.cos(Math.PI * 0.6)}" fill="none" stroke="${INK}" stroke-width="6"/>`);
  s.text(x + 180, 366, '00:42', { size: 32, weight: 700, anchor: 'middle' });
  s.text(x + 180, 394, '修炼中', { size: 13, color: SOFT, anchor: 'middle' });
  s.text(x + 180, 484, '约 42 秒后由机器人在 QQ 中结算', { size: 13, anchor: 'middle' });
  s.text(x + 180, 508, '结算后刷新本页查看最新修为', { size: 12, color: SOFT, anchor: 'middle' });
  s.rect(x + 16, 540, 328, 150, { r: 10 });
  s.text(x + 32, 566, '修炼相关操作（在 QQ 中完成）', { size: 13, weight: 600 });
  [['修炼', '60 秒'], ['闭关 / 出关', '按时长结算'], ['灵石修炼', '灵石换修为']].forEach(([t, d], i) => {
    const cy = 600 + i * 30;
    s.text(x + 32, cy, t, { size: 13 });
    s.text(x + 150, cy, d, { size: 11, color: SOFT });
    s.btn(x + 262, cy - 19, 66, 26, '去 QQ', { size: 12 });
  });
  s.btn(x + 16, 712, 328, 46, '刷新状态');
  h5Tabs(s, x, '修炼');
  arrow(s, 402, 640, 446, 640);

  x = 450;
  qqBrowser(s, x, '突破');
  s.rect(x + 16, 166, 328, 96, { r: 10 });
  s.text(x + 32, 194, '下一境界：感气境中期', { size: 15, weight: 600 });
  s.text(x + 32, 222, '需求修为 2,000 · 当前 2,130 · 已达标', { size: 12, color: SOFT });
  s.text(x + 32, 246, '成功率 50 / 101 ≈ 49.5%', { size: 12, color: SOFT });
  ['直接突破', '渡厄突破', '渡厄金丹突破'].forEach((t, i) => {
    s.rect(x + 16, 276 + i * 64, 328, 54, { r: 10, sw: i === 1 ? 3 : 1.5 });
    s.text(x + 32, 308 + i * 64, t, { size: 15, weight: 600 });
    s.text(x + 328, 308 + i * 64, '去 QQ ›', { size: 13, color: SOFT, anchor: 'end' });
  });
  dim(s, x, 152, 470);
  bottomSheet(s, x, 440);
  s.text(x + 24, 486, '在 QQ 中完成「渡厄突破」', { size: 18, weight: 700 });
  [['消耗', '渡厄丹 ×1（持有 20）'], ['当前成功率', '50 / 101 ≈ 49.5%'], ['失败后果', '不扣修为，失败加成 +8']].forEach(([k, v], i) => {
    s.text(x + 24, 520 + i * 26, k, { size: 13, color: SOFT });
    s.text(x + 336, 520 + i * 26, v, { size: 13, weight: 600, anchor: 'end' });
  });
  s.text(x + 24, 604, '以上仅供参考，以 QQ 中的结算为准', { size: 11, color: SOFT });
  s.rect(x + 24, 618, 312, 48, { r: 8, dash: '4 3' });
  s.text(x + 40, 648, '渡厄突破', { size: 16, weight: 600 });
  s.btn(x + 256, 627, 64, 30, '复制', { size: 13 });
  s.btn(x + 24, 680, 312, 46, '复制指令并回到 QQ', { kind: 'primary' });
  s.btn(x + 24, 736, 312, 40, '取消', { size: 13 });
  arrow(s, 812, 703, 856, 703);

  x = 860;
  qqChat(s, x, '修仙机器人');
  const ut = '渡厄突破';
  const uw = tw(ut, 13) + 24;
  s.rect(x + 306 - uw, 176, uw, 34, { r: 10, fill: '#e6e6e6', stroke: 'none' });
  s.text(x + 306 - uw / 2, 198, ut, { size: 13, anchor: 'middle' });
  s.avatar(x + 332, 193, 14);
  s.avatar(x + 30, 242, 14);
  s.rect(x + 52, 230, 292, 158, { r: 10 });
  s.text(x + 68, 256, '渡厄突破成功', { size: 14, weight: 700 });
  ['感气境初期 → 感气境中期', '消耗 渡厄丹 ×1（剩余 19）'].forEach((t, i) => s.text(x + 68, 284 + i * 24, t, { size: 13 }));
  s.btn(x + 68, 340, 150, 32, '在网页查看 ↗（P1）', { size: 12 });
  s.para(x + 180, 430, '回到网页后刷新，显示新的境界和背包数量。', 290, { size: 12, color: SOFT, anchor: 'middle', lh: 20 });
  s.rect(x + 16, 480, 328, 120, { r: 10, dash: '6 4' });
  s.text(x + 32, 508, '回不到 QQ 时', { size: 14, weight: 700 });
  s.para(x + 32, 534, '指令已复制。请点左上角 ✕ 关闭网页，在机器人对话框长按粘贴并发送。', 296, { size: 12, color: SOFT, lh: 20 });
  s.input(x + 16, 790, 280, 40, '发消息…');

  s.note(1, 366, 182);
  s.note(2, 70, 484);
  s.note(3, 796, 470);
  s.note(4, 464, 703);
  s.note(5, 878, 256);
  s.notes([
    '一期网页只查看状态：修炼、闭关、突破、使用物品、签到等所有写操作都在 QQ 中向机器人发送指令完成，网页不提交任何操作。',
    '状态和倒计时来自 QQ 端的真实记录，只做展示；结算由机器人在 QQ 中完成，网页刷新后看到最新结果。',
    '点击操作弹出引导层：说明在 QQ 中完成，列出参考数值（以 QQ 结算为准）和对应指令；指令可带参数（如物品名、数量），一键复制。',
    '“复制指令并回到 QQ”复制后尝试关闭网页回到 QQ 会话；回不去时提示手动返回并粘贴发送（QQ 内置浏览器行为待验证）。',
    '机器人在 QQ 中照常回复结果（一期不改现有回复），回到网页刷新即可看到新状态；网页不另发推送。P1 可在关键回复加“在网页查看”链接（不带票据，依赖已有会话）。',
  ]);
  return s;
}

function sheetH5Edge() {
  const s = new Sheet('15-H5-链接边界态与小程序形态.svg', '15 H5 · 链接边界态 / 分享名片（长期有效） / 小程序形态（P2）');
  let x = 40;
  qqBrowser(s, x, '修仙 · 网页版');
  s.circle(x + 180, 262, 42, { sw: 3 });
  s.text(x + 180, 276, '!', { size: 38, weight: 700, anchor: 'middle' });
  s.text(x + 180, 346, '链接已失效', { size: 20, weight: 700, anchor: 'middle' });
  s.para(x + 180, 380, '链接 5 分钟内有效且只能使用一次。请回到 QQ，向机器人发送「网页」重新获取。', 290, { size: 13, color: SOFT, anchor: 'middle', lh: 22 });
  s.btn(x + 24, 466, 312, 46, '复制指令「网页」', { kind: 'primary' });
  s.btn(x + 24, 524, 312, 46, '回到 QQ');
  s.text(x + 180, 600, '网页版没有账号密码，只能从手机 QQ 进入', { size: 12, color: SOFT, anchor: 'middle' });

  x = 450;
  qqBrowser(s, x, '道友名片');
  s.rect(x + 16, 166, 328, 46, { r: 8, dash: '5 4' });
  s.text(x + 180, 194, '「青云子」邀请你一起修仙', { size: 13, weight: 600, anchor: 'middle' });
  s.avatar(x + 180, 266, 40);
  s.text(x + 180, 334, '青云子', { size: 20, weight: 700, anchor: 'middle' });
  s.chip(x + 140, 346, '感气境初期');
  s.rect(x + 16, 386, 328, 132, { r: 10 });
  [['宗门', '太虚宗'], ['修为排行', '第 1,024 位'], ['称号', '初入仙途'], ['修仙天数', '9 天']].forEach(([k, v], i) => {
    s.text(x + 32, 416 + i * 28, k, { size: 13, color: SOFT });
    s.text(x + 328, 416 + i * 28, v, { size: 13, weight: 600, anchor: 'end' });
  });
  s.text(x + 180, 540, '实时数据 · 更新于 10:20 · 不含灵石、背包等私有信息', { size: 11, color: SOFT, anchor: 'middle' });
  s.rect(x + 16, 556, 328, 48, { r: 8, dash: '4 3' });
  s.text(x + 44, 586, '邀请码  QY7K2M', { size: 15, weight: 700 });
  s.btn(x + 264, 565, 64, 30, '复制', { size: 13 });
  s.btn(x + 24, 620, 312, 46, '我也要修仙（去 QQ 添加机器人）', { kind: 'primary' });
  s.para(x + 180, 692, '创建角色后向机器人发送「邀请码 QY7K2M」', 300, { size: 12, color: SOFT, anchor: 'middle', lh: 18 });
  s.text(x + 180, 740, '名片关闭或重置后，旧链接显示“该名片已失效”', { size: 11, color: SOFT, anchor: 'middle' });

  x = 860;
  miniFrame(s, x, '修仙');
  s.chip(x + 16, 164, 'P2 示意 · 与 H5 共用同一后端接口', { dash: '4 3', fill: '#fff', color: SOFT });
  s.avatar(x + 44, 230, 26);
  s.text(x + 80, 226, '青云子', { size: 17, weight: 700 });
  s.chip(x + 136, 210, '感气境初期');
  s.text(x + 80, 250, '灵石 12,345,678 · 体力 80/100', { size: 12, color: SOFT });
  s.rect(x + 16, 274, 328, 112, { r: 10 });
  s.text(x + 32, 300, '修为 1,250 / 2,000', { size: 15, weight: 600 });
  s.progress(x + 32, 312, 296, 12, 0.625);
  s.btn(x + 32, 338, 140, 36, '修炼', { kind: 'primary' });
  s.btn(x + 188, 338, 140, 36, '突破');
  s.rect(x + 16, 400, 328, 140, { r: 10 });
  s.text(x + 32, 426, '今日', { size: 14, weight: 600 });
  [['修仙签到', '去 QQ'], ['仙途奇缘', '去 QQ'], ['悬赏令', '去 QQ']].forEach(([t, b], i) => {
    const cy = 460 + i * 30;
    s.text(x + 32, cy, t, { size: 13 });
    s.btn(x + 270, cy - 19, 58, 26, b, { size: 12 });
  });
  ['背包', '功法', '宗门', '历练', '坊市', '排行', '炼体', '更多'].forEach((t, i) => {
    const cx = x + 16 + (i % 4) * 84;
    const cy = 556 + Math.floor(i / 4) * 78;
    s.rect(cx, cy, 76, 66, { r: 8 });
    s.rect(cx + 28, cy + 10, 20, 20, { r: 5, fill: FILL });
    s.text(cx + 38, cy + 52, t, { size: 12, anchor: 'middle' });
  });
  h5Tabs(s, x, '总览');

  s.note(1, 70, 489);
  s.note(2, 474, 189);
  s.note(3, 474, 580);
  s.note(6, 474, 643);
  s.note(4, 1206, 102);
  s.note(5, 1114, 176);
  s.notes([
    '票据过期或已使用时不建立会话，引导回 QQ 发「网页」重新获取；没有其他登录方式。',
    '分享名片长期有效，直到本人关闭或重置（QQ 发「关闭名片」/「重置名片」）；链接里是随机分享码，不含玩家 ID，只能看名片，不能登录或操作。每次打开显示实时数据并标注更新时间。',
    '只公开道号、境界、宗门、修为排行、称号、修仙天数；不含灵石、背包、属性。任何浏览器都能打开。',
    'QQ 小程序为 P2：界面沿用 H5，右上角为小程序胶囊按钮，共用同一后端接口；需要单独注册小程序并过审。',
    '平台规则待验证：QQ 链接按钮的域名要求、能否从机器人消息直接打开小程序。',
    '“我也要修仙”进入加机器人好友引导；新玩家创建角色后发「邀请码 QY7K2M」，沿用现有邀请系统记录邀请关系（每人只能填一次、不能填自己），网页端不新增奖励。',
  ]);
  return s;
}

const sheets = [
  sheetEntry, sheetOnboard, sheetHome, sheetCultivate, sheetBreak, sheetBag, sheetGuide, sheetMessages, sheetMine, sheetMobile,
  sheetH5Entry, sheetH5Detail, sheetH5World, sheetH5Guide, sheetH5Edge, sheetTicketView, sheetHelpButton,
  sheetRegisterP2, sheetCreateP2, sheetBindP2, sheetH5Action, sheetWebPush,
];
for (const build of sheets) {
  const s = build();
  const out = path.join(__dirname, s.file);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, s.svg());
  console.log('wrote', s.file);
}
