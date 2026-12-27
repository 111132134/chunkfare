import { main } from "./common.js";
export function map(stations) {
  const box = document.createElement("section");
  box.className = "map";
  for (const { name, x, y, note } of stations) {
    const pin = document.createElement("button");
    pin.textContent = name;
    pin.title = note;
    pin.style.left = x + "px";
    pin.style.top = y + "px";
    pin.onclick = () => {
      let detail = main.querySelector("aside");
      if (!detail) {
        detail = document.createElement("aside");
        main.append(detail);
      }
      detail.textContent = note;
    };
    box.append(pin);
  }
  return box;
}
