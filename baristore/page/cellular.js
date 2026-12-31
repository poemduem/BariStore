"use strict";
// Self-contained Cellular Refresh UI overlay for Options > Install options.
// Wraps VIEWS.install and toggled without modifying options.js or core.js.
(function () {
  if (typeof VIEWS === "object" && typeof VIEWS.install === "function") {
    const origInstall = VIEWS.install;
    VIEWS.install = function () {
      const html = origInstall.apply(this, arguments);
      const set = (S && S.settings) || {};
      const offName = set.cellular_off_shortcut || "TurnOffData";
      const onName = set.cellular_on_shortcut || "TurnOnData";
      const offDelay = typeof set.cellular_off_delay === "number" ? set.cellular_off_delay : 1;
      const onDelay = typeof set.cellular_on_delay === "number" ? set.cellular_on_delay : 1;
      const extra = `
        ${lab(t("Cellular refresh"))}<div class="card ics">
        ${toggleRow("cellular_refresh", t("Cellular refresh"), t("Automatically toggle mobile data via Shortcuts when off Wi-Fi."), !!set.cellular_refresh, false, sq("refresh", COLOURS.green))}
        ${!set.cellular_refresh ? "" : `
          ${navRow("editCellularShortcut('cellular_off_shortcut','TurnOffData')", "", t("Turn Off shortcut"), esc(offName))}
          ${navRow("editCellularShortcut('cellular_on_shortcut','TurnOnData')", "", t("Turn On shortcut"), esc(onName))}
          ${navRow("editCellularDelay('cellular_off_delay',1)", "", t("Turn Off delay"), esc(offDelay + " s"))}
          ${navRow("editCellularDelay('cellular_on_delay',1)", "", t("Turn On delay"), esc(onDelay + " s"))}
          <button class="li tap" onclick="resetCellularDefaults()"><span class="grow t center bad">${t("Reset defaults")}</span></button>`}</div>
        ${!set.cellular_refresh ? "" : foot(t("Make two Shortcuts (TurnOffData and TurnOnData) that toggle Cellular Data and open {0}.", APP))}`;
      const idx = html.lastIndexOf("</div>");
      return idx >= 0 ? html.slice(0, idx) + extra + html.slice(idx) : html + extra;
    };
  }

  if (typeof toggled === "function") {
    const origToggled = toggled;
    window.toggled = function (id, value) {
      origToggled(id, value);
      if (id === "cellular_refresh") render();
    };
  }
})();

function editCellularShortcut(key, fallback) {
  const curVal = (S && S.settings && S.settings[key]) || fallback;
  const title = key === "cellular_off_shortcut" ? t("Turn Off shortcut") : t("Turn On shortcut");
  let next = curVal;
  ask({
    title,
    ok: t("Save"),
    html: `<p class="muted">${t("Name of the shortcut in the Shortcuts app.")}</p>
      <input class="field" id="cellsc" type="text" autocapitalize="none" autocorrect="off" spellcheck="false" placeholder="${esc(fallback)}" value="${esc(curVal)}">`,
    check: () => {
      next = ($("#cellsc")?.value || "").replace(/[\x00-\x1f\x7f/:]/g, "").trim().slice(0, 100) || fallback;
      return true;
    },
    run: () => saveSettings({ [key]: next }).then(render),
  });
}

function editCellularDelay(key, fallback) {
  const curVal = S && S.settings && typeof S.settings[key] === "number" ? S.settings[key] : fallback;
  const title = key === "cellular_off_delay" ? t("Turn Off delay") : t("Turn On delay");
  let next = curVal;
  ask({
    title,
    ok: t("Save"),
    html: `<p class="muted">${t("Seconds to wait after running the shortcut.")}</p>
      <input class="field" id="celldelay" type="number" inputmode="decimal" min="0" step="0.5" placeholder="${fallback}" value="${curVal}">`,
    check: () => {
      const v = parseFloat($("#celldelay")?.value);
      next = Number.isFinite(v) && v >= 0 ? v : fallback;
      return true;
    },
    run: () => saveSettings({ [key]: next }).then(render),
  });
}

function resetCellularDefaults() {
  saveSettings({
    cellular_off_shortcut: "TurnOffData",
    cellular_on_shortcut: "TurnOnData",
    cellular_off_delay: 1.0,
    cellular_on_delay: 1.0,
  }).then(render);
}
