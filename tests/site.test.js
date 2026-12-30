// Run with node tests/site.test.js. Simulates only DOM calls used by both modules.
"use strict";
const fs = require("node:fs");
const read = path => fs.readFileSync(path, "utf8");
let count = 0;
function check(condition, message) {
  count++;
  if (!condition) throw new Error(message);
}
function element(dataset = {}) {
  const handlers = {};
  const el = {dataset, value: "", handlers, textContent: "", options: [],
    focus() {}, add(option) {this.options.push(option);},
    addEventListener(name, fn) {handlers[name] = fn;},
    setAttribute(name, value) {el[name] = value;},
    classList: {toggle(name, on) {el[name] = on;}}
  };
  return el;
}
function dom(ids, groups) {
  return {
    querySelector: () => null,
    getElementById: name => ids[name] || null,
    querySelectorAll: selector => groups[selector] || []
  };
}
const page = read("docs/fontes/index.html");
const cards = [...page.matchAll(/<article class="source" data-level="([^"]+)" data-region="([^"]+)">([\s\S]*?)<\/article>/g)]
  .map(([,level,region,html]) => Object.assign(element({level,region}), {
    textContent: html.replace(/<[^>]+>/g, " ")
  }));
const levels = ["all", "image", "record", "catalog", "information", "blocked"].map(filter => element({filter}));
const search = element(), region = element(), clear = element(), total = element();
const catalog = dom({"source-query": search, "source-region": region, "source-clear": clear,
  "source-count": total}, {".source": cards, "[data-filter]": levels});
const app = read("tools/assets/app.js");
check(app === read("docs/assets/app.js"), "site and JS disagree");
new Function("document", "Option", "location", app)(catalog, function Option(name) {this.value=name;},
  {pathname:"/fontes/", href:"https://example.org/fontes/"});
check(cards.length > 40 && +total.textContent === cards.length, "initial count");
check(region.options.some(o => o.value === "Açores"), "region dropdown");
for (const term of ["acores","EVoRA","PT/ADVIS/PRQ/PVIS05/001/0006","ad-viseu","Calde 1880"]) {
  search.value = term;
  search.handlers.input();
  check(+total.textContent > 0, "missing " + term);
}
region.value = "Viseu";
region.handlers.change();
check(cards.every(c => c.hidden || c.dataset.region === "Viseu"), "region filter");
levels[1].handlers.click();
check(+total.textContent >= 1 && cards.every(c => c.hidden || c.dataset.level === "image"), "level filter");
levels[5].handlers.click();
check(+total.textContent === 0, "combined filters");
clear.handlers.click();
check(+total.textContent === cards.length && !region.value && !search.value, "clear");

const tree = read("exemplos/arvore.html");
const script = tree.match(/<script>([\s\S]+?)<\/script>/)[1];
const year = element(), who = element(), output = element();
const row = element({birth:"1880", death:"1950", name:"A"});
const testDom = dom({year, "who-lived":who, "year-output":output}, {".life":[row]});
new Function("document", script)(testDom);
for (const [value,message,living] of [[1879,"tinha nascido",false], [1880,"vivia A",true],
    [1950,"vivia A",true], [1951,"já tinham falecido",false]]) {
  year.value = String(value);
  year.handlers.input();
  check(who.textContent.includes(message) && row.living === living && output.textContent === String(value), "year " + value);
}
row.dataset.death = "";
year.handlers.input();
check(who.textContent.includes("sem óbito conhecido"), "unknown death");
const second = element({birth:"1960", death:"2000", name:"B"});
row.dataset.death = "1950";
const gap = dom({year, "who-lived":who, "year-output":output}, {".life":[row, second]});
new Function("document", script)(gap);
check(who.textContent.includes("não há pessoas com vida registada"), "gap between two lives");
console.log(count + " checks passed");
