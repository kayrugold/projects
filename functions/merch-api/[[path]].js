import {handle} from "../../workers/merch-checkout.js";

export function onRequest({request,env}) {
  return handle(request,env);
}
