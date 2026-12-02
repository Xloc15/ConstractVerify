import {describe,it,expect} from "vitest";
import {changedEdits} from "../src/components/confirm/confirmationState";
import type {Edits} from "../src/api/intake";
const base:Edits={extraction_id:"x",confirmed_fields:["fields.principal_stated","fields.amount_received","money_items[m1]"],field_overrides:{},confirmed_derived:[],acknowledged_warnings:[]};
describe("confirmation state",()=>{
 it("retains unrelated confirmations",()=>{const next=changedEdits(base,{...base,field_overrides:{"fields.amount_received":8}});expect(next.confirmed_fields).toEqual(["fields.principal_stated","money_items[m1]"]);});
 it("retains confirmations when lender changes",()=>{expect(changedEdits(base,{...base,lender_kind:"pawn_shop"}).confirmed_fields).toEqual(base.confirmed_fields);});
 it("invalidates only the edited fee",()=>{expect(changedEdits(base,{...base,money_item_decisions:[{id:"m1",amount:10}]}).confirmed_fields).toEqual(["fields.principal_stated","fields.amount_received"]);});
});

it("rechecks derived amounts when an unaccounted decision changes, retaining core acknowledgements",()=>{
 const prior={...base,confirmed_derived:["fields.amount_received"],acknowledged_warnings:["warning"]};
 const next=changedEdits(prior,{...prior,unaccounted_decisions:[{id:"u",action:"ignore",reason:"zero"}]});
 expect(next.confirmed_fields).toEqual(base.confirmed_fields);
 expect(next.confirmed_derived).toEqual([]);expect(next.acknowledged_warnings).toEqual([]);
});
