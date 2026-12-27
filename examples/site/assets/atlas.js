import { stations, main } from "./common.js";
import { map } from "./map.js";

main.append(map(stations));
document.querySelector("#print").onclick = async () => (await import("./export.js")).printNotes();
