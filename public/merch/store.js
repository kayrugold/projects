const group = document.body.dataset.audience;
const query = new URLSearchParams(location.search);
let previewMode = group === "public" && query.get("preview") === "1";
const notice = document.querySelector("#notice");
const count = document.querySelector("#count");
const grid = document.querySelector("#products");
const gate = document.querySelector("#gate");
const tabs = document.querySelector(".tabs");
const collectionNav = document.querySelector("#collections");
const discovery = document.querySelector("#storefront-discovery");
const moreGear = document.querySelector("#more-gear");
const categoryShelves = [
  ["work-tees", "Work tees"],
  ["hoodies", "Work hoodies"],
  ["hats", "Trucker caps"],
  ["stickers", "Stickers & decals"],
  ["long-sleeves", "Long sleeves"],
  ["pocket-tees", "Pocket tees"],
];
const collections = [
  ["after-hours", "After Hours", item => /\b(night\s?shift|night|midnight|after dark|blue hour)\b/i.test(item.title.split(" | ")[0])],
  ["cold-starts", "Cold Starts", item => item.tags.some(tag => tag === "winter-run" || tag === "winter") ||
    /\b(cold|frost|winter|snow|north pole|christmas|santa|sleigh)\b/i.test(item.title.split(" | ")[0])],
  ["heavy-iron", "Heavy Iron", item => /\b(iron|diesel|steel|truck|wrench(?:es)?|chain|gearbox|piston)\b/i.test(item.title.split(" | ")[0])],
];
const shelfSizes = discovery && new ResizeObserver(entries => {
  for (const { target } of entries) target.dispatchEvent(new Event("shelfresize"));
});
const usd = new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"});
const labels = {
  all:"All Gear",holiday:"Holiday Specials","work-tees":"Work Tees","pocket-tees":"Pocket Tees",
  "long-sleeves":"Long Sleeves",hoodies:"Hoodies",hats:"Trucker Caps","distressed-hats":"Distressed Hats",beanies:"Beanies",stickers:"Stickers",tumblers:"Tumblers"
};
let products = [];
let selectedTab = "all";
let major;
let deals = null;
let lightboxTrigger;

function computeDeal(basePriceCents, item) {
  if (!deals || !Number.isSafeInteger(basePriceCents) || basePriceCents < (deals.minPriceForDiscountCents ?? 1200)) {
    return { price: basePriceCents, oldPrice: null, label: "" };
  }
  const tags = Array.isArray(item.tags) ? item.tags : [];
  let best = basePriceCents;
  let label = "";
  const pct = (p) => {
    const n = Number(p);
    if (!Number.isFinite(n) || n <= 0 || n > 30) return;
    const c = Math.max(999, Math.round(basePriceCents * (100 - n) / 100));
    if (c < best) { best = c; label = `${n}% OFF`; }
  };
  const fixed = (cents) => {
    const n = Number(cents);
    if (!Number.isSafeInteger(n) || n <= 0 || n > 1500) return;
    const c = Math.max(999, basePriceCents - n);
    if (c < best) { best = c; label = `$${(n / 100).toFixed(0)} OFF`; }
  };
  pct(deals.audienceDeals?.[group]);
  pct(deals.categoryDeals?.[item.category]);
  if (tags.includes("holiday")) pct(deals.categoryDeals?.holiday);
  const pr = deals.productDeals?.[item.id];
  if (pr?.type === "pct") pct(pr.value);
  else if (pr?.type === "fixed") fixed(pr.value);
  return { price: best, oldPrice: best < basePriceCents ? basePriceCents : null, label };
}

function renderDealBanner() {
  document.getElementById("deal-strip")?.remove();
  if (!deals) return;
  const parts = [];
  if (deals.bannerText?.trim()) parts.push(deals.bannerText.trim());
  const audPct = Number(deals.audienceDeals?.[group] || 0);
  if (audPct > 0) parts.push(group === "pfg" ? `PFG CREW RATE: ${audPct}% OFF AUTOMATICALLY APPLIED` : `STOREWIDE DEAL: ${audPct}% OFF AUTOMATICALLY APPLIED`);
  const freeAt = Number(deals.freeShippingThresholdCents || 0);
  if (freeAt > 0) parts.push(`FREE US SHIPPING ON ITEMS $${(freeAt / 100).toFixed(0)}+`);
  if (!parts.length) return;
  const strip = el("div", null, "deal-strip");
  strip.id = "deal-strip";
  strip.innerHTML = `<div class="shell deal-strip-inner"><span class="deal-tag">⚡ DISPATCH DEAL</span><span>${parts.join(" · ")}</span></div>`;
  const tape = document.querySelector(".tape");
  if (tape) tape.after(strip);
}

