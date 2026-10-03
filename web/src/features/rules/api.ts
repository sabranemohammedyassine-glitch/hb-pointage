/** Typed calls to the rule-set API (DE-API-04). */
import { api, unwrap, type Schemas } from "../../api/client";
import { clean, type PageQuery } from "../org/api";

export type RuleSet = Schemas["RuleSetOut"];
export type RuleSetUpdate = Schemas["RuleSetUpdate"];
export type Category = Schemas["CategoryIn"];

export const keys = { ruleSets: ["rule-sets"] as const };

export const listRuleSets = (q: PageQuery & { current?: boolean; company_id?: number }) =>
  unwrap(api.GET("/api/v1/rule-sets", { params: { query: clean(q) } }));
export const createRuleSet = (body: Schemas["RuleSetCreate"]) =>
  unwrap(api.POST("/api/v1/rule-sets", { body }));
/** Stores the change as the next version (never in place). */
export const updateRuleSet = (id: number, body: RuleSetUpdate) =>
  unwrap(
    api.PATCH("/api/v1/rule-sets/{rule_set_id}", { params: { path: { rule_set_id: id } }, body }),
  );
