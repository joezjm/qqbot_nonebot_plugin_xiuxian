/*
 * 修仙网页版（一期只读 H5）。
 * - hash 路由：底部标签 #/home #/daily #/rank #/backpack；二级页 #/train #/breakthrough。
 * - 只发 GET /api/p1/*；不提交任何写操作。需要操作时弹出“在 QQ 中完成”引导层，复制指令回 QQ。
 * - 数据插入只用 textContent；大数原样展示服务端给出的字符串。
 */
(function () {
  "use strict";

  var shell = document.getElementById("appShell");
  if (!shell) {
    return;
  }
  var main = document.getElementById("appMain");
  var titleEl = document.getElementById("appTitle");
  var backBtn = document.getElementById("appBack");
  var ticketLeft = document.getElementById("ticketLeft");
  var badge = document.getElementById("dailyBadge");
  var sheet = document.getElementById("sheet");
  var sheetMask = document.getElementById("sheetMask");
  var expiredView = document.getElementById("expiredView");

  var TABS = { home: "home", daily: "daily", rank: "rank", backpack: "backpack", train: "home", breakthrough: "home" };
  var TITLES = {
    home: "角色档案",
    daily: "今日日常",
    rank: "排行榜",
    backpack: "我的背包",
    train: "修炼状态",
    breakthrough: "修为与突破"
  };
  var SUB_PAGES = { train: true, breakthrough: true };
  var EXPIRED_TITLES = {
    player_web_ticket_invalid: "链接无效",
    player_web_ticket_expired: "链接已过期",
    player_web_character_missing: "角色不存在",
    player_web_disabled: "网页版暂未开放",
    player_web_not_found: "页面不存在"
  };
  var EXPIRED_MESSAGE = "链接已过期，请回到 QQ 私聊机器人发送「网页」重新获取。";
  var BUSY_TEXT = "访问的人有点多，请稍后刷新";
  var RANK_BOARDS = [
    ["realm", "境界", "修为"],
    ["stone", "灵石", "灵石"],
    ["power", "战力", "战力"],
    ["sect", "宗门", "建设度"],
    ["root", "轮回", "轮回"]
  ];

  var state = {
    expiresAt: 0,
    clockOffset: 0,
    expired: false,
    route: "home",
    renderSeq: 0,
    guides: null,
    rankBoard: "realm",
    backpack: { cat: "all", q: "", page: 1 }
  };

  /* ---------- 基础 ---------- */

  function now() {
    return Date.now();
  }

  function serverNowSeconds() {
    return Math.floor((now() + state.clockOffset) / 1000);
  }

  function syncServerClock(serverNow) {
    if (typeof serverNow === "number" && serverNow > 0) {
      state.clockOffset = serverNow * 1000 - now();
    }
  }

  function setExpiresIn(seconds) {
    var value = parseInt(seconds, 10);
    if (!isNaN(value)) {
      state.expiresAt = now() + Math.max(0, value) * 1000;
    }
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function append(parent) {
    for (var i = 1; i < arguments.length; i += 1) {
      var child = arguments[i];
      if (child) {
        parent.appendChild(child);
      }
    }
    return parent;
  }

  function clear(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function pad(n) {
    return n < 10 ? "0" + n : String(n);
  }

  function formatLeft(seconds) {
    var s = Math.max(0, Math.floor(seconds));
    var h = Math.floor(s / 3600);
    var m = Math.floor((s % 3600) / 60);
    if (h >= 1) {
      return pad(h) + ":" + pad(m);
    }
    return pad(m) + ":" + pad(s % 60);
  }

  function formatDuration(seconds) {
    var s = Math.max(0, Math.floor(seconds));
    var d = Math.floor(s / 86400);
    var h = Math.floor((s % 86400) / 3600);
    var m = Math.floor((s % 3600) / 60);
    if (d > 0) {
      return d + " 天 " + h + " 小时 " + m + " 分";
    }
    if (h > 0) {
      return h + " 小时 " + m + " 分";
    }
    return m + " 分 " + (s % 60) + " 秒";
  }

  function ratio(current, total) {
    var a = Number(current);
    var b = Number(total);
    if (!isFinite(a) || !isFinite(b) || b <= 0) {
      return 0;
    }
    return Math.max(0, Math.min(1, a / b));
  }

  function percentText(current, total) {
    return Math.floor(ratio(current, total) * 100) + "%";
  }

  function textOr(value, fallback) {
    return value === null || value === undefined || value === "" ? fallback : String(value);
  }

  /* ---------- 接口 ---------- */

  function ApiError(kind, message, errorId) {
    this.kind = kind;
    this.message = message;
    this.errorId = errorId || "";
  }

  function api(path) {
    return fetch("/api/p1/" + path, {
      method: "GET",
      credentials: "same-origin",
      cache: "no-store",
      headers: { Accept: "application/json" }
    }).then(
      function (response) {
        return response.json().then(
          function (body) {
            return { status: response.status, body: body };
          },
          function () {
            return { status: response.status, body: null };
          }
        );
      },
      function () {
        throw new ApiError("network", "网络连接失败，请稍后刷新");
      }
    ).then(function (result) {
      var body = result.body || {};
      if (result.status === 200 && body.ok) {
        return body.data;
      }
      var error = body.error || {};
      if (result.status === 401 || error.code === "player_web_disabled") {
        showExpired(error.code, error.message);
        throw new ApiError("expired", error.message || EXPIRED_MESSAGE);
      }
      if (result.status === 503 || result.status === 429) {
        throw new ApiError("busy", BUSY_TEXT);
      }
      if (result.status === 404 && error.code === "player_web_not_found") {
        throw new ApiError("not_found", "要查看的内容不存在");
      }
      throw new ApiError("error", "暂时无法加载", error.error_id || body.request_id || "");
    });
  }

  function errorBlock(error, retry) {
    var box = el("div", "load-error");
    if (error && error.kind === "busy") {
      append(box, el("p", "load-error-title", BUSY_TEXT));
    } else if (error && (error.kind === "network" || error.kind === "not_found")) {
      append(box, el("p", "load-error-title", error.message));
    } else {
      append(box, el("p", "load-error-title", "暂时无法加载"));
      if (error && error.errorId) {
        append(box, el("p", "load-error-id", "定位号 " + error.errorId));
      }
    }
    if (retry) {
      var button = el("button", "btn btn-secondary btn-small", "刷新");
      button.type = "button";
      button.addEventListener("click", retry);
      append(box, button);
    }
    return box;
  }

  function sectionError(error) {
    var text = "暂时无法加载";
    if (error && error.error_id) {
      text += "（定位号 " + error.error_id + "）";
    }
    return el("p", "section-error", text);
  }

  /* ---------- 剩余时间与倒计时 ---------- */

  function showExpired(code, message) {
    if (state.expired) {
      return;
    }
    state.expired = true;
    closeSheet();
    shell.hidden = true;
    expiredView.hidden = false;
    document.getElementById("expiredTitle").textContent = EXPIRED_TITLES[code] || "链接已过期";
    document.getElementById("expiredMessage").textContent = message || EXPIRED_MESSAGE;
    var copyButton = document.getElementById("expiredCopy");
    var command = code === "player_web_character_missing" ? "我要修仙" : "网页";
    copyButton.setAttribute("data-command", command);
    copyButton.textContent = "复制指令「" + command + "」";
    document.title = (EXPIRED_TITLES[code] || "链接已过期") + " · 修仙网页版";
  }

  function tick() {
    if (state.expired) {
      return;
    }
    var left = (state.expiresAt - now()) / 1000;
    if (state.expiresAt && left <= 0) {
      showExpired("player_web_ticket_expired", EXPIRED_MESSAGE);
      return;
    }
    ticketLeft.textContent = "剩余 " + formatLeft(left);
    var nowSec = serverNowSeconds();
    var nodes = main.querySelectorAll("[data-until]");
    var i;
    for (i = 0; i < nodes.length; i += 1) {
      var until = parseInt(nodes[i].getAttribute("data-until"), 10);
      var remain = until - nowSec;
      nodes[i].textContent = remain > 0
        ? (nodes[i].getAttribute("data-prefix") || "") + formatLeft(remain)
        : (nodes[i].getAttribute("data-done") || "等待机器人结算");
    }
    var since = main.querySelectorAll("[data-since]");
    for (i = 0; i < since.length; i += 1) {
      var start = parseInt(since[i].getAttribute("data-since"), 10);
      since[i].textContent = (since[i].getAttribute("data-prefix") || "") + formatDuration(nowSec - start);
    }
  }

  function untilNode(className, until, prefix, doneText) {
    var node = el("span", className);
    node.setAttribute("data-until", String(until));
    node.setAttribute("data-prefix", prefix || "");
    node.setAttribute("data-done", doneText || "等待机器人结算");
    return node;
  }

  function sinceNode(className, since, prefix) {
    var node = el("span", className);
    node.setAttribute("data-since", String(since));
    node.setAttribute("data-prefix", prefix || "");
    return node;
  }

  function refreshMe() {
    return api("me").then(function (data) {
      setExpiresIn(data.expires_in);
      var todo = data.daily_todo;
      if (typeof todo === "number" && todo > 0) {
        badge.textContent = todo > 99 ? "99+" : String(todo);
        badge.hidden = false;
      } else {
        badge.hidden = true;
      }
      tick();
      return data;
    }, function () {
      return null;
    });
  }

  /* ---------- 复制指令 / 回到 QQ ---------- */

  function fallbackCopy(text) {
    var area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "readonly");
    area.style.position = "fixed";
    area.style.top = "-1000px";
    document.body.appendChild(area);
    area.select();
    var ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (err) {
      ok = false;
    }
    document.body.removeChild(area);
    return ok;
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(
        function () { return true; },
        function () { return fallbackCopy(text); }
      );
    }
    return Promise.resolve(fallbackCopy(text));
  }

  function selectText(node) {
    try {
      var range = document.createRange();
      range.selectNodeContents(node);
      var selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
    } catch (err) {
      /* 选不中时玩家仍可长按复制 */
    }
  }

  function tryBackToQQ(hint) {
    try {
      window.close();
    } catch (err) {
      /* 部分内置浏览器不允许脚本关闭页面 */
    }
    window.setTimeout(function () {
      if (hint) {
        hint.hidden = false;
      }
    }, 300);
  }

  function bindNoticeButtons() {
    var copyButton = document.getElementById("expiredCopy");
    var back = document.getElementById("expiredBack");
    var hint = document.getElementById("expiredHint");
    copyButton.addEventListener("click", function () {
      var command = copyButton.getAttribute("data-command") || "网页";
      var original = copyButton.textContent;
      copyText(command).then(function (ok) {
        copyButton.textContent = ok ? "已复制，请回到 QQ 粘贴发送" : "复制失败，请长按指令手动复制";
        window.setTimeout(function () {
          copyButton.textContent = original;
        }, 2500);
      });
    });
    back.addEventListener("click", function () {
      tryBackToQQ(hint);
    });
  }

  /* ---------- 底部弹层 ---------- */

  function openSheet(build) {
    clear(sheet);
    var handle = el("div", "sheet-handle");
    var close = el("button", "sheet-close", "×");
    close.type = "button";
    close.setAttribute("aria-label", "关闭");
    close.addEventListener("click", closeSheet);
    append(sheet, handle, close);
    build(sheet);
    sheet.hidden = false;
    sheetMask.hidden = false;
    document.body.classList.add("sheet-open");
  }

  function closeSheet() {
    sheet.hidden = true;
    sheetMask.hidden = true;
    clear(sheet);
    document.body.classList.remove("sheet-open");
  }

  sheetMask.addEventListener("click", closeSheet);

  function loadGuides() {
    if (state.guides) {
      return Promise.resolve(state.guides);
    }
    return api("guides").then(function (data) {
      var map = {};
      (data.guides || []).forEach(function (guide) {
        map[guide.key] = guide;
      });
      state.guides = map;
      return map;
    });
  }

  /*
   * 引导层：标题“在 QQ 中完成「操作名」”、参考数值、完整指令（可单独复制）、
   * 主按钮“复制指令并回到 QQ”、回不去时的手动返回提示。
   */
  function openGuide(options) {
    openSheet(function (box) {
      append(box, el("h2", "sheet-title", "在 QQ 中完成「" + options.label + "」"));
      var refs = options.refs || [];
      if (refs.length) {
        var list = el("dl", "guide-refs");
        refs.forEach(function (pair) {
          append(list, el("dt", "", pair[0]), el("dd", "num", pair[1]));
        });
        append(box, list);
      }
      append(box, el("p", "guide-note", "以上仅供参考，以 QQ 中的结算为准"));
      var hintText = String(options.hint || "").replace(/，?以 QQ 中的结算为准$/, "");
      if (hintText) {
        append(box, el("p", "guide-hint", hintText));
      }
      var commandRow = el("div", "guide-command");
      var commandText = el("span", "guide-command-text", options.command);
      var copyOne = el("button", "btn btn-secondary btn-small", "复制");
      copyOne.type = "button";
      append(commandRow, commandText, copyOne);
      append(box, commandRow);
      var status = el("p", "guide-status");
      status.hidden = true;
      var primary = el("button", "btn btn-primary", "复制指令并回到 QQ");
      primary.type = "button";
      var cancel = el("button", "btn btn-secondary", "取消");
      cancel.type = "button";
      var hint = el("p", "guide-back-hint", "指令已复制，请关闭网页回到机器人对话框粘贴发送");
      hint.hidden = true;
      append(box, status, primary, cancel, hint);

      function copied(ok) {
        status.hidden = false;
        if (ok) {
          status.textContent = "已复制：" + options.command;
          status.className = "guide-status ok";
        } else {
          status.textContent = "复制失败，请长按上方指令手动复制";
          status.className = "guide-status fail";
          selectText(commandText);
        }
        return ok;
      }

      copyOne.addEventListener("click", function () {
        copyText(options.command).then(copied);
      });
      primary.addEventListener("click", function () {
        copyText(options.command).then(function (ok) {
          if (copied(ok)) {
            tryBackToQQ(hint);
          }
        });
      });
      cancel.addEventListener("click", closeSheet);
    });
  }

  function openGuideByKey(key, extra) {
    loadGuides().then(function (guides) {
      var guide = guides[key];
      if (!guide) {
        return;
      }
      var options = extra || {};
      openGuide({
        label: options.label || guide.label,
        command: options.command || guide.template,
        hint: options.hint !== undefined ? options.hint : (guide.hint || ""),
        refs: options.refs || []
      });
    }, function (error) {
      if (error && error.kind !== "expired") {
        openSheet(function (box) {
          append(box, errorBlock(error));
        });
      }
    });
  }

  function guideButton(text, key, extra, className) {
    var button = el("button", className || "btn-go", text);
    button.type = "button";
    button.addEventListener("click", function (event) {
      event.stopPropagation();
      openGuideByKey(key, typeof extra === "function" ? extra() : extra);
    });
    return button;
  }

  /* ---------- 通用组件 ---------- */

  function card(title, options) {
    var opts = options || {};
    var node = el("section", "card" + (opts.href ? " card-nav" : "") + (opts.className ? " " + opts.className : ""));
    if (opts.href) {
      /* 卡片内还有按钮，不能用 <a> 包住；整卡点击切到二级页 */
      node.setAttribute("role", "link");
      node.tabIndex = 0;
      var go = function () {
        window.location.hash = opts.href;
      };
      node.addEventListener("click", go);
      node.addEventListener("keydown", function (event) {
        if (event.key === "Enter") {
          go();
        }
      });
    }
    if (title) {
      var head = el("div", "card-head");
      append(head, el("h2", "card-title", title));
      if (opts.more) {
        append(head, el("span", "card-more", opts.more));
      }
      if (opts.link) {
        var link = el("a", "card-more card-more-link", opts.link[1]);
        link.href = opts.link[0];
        append(head, link);
      }
      append(node, head);
    }
    return node;
  }

  function progress(current, total) {
    var bar = el("div", "progress");
    var fill = el("div", "progress-fill");
    fill.style.width = (ratio(current, total) * 100).toFixed(1) + "%";
    append(bar, fill);
    return bar;
  }

  function stat(label, value, className) {
    var cell = el("div", "stat" + (className ? " " + className : ""));
    append(cell, el("span", "stat-label", label), el("span", "stat-value num", value));
    return cell;
  }

  function truncCell(label, value) {
    var cell = el("div", "gear-cell");
    var text = el("span", "gear-value trunc", value);
    text.title = value;
    text.addEventListener("click", function (event) {
      event.preventDefault();
      event.stopPropagation();
      text.classList.toggle("full");
    });
    append(cell, el("span", "stat-label", label), text);
    return cell;
  }

  function kv(label, value, className) {
    var row = el("div", "kv" + (className ? " " + className : ""));
    append(row, el("span", "kv-label", label), el("span", "kv-value", value));
    return row;
  }

  /* ---------- 总览 ---------- */

  function sectionBody(section, render) {
    if (!section || !section.ok) {
      return sectionError(section && section.error);
    }
    return render(section.data);
  }

  function renderIdentity(d) {
    var box = el("div", "identity");
    var avatar = el("div", "avatar", (d.name || "道").charAt(0));
    var info = el("div", "identity-info");
    var nameRow = el("div", "identity-name-row");
    append(nameRow, el("span", "identity-name", d.name));
    if (d.title) {
      append(nameRow, el("span", "chip", d.title));
    }
    append(nameRow, el("span", "chip chip-gold", d.level));
    var root = d.root || {};
    append(
      info,
      nameRow,
      el("p", "identity-sub", "灵根 " + root.name + "（" + root.type + " +" + root.rate_percent + "%）"),
      el("p", "identity-sub", d.sect + " · " + d.sect_position + " · 第 " + d.register_no + " 位道友")
    );
    return append(box, avatar, info);
  }

  function renderCultivation(d) {
    var box = el("div", "cultivation");
    var line = el("div", "exp-line");
    append(line, el("span", "exp-now num", d.exp));
    if (d.next_level) {
      append(line, el("span", "exp-need num", " / " + d.next_need), el("span", "exp-next", "→ " + d.next_level));
    } else {
      append(line, el("span", "exp-next", "位面至高"));
    }
    append(box, line);
    append(box, progress(d.exp, d.next_level ? d.next_need : d.exp));
    var foot = el("div", "exp-foot");
    append(foot, el("span", "", d.breakthrough_text), el("span", "", "突破概率 " + d.breakthrough_rate + "%"));
    append(box, foot);
    return box;
  }

  function renderResources(d) {
    var box = el("div", "stat-grid stat-grid-4");
    var rank = d.exp_rank === null || d.stone_rank === null
      ? "排名稍后可见"
      : "#" + d.exp_rank + " / #" + d.stone_rank;
    append(
      box,
      stat("灵石", d.stone, "gold"),
      stat("战力", d.power),
      stat("体力 +" + d.stamina_recovery_per_min + "/分", d.stamina + "/" + d.stamina_max),
      stat("修为 / 灵石排行", rank)
    );
    return box;
  }

  function activityLine(d, className) {
    var line = el("div", className || "current-line");
    append(line, el("span", "current-label state-" + d.state, d.label));
    if (d.state === "training" && d.settle_at) {
      append(line, untilNode("current-time num", d.settle_at, "剩余 ", "等待机器人结算"));
    } else if ((d.state === "closing" || d.state === "rift" || d.state === "work" || d.state === "impart") && d.started_at) {
      var prefix = d.state === "closing" ? "已闭关 " : "已进行 ";
      append(line, sinceNode("current-time num", d.started_at, prefix));
    }
    return line;
  }

  function renderCurrent(d) {
    syncServerClock(d.server_now);
    var box = el("div", "current");
    var line = activityLine(d);
    line.insertBefore(el("span", "current-title", "④ 当前状态"), line.firstChild);
    append(box, line);
    if (d.state === "idle") {
      append(box, guideButton("去 QQ 修炼", "training", null, "btn-go btn-go-strong"));
    } else {
      append(box, el("span", "card-more current-more", "修炼状态 ›"));
    }
    return box;
  }

  function renderCombat(d) {
    var grid = el("div", "stat-grid stat-grid-combat");
    append(
      grid,
      stat("气血", d.hp + "/" + d.hp_max + "（" + percentText(d.hp, d.hp_max) + "）", "wide"),
      stat("真元", d.mp + "/" + d.mp_max + "（" + percentText(d.mp, d.mp_max) + "）", "wide"),
      stat("攻击", d.atk),
      stat("会心率", d.crit_rate + "%"),
      stat("会心伤害", d.crit_damage + "%"),
      stat("减伤率", d.damage_reduction + "%"),
      stat("抗暴率", d.crit_resist + "%"),
      stat("减会伤", d.crit_damage_reduction + "%"),
      stat("护甲穿透", d.armor_penetration + "%"),
      stat("速度", d.speed),
      stat("BOSS 增伤", d.boss_damage_bonus + "%"),
      stat("修炼效率", d.cultivation_efficiency + "%")
    );
    var practice = d.practice || {};
    var p = function (key, name) {
      var item = practice[key] || {};
      return name + " " + textOr(item.level, "0") + " 级 +" + textOr(item.bonus_percent, "0") + "%";
    };
    var box = el("div", "combat");
    append(box, grid, el("p", "practice-line", "修炼等级　" + p("atk", "攻修") + "　" + p("hp", "元血") + "　" + p("mp", "灵海")));
    return box;
  }

  function gearName(item) {
    if (!item) {
      return "无";
    }
    return item.level ? item.name + "（" + item.level + "）" : item.name;
  }

  function renderGear(d) {
    var box = el("div", "gear");
    var grid = el("div", "gear-grid");
    var natal = d.natal_treasure ? d.natal_treasure.name + " Lv." + d.natal_treasure.level : "无";
    append(
      grid,
      truncCell("主修功法", d.main_buff),
      truncCell("辅修功法", d.sub_buff),
      truncCell("副修神通", d.sec_buff),
      truncCell("身法", d.effect1),
      truncCell("瞳术", d.effect2),
      truncCell("法器", gearName(d.weapon)),
      truncCell("防具", gearName(d.armor)),
      truncCell("本命法宝", natal)
    );
    append(box, grid);
    var lines = [].concat(d.accessory_bonus || [], d.set_bonus || []);
    if (lines.length) {
      var list = el("ul", "bonus-list");
      lines.forEach(function (text) {
        append(list, el("li", "", text));
      });
      append(box, list);
    }
    return box;
  }

  function renderRelations(d) {
    var box = el("div", "kv-list");
    append(
      box,
      kv("道侣", d.partner),
      kv("师父", d.mentor),
      kv("徒弟", d.apprentices),
      kv("双修保护", d.dual_protection)
    );
    return box;
  }

  function renderHome(seq) {
    return api("overview").then(function (data) {
      if (seq !== state.renderSeq) {
        return;
      }
      setExpiresIn(data.expires_in);
      syncServerClock(data.server_now);
      var s = data.sections || {};
      var names = ["identity", "cultivation", "resources", "current", "combat", "gear", "relations"];
      var allFailed = names.every(function (name) {
        return !s[name] || !s[name].ok;
      });
      clear(main);
      if (allFailed) {
        var firstError = (s.identity && s.identity.error) || {};
        append(main, errorBlock(new ApiError("error", "", firstError.error_id), rerender));
        return;
      }
      var identity = card(null, { className: "card-identity" });
      append(identity, sectionBody(s.identity, renderIdentity));
      var cultivation = card("② 修为与突破", { href: "#/breakthrough", more: "修为与突破 ›" });
      append(cultivation, sectionBody(s.cultivation, renderCultivation));
      var resources = card("③ 资源与排名", { more: "排名 1 分钟内更新" });
      append(resources, sectionBody(s.resources, renderResources));
      var current = card(null, { href: "#/train", className: "card-current" });
      if (!s.current || !s.current.ok) {
        append(current, el("span", "current-title", "④ 当前状态"));
      }
      append(current, sectionBody(s.current, renderCurrent));
      var combat = card("⑤ 战斗属性");
      append(combat, sectionBody(s.combat, renderCombat));
      var gear = card("⑥ 功法与装备", { link: ["#/backpack", "背包 ›"] });
      append(gear, sectionBody(s.gear, renderGear));
      var relations = card("⑦ 关系与开关");
      append(relations, sectionBody(s.relations, renderRelations));
      append(main, identity, cultivation, resources, current, combat, gear, relations);
      tick();
    });
  }

  /* ---------- 日常 ---------- */

  function dailyRow(item) {
    var row = el("div", "daily-row kind-" + item.kind);
    append(row, el("span", "daily-label", item.label));
    if (item.error_id) {
      append(row, el("span", "daily-text section-error", "暂时无法加载（定位号 " + item.error_id + "）"));
    } else {
      append(row, el("span", "daily-text", item.text));
    }
    if (item.guide_key) {
      row.classList.add("clickable");
      var go = guideButton("去 QQ ›", item.guide_key);
      append(row, go);
      row.addEventListener("click", function () {
        go.click();
      });
    }
    return row;
  }

  function renderDaily(seq) {
    return api("daily").then(function (data) {
      if (seq !== state.renderSeq) {
        return;
      }
      clear(main);
      var head = card(null, { className: "card-todo" });
      var line = el("div", "todo-line");
      append(line, el("span", "todo-count", "今日待办 " + data.todo_count + " 项"), el("span", "todo-tip", "点待办项可复制指令回 QQ"));
      append(head, line);
      append(main, head);
      var todo = (data.items || []).filter(function (item) { return item.kind === "todo"; });
      var others = (data.items || []).filter(function (item) { return item.kind !== "todo"; });
      if (todo.length) {
        append(main, el("h3", "group-title", "待办"));
        var todoList = el("div", "daily-list");
        todo.forEach(function (item) { append(todoList, dailyRow(item)); });
        append(main, todoList);
      }
      if (others.length) {
        append(main, el("h3", "group-title", "其他"));
        var otherList = el("div", "daily-list");
        others.forEach(function (item) { append(otherList, dailyRow(item)); });
        append(main, otherList);
      }
      append(main, el("p", "page-foot", "✅ 已完成　❗ 可做　⏳ 冷却 / 进行中　⬜ 未开启（与 QQ「日常」一致）"));
    });
  }

  /* ---------- 排行榜 ---------- */

  function renderRank(seq) {
    var board = state.rankBoard;
    return api("rank?board=" + encodeURIComponent(board)).then(function (data) {
      if (seq !== state.renderSeq) {
        return;
      }
      clear(main);
      var tabs = el("div", "segment", null);
      tabs.setAttribute("role", "tablist");
      var valueLabel = "";
      RANK_BOARDS.forEach(function (item) {
        var button = el("button", "segment-item" + (item[0] === board ? " active" : ""), item[1]);
        button.type = "button";
        button.setAttribute("role", "tab");
        button.setAttribute("aria-selected", item[0] === board ? "true" : "false");
        button.addEventListener("click", function () {
          if (state.rankBoard !== item[0]) {
            state.rankBoard = item[0];
            rerender();
          }
        });
        append(tabs, button);
        if (item[0] === board) {
          valueLabel = item[2];
        }
      });
      append(main, tabs);
      var me = data.me || {};
      var mine = card(null, { className: "card-mine" });
      var mineText = me.exp_rank === null || me.stone_rank === null
        ? "排名稍后可见"
        : "修为第 " + me.exp_rank + " 位　灵石第 " + me.stone_rank + " 位";
      var mineLine = el("div", "mine-line");
      append(mineLine, el("span", "mine-label", "我的名次"), el("span", "mine-value", mineText), el("span", "mine-tip", "1 分钟内更新"));
      append(mine, mineLine);
      append(main, mine);
      append(main, el("h3", "group-title", data.title + " · 前五十"));
      var rows = data.rows || [];
      if (!rows.length) {
        append(main, el("p", "empty", "榜单暂时没有数据"));
      } else {
        var list = el("ol", "rank-list");
        rows.forEach(function (row) {
          var li = el("li", "rank-row" + (row.is_me ? " me" : "") + (row.no <= 3 ? " top" : ""));
          append(li, el("span", "rank-no num", row.no));
          var name = el("span", "rank-name trunc", row.name + (row.is_me ? "（我）" : ""));
          name.title = row.name;
          append(li, name);
          if (row.level) {
            append(li, el("span", "rank-level", row.level));
          }
          append(li, el("span", "rank-value num", valueLabel + " " + row.value));
          append(list, li);
        });
        append(main, list);
      }
      append(main, el("p", "page-foot", "只显示道号 / 宗门名；与 QQ「排行榜」同一份榜单"));
    });
  }

  /* ---------- 修炼状态 ---------- */

  var TRAIN_OPS = [
    ["training", "修炼", "60 秒后由机器人结算"],
    ["closing", "闭关", "按闭关时长结算"],
    ["closing_out", "出关", "结束闭关并结算"]
  ];

  function renderTrain(seq) {
    return api("training").then(function (data) {
      if (seq !== state.renderSeq) {
        return;
      }
      syncServerClock(data.server_now);
      clear(main);
      var hero = card(null, { className: "card-train state-" + data.state });
      var ring = el("div", "train-ring");
      var center = el("div", "train-ring-inner");
      if (data.state === "training" && data.settle_at) {
        append(center, untilNode("train-time num", data.settle_at, "", "待结算"));
      } else if (data.started_at && data.state !== "idle") {
        append(center, sinceNode("train-time train-time-small num", data.started_at, ""));
      } else {
        append(center, el("span", "train-time", "空闲"));
      }
      append(center, el("span", "train-label", data.label));
      append(ring, center);
      append(hero, ring);
      if (data.state === "training") {
        if (data.settle_at) {
          var note = el("p", "train-note");
          append(note, untilNode("", data.settle_at, "距离结算约 ", "等待机器人结算"));
          append(hero, note);
          if (data.settle_at > serverNowSeconds()) {
            append(hero, el("p", "train-sub", "到时由机器人在 QQ 中结算，结算后刷新本页查看最新修为"));
          } else {
            append(hero, el("p", "train-sub", "机器人会在 QQ 中结算，结算后刷新本页查看最新修为"));
          }
        }
        if (data.exp_gain) {
          append(hero, el("p", "train-sub", "预计获得修为 " + data.exp_gain + "（以 QQ 中的结算为准）"));
        }
      } else if (data.state === "closing") {
        append(hero, el("p", "train-sub", "闭关中，出关时按闭关时长结算"));
      } else if (data.state !== "idle") {
        append(hero, el("p", "train-sub", "当前" + data.label + "，结束后才能修炼或闭关"));
      }
      append(main, hero);

      var ops = card("修炼相关操作（在 QQ 中完成）");
      var allowed = {};
      (data.guide_keys || []).forEach(function (key) { allowed[key] = true; });
      TRAIN_OPS.forEach(function (op) {
        var row = el("div", "op-row");
        var text = el("div", "op-text");
        append(text, el("span", "op-name", op[1]), el("span", "op-desc", op[2]));
        append(row, text);
        if (allowed[op[0]]) {
          append(row, guideButton("去 QQ", op[0], null, "btn-go btn-go-outline"));
        } else {
          var reason = op[0] === "closing_out" ? "未在闭关中" : "当前" + data.label;
          append(row, el("span", "op-disabled", reason));
        }
        append(ops, row);
      });
      append(ops, el("p", "card-note", "状态说明仅作提示，以 QQ 中的判定为准"));
      append(main, ops);
      var refresh = el("button", "btn btn-secondary", "刷新状态");
      refresh.type = "button";
      refresh.addEventListener("click", rerender);
      append(main, refresh);
      tick();
    });
  }

  /* ---------- 修为与突破 ---------- */

  function renderBreakthrough(seq) {
    return api("breakthrough").then(function (data) {
      if (seq !== state.renderSeq) {
        return;
      }
      syncServerClock(data.server_now);
      clear(main);
      var expCard = card("当前修为");
      var line = el("div", "exp-line");
      append(line, el("span", "exp-now num big", data.exp));
      if (data.next_level) {
        append(line, el("span", "exp-need num", " / " + data.need_exp));
      }
      append(expCard, line, progress(data.exp, data.next_level ? data.need_exp : data.exp));
      append(expCard, el("p", "exp-status", data.status_text));
      append(main, expCard);

      var cond = card("突破条件");
      var list = el("div", "kv-list");
      append(
        list,
        kv("当前境界", data.level, "gold"),
        kv("下一境界", textOr(data.next_level, "位面至高"), "gold"),
        kv("所需修为", textOr(data.need_exp, "—")),
        kv("还差修为", data.remaining),
        kv("突破成功率", data.rate + "%"),
        kv("突破冷却", data.cooldown_seconds > 0 ? data.cooldown_text : "无")
      );
      data.methods.forEach(function (method) {
        if (method.item_name) {
          append(list, kv(method.item_name + "持有", method.item_count));
        }
      });
      append(cond, list);
      if (data.need_tribulation) {
        append(cond, el("p", "warn", data.tribulation_text));
      }
      append(main, cond);

      var methods = card("突破方式（在 QQ 中完成）");
      loadGuides().then(function (guides) {
        data.methods.forEach(function (method) {
          var guide = guides[method.guide_key] || { label: method.guide_key, hint: "" };
          var row = el("div", "op-row");
          var text = el("div", "op-text");
          append(text, el("span", "op-name", guide.label), el("span", "op-desc", method.item_desc || guide.hint || ""));
          append(row, text);
          var reason = "";
          if (!data.next_level) {
            reason = "已是位面至高";
          } else if (data.need_tribulation) {
            reason = "需要先渡劫";
          } else if (method.item_name && !method.available) {
            reason = "未持有" + method.item_name;
          } else if (data.cooldown_seconds > 0) {
            reason = "冷却中";
          }
          if (method.available && !reason) {
            var refs = [["当前成功率", data.rate + "%"], ["当前修为", data.exp + (data.need_exp ? " / " + data.need_exp : "")]];
            if (method.item_name) {
              refs.unshift(["消耗", method.item_name + " ×1（持有 " + method.item_count + "）"]);
            }
            append(row, guideButton("去 QQ", method.guide_key, { refs: refs }, "btn-go btn-go-outline"));
          } else {
            append(row, el("span", "op-disabled", reason || "暂不可用"));
          }
          append(methods, row);
        });
        append(methods, el("p", "card-note", "参考数值，以 QQ 中的结算为准"));
      }, function (error) {
        append(methods, errorBlock(error));
      });
      append(main, methods);
    });
  }

  /* ---------- 背包 ---------- */

  function backpackQuery() {
    var b = state.backpack;
    return "backpack?cat=" + encodeURIComponent(b.cat) + "&q=" + encodeURIComponent(b.q) + "&page=" + b.page;
  }

  function renderBackpack(seq) {
    return api(backpackQuery()).then(function (data) {
      if (seq !== state.renderSeq) {
        return;
      }
      state.backpack.page = data.page;
      clear(main);
      var form = el("form", "search");
      form.setAttribute("role", "search");
      var input = el("input", "search-input");
      input.type = "search";
      input.placeholder = "搜索物品";
      input.maxLength = 30;
      input.value = data.q || "";
      input.setAttribute("enterkeyhint", "search");
      var submit = el("button", "search-btn", "搜索");
      submit.type = "submit";
      append(form, input, submit);
      form.addEventListener("submit", function (event) {
        event.preventDefault();
        state.backpack.q = input.value.trim();
        state.backpack.page = 1;
        input.blur();
        rerender();
      });
      append(main, form);

      var cats = el("div", "cat-tabs");
      (data.categories || []).forEach(function (cat) {
        var button = el("button", "cat-tab" + (cat.key === data.cat ? " active" : ""), cat.label + " " + cat.count);
        button.type = "button";
        button.addEventListener("click", function () {
          state.backpack.cat = cat.key;
          state.backpack.page = 1;
          rerender();
        });
        append(cats, button);
      });
      append(main, cats);

      var items = data.items || [];
      if (!items.length) {
        append(main, el("p", "empty", data.q ? "没有找到匹配的物品" : "这里还没有物品"));
      } else {
        var grid = el("div", "item-grid");
        items.forEach(function (item) {
          var cell = el("button", "item-cell" + (item.usable ? " usable" : ""));
          cell.type = "button";
          var name = el("span", "item-name trunc", item.name);
          append(cell, el("span", "item-badge", item.sub || item.type), name,
            el("span", "item-count num", item.equipped ? "已装备" : "×" + item.count));
          cell.addEventListener("click", function () {
            openItem(item.goods_id);
          });
          append(grid, cell);
        });
        append(main, grid);
      }
      if (data.pages > 1) {
        var pager = el("div", "pager");
        var prev = el("button", "btn btn-secondary btn-small", "上一页");
        prev.type = "button";
        prev.disabled = data.page <= 1;
        prev.addEventListener("click", function () {
          state.backpack.page = data.page - 1;
          rerender();
        });
        var next = el("button", "btn btn-secondary btn-small", "下一页");
        next.type = "button";
        next.disabled = data.page >= data.pages;
        next.addEventListener("click", function () {
          state.backpack.page = data.page + 1;
          rerender();
        });
        append(pager, prev, el("span", "pager-text", "第 " + data.page + " / " + data.pages + " 页 · 共 " + data.total + " 种"), next);
        append(main, pager);
      }
      append(main, el("p", "page-foot", "网页只能查看，使用物品请复制指令回 QQ 发送"));
    });
  }

  function useCommand(template, name, quantity) {
    return template.replace("{item_name}", name).replace("{quantity}", String(quantity));
  }

  function openItem(goodsId) {
    openSheet(function (box) {
      append(box, el("p", "app-loading", "加载中…"));
    });
    api("items/" + encodeURIComponent(goodsId)).then(function (item) {
      return loadGuides().then(function (guides) {
        return { item: item, guides: guides };
      });
    }).then(function (result) {
      var item = result.item;
      var guide = result.guides.use_item;
      openSheet(function (box) {
        append(box, el("h2", "sheet-title", item.name));
        var meta = [item.sub || item.type];
        if (item.level) {
          meta.push(item.level);
        }
        meta.push("持有 " + item.count);
        if (item.equipped) {
          meta.push("已装备");
        }
        append(box, el("p", "item-meta", meta.join(" · ")));
        if (item.desc) {
          append(box, el("p", "item-desc", item.desc));
        }
        if (item.use && guide) {
          var max = parseInt(item.use.max_quantity, 10) || 1;
          var qty = 1;
          var stepper = el("div", "stepper");
          var minus = el("button", "stepper-btn", "−");
          minus.type = "button";
          minus.setAttribute("aria-label", "减少");
          var value = el("span", "stepper-value num", "1");
          var plus = el("button", "stepper-btn", "+");
          plus.type = "button";
          plus.setAttribute("aria-label", "增加");
          var update = function () {
            value.textContent = String(qty);
            minus.disabled = qty <= 1;
            plus.disabled = qty >= max;
          };
          minus.addEventListener("click", function () {
            if (qty > 1) {
              qty -= 1;
              update();
            }
          });
          plus.addEventListener("click", function () {
            if (qty < max) {
              qty += 1;
              update();
            }
          });
          update();
          if (max > 1) {
            var qtyRow = el("div", "qty-row");
            append(qtyRow, el("span", "", "使用数量（1–" + max + "）"), append(stepper, minus, value, plus));
            append(box, qtyRow);
          }
          var go = el("button", "btn btn-primary", "去 QQ 使用");
          go.type = "button";
          go.addEventListener("click", function () {
            openGuide({
              label: "使用 " + item.use.item_name,
              command: useCommand(guide.template, item.use.item_name, qty),
              hint: item.use.hint || guide.hint || "",
              refs: [["使用数量", String(qty)], ["当前持有", item.count]]
            });
          });
          append(box, go);
        } else if (item.note) {
          append(box, el("p", "item-note", item.note));
        }
        append(box, el("p", "sheet-foot", "网页只能查看，使用物品请回 QQ 发送指令"));
      });
    }, function (error) {
      if (error && error.kind === "expired") {
        return;
      }
      if (error && error.kind === "not_found") {
        error = new ApiError("not_found", "背包中已没有这件物品，请刷新背包查看");
      }
      openSheet(function (box) {
        append(box, errorBlock(error));
      });
    });
  }

  /* ---------- 路由 ---------- */

  var RENDERERS = {
    home: renderHome,
    daily: renderDaily,
    rank: renderRank,
    backpack: renderBackpack,
    train: renderTrain,
    breakthrough: renderBreakthrough
  };

  function parseRoute() {
    var name = (window.location.hash || "").replace(/^#\/?/, "").split(/[/?]/)[0];
    return RENDERERS[name] ? name : "home";
  }

  function updateChrome(route) {
    /* 标签页标题由手机 QQ 内置浏览器的顶栏显示（document.title）；二级页额外显示“‹ 总览”返回行 */
    titleEl.textContent = TITLES[route];
    document.title = TITLES[route];
    backBtn.hidden = !SUB_PAGES[route];
    shell.classList.toggle("is-sub", !!SUB_PAGES[route]);
    var tabs = document.querySelectorAll(".tab");
    for (var i = 0; i < tabs.length; i += 1) {
      var active = tabs[i].getAttribute("data-tab") === TABS[route];
      tabs[i].classList.toggle("active", active);
      if (active) {
        tabs[i].setAttribute("aria-current", "page");
      } else {
        tabs[i].removeAttribute("aria-current");
      }
    }
  }

  function render(options) {
    if (state.expired) {
      return;
    }
    var route = parseRoute();
    var changed = route !== state.route;
    state.route = route;
    state.renderSeq += 1;
    var seq = state.renderSeq;
    updateChrome(route);
    if (changed || !(options && options.keepContent)) {
      clear(main);
      append(main, el("p", "app-loading", "加载中…"));
    }
    if (changed) {
      window.scrollTo(0, 0);
    }
    refreshMe();
    RENDERERS[route](seq).then(null, function (error) {
      if (seq !== state.renderSeq || (error && error.kind === "expired")) {
        return;
      }
      clear(main);
      append(main, errorBlock(error instanceof ApiError ? error : new ApiError("error", ""), rerender));
    });
  }

  function rerender() {
    render({ keepContent: true });
  }

  backBtn.addEventListener("click", function () {
    window.location.hash = "#/home";
  });
  window.addEventListener("hashchange", function () {
    closeSheet();
    render();
  });
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible" && !state.expired) {
      tick();
      if (sheet.hidden) {
        rerender();
      }
    }
  });

  bindNoticeButtons();
  setExpiresIn(shell.getAttribute("data-expires-in"));
  if (!window.location.hash) {
    var landing = shell.getAttribute("data-landing") || "home";
    var target = "#/" + (RENDERERS[landing] ? landing : "home");
    if (window.history && window.history.replaceState) {
      window.history.replaceState(null, "", target);
    } else {
      window.location.hash = target;
    }
  }
  tick();
  window.setInterval(tick, 1000);
  render();
})();