function el(tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function message(text) {
  notice.hidden = !text;
  notice.textContent = text || "";
}

async function api(path, body) {
  const response = await fetch(`/merch-api/${path}`,body ? {
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)
  } : {});
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error || "Store unavailable."),{status:response.status});
  return data;
}

const themeAliases = {
  christmas:"winter-run", xmas:"winter-run", winter:"winter-run",
  thanksgiving:"thanksgiving", turkey:"thanksgiving",
  halloween:"night-shift", spooky:"night-shift",
  easter:"easter", spring:"easter",
  valentine:"valentines-day", valentines:"valentines-day",
  july4:"independence-day", "4th":"independence-day", "july-4":"independence-day",
  newyear:"new-year", nye:"new-year",
  mlk:"mlk-day", presidents:"presidents-day",
  stpatricks:"st-patricks-day", "st-patricks":"st-patricks-day",
  earth:"earth-day", cinco:"cinco-de-mayo",
  mothers:"mothers-day", flag:"flag-day", juneteenth:"juneteenth",
  memorial:"memorial-day", veterans:"veterans-day",
  fathers:"fathers-day", labor:"labor-day", driver:"driver-appreciation",
  graduation:"graduation", grad:"graduation",
  summer:"summer-haul", "summer-haul":"summer-haul",
  school:"back-to-school", "back-to-school":"back-to-school",
};
const themeStamps = {
  "winter-run":"❄ WINTER RUN · HOLIDAY DISPATCH",
  "thanksgiving":"🍂 THANKSGIVING · HARVEST HAUL",
  "night-shift":"🎃 NIGHT SHIFT · GRAVEYARD RUN",
  "easter":"✦ EASTER · SPRING LINEHAUL",
  "independence-day":"★ JULY FOURTH · AMERICAN LINEHAUL",
  "memorial-day":"★ MEMORIAL DAY · MILES OF REMEMBRANCE",
  "veterans-day":"★ VETERANS DAY · HONOR THE ROAD BEHIND",
  "st-patricks-day":"☘ ST. PATRICK’S DAY · LUCK RIDES SHOTGUN",
  "valentines-day":"♥ VALENTINE’S DAY · ROAD ROMANCE",
  "mothers-day":"♥ MOTHER’S DAY · BUILT STRONG",
  "fathers-day":"★ FATHER’S DAY · DAD’S DISPATCH",
  "mlk-day":"★ MLK DAY · MOVING FORWARD",
  "presidents-day":"★ PRESIDENTS’ DAY · AMERICAN FREIGHT",
  "earth-day":"✦ EARTH DAY · OPEN SKIES",
  "cinco-de-mayo":"★ CINCO DE MAYO · ROLLING STRONG",
  "flag-day":"★ FLAG DAY · STARS & STRIPES",
  "juneteenth":"★ JUNETEENTH · ROLLING FREE",
  "labor-day":"★ LABOR DAY · BUILT BY WORKING HANDS",
  "new-year":"★ NEW YEAR · FRESH MILES",
  "driver-appreciation":"★ DRIVER APPRECIATION WEEK",
  "graduation":"🎓 GRADUATION · NEW ROAD AHEAD",
  "summer-haul":"☀ SUMMER HAUL · SUN-BAKED ASPHALT",
  "back-to-school":"✎ BACK TO SCHOOL · BACK TO THE GRIND",
};

