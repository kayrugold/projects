const STRIPE = "https://api.stripe.com/v1";
const PRINTIFY = "https://api.printify.com/v1";
const categories = ["work-tees","pocket-tees","long-sleeves","hoodies","hats","distressed-hats","beanies","stickers","tumblers"];
const encoder = new TextEncoder();
const portalCookie = "__Host-linehaul-crew";

class RouteError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function json(body, status = 200) {
  return Response.json(body, {status, headers: {"Cache-Control":"private, no-store","X-Robots-Tag":"noindex, nofollow"}});
}

function assert(condition, status, message) {
  if (!condition) throw new RouteError(status, message);
}

async function provider(url, token, options = {}) {
  assert(token, 503, "Merch service is unavailable.");
  const response = await fetch(url, {...options, headers: {...options.headers, Authorization:`Bearer ${token}`}});
  const data = await response.json().catch(() => ({}));
  return {response, data};
}

function shopId(env) {
  return env.PRINTIFY_SHOP_ID || "26394522";
}

function liveEnabled(env) {
  return env.MERCH_LIVE_FULFILLMENT !== "false";
}

async function printify(env, path, body, method) {
  const id = shopId(env);
  assert(/^\d+$/.test(id), 503, "Merch service is unavailable.");
  const reqMethod = method || (body ? "POST" : "GET");
  return provider(`${PRINTIFY}/shops/${id}/${path}`, env.PRINTIFY_TOKEN, body ? {
    method:reqMethod, headers:{"Content-Type":"application/json"},body:JSON.stringify(body)
  } : {method:reqMethod});
}

async function stripe(env, path, params, key) {
  const headers = {};
  if (key) headers["Idempotency-Key"] = key;
  return provider(`${STRIPE}/${path}`, env.STRIPE_SECRET_KEY, params ? {
    method:"POST", headers:{...headers,"Content-Type":"application/x-www-form-urlencoded"},body:new URLSearchParams(params)
  } : {headers});
}

function sameValue(a, b) {
  let diff = a.length ^ b.length;
  for (let i = 0; i < Math.max(a.length,b.length); i++) diff |= (a.charCodeAt(i)||0) ^ (b.charCodeAt(i)||0);
  return diff === 0;
}

async function hmac(secret, string) {
  const key = await crypto.subtle.importKey("raw", encoder.encode(secret), {name:"HMAC",hash:"SHA-256"}, false, ["sign"]);
  const bytes = await crypto.subtle.sign("HMAC",key,encoder.encode(string));
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2,"0")).join("");
}

async function hasCrewAccess(request, env) {
  if ((env.PFG_UNLISTED ?? "true") === "true" && !env.PFG_PASSCODE) return true;
  if (!env.PFG_PASSCODE) return false;
  const cookie = (request.headers.get("Cookie") || "").split(/;\s*/).find(c => c.startsWith(portalCookie+"="));
  const [expiry, signature] = cookie?.slice(portalCookie.length+1).split(".") || [];
  return Boolean(/^\d+$/.test(expiry) && Number(expiry) > Date.now()
    && signature && sameValue(signature,await hmac(env.PFG_PASSCODE,`crew:${expiry}`)));
}

function audience(product) {
  const tags = product.tags || [];
  const matches = ["public","pfg","cargo"].filter(t => tags.includes(t));
  return matches.length === 1 ? matches[0] : undefined;
}

function approved(product) {
  const tags = Array.isArray(product.tags) ? product.tags : [];
  return product.visible === true && !product.is_locked && Boolean(audience(product))
    && (product.external?.id === `linehaul:${product.id}` || tags.includes("approved"));
}

function variants(product) {
  return (product.variants || []).filter(v => v.is_enabled && v.is_available === true
    && Number.isSafeInteger(v.price) && v.price > 0);
}

