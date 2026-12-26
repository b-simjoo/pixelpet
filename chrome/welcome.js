"use strict";
const part = (id) => document.getElementById(id);

function show(agreed) {
    part("ask").classList.toggle("hidden", agreed === true);
    part("in").classList.toggle("hidden", agreed !== true);
    part("out").classList.toggle("hidden", agreed !== false);
}

for (const [id, agreed] of [["yes", true], ["no", false], ["undo", false]])
    part(id).addEventListener("click", async () => { await chrome.storage.local.set({ agreed }); show(agreed); });
chrome.storage.local.get("agreed").then((s) => show(s.agreed));