async function season() {
  const response = await fetch("/merch/seasons.json");
  if (!response.ok) return;
  const rows = await response.json();
  const date = new Intl.DateTimeFormat("en-CA",{timeZone:"America/Los_Angeles",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
  const rawOverride = (query.get("theme") || "").trim().toLowerCase();
  const override = themeAliases[rawOverride] || rawOverride;
  const active = override ? rows.filter(row => row.slug === override) : rows.filter(row => row.start<=date && row.end>=date);
  active.sort((a,b) => Number(a.day<date)-Number(b.day<date) || a.day.localeCompare(b.day));
  major = active.find(row => row.tier==="major");
  const minor = active.find(row => row.tier==="minor");
  if (major) {
    document.body.dataset.majorTheme = major.slug;
    document.body.style.setProperty("--tape",major.color);
    document.body.style.setProperty("--accent",major.color);
  }
  if (minor) {
    document.body.dataset.minorTheme = minor.slug;
    document.body.style.setProperty("--minor",minor.color);
    labels.seasonal = "Seasonal Pick";
    if (!major && override) document.body.style.setProperty("--accent",minor.color);
  }
  if (major || minor) {
    const slug = major?.slug || minor.slug;
    const stamp = document.querySelector("#season");
    stamp.textContent = themeStamps[slug] || major?.label || minor.label;
    stamp.hidden = false;
  }
}

function openLightbox(src, title) {
  let box = document.querySelector("#merch-lightbox");
  if (!box) {
    box = el("div", null, "lightbox");
    box.id = "merch-lightbox";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    const bar = el("div", null, "lightbox-bar");
    const label = el("span", "", "lightbox-title");
    const actions = el("div", null, "lightbox-actions");
    const zoomBtn = el("button", "Zoom 2×", "rocker");
    zoomBtn.type = "button";
    const closeBtn = el("button", "Close ✕", "rocker");
    closeBtn.type = "button";
    actions.append(zoomBtn, closeBtn);
    bar.append(label, actions);
    const stage = el("div", null, "lightbox-stage");
    const fullImg = el("img");
    stage.append(fullImg);
    box.append(bar, stage);
    const toggleZoom = () => {
      const on = stage.classList.toggle("zoomed");
      zoomBtn.textContent = on ? "Fit screen" : "Zoom 2×";
    };
    const close = () => {
      box.hidden = true;
      stage.classList.remove("zoomed");
      zoomBtn.textContent = "Zoom 2×";
      lightboxTrigger?.focus();
    };
    zoomBtn.addEventListener("click", toggleZoom);
    fullImg.addEventListener("click", toggleZoom);
    closeBtn.addEventListener("click", close);
    box.addEventListener("click", (e) => { if (e.target === box) close(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !box.hidden) close(); });
    document.body.append(box);
  }
  box.querySelector(".lightbox-title").textContent = title;
  const fullImg = box.querySelector(".lightbox-stage img");
  fullImg.src = src;
  fullImg.alt = title;
  box.querySelector(".lightbox-stage").classList.remove("zoomed");
  box.querySelector(".lightbox-actions button").textContent = "Zoom 2×";
  lightboxTrigger = document.activeElement;
  box.hidden = false;
  box.querySelector(".lightbox-actions button:last-child").focus();
}

function renderCard(item, heading = "h3", featured = false) {
  const card = el("article",null,"card");
  card.id = item.id;
  const shot = el("button",null,"shot");
  shot.type = "button";
  shot.setAttribute("aria-label", `Zoom ${item.title}`);
  const img = el("img");
  img.loading = "lazy";
  img.alt = item.title;
  shot.append(img, el("span", "Tap to zoom", "zoom-hint"));
  shot.addEventListener("click", () => openLightbox(img.src, item.title));
  if (item.tags.includes("holiday")) shot.append(el("span","Holiday edition","stamp"));
  const dealStamp = el("span", "", "stamp deal-stamp");
  dealStamp.hidden = true;
  shot.append(dealStamp);
  const body = el("div",null,"card-body");
  const [name, blank] = featured ? item.title.split(" | ", 2) : [item.title];
  body.append(el("span",labels[item.category],"meta"),el(heading,name,"product-title"));
  if (blank) body.append(el("p",blank,"product-blank"));
  body.append(el("p",item.description));
  const variantLabel = el("label","Color and size");
  const field = el("select");
  variantLabel.append(field);
  const grouped = new Map();
  for (const variant of item.variants) {
    const [color,size] = variant.title.split(" / ");
    const groupName = size ? color : "Options";
    if (!grouped.has(groupName)) grouped.set(groupName,[]);
    grouped.get(groupName).push({...variant,label:size || color});
  }
  for (const color of grouped.keys()) field.add(new Option(color,color));
  if (grouped.size>1) body.append(variantLabel);
  const sizes = el("div",null,"choice");
  sizes.setAttribute("role","group");
  sizes.setAttribute("aria-label","Available sizes or options");
  const sku = el("div",null,"meta");
  const price = el("span",null,"price");
  const action = el("button",previewMode ? "Dropping soon" : "Buy now","buy");
  action.type = "button";
  action.disabled = previewMode;
  const pricing = el("div",null,"pricing");
  pricing.append(price,action);
  body.append(sizes,sku,pricing);
  let pick;
  let attempt;
  function select(variant) {
    pick = variant;
    attempt = crypto.randomUUID();
    const photos = item.images.filter(im => !im.variant_ids?.length || im.variant_ids.includes(variant.id));
    const photo = photos.find(im => im.default) || photos[0] || item.images[0];
    img.src = photo?.src || "/merch/linehaul-art.webp";
    const d = computeDeal(variant.price, item);
    if (d.oldPrice) {
      price.innerHTML = `<span class="price-old">${usd.format(d.oldPrice/100)}</span> <span class="price-sale">${usd.format(d.price/100)}</span>`;
      dealStamp.textContent = d.label;
      dealStamp.hidden = false;
    } else {
      price.textContent = usd.format(variant.price/100);
      dealStamp.hidden = true;
    }
    sku.textContent = variant.sku ? `SKU ${variant.sku}` : "";
    for (const rocker of sizes.children) rocker.setAttribute("aria-pressed",String(Number(rocker.dataset.id)===variant.id));
  }
  function selectColor() {
    const options = grouped.get(field.value);
    sizes.replaceChildren(...options.map(variant => {
      const rocker = el("button",variant.label,"rocker");
      rocker.type = "button";
      rocker.dataset.id = variant.id;
      rocker.addEventListener("click",() => select(variant));
      return rocker;
    }));
    select(options[0]);
  }
  field.addEventListener("change",selectColor);
  selectColor();
  action.addEventListener("click",async () => {
    action.disabled = true;
    message("");
    try {
      const data = await api("create-checkout",{productId:item.id,variantId:pick.id,attempt});
      location.assign(data.url);
    } catch (error) {
      message(error.message);
      notice.scrollIntoView({block:"nearest"});
      action.disabled = false;
    }
  });
  card.append(shot,body);
  return card;
}

function selectCategory(category) {
  selectedTab = category;
  render();
}

function categoryShelf(category, title, products) {
  const section = el("section", null, "category-shelf");
  const heading = el("h3", title);
  heading.id = `browse-${category}`;
  section.setAttribute("aria-labelledby", heading.id);
  const head = el("div", null, "discovery-heading");
  const controls = el("div", null, "shelf-controls");
  const track = el("div", null, "shelf-track");
  track.id = `shelf-${category}`;
  track.tabIndex = 0;
  track.setAttribute("role", "group");
  track.setAttribute("aria-labelledby", heading.id);
  track.append(...products.map(item => renderCard(item, "h4")));

  const viewAll = el("button", "View all", "shelf-all");
  viewAll.type = "button";
  viewAll.setAttribute("aria-label", `View all ${title.toLowerCase()}`);
  viewAll.addEventListener("click", () => {
    selectCategory(category);
    tabs.querySelector(`[data-tab="${category}"]`)?.focus({preventScroll:true});
    tabs.scrollIntoView({block:"start"});
  });
  const arrows = [-1, 1].map(direction => {
    const arrow = el("button", direction < 0 ? "←" : "→", "rocker shelf-arrow");
    arrow.type = "button";
    arrow.setAttribute("aria-label", `${direction < 0 ? "Previous" : "Next"} ${title.toLowerCase()}`);
    arrow.setAttribute("aria-controls", track.id);
    arrow.addEventListener("click", () => move(direction));
    return arrow;
  });
  function move(direction) {
    const [first, next] = track.children;
    track.scrollBy({left: direction * (next.offsetLeft - first.offsetLeft),
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth"});
  }
  function updateArrows() {
    arrows[0].disabled = track.scrollLeft < 2;
    arrows[1].disabled = track.scrollLeft + track.clientWidth >= track.scrollWidth - 2;
  }
  track.addEventListener("scroll", updateArrows, {passive:true});
  track.addEventListener("shelfresize", updateArrows);
  track.addEventListener("keydown", event => {
    if (event.target !== track || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    move(event.key === "ArrowLeft" ? -1 : 1);
  });
  shelfSizes.observe(track);
  controls.append(viewAll, ...arrows);
  head.append(heading, controls);
  section.append(head, track);
  return section;
}

function renderDiscovery(list) {
  shelfSizes?.disconnect();
  if (!discovery) return list;
  discovery.replaceChildren();
  discovery.hidden = selectedTab !== "all" || list.length < 2;
  moreGear.hidden = true;
  if (discovery.hidden) return list;

  const featured = ["work-tees", "hoodies"].map(category =>
    list.find(item => item.category === category && item.images.length));
  const picks = featured.filter(Boolean);
  for (const item of list) {
    if (picks.length === 2) break;
    if (item.images.length && !picks.includes(item)) picks.push(item);
  }
  let remaining = list.filter(item => !picks.includes(item));
  if (picks.length) {
    const section = el("section", null, "featured-gear");
    section.setAttribute("aria-labelledby", "featured-gear-title");
    const title = el("h3", "Featured gear");
    title.id = "featured-gear-title";
    const cards = el("div", null, "featured-grid");
    cards.append(...picks.map((item, index) => {
      const card = renderCard(item, "h4", true);
      const image = card.querySelector("img");
      image.loading = "eager";
      if (index === 0) image.fetchPriority = "high";
      return card;
    }));
    section.append(title, cards);
    discovery.append(section);
  }
  let shelfCount = 0;
  for (const [category, title] of categoryShelves) {
    const items = remaining.filter(item => item.category === category);
    if (items.length < 3) continue;
    discovery.append(categoryShelf(category, title, items));
    remaining = remaining.filter(item => item.category !== category);
    if (++shelfCount === 4) break;
  }
  moreGear.hidden = !remaining.length || !discovery.children.length;
  return remaining;
}

function render() {
  const collection = collections.find(([key]) => key === selectedTab);
  const list = products.filter(item => selectedTab==="all" || item.category===selectedTab
    || (selectedTab==="holiday" && item.tags.includes("holiday"))
    || (selectedTab==="seasonal" && item.tags.includes(document.body.dataset.minorTheme))
    || collection?.[2](item));
  if (major) list.sort((a,b) => Number(b.tags.includes(major.slug))-Number(a.tags.includes(major.slug)));
  for (const tab of document.querySelectorAll(".tabs [data-tab], .collection-nav [data-tab]")) {
    tab.setAttribute("aria-pressed",String(tab.dataset.tab===selectedTab));
  }
  grid.replaceChildren(...renderDiscovery(list).map(item => renderCard(item)));
  count.textContent = list.length ? `${list.length} ${list.length===1 ? "item" : "items"}` : "";
  if (!list.length) grid.append(el("p",products.length ? "No products in this category yet." : "No gear is available to order yet.","fine"));
}

function filterButton(key, label) {
  const button = el("button",label,"rocker");
  button.type = "button";
  button.dataset.tab = key;
  button.addEventListener("click",() => selectCategory(key));
  return button;
}

async function load() {
  try {
    const data = group==="pfg" ? await api("catalog") : await fetch(previewMode ? "/merch/preview.json" : "/data/catalog.json").then(response => {
      if (!response.ok) throw new Error("The catalog is unavailable.");
      return response.json();
    });
    products = data[group] || [];
    let autoLookbook = false;
    if (group === "public" && !products.length && !previewMode) {
      const sampleRes = await fetch("/merch/preview.json");
      if (sampleRes.ok) {
        const sampleData = await sampleRes.json();
        products = sampleData.public || [];
        previewMode = true;
        autoLookbook = true;
      }
    }
    gate.hidden = true;
    tabs.replaceChildren(...Object.entries(labels).map(([key,label]) => filterButton(key, label)));
    tabs.hidden = !products.length;
    if (collectionNav) {
      const filters = collections.filter(([, , matches]) => products.some(matches));
      collectionNav.replaceChildren(el("span","Collections","meta"),
        ...filters.map(([key, label]) => filterButton(key, label)));
      collectionNav.hidden = !filters.length;
    }
    render();
    const item = query.get("item");
    if (item) document.getElementById(item)?.scrollIntoView();
    if (autoLookbook) message("First run in press — previewing launch designs while Printify drafts are reviewed. Live ordering opens shortly.");
    else if (previewMode) message("Store preview. Sample items are for display only.");
    if (query.get("checkout")==="canceled") message("Checkout canceled. You can try again anytime.");
    if (query.get("checkout")==="complete") {
      const data = await api(`order-status?session_id=${encodeURIComponent(query.get("session_id")||"")}`);
      message(data.paid ? "Payment received. Watch your email for the shipping update." : "Payment is still processing.");
      notice.scrollIntoView();
    }
  } catch(error) {
    gate.hidden = !(group==="pfg" && error.status===401);
    message(error.message);
  }
}

gate.addEventListener("submit",async event => {
  event.preventDefault();
  const field = document.querySelector("#passcode");
  const button = gate.querySelector("button");
  button.disabled = true;
  try {
    await api("unlock",{passcode:field.value});
    field.value = "";
    message("");
    await load();
  } catch(error) { message(error.message); }
  finally { button.disabled = false; }
});
await season().catch(() => {});
try {
  const dr = await fetch("/data/deals.json", { cache: "no-store" });
  if (dr.ok) deals = await dr.json();
} catch {}
renderDealBanner();
await load();