function cleanDesc(value) {
  return String(value || "")
    .replace(/<[^>]*>/g," ")
    .replace(/&nbsp;/gi," ")
    .replace(/&amp;/gi,"&")
    .replace(/&quot;/gi,'"')
    .replace(/&#39;|&apos;/gi,"'")
    .replace(/&lt;/gi,"<")
    .replace(/&gt;/gi,">")
    .replace(/\s+/g," ")
    .trim();
}

function cleanProduct(product) {
  return {
    id:product.id, title:product.title, description:cleanDesc(product.description),
    tags:product.tags, category:product.tags.find(tag => categories.includes(tag)) || "work-tees",
    images:(product.images || []).filter(im => /^https:\/\//.test(im.src))
      .map(im => ({src:im.src,variant_ids:im.variant_ids,default:im.is_default})),
    variants:variants(product).map(({id,price,title,sku}) => ({id,price,title,sku}))
  };
}

async function crewCatalog(request, env) {
  assert(await hasCrewAccess(request,env),401,"Enter the crew passcode.");
  const items = [];
  for (let page = 1; ; page++) {
    const {response,data} = await printify(env,`products.json?limit=50&page=${page}`);
    assert(response.ok && Array.isArray(data.data) && Number.isInteger(data.last_page),502,"Unable to load the catalog.");
    for (const product of data.data) {
      if (approved(product) && audience(product)==="pfg") {
        const item = cleanProduct(product);
        if (item.variants.length && item.images.length) items.push(item);
      }
    }
    if (page >= data.last_page) break;
  }
  return json({pfg:items});
}

function computeDealPrice(basePriceCents, product, group, deals) {
  if (!deals || !Number.isSafeInteger(basePriceCents) || basePriceCents < (deals.minPriceForDiscountCents ?? 1200)) {
    return { finalPriceCents: basePriceCents, discountLabel: "" };
  }
  const tags = Array.isArray(product.tags) ? product.tags : [];
  const cat = tags.find(t => categories.includes(t)) || "work-tees";
  let bestPrice = basePriceCents;
  let bestLabel = "";

  const applyPct = (pct) => {
    const p = Number(pct);
    if (!Number.isFinite(p) || p <= 0 || p > 30) return;
    const candidate = Math.max(999, Math.round(basePriceCents * (100 - p) / 100));
    if (candidate < bestPrice) {
      bestPrice = candidate;
      bestLabel = `${p}% OFF`;
    }
  };
  const applyFixed = (cents) => {
    const c = Number(cents);
    if (!Number.isSafeInteger(c) || c <= 0 || c > 1500) return;
    const candidate = Math.max(999, basePriceCents - c);
    if (candidate < bestPrice) {
      bestPrice = candidate;
      bestLabel = `$${(c / 100).toFixed(0)} OFF`;
    }
  };

  applyPct(deals.audienceDeals?.[group]);
  applyPct(deals.categoryDeals?.[cat]);
  if (tags.includes("holiday")) applyPct(deals.categoryDeals?.holiday);
  const pRule = deals.productDeals?.[product.id];
  if (pRule?.type === "pct") applyPct(pRule.value);
  else if (pRule?.type === "fixed") applyFixed(pRule.value);

  return { finalPriceCents: bestPrice, discountLabel: bestLabel };
}

async function loadDeals(origin, env) {
  if (!env?.ASSETS?.fetch) return null;
  try {
    const res = await env.ASSETS.fetch(new Request(`${origin}/data/deals.json`));
    if (res.ok) return await res.json();
  } catch {
    // Fallback to no active deals if deals.json is unavailable.
  }
  return null;
}

async function checkout(request, env) {
  assert(!/^(sk|rk)_live_/.test(env.STRIPE_SECRET_KEY) || liveEnabled(env),
    503,"Live checkout is currently paused.");
  const {productId,variantId,attempt} = await request.json();
  assert(typeof productId==="string" && /^[a-z0-9]{12,64}$/i.test(productId)
    && Number.isSafeInteger(variantId) && /^[a-f\d-]{36}$/i.test(attempt),400,"Choose a valid product and variant.");
  const {response,data:product} = await printify(env,`products/${productId}.json`);
  assert(response.ok && approved(product),404,"This product is unavailable.");
  const group = audience(product);
  assert(group!=="pfg" || await hasCrewAccess(request,env),401,"Enter the crew passcode.");
  const variant = variants(product).find(v => v.id === variantId);
  assert(variant,404,"This size or color is unavailable.");
  const origin = env.SITE_ORIGIN || new URL(request.url).origin;
  const shopPath = group==="pfg" ? "/pfg/" : (group==="cargo" ? "/#cargo-bay" : "/trucking-shirts/");
  const successUrl = group==="cargo"
    ? `${origin}/?checkout=complete&session_id={CHECKOUT_SESSION_ID}#cargo-bay`
    : `${origin}${shopPath}?checkout=complete&session_id={CHECKOUT_SESSION_ID}`;
  const cancelUrl = group==="cargo"
    ? `${origin}/?checkout=canceled&item=${productId}#cargo-bay`
    : `${origin}${shopPath}?checkout=canceled&item=${productId}`;
  const shippingRaw = env.MERCH_US_SHIPPING_CENTS ?? "499";
  const baseShipping = Number(shippingRaw);
  assert(Number.isSafeInteger(baseShipping) && baseShipping >= 0,503,"Shipping is unavailable.");
  const deals = await loadDeals(origin, env);
  const { finalPriceCents, discountLabel } = computeDealPrice(variant.price, product, group, deals);
  const freeThreshold = Number(deals?.freeShippingThresholdCents || 0);
  const shipping = (freeThreshold > 0 && finalPriceCents >= freeThreshold) ? 0 : baseShipping;
  const shippingLabel = shipping === 0 ? "Free US Shipping" : "Standard US Shipping";
  const variantPhotos = (product.images || []).filter(im => typeof im?.src === "string" && im.src.startsWith("https://") && (!im.variant_ids?.length || im.variant_ids.includes(variant.id)));
  const checkoutPhoto = (variantPhotos.find(im => im.is_default) || variantPhotos[0] || (product.images || []).find(im => im?.src?.startsWith("https://")))?.src;
  const checkoutDesc = [discountLabel ? `DEAL APPLIED: ${discountLabel}.` : "", cleanDesc(product.description)].filter(Boolean).join(" ").slice(0, 180);
  const params = {
    mode:"payment","payment_method_types[0]":"card",
    success_url:successUrl,
    cancel_url:cancelUrl,
    allow_promotion_codes:"true",
    "shipping_address_collection[allowed_countries][0]":"US",
    "phone_number_collection[enabled]":"true",
    "line_items[0][quantity]":"1",
    "line_items[0][adjustable_quantity][enabled]":"true",
    "line_items[0][adjustable_quantity][minimum]":"1",
    "line_items[0][adjustable_quantity][maximum]":"10",
    "line_items[0][price_data][currency]":"usd",
    "line_items[0][price_data][unit_amount]":String(finalPriceCents),
    "line_items[0][price_data][product_data][name]":`${product.title} · ${variant.title}`.slice(0,120),
    ...(checkoutDesc ? {"line_items[0][price_data][product_data][description]":checkoutDesc} : {}),
    ...(checkoutPhoto ? {"line_items[0][price_data][product_data][images][0]":checkoutPhoto} : {}),
    "shipping_options[0][shipping_rate_data][type]":"fixed_amount",
    "shipping_options[0][shipping_rate_data][display_name]":shippingLabel,
    "shipping_options[0][shipping_rate_data][fixed_amount][amount]":String(shipping),
    "shipping_options[0][shipping_rate_data][fixed_amount][currency]":"usd",
    "metadata[merch_pipeline]":"linehaul-v1","metadata[product_id]":productId,
    "metadata[variant_id]":String(variantId),"metadata[shop_id]":shopId(env),
    "metadata[audience]":group,
  };
  if (env.STRIPE_AUTOMATIC_TAX==="true") params["automatic_tax[enabled]"]="true";
  const session = await stripe(env,"checkout/sessions",params,`linehaul-${attempt}`);
  const stripeErr = session.data?.error?.message;
  assert(session.response.ok && session.data.url,502,stripeErr ? `Stripe Checkout error: ${stripeErr}` : "Unable to start Stripe Checkout.");
  return json({url:session.data.url});
}

export async function verifySignature(body, header, secret, now = Date.now()) {
  if (!secret || !header) return false;
  const fields = header.split(",").map(s => s.trim());
  const time = fields.find(s => s.startsWith("t="))?.slice(2);
  if (!/^\d+$/.test(time) || Math.abs(now/1000-Number(time)) > 300) return false;
  const wanted = await hmac(secret,`${time}.${body}`);
  return fields.filter(s => s.startsWith("v1=")).some(s => sameValue(s.slice(3),wanted));
}

async function webhook(request, env) {
  const body = await request.text();
  assert(await verifySignature(body,request.headers.get("Stripe-Signature"),env.STRIPE_WEBHOOK_SECRET),
    400,"Invalid webhook signature.");
  const event = JSON.parse(body);
  if (!["checkout.session.completed","checkout.session.async_payment_succeeded"].includes(event.type)) return json({received:true});
  const session = event.data.object;
  const meta = session.metadata;
  if (session.payment_status!=="paid" || meta?.merch_pipeline!=="linehaul-v1") return json({received:true});
  assert(meta.shop_id === shopId(env),400,"Unexpected shop.");
  if (!session.livemode) {
    console.info("Linehaul fulfillment suppressed",session.id);
    return json({received:true,fulfilled:false});
  }
  assert(liveEnabled(env),503,"Live fulfillment is paused.");
  const shipping = session.collected_information?.shipping_details || session.shipping_details;
  const address = shipping?.address;
  const customer = session.customer_details;
  const [first,...last] = (shipping?.name || "").trim().split(/\s+/);
  assert(address?.country==="US" && first && customer?.email && customer.phone
    && address.line1 && address.city && address.state && address.postal_code,422,"Shipping details are incomplete.");
  const result = await printify(env,"orders.json",{
    external_id:session.id, shipping_method:1, send_shipping_notification:true,
    line_items:[{product_id:meta.product_id,variant_id:Number(meta.variant_id),quantity:1}],
    address_to:{first_name:first,last_name:last.join(" ") || first,email:customer.email,phone:customer.phone,
      country:address.country,region:address.state,address1:address.line1,address2:address.line2 || "",
      city:address.city,zip:address.postal_code}
  });
  const duplicate = result.response.status === 409 && result.data.order?.external_id === session.id;
  assert(result.response.ok || duplicate,502,"Printify order submission failed.");
  return json({received:true,fulfilled:true});
}

async function orderStatus(request, env) {
  const id = new URL(request.url).searchParams.get("session_id");
  assert(/^cs_(test|live)_[a-zA-Z0-9]+$/.test(id),400,"Invalid checkout session.");
  const {response,data} = await stripe(env,`checkout/sessions/${id}`);
  assert(response.ok && data.metadata?.merch_pipeline==="linehaul-v1",404,"Checkout session unavailable.");
  assert(data.metadata.audience!=="pfg" || await hasCrewAccess(request,env),401,"Enter the crew passcode.");
  return json({paid:data.payment_status==="paid"});
}

async function unlock(request, env) {
  assert(env.PFG_PASSCODE?.length >= 16,503,"Crew passcode is unavailable.");
  const {passcode} = await request.json();
  assert(typeof passcode==="string" && passcode.length<=256 && sameValue(passcode,env.PFG_PASSCODE),401,"Incorrect crew passcode.");
  const expiry = Date.now()+12*60*60*1000;
  const signature = await hmac(env.PFG_PASSCODE,`crew:${expiry}`);
  const response = json({ok:true});
  response.headers.set("Set-Cookie",`${portalCookie}=${expiry}.${signature}; Path=/; Max-Age=43200; Secure; HttpOnly; SameSite=Strict`);
  return response;
}

async function salesSummary(request, env) {
  assert(env.COUNCIL_SUMMARY_TOKEN?.length >= 24,503,"Council summary credential is not configured.");
  const auth = request.headers.get("Authorization") || "";
  const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
  assert(token && sameValue(token,env.COUNCIL_SUMMARY_TOKEN),401,"Unauthorized.");
  const {response,data} = await stripe(env,"checkout/sessions?limit=100");
  assert(response.ok && Array.isArray(data.data),502,"Unable to read sales summary.");
  const byAudience = {public:{orders:0,grossCents:0},pfg:{orders:0,grossCents:0},cargo:{orders:0,grossCents:0}};
  let totalOrders = 0;
  let grossRevenueCents = 0;
  for (const session of data.data) {
    if (session.payment_status !== "paid" || session.metadata?.merch_pipeline !== "linehaul-v1") continue;
    if (!session.livemode && env.MERCH_LIVE_FULFILLMENT === "true") continue;
    const amount = Number.isSafeInteger(session.amount_total) ? session.amount_total : 0;
    const group = ["pfg","cargo"].includes(session.metadata.audience) ? session.metadata.audience : "public";
    totalOrders += 1;
    grossRevenueCents += amount;
    byAudience[group].orders += 1;
    byAudience[group].grossCents += amount;
  }
  return json({
    pipeline:"linehaul-v1",
    liveFulfillment:env.MERCH_LIVE_FULFILLMENT === "true",
    currency:"usd",
    totalOrders,
    grossRevenueCents,
    byAudience,
    generatedAt:new Date().toISOString(),
  });
}

function summarizeAdminProduct(product) {
  const enabledVariants = (product.variants || []).filter(v => v.is_enabled);
  const prices = enabledVariants.map(v => v.price).filter(n => Number.isSafeInteger(n) && n > 0);
  const costs = enabledVariants.map(v => v.cost).filter(n => Number.isSafeInteger(n) && n >= 0);
  const minPrice = prices.length ? Math.min(...prices) : 0;
  const maxPrice = prices.length ? Math.max(...prices) : 0;
  const minCost = costs.length ? Math.min(...costs) : 0;
  const tags = Array.isArray(product.tags) ? product.tags : [];
  const images = (product.images || [])
    .filter(im => typeof im?.src === "string" && im.src.startsWith("https://"))
    .map(im => ({src:im.src,position:im.position || "",isDefault:Boolean(im.is_default)}))
    .sort((a,b) => Number(b.isDefault) - Number(a.isDefault));
  const group = audience(product) || "other";
  return {
    id:product.id,
    title:product.title || "Untitled Draft",
    description:cleanDesc(product.description),
    audience:group,
    category:tags.find(tag => categories.includes(tag)) || "work-tees",
    tags,
    approved:approved(product),
    visible:Boolean(product.visible),
    createdAt:product.created_at || null,
    images,
    variantCount:enabledVariants.length,
    minPriceCents:minPrice,
    maxPriceCents:maxPrice,
    minCostCents:minCost,
    estProfitCents:minPrice > 0 && minCost > 0 ? Math.max(0, minPrice - minCost) : null,
    printifyUrl:"https://printify.com/app/store/products/1",
    storeUrl:group === "cargo"
      ? "https://andysdevstudio.pages.dev/#cargo-bay"
      : `https://andysdevstudio.pages.dev/${group === "pfg" ? "pfg" : "trucking-shirts"}/?item=${product.id}`,
  };
}

function assertBridgeAuth(request, env) {
  assert(env.COUNCIL_MERCH_BRIDGE_TOKEN?.length >= 32,503,"Council merch bridge is not configured.");
  const auth = request.headers.get("Authorization") || "";
  const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
  assert(token && sameValue(token,env.COUNCIL_MERCH_BRIDGE_TOKEN),401,"Unauthorized.");
}

async function adminReviewGet(request, env) {
  assertBridgeAuth(request, env);
  const all = [];
  for (let page = 1; page <= 10; page++) {
    const {response,data} = await printify(env,`products.json?limit=50&page=${page}`);
    assert(response.ok && Array.isArray(data.data),502,"Unable to read Printify products.");
    all.push(...data.data);
    if (!data.last_page || page >= data.last_page) break;
  }
  const items = all.map(summarizeAdminProduct);
  const drafts = items.filter(p => !p.approved);
  const live = items.filter(p => p.approved);
  return json({shopId:shopId(env),draftCount:drafts.length,liveCount:live.length,drafts,live,fetchedAt:new Date().toISOString()});
}

async function adminReviewPost(request, env) {
  assertBridgeAuth(request, env);
  const payload = await request.json();
  const action = payload?.action;
  const rawIds = Array.isArray(payload?.productIds) ? payload.productIds : (typeof payload?.productId === "string" ? [payload.productId] : []);
  const productIds = [...new Set(rawIds.filter(id => typeof id === "string" && /^[a-z0-9]{12,64}$/i.test(id)))];
  assert(["approve","decline","withdraw"].includes(action) && productIds.length && productIds.length <= 25,400,"Invalid action or product IDs.");
  const results = [];
  for (const pid of productIds) {
    try {
      if (action === "decline") {
        const {response} = await printify(env,`products/${pid}.json`,null,"DELETE");
        if (!response.ok) throw new Error(`Printify delete failed (${response.status})`);
        results.push({id:pid,ok:true,action:"declined"});
      } else if (action === "withdraw") {
        const {response,data:product} = await printify(env,`products/${pid}.json`);
        if (!response.ok || !product) throw new Error(`Product lookup failed (${response.status})`);
        const nextTags = (Array.isArray(product.tags) ? product.tags : []).filter(t => t !== "approved");
        const vis = await printify(env,`products/${pid}.json`,{visible:false,tags:nextTags},"PUT");
        if (!vis.response.ok) throw new Error(`Withdraw failed (${vis.response.status})`);
        results.push({id:pid,ok:true,action:"withdrawn"});
      } else {
        const {response,data:product} = await printify(env,`products/${pid}.json`);
        if (!response.ok || !product) throw new Error(`Product lookup failed (${response.status})`);
        const existingTags = Array.isArray(product.tags) ? product.tags : [];
        const group = audience(product) || "cargo";
        const handle = group === "cargo"
          ? "https://andysdevstudio.pages.dev/#cargo-bay"
          : `https://andysdevstudio.pages.dev/${group === "pfg" ? "pfg" : "trucking-shirts"}/?item=${pid}`;
        const nextTags = [...new Set([...existingTags, group, "approved"])];
        if (product?.external?.id !== `linehaul:${pid}`) {
          if (!product.is_locked) {
            await printify(env,`products/${pid}/publish.json`,{
              title:true,description:true,images:true,variants:true,tags:true,keyFeatures:true,shipping_template:true
            }).catch(() => {});
          }
          await printify(env,`products/${pid}/publishing_succeeded.json`,{external:{id:`linehaul:${pid}`,handle}}).catch(() => {});
        }
        const vis = await printify(env,`products/${pid}.json`,{visible:true,tags:nextTags},"PUT");
        if (!vis.response.ok) throw new Error(`Visibility update failed (${vis.response.status})`);
        results.push({id:pid,ok:true,action:"approved",audience:group,handle});
      }
    } catch (err) {
      results.push({id:pid,ok:false,error:err.message || "Action failed."});
    }
  }
  const succeeded = results.filter(r => r.ok).length;
  return json({ok:succeeded > 0,action,succeeded,failed:results.length - succeeded,results},succeeded > 0 ? 200 : 502);
}

async function adminCatalogGet(request, env) {
  assertBridgeAuth(request, env);
  const q = (new URL(request.url).searchParams.get("q") || "").trim().toLowerCase();
  const {response,data} = await provider(`${PRINTIFY}/catalog/blueprints.json`, env.PRINTIFY_TOKEN);
  assert(response.ok && Array.isArray(data),502,"Unable to load Printify catalog.");
  const filtered = q
    ? data.filter(b => `${b.title} ${b.brand} ${b.model} ${b.description}`.toLowerCase().includes(q))
    : data.filter(b => /trucker|beanie|distressed|tumbler|hoodie|pocket|mug|desk mat|gildan/i.test(b.title || ""));
  const items = filtered.slice(0, 36).map(b => ({
    id:b.id,
    title:b.title,
    brand:b.brand || "",
    model:b.model || "",
    description:cleanDesc(b.description).slice(0, 180),
    image:(Array.isArray(b.images) && b.images[0]) || "",
  }));
  return json({query:q,totalMatches:filtered.length,items});
}

export async function handle(request, env) {
  const url = new URL(request.url);
  const path = url.pathname.replace(/^\/merch-api(?=\/)/,"");
  try {
    if (path === "/stripe-webhook" && request.method==="POST") return await webhook(request,env);
    if (path === "/admin-review" && request.method==="GET") return await adminReviewGet(request,env);
    if (path === "/admin-review" && request.method==="POST") return await adminReviewPost(request,env);
    if (path === "/admin-catalog" && request.method==="GET") return await adminCatalogGet(request,env);
    if (request.method==="POST") {
      assert(request.headers.get("Origin") === url.origin,403,"Use the storefront to continue.");
      assert(request.headers.get("Content-Type")?.startsWith("application/json"),415,"Expected JSON.");
      assert(Number(request.headers.get("Content-Length")||0) <= 4096,413,"Request is too large.");
      if (path === "/create-checkout") return await checkout(request,env);
      if (path === "/unlock") return await unlock(request,env);
    }
    if (path === "/catalog" && request.method==="GET") return await crewCatalog(request,env);
    if (path === "/order-status" && request.method==="GET") return await orderStatus(request,env);
    if (path === "/sales-summary" && request.method==="GET") return await salesSummary(request,env);
    return json({error:"Route unavailable."},404);
  } catch (error) {
    if (error instanceof RouteError) return json({error:error.message},error.status);
    if (error instanceof SyntaxError) return json({error:"Invalid JSON."},400);
    console.error("Linehaul request failed", error.name);
    return json({error:"Merch service is temporarily unavailable."},502);
  }
}

export default {fetch:handle};
