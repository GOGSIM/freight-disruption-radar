import test from "node:test";
import assert from "node:assert/strict";
import {userMessage, capabilityMessage, compatibleAnalyticsLayers} from "../src/app/unified/ui-messages.js";

test("DB analytics has one graph and network gate, accepting canonical number/string release identities", () => {
  const layers = {freight:{type:"FeatureCollection",features:[]}};
  const state = {pack:"dev-mini",view:"analytics",capabilities:{graph:{graph_version:"dev-mini-v1",network_release_id:"17"}},
    analytics:{status:"ready",identity:{pack:"dev-mini"},data:{context:{graph_version:"dev-mini-v1",network_release_id:17},layers}}};
  assert.equal(compatibleAnalyticsLayers(state), layers);
  const changed = structuredClone(state); changed.analytics.data.context.network_release_id = 18;
  assert.equal(compatibleAnalyticsLayers(changed), null, "same graph but a different network release must hide all snapshot layers");
  changed.analytics.data.context.network_release_id = 17; changed.analytics.data.context.graph_version = "other-v1";
  assert.equal(compatibleAnalyticsLayers(changed), null);
  assert.equal(compatibleAnalyticsLayers({...state,view:"route"}), null);
  assert.equal(compatibleAnalyticsLayers({...state,analytics:{...state.analytics,status:"loading"}}), null);
  assert.equal(compatibleAnalyticsLayers({...state,analytics:{...state.analytics,identity:{pack:"eu-nl-de-be-2024"}}}), null);
});

test("independent reference layers need no routing network identity", () => {
  const layers={zones:{features:[]},hazards:{features:[]}};
  assert.equal(compatibleAnalyticsLayers({pack:"eu-nl-de-be-2024",view:"analytics",analytics:{status:"ready",identity:{pack:"eu-nl-de-be-2024"},data:{layers}}}),layers);
});

test("capabilities distinguish unknown, unavailable and unsupported without leaking reason codes", () => {
  assert.equal(capabilityMessage({state:"ready",reasons:[]}),"Готово");
  assert.match(capabilityMessage({state:"unknown",reasons:[{code:"geometry_not_verified",message:"geometry_not_verified"}]}),/^Ещё не проверено\. Геометрия/);
  assert.match(capabilityMessage({state:"unavailable",reasons:[{code:"native_unavailable",message:"native_unavailable"}]}),/^Сейчас недоступно\. Нативный/);
  assert.match(capabilityMessage({state:"unsupported",reasons:[{code:"eu_ml_not_validated",message:"eu_ml_not_validated"}]}),/^Не поддерживается\. Модель/);
  const unknown = capabilityMessage({state:"unknown",reasons:[{code:"private_internal_code",message:"private_internal_code"}]});
  assert.match(unknown,/Ещё не проверено/); assert.doesNotMatch(unknown,/private_internal_code/);
});

test("user validation errors are localized, and raw technical details remain diagnostic only", () => {
  assert.match(userMessage(Error("Unknown or duplicate directed edge ID.")),/направленный переход/);
  assert.match(userMessage("Risk must be finite in [0,1] or inherit; blocked must be boolean."),/от 0 до 1/);
  assert.match(userMessage("Enter a name of 1–80 characters."),/название/);
  assert.match(userMessage("Точка origin: заполните координаты."),/Точка A/);
  assert.doesNotMatch(userMessage("Some secret graph internal ID 111"),/secret|111/);
  assert.match(userMessage("request status: 503"),/HTTP 503/);
});
