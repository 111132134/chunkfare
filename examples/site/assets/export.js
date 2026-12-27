import { main, stations } from "./common.js";
export function printNotes() {
  const page = document.createElement("article");
  page.textContent = stations.map(s => s.name + " · " + s.note).join("\n");
  main.append(page);
  window.print();
  page.remove();
}
