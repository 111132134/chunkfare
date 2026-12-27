import { main, stations } from "./common.js";
main.onclick = async () => main.replaceChildren((await import("./map.js")).map(stations));
