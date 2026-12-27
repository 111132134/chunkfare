import { main, stations } from "./common.js";
main.textContent = stations.map(s => s.note).join("\n");
document.querySelector("#print").onclick = async () => (await import("./export.js")).printNotes();
