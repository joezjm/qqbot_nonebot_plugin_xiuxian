const fs = require('node:fs');
const path = require('node:path');

const DIR = __dirname;
const WIDTH = 1800;
const C = {
  ink: '#1E293B', muted: '#64748B', line: '#BBBFC4',
  blue: ['#EFF6FF', '#93C5FD'], green: ['#F0FDF4', '#86EFAC'],
  purple: ['#F5F3FF', '#C4B5FD'], amber: ['#FFFBEB', '#FCD34D'],
  slate: ['#F8FAFC', '#CBD5E1'],
};

function text(id, x, y, width, value, size = 21, color = C.ink) {
  return { type: 'text', id, x, y, width, height: 'fit-content', text: value,
    fontSize: size, textColor: color, textAlign: 'left', verticalAlign: 'top' };
}
function card(id, x, y, width, value, color = C.slate, type = 'rect', size = 21) {
  return { type, id, x, y, width, height: 'fit-content', text: value,
    fontSize: size, textColor: C.ink, fillColor: '#FFFFFF',
    borderColor: color[1], borderWidth: 2, borderRadius: 12,
    textAlign: 'center', verticalAlign: 'middle' };
}
function frame(id, x, y, width, height, color = C.slate) {
  return { type: 'frame', id, x, y, width, height, layout: 'none', gap: 24,
    padding: 24, fillColor: color[0], borderColor: color[1], borderWidth: 2,
    borderRadius: 16, children: [] };
}
function edge(id, from, to, fromAnchor = 'right', toAnchor = 'left', label = '', dashed = false) {
  return { type: 'connector', id, connector: { from, to, fromAnchor, toAnchor,
    lineShape: 'straight', lineColor: C.line, lineWidth: 2, endArrow: 'triangle',
    lineStyle: dashed ? 'dashed' : 'solid', label } };
}
function title(nodes, value, subtitle) {
  nodes.push(text('title', 50, 35, 1700, value, 38));
  nodes.push(text('subtitle', 50, 94, 1700, subtitle, 21, C.muted));
}

function architecture() {
  const nodes = [];
  title(nodes, '修仙插件 · 当前技术架构', 'Python / NoneBot 混合式模块化单体  |  源码基线 fe8a8f54  |  静态分析，不代表运行验证');
  const layers = [
    ['接入层', C.blue, [
      'QQ / OneBot V11\n平台消息与会话', '浏览器 / 管理客户端\nHTTP 与模板页面',
      'CLI 维护入口\nhealth / migrate / backup', 'APScheduler\n周期任务与后台触发']],
    ['适配层', C.blue, [
      '新 NoneBot matcher\nCommandContext / ReplyPlan', '历史 xiuxian_* handler\n仍加载，部分回注新用例',
      '两套 Flask app\n旧实际监听 / 新 factory', 'JobRegistry / Executor\n兼容调度桥与新任务']],
    ['应用层', C.green, [
      '修炼 / 玩家 / 日常\nbuff / info / sign_in', '经济 / 背包 / 制作\ntrade / back / pet',
      '战斗 / 宗门 / 活动\nboss / sect / activity', '管理与运维用例\nconfig / database / backup']],
    ['边界层', C.purple, [
      '领域规则与冻结快照\n纯计算 / resolver / DTO', 'Compatibility / 旧 DAO\n历史引擎、工具与状态',
      'SQL Repository / UoW\n回执 / ledger / audit / outbox', 'MessageDeliveryService\n能力选路 / 媒体 / 平台发送']],
  ];
  layers.forEach(([name, color, items], i) => {
    const y = 165 + i * 215;
    nodes.push(frame(`layer${i}`, 180, y, 1570, 168, color));
    nodes.push(text(`label${i}`, 40, y + 60, 125, name, 27));
    items.forEach((value, j) => nodes.push(card(`layer${i}card${j}`, 210 + j * 385, y + 38, 350, value, color)));
    if (i > 0) nodes.push(edge(`layeredge${i}`, `layer${i - 1}`, `layer${i}`, 'bottom', 'top'));
  });
  const y = 1025;
  nodes.push(frame('storage', 180, y, 1570, 203, C.amber));
  nodes.push(text('storage-label', 40, y + 65, 125, '存储层', 27));
  const stores = [
    ['核心 / 交易', 'xiuxian.db / trade.db\n资产、库存、交易与回执'],
    ['扩展 / 传承', 'player.db / xiuxian_impart.db\n统计、任务、Boss、传承'],
    ['消息记录', 'message.db\n消息、昵称、赛季投影'],
    ['配置 / 活动', 'JSON / activity.db\n旧状态、定义、文件缓存'],
  ];
  stores.forEach(([name, desc], j) => {
    const x = 210 + j * 385;
    nodes.push(card(`db${j}`, x + 75, y + 23, 200, name, C.amber, 'cylinder', 21));
    nodes.push(text(`dbdesc${j}`, x, y + 114, 350, desc, 20, C.muted));
  });
  nodes.push(edge('to-storage', 'layer3', 'storage', 'bottom', 'top'));
  nodes.push(frame('runtime', 180, 1300, 1570, 150, C.slate));
  nodes.push(text('runtime-label', 40, 1335, 125, '控制面', 27));
  nodes.push(card('lifecycle', 210, 1326, 470, '组合根与生命周期\nfilesystem → migrations → services\n→ jobs → Web', C.slate, 'rect', 20));
  nodes.push(card('observation', 710, 1326, 470, '观测与故障定位\nrequest / operation / job、审计与补偿', C.slate, 'rect', 20));
  nodes.push(card('backup', 1210, 1326, 500, '配置、迁移与恢复\n单库快照 ≠ 全数据跨库一致冷备份', C.slate, 'rect', 20));
  nodes.push(text('note', 180, 1473, 1560,
    '层间箭头表示主要职责流，不保证历史路径严格分层。平台表分布在五个登记库；活动玩家状态部分已迁入主库。', 21, C.muted));
  return { version: 2, nodes };
}

