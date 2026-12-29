/* 失效页 / 引导页：“复制指令”与“回到 QQ”。只读页面，不请求任何接口。 */
(function () {
  var back = document.getElementById("backToQQ");
  var hint = document.getElementById("backHint");
  if (back) {
    back.addEventListener("click", function () {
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
    });
  }
  var button = document.getElementById("copyCommand");
  if (!button) {
    return;
  }
  var original = button.textContent;
  function done(ok) {
    button.textContent = ok ? "已复制，请回到 QQ 粘贴发送" : "复制失败，请长按指令手动复制";
    window.setTimeout(function () {
      button.textContent = original;
    }, 2500);
  }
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
  button.addEventListener("click", function (event) {
    event.preventDefault();
    var text = button.getAttribute("data-command") || "";
    if (!text) {
      return;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(
        function () { done(true); },
        function () { done(fallbackCopy(text)); }
      );
      return;
    }
    done(fallbackCopy(text));
  });
})();
