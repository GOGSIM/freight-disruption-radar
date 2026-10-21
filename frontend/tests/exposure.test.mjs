import test from 'node:test';
import assert from 'node:assert/strict';
import {validateExposure,renderExposure} from '../src/features/exposure/exposure.js';
const row={commodity_id:'1',commodity:'Food',total_flows:3,assigned_flows:2,exposed_flows:1,total_tonnage:175,exposed_tonnage:100};
test('rejects impossible totals, nonfinite values and duplicate categories',()=>{
 for(const change of [{exposed_flows:3},{assigned_flows:4},{exposed_tonnage:176},{total_tonnage:NaN},{total_flows:1.1}])
 assert.throws(()=>validateExposure({temporal_overlap:true,commodities:[{...row,...change}]}));
 assert.throws(()=>validateExposure({temporal_overlap:true,commodities:[row,row]}));
 assert.equal(validateExposure({temporal_overlap:true,commodities:[row]}).commodities.length,1);
});
function element(){return {children:[],style:{},append(...items){this.children.push(...items)},replaceChildren(){this.children=[]},setAttribute(){}};}
const doc={createElement:element};
test('shows missing coverage, inserts labels as text and refuses non-overlapping periods',()=>{
 const target=element();renderExposure(doc,target,{temporal_overlap:true,commodities:[{...row,commodity:'<script>alert(1)</script>'}]});
 assert.equal(target.children[0].children[0].textContent,'<script>alert(1)</script>');
 assert.match(target.children[0].children[3].textContent,/Без маршрута: 1/);
 renderExposure(doc,target,{temporal_overlap:false,commodities:[row]});
 assert.match(target.children[0].textContent,/не пересекается/);
 renderExposure(doc,target,{temporal_overlap:true,commodities:[]});
 assert.match(target.children[0].textContent,/нет автомобильных/);
});