function dataFlow() {
  const nodes = [];
  title(nodes, '数据调用链路 · 提交与恢复边界', '核心资产提交、附加投影、消息送达是三个不同结果；不可用发送失败推断业务没有扣费');
  const inputs = [
    ['input', '平台 / Web / Job\n提取身份与操作输入'],
    ['app', 'Feature Application\n校验 / 稳定 operation_id'],
    ['plan', '规则与快照\n收益计划 / expected state'],
    ['core', 'Repository / UoW\n资产 / 回执 / 写后校验'],
    ['receipt', '持久化结果\n业务回执 / ledger / audit'],
  ];
  inputs.forEach(([id, value], i) => nodes.push(card(id, 50 + 350 * i, 195, 300, value, C.blue)));
  inputs.slice(1).forEach(([id], i) => nodes.push(edge(`main${i}`, inputs[i][0], id)));
  nodes.push(text('read-note', 50, 320, 1680,
    '读取：只读投影 / 批量预加载 → 规则计划；写入时重新校验快照。所有 QPS、峰值与崩溃恢复效果均未实测。', 21, C.muted));
  const after = [
    ['committed', '核心 COMMIT\n已经结算，不得重复资产'],
    ['effects', 'Outbox / Effects\n稳定 event_id 与幂等投影'],
    ['gateway', 'ReplyPlan / Gateway\n消息能力适配与错误分类'],
    ['platform', '平台接受 / 审核 / 失败\n发送结果不撤销已提交数据'],
  ];
  after.forEach(([id, value], i) => nodes.push(card(id, 50 + 440 * i, 440, 370, value, C.green)));
  after.slice(1).forEach(([id], i) => nodes.push(edge(`after${i}`, after[i][0], id)));
  nodes.push(edge('core-commit', 'core', 'committed', 'bottom', 'top', '', true));
  nodes[nodes.length - 1].connector.lineShape = 'polyline';
  nodes[nodes.length - 1].connector.waypoints = [{ x: 1250, y: 375 }, { x: 235, y: 375 }];
  nodes.push(text('after-note', 50, 580, 1680,
    '投影失败：保留 failed / pending 与重放证据，reconcile 仅处理已注册动作。domain outbox 不是所有聊天回复的可靠发件箱。', 21, C.muted));
  const panels = [
    ['single', C.green, 'A · 单库事务', [
      '同连接：BEGIN / BEGIN IMMEDIATE', '资产 + 业务回执 + 账本 / 事件', '完整 SAVEPOINT 拒绝回滚', 'COMMIT 后投影 / 发送独立'],
      '示例：正常签到、赠送核心事务\n事务内失败可回滚；已提交后不可撤销'],
    ['attach', C.purple, 'B · 单连接 ATTACH', [
      '主库连接附加 player / activity', '同一事务更新多个文件', '异常可回滚未提交变更', 'WAL 下不保证断电级跨文件原子'],
      '示例：Boss 等多库核心结算\n须保留回执与跨文件对账策略'],
    ['staged', C.amber, 'C · 独立阶段提交', [
      'UoW-1：ledger.started → COMMIT', 'UoW-2：核心回执 / outbox → COMMIT', 'UoW-3：ledger.finish → COMMIT', 'effects / reconcile 恢复附加状态'],
      '示例：正常出关\n后续错误不回滚已完成阶段'],
  ];
  panels.forEach(([id, color, name, steps, note], i) => {
    const x = 50 + i * 580;
    nodes.push(frame(id, x, 690, 540, 485, color));
    nodes.push(text(`${id}title`, x + 24, 715, 490, name, 28));
    steps.forEach((value, j) => {
      nodes.push(card(`${id}step${j}`, x + 24, 777 + 75 * j, 490, value, color, 'rect', 20));
    });
    nodes.push(text(`${id}note`, x + 24, 1097, 490, note, 20, C.muted));
  });
  nodes.push(text('footer', 50, 1225, 1700,
    '已知拒绝：reason + subject 贯穿仓储、回执与回复。未知异常：日志 + 安全定位号。重试必须使用稳定请求身份。', 22));
  return { version: 2, nodes };
}

