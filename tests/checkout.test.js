import {afterEach,test} from "node:test";
import assert from "node:assert/strict";
import {createHmac} from "node:crypto";
import {handle,verifySignature} from "../workers/merch-checkout.js";

const env = {PRINTIFY_TOKEN:"test",PRINTIFY_SHOP_ID:"7",STRIPE_SECRET_KEY:"test",STRIPE_WEBHOOK_SECRET:"example",
  MERCH_US_SHIPPING_CENTS:"899",MERCH_LIVE_FULFILLMENT:"true",PFG_PASSCODE:"a randomly generated long crew password"};
const origin = "https://studio.example";
const productId = "632000000000000000000001";
const startingFetch = globalThis.fetch;
const item = {id:productId,visible:true,external:{id:`linehaul:${productId}`},title:"Crew tee",description:"Shirt",
  tags:["pfg","work-tees"],variants:[{id:1,title:"Black / L",price:2499,is_enabled:true,is_available:true}]};
const post = (path,data,headers={}) => new Request(origin+path,{method:"POST",
  headers:{Origin:origin,"Content-Type":"application/json",...headers},body:JSON.stringify(data)});

afterEach(() => { globalThis.fetch=startingFetch; });

test("checkout checks crew access and uses the approved server-side price",async () => {
  let calls=0;
  globalThis.fetch=async (url, options) => {
    if (url.includes("printify.com")) return Response.json(item);
    calls++;
    const form = options.body;
    assert.equal(form.get("line_items[0][price_data][unit_amount]"),"2499");
    assert.equal(form.get("metadata[product_id]"),productId);
    assert.equal(form.get("shipping_options[0][shipping_rate_data][fixed_amount][amount]"),"899");
    return Response.json({url:"https://checkout.stripe.com/example"});
  };
  const data = {productId,variantId:1,price:1,attempt:crypto.randomUUID()};
  assert.equal((await handle(post("/merch-api/create-checkout",data),env)).status,401);
  const login = await handle(post("/merch-api/unlock",{passcode:env.PFG_PASSCODE}),env);
  const cookie = login.headers.get("Set-Cookie").split(";")[0];
  assert.equal(login.status,200);
  assert.equal((await handle(post("/merch-api/create-checkout",data,{Cookie:cookie}),env)).status,200);
  assert.equal(calls,1);
});

test("checkout rejects drafts, unavailable variants and cross-origin posts",async () => {
  const data = {productId,variantId:1,attempt:crypto.randomUUID()};
  assert.equal((await handle(post("/merch-api/create-checkout",data,{Origin:"https://elsewhere.example"}),env)).status,403);
  globalThis.fetch=async () => Response.json({...item,visible:false,tags:["public"]});
  assert.equal((await handle(post("/merch-api/create-checkout",data),env)).status,404);
  globalThis.fetch=async () => Response.json({...item,tags:["public"],variants:[{...item.variants[0],is_available:false}]});
  assert.equal((await handle(post("/merch-api/create-checkout",data),env)).status,404);
});

function signed(data, milliseconds = Date.now()) {
  const body=JSON.stringify(data);
  const time=Math.floor(milliseconds/1000);
  const sig=createHmac("sha256",env.STRIPE_WEBHOOK_SECRET).update(`${time}.${body}`).digest("hex");
  return {body,signature:`t=${time},v1=${sig}`};
}

test("webhook accepts signed, paid live events and acknowledges a Printify duplicate",async () => {
  const session = {id:"cs_live_123",livemode:true,payment_status:"paid",
    metadata:{merch_pipeline:"linehaul-v1",shop_id:"7",product_id:productId,variant_id:"1"},
    collected_information:{shipping_details:{name:"Example Customer",address:{country:"US",state:"CA",city:"Anderson",line1:"1 Example",postal_code:"96007"}}},
    customer_details:{email:"example@example.com",phone:"5550101"}};
  const event = {type:"checkout.session.completed",data:{object:session}};
  let calls = 0;
  globalThis.fetch=async (_url,options) => {
    const order=JSON.parse(options.body);
    assert.equal(order.external_id,session.id);
    assert.equal(order.send_shipping_notification,true);
    assert.equal(order.address_to.city,"Anderson");
    calls++;
    return calls===1 ? Response.json({id:"one-order"}) : Response.json({order:{id:"one-order",external_id:session.id}},{status:409});
  };
  const deliver = async () => {
    const {body,signature}=signed(event);
    return handle(new Request(origin+"/merch-api/stripe-webhook",{method:"POST",
      headers:{"Stripe-Signature":signature},body}),env);
  };
  assert.equal((await deliver()).status,200);
  assert.equal((await deliver()).status,200);
  session.livemode=false;
  assert.deepEqual(await (await deliver()).json(),{received:true,fulfilled:false});
  session.livemode=true;
  session.payment_status="unpaid";
  assert.equal((await deliver()).status,200);
  assert.equal(calls,2);
});

test("webhook rejects tampering and expired signatures",async () => {
  const {body,signature}=signed({type:"test"});
  assert.equal(await verifySignature(body,signature,env.STRIPE_WEBHOOK_SECRET),true);
  assert.equal(await verifySignature(body+" ",signature,env.STRIPE_WEBHOOK_SECRET),false);
  assert.equal(await verifySignature(body,signature,env.STRIPE_WEBHOOK_SECRET,Date.now()+360000),false);
});

test("public directory cannot leak the crew catalog by calling the catalog endpoint",async () => {
  globalThis.fetch=async () => { throw new Error("Must authenticate before reading catalog"); };
  const resp=await handle(new Request(origin+"/merch-api/catalog"),env);
  assert.equal(resp.status,401);
});
