"use strict";
const $ = id => document.getElementById(id);
const E = window.RECORD_DATE_EVIDENCE;
const integer = new Intl.NumberFormat("en-US");
const usd = new Intl.NumberFormat("en-US", {style:"currency",currency:"USD"});
const num = v => integer.format(v);
const amount = (v, event) => event.kind === "cash" ? usd.format(v / 100) : num(v) + " sh.";
const sign = (v,event) => (v > 0 ? "+" : "") + amount(v,event);
const known = m => m === 0 ? "Record close" : String(Math.floor(m / 60)).padStart(2,"0") + ":" + String(m%60).padStart(2,"0") + " next day";
const effective = day => day ? "+" + day : "Record day";
let selectedEvent = null;
let checkpoint = 720;
const time = m => known(m).split(" ")[0];
const add = (parent, value, tag="td") => {
  const el = document.createElement(tag);
  el.textContent = value;
  parent.append(el);
  return el;
};
function snapshot(versions, at) {
  return [...versions].filter(r => r[0] <= 0 && r[1] <= at)
    .sort((a,b) => b[0]-a[0] || b[1]-a[1] || b[2]-a[2])[0];
}
function decision(v,start,end) {
  if (v[0] > 0) return "Future effective · excluded";
  if (v[1] > checkpoint) return "Arrived after " + time(checkpoint) + " · deferred";
  if (v === start && v === end) return "Used at both checkpoints";
  if (v === start) return "Used at 08:00";
  if (v === end) return "Used at " + time(checkpoint);
  return "Eligible but superseded";
}
function currentWitness() {
  return selectedEvent.sample.find(item => item.book === $("book").value);
}
function renderWitness() {
  const b = currentWitness(), e = selectedEvent;
  const start = snapshot(b.versions,480), end = snapshot(b.versions,checkpoint);
  $("book-change").textContent = b.book + " · Position " + num(b.q0) + " → " + num(b.q1) + " shares; entitlement " +
    amount(b.a0,e) + " → " + amount(b.a1,e) + " (" + sign(b.delta,e) + ").";
  const body = $("history");
  body.replaceChildren();
  for (const v of [...b.versions].sort((a,b) => a[1]-b[1] || a[2]-b[2])) {
    const row = document.createElement("tr");
    row.dataset.chosen = String(v === start || v === end);
    add(row,"v"+v[2]);add(row,effective(v[0]));add(row,known(v[1]));add(row,num(v[3]));add(row,decision(v,start,end));
    body.append(row);
  }
  $("remainder").textContent = e.kind === "stock"
    ? "Fractional remainder for this book: " + b.r0 + "/" + e.denominator + " → " + b.r1 + "/" + e.denominator + " share; not included in whole-share liabilities."
    : "No fractional shares. Cash is stored and calculated in integer cents.";
}
function renderEvent() {
  const raw = E.aggregate.find(item => item.id === $("event").value);
  const previousBook = selectedEvent?.id === raw.id ? $("book").value : null;
  checkpoint = Number($("checkpoint").value);
  const e = checkpoint === 720 ? raw : {...raw, ...raw.checkpoints[checkpoint]};
  selectedEvent = e;
  $("checkpoint-name").textContent = time(checkpoint) + " · CORRECTED LIABILITY";
  $("case-id").textContent = "02 / CASE FILE " + e.id;
  $("kind").textContent = e.kind === "cash" ? "CASH DISTRIBUTION" : "STOCK DISTRIBUTION";
  $("case-title").textContent = e.issuer;
  $("record").textContent = "Record date " + e.date + " · " + num(e.raw) + " position versions · " +
    (e.kind === "cash" ? usd.format(e.rate/100) + " per share" : e.rate + " new for " + e.denominator + " held");
  $("initial").textContent = amount(e.base,e);
  $("corrected").textContent = amount(e.revision,e);
  $("net").textContent = sign(e.revision-e.base,e);
  $("gross").textContent = amount(e.positive+e.negative,e);
  $("affected").textContent = num(e.amended) + " / " + num(e.books);
  $("finding").textContent = amount(e.positive,e) + " in increases and " + amount(e.negative,e) +
    " in reductions need separate review. " + num(e.deferred) + " books have a record-date version arriving after " + time(checkpoint) + "; " +
    num(e.excludedFuture) + " books have a future-effective version known by " + time(checkpoint) + ". Those counts can overlap.";
  $("book").replaceChildren(...e.sample.map(b => new Option(b.book + " · " + sign(b.delta,e),b.book)));
  if (previousBook && e.sample.some(b => b.book === previousBook)) $("book").value = previousBook;
  renderWitness();
}
function renderIndex() {
  const filter = $("filter").value;
  $("event").replaceChildren(...E.aggregate.filter(e=>filter==="all" || e.kind===filter)
    .map(e=>new Option(e.id + " · " + e.issuer, e.id)));
  renderEvent();
}
$("filter").addEventListener("change", renderIndex);
$("event").addEventListener("change",renderEvent);
$("checkpoint").addEventListener("change",renderEvent);
$("book").addEventListener("change",renderWitness);
$("export").addEventListener("click", () => {
  const e = selectedEvent, b = currentWitness(), start = snapshot(b.versions,480), end = snapshot(b.versions,checkpoint);
  const rows = [["event","record_date","distribution","amount_unit","book","seq","effective_day","known_minute","position","used_0800","used_" + time(checkpoint).replace(":","") + (checkpoint===480 ? "_comparison" : ""),"initial_amount","corrected_amount"],
    ...b.versions.map(v=>[e.id,e.date,e.kind,e.kind==="cash"?"USD_cents":"whole_shares",b.book,v[2],v[0],v[1],v[3],Number(v===start),Number(v===end),b.a0,b.a1])];
  const url = URL.createObjectURL(new Blob([rows.map(r=>r.join(",")).join("\r\n")+"\r\n"], {type:"text/csv"}));
  const a=document.createElement("a");a.href=url;a.download=e.id+"-"+b.book+"-exhibit.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
$("coverage").textContent = num(E.positions) + " versions · " + E.aggregate.length + " corporate actions";
$("source").textContent = "Source SHA-256 (ordered synthetic position-version rows): " + E.source_hash;
renderIndex();