function escapeXml(value) {
  return String(value).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' }[c]));
}
function dimensions(node) {
  const font = node.fontSize || 21;
  const lines = String(node.text || '').split('\n');
  const height = typeof node.height === 'number' ? node.height :
    lines.length * font * 1.45 + (node.type === 'text' ? 4 : node.type === 'cylinder' ? 44 : 30);
  return { x: node.x || 0, y: node.y || 0, width: node.width, height, font, lines };
}
function anchor(node, name) {
  const b = dimensions(node);
  return { top: [b.x + b.width / 2, b.y], bottom: [b.x + b.width / 2, b.y + b.height],
    left: [b.x, b.y + b.height / 2], right: [b.x + b.width, b.y + b.height / 2] }[name];
}
function render(document, height) {
  const ids = new Map(document.nodes.filter(n => n.id).map(n => [n.id, n]));
  if (ids.size !== document.nodes.filter(n => n.id).length) throw new Error('Duplicate node id');
  const svg = [`<svg xmlns="http://www.w3.org/2000/svg" width="${WIDTH}" height="${height}" viewBox="0 0 ${WIDTH} ${height}">`,
    '<defs><marker id="arrow" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto"><path d="M0,0 L9,4.5 L0,9 Z" fill="#BBBFC4"/></marker></defs>',
    `<rect width="${WIDTH}" height="${height}" fill="#FFFFFF"/>`,
    '<g font-family="PingFang SC, Microsoft YaHei, Noto Sans CJK SC, Arial, sans-serif">'];
  for (const node of document.nodes.filter(n => n.type !== 'connector')) {
    const b = dimensions(node);
    if (b.x < 0 || b.y < 0 || b.x + b.width > WIDTH || b.y + b.height > height) throw new Error(`Out of bounds: ${node.id}`);
    const style = `fill="${node.fillColor || 'none'}" stroke="${node.borderColor || 'none'}" stroke-width="${node.borderWidth || 0}"`;
    if (node.type === 'frame' || node.type === 'rect') {
      svg.push(`<rect x="${b.x}" y="${b.y}" width="${b.width}" height="${b.height}" rx="${node.borderRadius || 0}" ${style}/>`);
    } else if (node.type === 'cylinder') {
      const d = `M${b.x},${b.y + 16} C${b.x},${b.y - 5} ${b.x + b.width},${b.y - 5} ${b.x + b.width},${b.y + 16} L${b.x + b.width},${b.y + b.height - 16} C${b.x + b.width},${b.y + b.height + 5} ${b.x},${b.y + b.height + 5} ${b.x},${b.y + b.height - 16} Z`;
      svg.push(`<path d="${d}" ${style}/>`);
      svg.push(`<path d="M${b.x},${b.y + 16} C${b.x},${b.y + 37} ${b.x + b.width},${b.y + 37} ${b.x + b.width},${b.y + 16}" fill="none" stroke="${node.borderColor}" stroke-width="2"/>`);
    }
    if (node.text) {
      const x = node.textAlign === 'center' ? b.x + b.width / 2 : b.x;
      const start = node.type === 'text' ? b.y + b.font : b.y + (b.height - b.lines.length * b.font * 1.45) / 2 + b.font + (node.type === 'cylinder' ? 9 : 0);
      svg.push(`<text fill="${node.textColor || C.ink}" font-size="${b.font}" text-anchor="${node.textAlign === 'center' ? 'middle' : 'start'}">`);
      b.lines.forEach((line, i) => svg.push(`<tspan x="${x}" y="${start + i * b.font * 1.45}">${escapeXml(line)}</tspan>`));
      svg.push('</text>');
    }
  }
  for (const node of document.nodes.filter(n => n.type === 'connector')) {
    const c = node.connector;
    if (!ids.has(c.from) || !ids.has(c.to)) throw new Error(`Unresolved connector: ${node.id}`);
    const start = anchor(ids.get(c.from), c.fromAnchor);
    const end = anchor(ids.get(c.to), c.toAnchor);
    const points = [start, ...(c.waypoints || []).map(p => [p.x, p.y]), end];
    svg.push(`<polyline points="${points.map(p => p.join(',')).join(' ')}" fill="none" stroke="${c.lineColor}" stroke-width="${c.lineWidth}" ${c.lineStyle === 'dashed' ? 'stroke-dasharray="7 6"' : ''} marker-end="url(#arrow)"/>`);
  }
  svg.push('</g></svg>');
  return svg.join('\n');
}

for (const [name, document, height] of [
  ['技术架构总览', architecture(), 1570],
  ['数据调用与一致性边界', dataFlow(), 1320],
]) {
  fs.writeFileSync(path.join(DIR, `${name}.json`), JSON.stringify(document, null, 2) + '\n');
  fs.writeFileSync(path.join(DIR, `${name}.svg`), render(document, WIDTH) + '\n');
  console.log(`${name}: ${document.nodes.length} nodes, square SVG ${WIDTH}x${WIDTH}, content height ${height}`);
}
