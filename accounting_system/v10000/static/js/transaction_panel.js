let data_type="",data_journal="",data_mode="",data_status="",data_item="",data_new="",data_page="",data_import="",data_entries="",rowCounter=0,isRestoring=false,init_=false;
let data_mode_budget="",rowCounter_budget=0,isRestoring_budget=false;
let data_mode_attachment="",data_view_attachment="",rowCounter_attachment=0,isRestoring_attachment=false;
let pageLoaded=false,budgetPageLoaded=false,attachmentPageLoaded=false,summaryTimer=null,importData={},restoreAccountData={};
let eventsLoaded=false;
let previousCash="";

const attachmentDB="attachment_db",attachmentStore="files";
const moneyFormat=new Intl.NumberFormat("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});

function scheduleSummary(){
  clearTimeout(summaryTimer);
  summaryTimer=setTimeout(calculate_summary,50);
}


const tsOptionsCache=new Map();
const accountExtrasCache=new Map();

function getTSOptions(templateId){
  if(tsOptionsCache.has(templateId))
    return tsOptionsCache.get(templateId);

  const template=document.getElementById(templateId);
  if(!template)return [];

  const options=[...(template.content||template).querySelectorAll("option")]
    .map(o=>({
      value:o.value,
      text:o.textContent.trim()
    }));

  tsOptionsCache.set(templateId,options);
  return options;
}

function initRowTS(row){
  if(!row)return;

  row.querySelectorAll("select").forEach(el=>{
    if(el.tomselect)return;

    const extra=el.classList.contains("extra-input");

    initTS(el,extra?{
      create:el.name==="tax_subsidiary_name",
      plugins:["remove_button"],
      onOptionAdd:(v,d)=>storeTomOption(data_type,el,v,d.text)
    }:{});
  });
}

function selectValue(el){
  return el?.tomselect?el.tomselect.getValue():(el?.value||"");
}

function selectText(el){
  if(!el)return "";
  if(el.tomselect){
    const v=el.tomselect.getValue();
    return el.tomselect.options[v]?.text?.trim()||"";
  }
  return el.selectedOptions?.[0]?.text?.trim()||"";
}

function getOrder(key){
  try{
    const x=JSON.parse(sessionStorage.getItem(key)||"[]");
    return Array.isArray(x)?x:[];
  }catch{
    return [];
  }
}

function setOrder(key,ids){
  sessionStorage.setItem(key,JSON.stringify(ids));
}

function addOrder(key,id,index=-1){
  const ids=getOrder(key);
  if(ids.includes(id))return;
  if(index<0||index>=ids.length)ids.push(id);
  else ids.splice(index,0,id);
  setOrder(key,ids);
}

function removeOrder(key,id){
  const ids=getOrder(key);
  const i=ids.indexOf(id);
  if(i>=0){
    ids.splice(i,1);
    setOrder(key,ids);
  }
}

function readRows(base,entryPrefix){
  const raw=getOrder(`${base}_entries`);
  if(!raw.length)return [];

  if(typeof raw[0]==="string"){
    return raw.map(id=>{
      try{
        return JSON.parse(sessionStorage.getItem(`${entryPrefix}${id}`)||"null");
      }catch{
        return null;
      }
    }).filter(Boolean);
  }

  const ids=[];
  raw.forEach(row=>{
    if(!row?.id)return;
    ids.push(row.id);
    sessionStorage.setItem(`${entryPrefix}${row.id}`,JSON.stringify(row));
  });
  setOrder(`${base}_entries`,ids);
  return raw;
}

function clearStoredRows(prefix,orderKey){
  Object.keys(sessionStorage)
    .filter(k=>k.startsWith(prefix))
    .forEach(k=>sessionStorage.removeItem(k));
  sessionStorage.removeItem(orderKey);
}

function load_page(){
  if(pageLoaded)return;
  pageLoaded=true;

  const addDepositBtn=document.getElementById("addDepositBtn");
  const addCollectionBtn=document.getElementById("addCollectionBtn");
  const addBtn=document.getElementById("addEntryBtn");
  const tableBody=document.getElementById("entries_table_body");

  
  document.addEventListener("click",e=>{
    const t=e.target;
    if (t.id == "addDepositBtn") {
      const r=addRem("dep","");
      if(r){
        document.getElementById("entries_table_body").appendChild(r);
        addOrder(`${data_type}_entries`,r.id);
        focusFirstInput(r);
        scheduleSummary();
      }
    }
    if (t.id == "addCollectionBtn") {
      const r=addRem("col","");
      if(r){
        document.getElementById("entries_table_body").appendChild(r);
        addOrder(`${data_type}_entries`,r.id);
        scheduleSummary();
      }
    }
    if (t.id == "addEntryBtn") {
      if(data_journal!=="collection"){
        const r=addRow("","");
        if(r){
          document.getElementById("entries_table_body").appendChild(r);
          addOrder(`${data_type}_entries`,r.id);
          focusFirstInput(r);
          scheduleSummary();
        }
      }
    }
    if (t.id == "addMultipleEntryBtn") {
      addImport(t);
    }
    if (t.id == "removeEntryBtn") {
      clearRows();
    }
  });

  if(!eventsLoaded){
    eventsLoaded=true;

    document.addEventListener("input",e=>{
      const t=e.target;

      if(t.name==="debit"||t.name==="credit"){
        let v=t.value;

        if(v.startsWith("=")){
          try{
            Function(`"use strict";return (${v.slice(1)})`)();
            clearInvalid(t);
          }catch{
            markInvalid(t);
          }
        }else{
          if(!/^\d*\.?\d{0,2}$/.test(v))t.value=v.slice(0,-1);
          if(v.startsWith("-"))t.value=v.replace("-","");
        }

        const row=t.closest(".entry-row");
        if(row)storeRow(row);
        scheduleSummary();
        return;
      }

      if(t.name==="amount"){
        const row=t.closest(".budget-row");
        if(!row)return;

        let v=t.value;

        if(v.startsWith("=")){
          try{
            Function(`"use strict";return (${v.slice(1)})`)();
            clearInvalid(t);
          }catch{
            markInvalid(t);
          }
        }else{
          if(!/^\d*\.?\d{0,2}$/.test(v))t.value=v.slice(0,-1);
          if(v.startsWith("-"))t.value=v.replace("-","");
        }

        storeBudgetRow(row);
      }

      if(t.closest("form")&&!t.closest("#budgetEntryList")&&!t.closest(".entry-row")&&!t.closest(".budget-row")){
        storeForm(t);
      }
    });

    document.addEventListener("focusin",e=>{
      const t=e.target;

      if(t.name==="debit"||t.name==="credit"||t.name==="amount"){
        if(t.dataset.formula)t.value=t.dataset.formula;
        else if(t.dataset.amount){
          t.value=t.dataset.amount.endsWith(".00")
            ?t.dataset.amount.slice(0,-3)
            :t.dataset.amount;
        }
      }
    });

    document.addEventListener("focusout",e=>{
      const t=e.target;

      if(t.name==="debit"||t.name==="credit"){
        normalizeAmount(t);
        const row=t.closest(".entry-row");
        if(row)storeRow(row);
        scheduleSummary();
        return;
      }

      if(t.name==="amount"){
        normalizeAmount(t);
        const row=t.closest(".budget-row");
        if(row)storeBudgetRow(row);
      }
    });

    document.addEventListener("change",e=>{
      const t=e.target;

      const row=t.closest(".entry-row");
      if(row){
        if(t.name==="account"&&!isRestoring)loadAccountExtras(row,t,false);
        storeRow(row);
        scheduleSummary();
        return;
      }

      const budgetRow=t.closest(".budget-row");
      if(budgetRow){
        storeBudgetRow(budgetRow);
        return;
      }

      const attachmentRow=t.closest(".attachment-row");
      if(attachmentRow){
        if(t.matches(".attachment-file"))handleAttachmentFile(attachmentRow);
        else storeAttachmentRow(attachmentRow);
        return;
      }

      if(t.closest("form")&&!t.closest("#budgetEntryList"))storeForm(t);

      if(t.id==="cash"){
        const currentCash=(t.tomselect?.getValue() ?? t.value)==="true";
        if(previousCash!==currentCash)restoreRows();
        previousCash=currentCash;
      }
    });

    document.addEventListener("click",e=>{
      const target=e.target;

      const remove=target.closest(".entry-row .less");
      if(remove){
        removeEntryClick(remove);
        return;
      }

      const copy=target.closest(".entry-row .copy");
      if(copy){
        const row=copy.closest(".entry-row");
        if(row)copyEntryRow(row);
        return;
      }

      const budgetRemove=target.closest(".budget-row .less");
      if(budgetRemove){
        const row=budgetRemove.closest(".budget-row");
        if(row){
          if([...row.querySelectorAll("input,select")].some(x=>selectValue(x).trim())&&!confirm("Are you sure you want to remove the row?"))return;
          deleteBudgetRow(row);
          row.querySelectorAll("select").forEach(x=>x.tomselect?.destroy());
          row.remove();
          sessionStorage.setItem("rowCounter_budget",rowCounter_budget);
        }
        return;
      }

      const attachmentRemove=target.closest(".attachment-row .less");
      if(attachmentRemove){
        const row=attachmentRemove.closest(".attachment-row");
        if(row){
          if([...row.querySelectorAll("input,select")].some(x=>selectValue(x).trim())&&!confirm("Are you sure you want to remove the row?"))return;
          deleteAttachmentRow(row);
          row.querySelectorAll("select").forEach(x=>x.tomselect?.destroy());
          row.remove();
          sessionStorage.setItem("rowCounter_attachment",rowCounter_attachment);
        }
        return;
      }

      const fileBtn=target.closest(".attachment-file-btn");
      if(fileBtn){
        fileBtn.nextElementSibling?.click();
        return;
      }

      const viewBtn=target.closest(".attachment-view-btn");
      if(viewBtn&&!viewBtn.disabled){
        const row=viewBtn.closest(".attachment-row");
        if(row)openAttachment(row);
      }
    });
    
  }
}

function normalizeAmount(t){
  let v=t.value.trim();

  if(!v){
    t.dataset.formula="";
    t.dataset.amount="";
    t.value="";
    clearInvalid(t);
  }else if(v.startsWith("=")){
    try{
      const result=Function(`"use strict";return (${v.slice(1)})`)();
      if(isNaN(result))throw 0;
      t.dataset.formula=v;
      t.dataset.amount=parseFloat(result).toFixed(2);
      t.value=t.dataset.amount;
      clearInvalid(t);
    }catch{
      t.dataset.formula=v;
      t.dataset.amount="";
      t.value=v;
      markInvalid(t);
    }
  }else{
    const valid=/^\d+(\.\d{1,2})?$/.test(v)&&parseFloat(v)>=0;

    if(!valid){
      t.dataset.formula=v;
      t.dataset.amount="";
      markInvalid(t);
      t.value=v;
    }else{
      t.dataset.formula="";
      t.dataset.amount=parseFloat(v).toFixed(2);
      t.value=t.dataset.amount;
      clearInvalid(t);
    }
  }
}

function removeEntryClick(remove){
  const row=remove.closest(".entry-row");
  const body=document.getElementById("entries_table_body");
  if(!row)return;

  if(row.dataset.rem==="col"||row.dataset.rem==="dep"){
    const remId=row.id;
    const children=[...body.querySelectorAll(`tr.entry-row[data-id="${remId}"]`)];
    const hasValue=[row,...children].some(r=>
      [...r.querySelectorAll("input,select")].some(el=>selectValue(el).trim())
    );

    if(hasValue&&!confirm("Are you sure you want to remove the collection/deposit row and all its entries?"))return;

    children.forEach(r=>{
      deleteRow(r);
      r.querySelectorAll("select").forEach(x=>x.tomselect?.destroy());
      r.remove();
    });

    deleteRow(row);
    row.querySelectorAll("select").forEach(x=>x.tomselect?.destroy());
    row.remove();
  }else{
    if([...row.querySelectorAll("input,select")].some(x=>selectValue(x).trim())&&!confirm("Are you sure you want to remove the row?"))return;

    deleteRow(row);
    row.querySelectorAll("select").forEach(x=>x.tomselect?.destroy());
    row.remove();
  }

  sessionStorage.setItem("rowCounter",rowCounter);
  scheduleSummary();
}

function focusFirstInput(row){
  row.querySelector("select[name='special']")?.focus();
}

function addRem(rem_type,rem_old_id){
  if(rem_type!=="col"&&rem_type!=="dep")return null;

  const rem_id=rem_old_id||generateRemID(rem_type);
  const newRem=document.createElement("tr");

  newRem.className="entry-row";
  newRem.id=rem_id;
  newRem.dataset.rem=rem_type;
  newRem.dataset.id=rem_id;

  const label=rem_type==="col"?"Collections":"Deposits";
  const template=rem_type==="col"?"cash_template":"dep_template";
  const name=rem_type==="col"?"Collector":"Depositor";
  const color=rem_type==="col"?"warning":"info";
  const disabled=data_mode==="view"?"disabled":"";

  newRem.innerHTML=`
    <td><button type="button" class="btn btn-outline-${color} btn-sm w-100 px-1 py-0" onclick="addRemRow(event,'${rem_type}','${rem_id}')"><i class="fas fa-plus-square"></i> ${label}</button></td>
    <td><select name="account" ${disabled} required>${document.getElementById(template).innerHTML}</select></td>
    <td><input type="text" class="form-control form-control-sm" name="rem_number" ${disabled} placeholder="Remittance Number"></td>
    <td><input type="text" class="form-control form-control-sm" name="rem_name" ${disabled} placeholder="${name}"></td>
    <td colspan=2 class="text-center">
      ${data_mode!=="view"?`
        <button type="button" class="btn btn-danger btn-sm add-rem-btn less me-1" style="width:20px;height:20px;padding:0;font-size:0.6rem;"><i class="fas fa-minus-square"></i></button>
        <button type="button" class="btn btn-outline-secondary btn-sm add-entry-btn me-1" style="width:20px;height:20px;padding:0;font-size:0.6rem;" data-type="entry" data-import="${data_entries}" data-url="${data_import}" data-rem="${rem_id}" onclick="addImport(this)"><i class="fas fa-upload"></i></button>
        `:""}
    </td>`;

  initTS(newRem.querySelector('[name="account"]'),{},rem_type);
  return newRem;
}

function addRemRow(e,type,id){
  const rows=document.querySelectorAll(`tr.entry-row[data-id="${id}"]`);
  if(!rows.length)return;

  const r=addRow(type,id);
  if(r){
    rows[rows.length-1].after(r);
    addOrder(`${data_type}_entries`,r.id,getOrder(`${data_type}_entries`).indexOf(rows[rows.length-1].id)+1);
    scheduleSummary();
  }
}

function addRow(type="",data_id="",row_id=null){
  const newRow=document.createElement("tr");

  newRow.className="entry-row";
  newRow.id=row_id||generateRowId();
  newRow.dataset.type=type;
  newRow.dataset.id=data_id;

  const disabled=data_mode==="view"?"disabled":"";

  newRow.innerHTML=`
    <td><select name="special" ${disabled} required>${document.getElementById("special_template").innerHTML}</select></td>
    <td><select name="account" ${disabled} required>${document.getElementById("account_template").innerHTML}</select></td>
    <td><input name="debit" type="text" class="form-control form-control-sm text-end" step="0.01" min="0" ${disabled} placeholder="Debit"></td>
    <td><input name="credit" type="text" class="form-control form-control-sm text-end" step="0.01" min="0" ${disabled} placeholder="Credit"></td>
    <td class="text-center">${data_mode!=="view"?`<button type="button" class="btn btn-outline-danger btn-sm add-entry-btn less px-1 py-0"><i class="fas fa-trash"></i></button>`:""}</td>
    <td class="text-center">${data_mode!=="view"?`<button type="button" data-type="${type}" data-id="${data_id}" class="btn btn-outline-secondary btn-sm add-entry-btn copy px-1 py-0"><i class="fas fa-copy"></i></button>`:""}</td>`;

  initTS(newRow.querySelector('[name="special"]'));
  initTS(newRow.querySelector('[name="account"]'));

  return newRow;
}

async function copyEntryRow(newRow){
  const specialValue=selectValue(newRow.querySelector('[name="special"]'));
  const accountValue=selectValue(newRow.querySelector('[name="account"]'));

  const r=addRow(newRow.dataset.type,newRow.dataset.id);
  if(!r)return;

  const body=document.getElementById("entries_table_body");

  if(newRow.dataset.type==="dep"||newRow.dataset.type==="col"){
    const rows=document.querySelectorAll(`tr.entry-row[data-id="${newRow.dataset.id}"]`);
    if(rows.length)rows[rows.length-1].after(r);
    else body.appendChild(r);
  }else body.appendChild(r);

  const ids=getOrder(`${data_type}_entries`);
  const i=ids.indexOf(newRow.id);
  addOrder(`${data_type}_entries`,r.id,i<0?-1:i+1);

  if(specialValue)r.querySelector('[name="special"]')?.tomselect?.setValue(specialValue,true);

  if(accountValue){
    const account=r.querySelector('[name="account"]');
    account.tomselect.setValue(accountValue,true);
    await loadAccountExtras(r,account,true);
  }

  scheduleSummary();
}

async function importEntryRow(rows){
  
  if(data_mode==="view"||!rows)return;

  const tableBody=document.getElementById("entries_table_body");
  if (!tableBody) return;


  const saveBtn=document.getElementById("saveTransactionBtn")
  if (saveBtn) saveBtn.disabled=true;
  
  importData=await loadRestoreAccountData(rows);

  for(const data of rows) {
    const frag=document.createDocumentFragment();
    if (!data.rem) {
      const r=addRow("","");
      await restoreRowData(r,data,true);
      frag.appendChild(r);
    } else {
      const rem = document.getElementById(data.rem);
      if (!rem) return;
      const r = addRow(rem.dataset.rem,rem.id);
      await restoreRowData(r,data,true);
      frag.appendChild(r);
    }
    tableBody.appendChild(frag);
  }
  if (saveBtn) saveBtn.disabled=false;

  scheduleSummary();
}

function clearAccountExtrasCache(){
  accountExtrasCache.clear();
}

async function loadAccountExtras(row,select,restoring=false){
  if(isRestoring&&!restoring)return;

  const ts=select.tomselect;
  const value=ts?.getValue();
  const option=ts?.options[value];
  const cell=row.querySelector("td:nth-child(2)");

  if(!cell)return;

  cell.classList.add("account-cell");

  cell.querySelectorAll(".extra-input").forEach(el=>{
    el.tomselect?.destroy();
    el.remove();
  });

  if(!option)return;

  const tbBody=document.getElementById("entries_table_body");
  if(!tbBody?.dataset.url)return;

  const cash=(document.getElementById("cash")?.tomselect?.getValue() ?? document.getElementById("cash")?.value)==="true";
  const cacheKey=`${option.value}|${data_mode}|${data_status}|${cash}`;

  let html=accountExtrasCache.get(cacheKey);

  try{
    if(!html){
      const url=new URL(tbBody.dataset.url,window.location.origin);

      const params={
        token:option.value,
        mode:data_mode,
        status:data_status,
        cash
      };

      Object.entries(params).forEach(([k,v])=>{
        if(v!==undefined&&v!==null&&v!=="")url.searchParams.set(k,v);
      });

      const response=await fetch(url);
      if(!response.ok)return;

      html=await response.text();
      accountExtrasCache.set(cacheKey,html);
    }

    const doc=new DOMParser().parseFromString(html,"text/html");

    const templates=[
      "bank_template","tax_template","tax_name_template","prior_template",
      "jev_template","control_template","control_name_template",
      "control_type_template","control_quantity_template","control_life_template",
      "control_particulars_template","cashflow_template"
    ];

    const frag=document.createDocumentFragment();

    templates.forEach(id=>{
      const el=doc.getElementById(id);
      if(el)frag.appendChild(el.cloneNode(true));
    });

    cell.appendChild(frag);

    const saved=JSON.parse(sessionStorage.getItem(`${data_type}_tom`)||"[]");

    cell.querySelectorAll("select.extra-input:not(.extra-2)").forEach(sel=>{
      const ts=initTS(sel,{
        create:sel.name==="tax_subsidiary_name",
        plugins:["remove_button"],
        onOptionAdd:(v,d)=>storeTomOption(data_type,sel,v,d.text)
      });

      if(sel.name==="tax_subsidiary_name"){
        saved.forEach(x=>{
          if(!ts.options[x.value])ts.addOption({value:x.value,text:x.text});
        });
      }
    });
  }catch(err){
    console.error("Error:",err);
  }
}

function deleteRow(row){
  sessionStorage.removeItem(`${data_type}_entry_${row.id}`);
  removeOrder(`${data_type}_entries`,row.id);
}

function storeRow(row){
  if(isRestoring||!row?.id)return;

  const special=row.querySelector('[name="special"]');
  const account=row.querySelector('[name="account"]');
  const debit=row.querySelector('[name="debit"]');
  const credit=row.querySelector('[name="credit"]');
  const rem_name=row.querySelector('[name="rem_name"]');
  const rem_number=row.querySelector('[name="rem_number"]');

  const accountTS=account?.tomselect;

  const rowData={
    id:row.id,
    special:selectValue(special),
    account:selectValue(account),
    account_type:accountTS?.input?.dataset.account_type||"",
    debitAmount:debit?.dataset.amount||"",
    debitFormula:debit?.dataset.formula||"",
    creditAmount:credit?.dataset.amount||"",
    creditFormula:credit?.dataset.formula||"",
    isRem:row.dataset.rem==="col"||row.dataset.rem==="dep",
    rem_id:row.dataset.id||"",
    rem_rem:row.dataset.rem||"",
    rem_type:row.dataset.type||"",
    rem_name:rem_name?.value||"",
    rem_number:rem_number?.value||""
  };

  row.querySelectorAll(".extra-input").forEach(el=>{
    if(el.name)rowData[el.name]=selectValue(el);
  });

  sessionStorage.setItem(
    `${data_type}_entry_${row.id}`,
    JSON.stringify(rowData)
  );

  if(!getOrder(`${data_type}_entries`).includes(row.id)){
    addOrder(`${data_type}_entries`,row.id);
  }
}

function storeTomOption(type,select,value,text){
  if(!value||!text)return;

  const key=`${type}_tom`;

  let items;

  try{
    items=JSON.parse(sessionStorage.getItem(key)||"[]");
  }catch{
    items=[];
  }

  if(!items.some(x=>x.value===value)){
    items.push({value,text});
    sessionStorage.setItem(key,JSON.stringify(items));
  }
}

async function restoreForm(){
  ["fund","book","transaction","name","office","accounts","cash"].forEach(reinitTomSelect);
  if (data_mode === "view") {return;}
  document.querySelectorAll("form input,form select,form textarea").forEach(el=>{
    const saved=sessionStorage.getItem(`${data_type}_form_${el.id}`);
    if(saved===null)return;

    if(el.tomselect)el.tomselect.setValue(saved,true);
    else el.value=saved;
  });

  previousCash=(document.querySelector("#cash")?.tomselect?.getValue() ?? document.querySelector("#cash")?.value)==="true";
  const book=document.getElementById("book");
  if(book)onChangeToolTip(book);
}

function reinitTomSelect(id){
  const el=document.getElementById(id);
  if(el&&!el.tomselect)initTS(el,{create:id==="name",});
}

function storeForm(el){
  sessionStorage.setItem(
    `${data_type}_form_${el.id}`,
    el.type==="checkbox"?(el.checked?"1":"0"):(el.value||"")
  );
}

async function loadRestoreAccountData(rows,data=null){
  if (data) {
    return data;
  }
  const tokens=[...new Set(rows.map(x=>x.account).filter(Boolean))];
  if(!tokens.length)return {};

  const tbBody=document.getElementById("entries_table_body");
  if(!tbBody?.dataset.url_multi)return {};

  const url=new URL(tbBody.dataset.url_multi,window.location.origin);
  const cash=(document.getElementById("cash")?.tomselect?.getValue() ?? document.getElementById("cash")?.value)==="true";

  try{
    const r=await fetch(url,{
      method:"POST",
      headers:{
        "Content-Type":"application/json",
        "X-CSRFToken":getCookie("csrftoken")
      },
      body:JSON.stringify({
        tokens,
        mode:data_mode,
        status:data_status,
        cash:cash
      })
    });

    if(!r.ok)throw Error(`HTTP ${r.status}`);
    return await r.json();
  }catch(err){
    console.error("Error loading account restore data:",err);
    return {};
  }
}

async function restoreRows(data=null){
  if (data_mode === "view") {return;}

  init_=true;

  const tableBody=document.getElementById("entries_table_body");
  if (!tableBody) {
    init_=false;
    isRestoring=false;
    tableBody.dataset.loading = false;
    return;
  }

  const rows=readRows(data_type,`${data_type}_entry_`);

  if(!rows.length){
    init_=false;
    isRestoring=false;
    tableBody.innerHTML="";
    tableBody.dataset.loading = false;
    return;
  }

  rows.sort((a,b)=>{
    const ar=a.id?.startsWith("row_");
    const br=b.id?.startsWith("row_");

    if(ar&&!br)return 1;
    if(!ar&&br)return -1;
    if(ar&&br)return a.id.localeCompare(b.id);

    return 0;
  });

  isRestoring=true;
  tableBody.innerHTML=`<tr><td colspan="6" style="text-align:center;">${loadingHtml(true)}</td></tr>`;
  tableBody.dataset.loading = true;

  try{
    restoreAccountData=await loadRestoreAccountData(rows,data);

    const remMap={},grouped={},standalone=[];

    const frag=document.createDocumentFragment();

    rows.forEach(data=>{
      if(data.rem_id&&!(data.rem_rem==="col"||data.rem_rem==="dep"))(grouped[data.rem_id]??=[]).push(data);
    });

    for(const data of rows){
      if(data.rem_rem==="col"||data.rem_rem==="dep"){
        const r=addRem(data.rem_rem,data.id);
        if(!r)continue;

        r.querySelector('[name="rem_name"]').value=data.rem_name||"";
        r.querySelector('[name="rem_number"]').value=data.rem_number||"";

        frag.appendChild(r);
        await restoreRowData(r,data);

        for(const child of grouped[data.id]||[]){
          const r=addRow(child.rem_type,data.id,child.id);
          r.dataset.id=data.id;
          r.dataset.type=child.rem_type;

          frag.appendChild(r);
          await restoreRowData(r,child);
        }
      }else if(!data.rem_id){
        const r=addRow("","",data.id);

        frag.appendChild(r);
        await restoreRowData(r,data);
      }
    }

    tableBody.replaceChildren(frag);

    isRestoring=false;
    init_=false;
    calculate_summary();
    tableBody.dataset.loading = false;
  }catch(err){
    console.error("Error restoring rows:",err);
    isRestoring=false;
    init_=false;
    tableBody.innerHTML="";
    tableBody.dataset.loading = false;
  }
}

async function restoreRowData(row,data,ei=false){
  const special=row.querySelector('[name="special"]');
  const account=row.querySelector('[name="account"]');

  if(data.special)special?.tomselect?.setValue(data.special,true);

  if(data.account&&account?.tomselect){
    account.tomselect.setValue(data.account,true);
    if (ei) {
      await restoreAccountExtras(row,importData[data.account]);
    } else {
      await restoreAccountExtras(row,restoreAccountData[data.account]);
    }

  }

  row.querySelectorAll(".extra-input").forEach(el=>{
    const value=data[el.name];

    if(value!==undefined&&value!==null&&value!==""){
      if(el.tomselect)el.tomselect.setValue(value,true);
      else el.value=value;
    }
  });

  const debit=row.querySelector('[name="debit"]');
  const credit=row.querySelector('[name="credit"]');

  if(debit){
    debit.dataset.formula=data.debitFormula||"";
    debit.dataset.amount=data.debitAmount||"";
    debit.value=debit.dataset.amount||debit.dataset.formula||"";
  }

  if(credit){
    credit.dataset.formula=data.creditFormula||"";
    credit.dataset.amount=data.creditAmount||"";
    credit.value=credit.dataset.amount||credit.dataset.formula||"";
  }

  if(ei)storeRow(row);
}

async function restoreAccountExtras(row,html){
  if(!html)return;

  const cell=row.querySelector("td:nth-child(2)");
  if(!cell)return;

  cell.classList.add("account-cell");

  cell.querySelectorAll(".extra-input").forEach(el=>{
    el.tomselect?.destroy();
    el.remove();
  });

  const doc=new DOMParser().parseFromString(html,"text/html");

  const templates=[
    "bank_template","tax_template","tax_name_template","prior_template",
    "jev_template","control_template","control_name_template",
    "control_type_template","control_quantity_template","control_life_template",
    "control_particulars_template","cashflow_template"
  ];

  const frag=document.createDocumentFragment();

  templates.forEach(id=>{
    const el=doc.getElementById(id);
    if(el)frag.appendChild(el.cloneNode(true));
  });

  cell.appendChild(frag);

  const saved=JSON.parse(sessionStorage.getItem(`${data_type}_tom`)||"[]");

  cell.querySelectorAll("select.extra-input:not(.extra-2)").forEach(sel=>{
    const ts=initTS(sel,{
      create:sel.name==="tax_subsidiary_name",
      plugins:["remove_button"],
      onOptionAdd:(v,d)=>storeTomOption(data_type,sel,v,d.text)
    });

    if(sel.name==="tax_subsidiary_name"){
      saved.forEach(x=>{
        if(!ts.options[x.value])ts.addOption({value:x.value,text:x.text});
      });
    }
  });
}

function calculate_summary(){
  const rows=document.querySelectorAll("#entries_table_body tr.entry-row");
  const summary={};

  rows.forEach(row=>{
    if(row.dataset.rem==="col"||row.dataset.rem==="dep")return;

    const special=row.querySelector('[name="special"]');
    const account=row.querySelector('[name="account"]');
    const debit=row.querySelector('[name="debit"]');
    const credit=row.querySelector('[name="credit"]');

    const specialLabel=selectText(special);
    let accountLabel=selectText(account);

    const main=row.querySelector('[name="bank_name"],[name="tax_name"]');

    if(main){
      const label=selectText(main)||main.value.trim();
      if(label)accountLabel=`${accountLabel} (${label})`;
    }

    const d=parseFloat(getLiveAmount(debit))||0;
    const c=parseFloat(getLiveAmount(credit))||0;

    if(!specialLabel||!accountLabel)return;

    const key=`${specialLabel}||${accountLabel}`;

    summary[key]??={
      special:specialLabel,
      account:accountLabel,
      debit:0,
      credit:0
    };

    summary[key].debit+=d;
    summary[key].credit+=c;
  });

  if(data_journal==="collection"){
    const remTotals={};

    rows.forEach(row=>{
      const remId=row.dataset.id;
      if(!remId)return;

      const specialLabel=selectText(row.querySelector('[name="special"]'));
      if(!specialLabel)return;

      const key=`${remId}||${specialLabel}`;

      remTotals[key]??={
        remId,
        special:specialLabel,
        debit:0,
        credit:0
      };

      remTotals[key].debit+=parseFloat(getLiveAmount(row.querySelector('[name="debit"]')))||0;
      remTotals[key].credit+=parseFloat(getLiveAmount(row.querySelector('[name="credit"]')))||0;
    });

    Object.values(remTotals).forEach(g=>{
      const remRow=document.getElementById(g.remId);
      if(!remRow)return;

      let accountLabel=selectText(remRow.querySelector('[name="account"]'));

      const main=remRow.querySelector('[name="bank_name"],[name="tax_name"]');

      if(main){
        const label=selectText(main)||main.value.trim();
        if(label)accountLabel=`${accountLabel} (${label})`;
      }

      if(!g.special||!accountLabel)return;

      const key=`${g.special}||${accountLabel}`;

      summary[key]??={
        special:g.special,
        account:accountLabel,
        debit:0,
        credit:0
      };

      const net=g.credit-g.debit;

      if(net>=0)summary[key].debit+=net;
      else summary[key].credit+=Math.abs(net);
    });
  }

  const summaryBody=document.getElementById("accounts_table_body");
  if(!summaryBody)return;

  const sorted=Object.values(summary).sort(
    (a,b)=>a.special.localeCompare(b.special)||a.account.localeCompare(b.account)
  );

  let totalDebit=0,totalCredit=0;
  const frag=document.createDocumentFragment();

  sorted.forEach(item=>{
    let d=item.debit,c=item.credit;

    if(d<0){
      c+=Math.abs(d);
      d=0;
    }

    if(c<0){
      d+=Math.abs(c);
      c=0;
    }

    const tr=document.createElement("tr");

    tr.innerHTML=`
      <td>${item.special||"No Special"}</td>
      <td>${item.account||"No Account"}</td>
      <td style="text-align:right;">${d===0?"-":moneyFormat.format(d)}</td>
      <td style="text-align:right;">${c===0?"-":moneyFormat.format(c)}</td>`;

    frag.appendChild(tr);

    totalDebit+=d;
    totalCredit+=c;
  });

  const balanced=totalDebit.toFixed(2)===totalCredit.toFixed(2);
  const tr=document.createElement("tr");

  tr.innerHTML=`
    <td></td>
    <td><strong>Total${balanced?"":" (Not Balanced)"}</strong></td>
    <td style="text-align:right;"><strong>${moneyFormat.format(totalDebit)}</strong></td>
    <td style="text-align:right;"><strong>${moneyFormat.format(totalCredit)}</strong></td>`;

  frag.appendChild(tr);
  summaryBody.replaceChildren(frag);
}

function modifyTransaction(e){
  if(!e)return;

  const url=new URL(e.dataset.url,window.location.origin);
  fetch(url,{headers:{"x-requested-with":"XMLHttpRequest"}})
    .then(r=>{
      if(!r.ok)throw Error("Permission denied");
      return r.json();
    })
    .then(data=>{
      document.getElementById("journalBodyInfo").innerHTML=data.html_journal;
      document.getElementById("journalBodyEntry").innerHTML=data.html_entry;
      initTransactionModal();
      initBudgetModal();
      initAttachmentModal();
    })
    .catch(console.error);
}

const formFieldNames={
  fund:"Fund",
  date:"Date",
  jev:"Journal Entry Number",
  book:"Book Type",
  cash:"Cash Flow Type",
  obr:"Obligation Request Number / Trust Utilization Number"
};

async function saveTransaction(e){
  if(!e)return;

  let entriesLoading = document.getElementById("entries_table_body")?.dataset.loading || false;
  let budgetLoading = document.getElementById("budaget_table_body")?.dataset.loading || false;
  let attachmentLoading = document.getElementById("attachment_table_body")?.dataset.loading || false;

  if(init_){
    showAlert("Please wait.","notice");
    return;
  }

  const modalId=document.getElementById("confirmTransactionModal");

  //START FORM
  let valid=true;

  const formInvalid=[],rowInvalid=[],budgetInvalid=[];
  const formData={};

  let jFund = null;
  let jType = null;
  let jDate = null;
  let jJev = null;
  let jCheck = null;
  let jCash = null;
  let jName = null;
  let jParticulars = null;
  const form=document.getElementById("transactionForm");
  form.querySelectorAll("input,select,textarea").forEach(el=>{
    if(el.closest("#budgetEntryList"))return;

    const value=el.tomselect
      ?el.tomselect.getValue()
      :el.type==="checkbox"
        ?el.checked
        :(el.value||"").trim();

    const text=el.tomselect
      ?el.tomselect.options[value]?.text||""
      :el.type==="checkbox"
        ?(el.checked?"Yes":"No")
        :(el.value||"").trim();

    formData[el.id]=value;
    if (el.id === "fund") {jFund = text;}
    if (el.id === "book") {jType = text;}
    if (el.id === "date") {jDate = text;}
    if (el.id === "jev") {jJev = text;}
    if (el.id === "check") {jCheck = text;}
    if (el.id === "cash") {jCash = text;}
    if (el.id === "name") {jName = text;}
    if (el.id === "particulars") {jParticulars = text;}

    if(el.required&&!value){
      formInvalid.push(el);
      valid=false;
    }
  });
  //END FORM

  ""
  document.getElementById("confirmTransactionModalTitle").innerText="Save Transaction";
  document.getElementById("confirmTransactionModalOthers").innerHTML=`
    <div class="row g-1">
      <div class="col-3 fw-semibold">Fund:</div>
      <div class="col-9">${jFund||""}</div>

      <div class="col-3 fw-semibold">Date:</div>
      <div class="col-9">${jDate||""}</div>

      <div class="col-3 fw-semibold">Type:</div>
      <div class="col-9">${jType||""}</div>

      <div class="col-3 fw-semibold">JEV:</div>
      <div class="col-9">${jJev||""}</div>

      <div class="col-3 fw-semibold">Check:</div>
      <div class="col-9">${jCheck||""}</div>

      <div class="col-3 fw-semibold">Cashflow:</div>
      <div class="col-9">${jCash||""}</div>

      <div class="col-3 fw-semibold">Name:</div>
      <div class="col-9">${jName||""}</div>

      <div class="col-3 fw-semibold">Particulars:</div>
      <div class="col-9">${jParticulars||""}</div>
    </div>
  `;

  document.getElementById("confirmTransactionModalMessage").innerText="Are you sure you want to save this transaction?";

  const modal=bootstrap.Modal.getOrCreateInstance(modalId);
  modal.show();

  const confirmBtn=document.getElementById("confirmSaveTransactionBtn");

  confirmBtn.onclick=async()=>{
    modal.hide();
    const saveTransactionBtn = document.getElementById("saveTransactionBtn")
    if (saveTransactionBtn) saveTransactionBtn.disabled=true;
    const saveUrl=form.dataset.url;
    const entries=[];

    document.querySelectorAll("#entries_table_body tr.entry-row").forEach(row=>{
      clearRowInvalid(row);

      const special=row.querySelector('[name="special"]');
      const account=row.querySelector('[name="account"]');
      const debit=row.querySelector('[name="debit"]');
      const credit=row.querySelector('[name="credit"]');
      const rem_name=row.querySelector('[name="rem_name"]');
      const rem_number=row.querySelector('[name="rem_number"]');

      const isRem=row.dataset.rem==="col"||row.dataset.rem==="dep";

      if(isRem?!selectValue(account):!selectValue(special)&&!selectValue(account)&&!debit?.value&&!credit?.value)return;

      const debitFormula=debit?.dataset.formula||(debit?.value?.startsWith("=")?debit.value:"");
      const creditFormula=credit?.dataset.formula||(credit?.value?.startsWith("=")?credit.value:"");

      const entry={
        id:row.id,
        special:selectValue(special),
        account:selectValue(account),
        debitFormula,
        debit:getLiveAmount(debit),
        creditFormula,
        credit:getLiveAmount(credit),
        isRem,
        rem_id:row.dataset.id||"",
        rem_rem:row.dataset.rem||"",
        rem_type:row.dataset.type||"",
        rem_name:rem_name?.value||"",
        rem_number:rem_number?.value||""
      };

      let invalid=false;

      [special,account,debit,credit].forEach(el=>{
        if(!el?.required)return;

        let value=selectValue(el);

        if(el.name==="debit"||el.name==="credit")value=getLiveAmount(el);

        if(!value){
          invalid=true;
          valid=false;
        }
      });

      if(!isRem){
        if(debitFormula&&!entry.debit){
          invalid=true;
          valid=false;
        }

        if(creditFormula&&!entry.credit){
          invalid=true;
          valid=false;
        }
      }

      row.querySelectorAll(".extra-input").forEach(el=>{
        if(!el.name)return;

        entry[el.name]=selectValue(el);

        if(el.required&&!entry[el.name]){
          invalid=true;
          valid=false;
        }
      });

      if(invalid){
        markRowInvalid(row);
        rowInvalid.push(row);
      }

      entries.push(entry);
    });

    const entries_budget=[];
    const entries_attachment=[];
    const attachmentInvalid=[];
    const payload=new FormData();

    if(data_new){
      document.querySelectorAll("#budget_table_body tr.budget-row").forEach(row=>{
        clearRowInvalid(row);

        const budget=row.querySelector('[name="budget"]');
        const amount=row.querySelector('[name="amount"]');

        if(!selectValue(budget)&&!amount?.value)return;

        const amountFormula=amount?.dataset.formula||(amount?.value?.startsWith("=")?amount.value:"");

        const entry={
          id:row.id,
          budget:selectValue(budget),
          amountFormula,
          amount:getLiveAmount(amount)
        };

        let invalid=false;

        [budget,amount].forEach(el=>{
          if(!el?.required)return;

          let value=selectValue(el);
          if(el.name==="amount")value=getLiveAmount(el);

          if(!value){
            invalid=true;
            valid=false;
          }
        });

        if(amountFormula&&!entry.amount){
          invalid=true;
          valid=false;
        }

        if(invalid){
          markRowInvalid(row);
          budgetInvalid.push(row);
        }

        entries_budget.push(entry);
      });

      document.querySelectorAll("#attachment_table_body tr.attachment-row").forEach(row=>{
        clearRowInvalid(row);

        const attachment=row.querySelector('[name="attachment"]');
        const reference=row.querySelector('[name="reference"]');

        if(!selectValue(attachment))return;

        const entry={
          id:row.id,
          attachment:selectValue(attachment),
          reference:reference?.value||""
        };

        let invalid=false;

        [attachment,reference].forEach(el=>{
          if(!el?.required)return;

          if(!selectValue(el)){
            invalid=true;
            valid=false;
          }
        });

        if(invalid){
          markRowInvalid(row);
          attachmentInvalid.push(row);
        }

        entries_attachment.push(entry);
      });
    }

    if(!valid){
      const msg=showInvalidPopup(formInvalid,rowInvalid,budgetInvalid,attachmentInvalid);

      showAlert(msg||"Please fill in all required fields.","error");
      if (saveTransactionBtn) saveTransactionBtn.disabled=false;
      return false;
    }

    if(data_new){
      for(const entry of entries_attachment){
        const file=await getAttachmentFile(entry.id);

        if(file){
          entry.filename=file.name;
          payload.append(`file_${entry.id}`,file,file.name);
        }
      }
    }

    payload.append("payload",JSON.stringify({
      entriesLoading:entriesLoading,
      budgetLoading:budgetLoading,
      attachmentLoading:attachmentLoading,
      form:formData,
      entries,
      entries_budget,
      entries_attachment
    }));

    try{
      const response=await fetch(saveUrl,{
        method:"POST",
        body:payload,
        headers:{
          "x-requested-with":"XMLHttpRequest",
          "X-CSRFToken":getCookie("csrftoken")
        }
      });

      const result=await response.json();

      showAlert(result.message,result.status,result.error);

      if(result.new){
        form.reset();

        const body=document.getElementById("entries_table_body");

        body.querySelectorAll("select").forEach(el=>el.tomselect?.destroy());
        body.innerHTML="";
        document.getElementById("accounts_table_body").innerHTML="";

        clearStoredRows(
          `${data_type}_entry_`,
          `${data_type}_entries`
        );

        form.querySelectorAll("input,select,textarea").forEach(el=>{
          sessionStorage.removeItem(`${data_type}_form_${el.id}`);
          el.tomselect?.clear();
        });

        if(data_new){
          const budgetBody=document.getElementById("budget_table_body");

          budgetBody?.querySelectorAll("select").forEach(el=>el.tomselect?.destroy());
          budgetBody.innerHTML="";

          clearStoredRows(
            `${data_type}_budget_entry_`,
            `${data_type}_budget_entries`
          );

          for(const row of document.querySelectorAll("#attachment_table_body tr.attachment-row")){
            await deleteAttachmentFile(row.id);
          }

          document.getElementById("attachment_table_body").innerHTML="";
          sessionStorage.removeItem(`${data_type}_attachment_entries`);
        }
        document.getElementById("journal_fund")?.focus();
      } else if(result.html_journal && result.html_entry){
        document.getElementById("journalBodyInfo").innerHTML=result.html_journal;
        document.getElementById("journalBodyEntry").innerHTML=result.html_entry;
        await initJournalModal();
      }

    }catch(err){
      showAlert("Error saving transaction.","error");
      console.error(err);
    }finally{
      if (saveTransactionBtn) saveTransactionBtn.disabled=false;
    }
  };
}

async function initTransactionModal(){
  accountExtrasCache.clear();
  tsOptionsCache.clear();

  const dataScript=document.getElementById("transaction-data");
  const saveBtn=document.getElementById("saveTransactionBtn");

  if(saveBtn)saveBtn.disabled=true;
  if(!dataScript)return;

  data_type=dataScript.dataset.type;
  data_journal=dataScript.dataset.journal;
  data_mode=dataScript.dataset.mode;
  data_status=dataScript.dataset.status;
  data_item=dataScript.dataset.item;
  data_page=dataScript.dataset.page;
  data_data=dataScript.dataset.data;
  data_import=dataScript.dataset.import;
  data_entries=dataScript.dataset.entries;

  load_page();

  ["fund","book","transaction","name","office","accounts","cash"].forEach(reinitTomSelect);
  if(!data_type.startsWith("new")){
    if (data_mode === "view") return;
      
    const tableBody=document.getElementById("entries_table_body");

    if (!tableBody) {return;}
    tableBody.innerHTML=`<tr><td colspan="6" style="text-align:center;">${loadingHtml(true)}</td></tr>`;
    tableBody.dataset.loading = true;

    let parsed;
    if(!data_data){
      console.error("Transaction data URL is missing");
      tableBody.innerHTML=`<tr><td colspan="6" style="text-align:center;">${loadingHtml(false)}</td></tr>`;
      tableBody.dataset.loading = false;
      return;
    } 
    
    try {
      const url = new URL(data_data,window.location.origin);
      url.searchParams.set("token", data_item);

      const response=await fetch(url,{
        credentials:"same-origin",
        headers:{"X-Requested-With":"XMLHttpRequest"}
      });

      if(!response.ok){throw new Error(`HTTP ${response.status}`);}
      parsed=await response.json();
    }catch(e){
      console.error("Unable to load transaction data",e);
      tableBody.innerHTML=`<tr><td colspan="6" style="text-align:center;">${loadingHtml(false)}</td></tr>`;
      tableBody.dataset.loading = false;
      return;
    }

    const dbForm=parsed.entry_forms||{};
    const dbEntries=parsed.entry_rows||[];
    const dbTypes=parsed.entry_types||[];
    
    rowCounter=0;
    isRestoring=false;
    
    Object.keys(sessionStorage).filter(k=>k.startsWith(`${data_type}_entry_`)||k.startsWith(`${data_type}_form_`)).forEach(k=>sessionStorage.removeItem(k));
    sessionStorage.removeItem(`${data_type}_entries`);

    if (Object.keys(dbForm).length) {
      Object.entries(dbForm).forEach(([key,value])=>{sessionStorage.setItem(`${data_type}_form_${key}`,value||"");});
    }
    
    const ids=[];
    dbEntries.forEach(row=>{
      if(!row?.id)return;
      ids.push(row.id);
      sessionStorage.setItem(`${data_type}_entry_${row.id}`,JSON.stringify(row));
    });

    setOrder(`${data_type}_entries`,ids);

    data_new=false;
    await restoreForm();
    await restoreRows(dbTypes);    
  }else{
    data_new=true;
    await restoreForm();
    await restoreRows();
  }

  document.getElementById("journal_fund")?.focus();
  if(saveBtn)saveBtn.disabled=false;
}

function load_page_budget(){
  if(budgetPageLoaded)return;
  budgetPageLoaded=true;

  const addBudgetBtn=document.getElementById("addBudgetBtn");
  const budgetBody=document.getElementById("budget_table_body");

  addBudgetBtn?.addEventListener("click",()=>{
    const r=addBudget("","");

    if(r){
      budgetBody.appendChild(r);
      addOrder(`${data_type}_budget_entries`,r.id);
      r.querySelector('[name="budget"]')?.focus();
    }
  });

  document.getElementById("removeBudgetBtn")?.addEventListener("click",clearBudgetRows);
}

function addBudget(type="",id=""){
  const newRow=document.createElement("tr");

  newRow.className="budget-row";
  newRow.id=generateRowId();
  newRow.dataset.type=type;
  newRow.dataset.id=id;

  newRow.innerHTML=`
    <td><select name="budget" ${data_mode_budget==="view"?"disabled":""} required>${document.getElementById("budget_template").innerHTML}</select></td>
    <td><input name="amount" type="text" class="form-control form-control-sm text-end" step="0.01" min="0" ${data_mode_budget==="view"?"disabled":""} placeholder="Amount"></td>
    <td class="text-center">${data_mode_budget!=="view"?'<button type="button" class="btn btn-outline-danger btn-sm add-entry-btn less w-100">Remove</button>':""}</td>`;

  initTS(newRow.querySelector('[name="budget"]'));

  return newRow;
}

function deleteBudgetRow(row){
  sessionStorage.removeItem(`${data_type}_budget_entry_${row.id}`);
  removeOrder(`${data_type}_budget_entries`,row.id);
}

function clearBudgetRows(){
  if(!confirm("Are you sure you want to clear all budget entries?"))return;

  clearStoredRows(
    `${data_type}_budget_entry_`,
    `${data_type}_budget_entries`
  );

  sessionStorage.removeItem("budget");
  sessionStorage.removeItem("rowCounter_budget");

  const body=document.getElementById("budget_table_body");

  body?.querySelectorAll("select").forEach(el=>el.tomselect?.destroy());
  body.innerHTML="";

  isRestoring_budget=false;
}

function storeBudgetRow(row){
  if(isRestoring_budget||!row?.id)return;

  const budget=row.querySelector('[name="budget"]');
  const amount=row.querySelector('[name="amount"]');

  const rowData={
    id:row.id,
    budget:selectValue(budget),
    amountAmount:amount?.dataset.amount||"",
    amountFormula:amount?.dataset.formula||""
  };

  sessionStorage.setItem(
    `${data_type}_budget_entry_${row.id}`,
    JSON.stringify(rowData)
  );

  if(!getOrder(`${data_type}_budget_entries`).includes(row.id)){
    addOrder(`${data_type}_budget_entries`,row.id);
  }
}

async function restoreBudgetRows(){
  init_=true;

  const rows=readRows(
    `${data_type}_budget`,
    `${data_type}_budget_entry_`
  );

  if(!rows.length){
    init_=false;
    return;
  }

  isRestoring_budget=true;

  const body=document.getElementById("budget_table_body");

  try{
    const frag=document.createDocumentFragment();

    rows.forEach(data=>{
      const r=addBudget("","");
      r.id=data.id;

      frag.appendChild(r);
      restoreBudgetRowData(r,data);
    });

    body.replaceChildren(frag);

    isRestoring_budget=false;
    init_=false;
  }catch(err){
    console.error("Error restoring budget rows:",err);
    isRestoring_budget=false;
    init_=false;
    body.innerHTML="";
  }
}

function restoreBudgetRowData(row,data){
  const budget=row.querySelector('[name="budget"]');
  const amount=row.querySelector('[name="amount"]');

  if(data.budget)budget?.tomselect?.setValue(data.budget,true);

  if(amount){
    amount.dataset.formula=data.amountFormula||"";
    amount.dataset.amount=data.amountAmount||"";
    amount.value=amount.dataset.amount||amount.dataset.formula||"";
  }
}

async function initBudgetModal(){
  const dataScript=document.getElementById("transaction-data-budget");
  if(!dataScript)return;

  data_mode_budget=dataScript.dataset.mode;
  load_page_budget();

  if(!data_type.startsWith("new")){
    let parsed;

    try{
      parsed=JSON.parse(dataScript.textContent);
    }catch(e){
      console.error("Invalid budget data",e);
      return;
    }

    const dbEntries=parsed.entries||[];

    rowCounter_budget=0;
    isRestoring_budget=false;

    Object.keys(sessionStorage)
      .filter(k=>k.startsWith(`${data_type}_budget_entry_`))
      .forEach(k=>sessionStorage.removeItem(k));

    sessionStorage.removeItem(`${data_type}_budget_entries`);

    const ids=[];

    dbEntries.forEach(row=>{
      if(!row?.id)return;

      ids.push(row.id);

      sessionStorage.setItem(
        `${data_type}_budget_entry_${row.id}`,
        JSON.stringify(row)
      );
    });

    setOrder(`${data_type}_budget_entries`,ids);
  }

  await restoreBudgetRows();
}

function modifyBudget(e){
  if(!e)return;

  const url=new URL(e.dataset.url,window.location.origin);

  fetch(url,{headers:{"x-requested-with":"XMLHttpRequest"}})
    .then(r=>{
      if(!r.ok)throw Error("Permission denied");
      return r.json();
    })
    .then(data=>{
      document.getElementById("budgetBody").innerHTML=data.html_budget;
      budgetPageLoaded=false;
      initBudgetModal();
    })
    .catch(console.error);
}

async function saveBudget(e){
  if(!e)return;

  if(init_){
    showAlert("Please wait.","info");
    return;
  }

  if(!confirm("Are you sure you want to save budget information?"))return;

  let entriesLoading = document.getElementById("entries_table_body")?.dataset.loading || false;
  let budgetLoading = document.getElementById("budaget_table_body")?.dataset.loading || false;
  let attachmentLoading = document.getElementById("attachment_table_body")?.dataset.loading || false;
  const saveBudgetBtn = document.getElementById("saveBudgetBtn");
  if (saveBudgetBtn) saveBudgetBtn.disabled=true;

  const saveUrl=e.dataset.url;

  let valid=true;

  const formInvalid=[],rowInvalid=[],budgetInvalid=[];
  const entries_budget=[];

  document.querySelectorAll("#budget_table_body tr.budget-row").forEach(row=>{
    clearRowInvalid(row);

    const budget=row.querySelector('[name="budget"]');
    const amount=row.querySelector('[name="amount"]');

    if(!selectValue(budget)&&!amount?.value)return;

    const amountFormula=amount?.dataset.formula||(amount?.value?.startsWith("=")?amount.value:"");

    const entry={
      id:row.id,
      budget:selectValue(budget),
      amountFormula,
      amount:getLiveAmount(amount)
    };

    let invalid=false;

    [budget,amount].forEach(el=>{
      if(!el?.required)return;

      let value=selectValue(el);

      if(el.name==="amount")value=getLiveAmount(el);

      if(!value){
        invalid=true;
        valid=false;
      }
    });

    if(amountFormula&&!entry.amount){
      invalid=true;
      valid=false;
    }

    if(invalid){
      markRowInvalid(row);
      budgetInvalid.push(row);
    }

    entries_budget.push(entry);
  });
  
  if(!valid){
    const msg=showInvalidPopup(formInvalid,rowInvalid,budgetInvalid,[]);

    showAlert(msg||"Please fill in all required fields.","error");
    if (saveBudgetBtn) saveBudgetBtn.disabled=false;
    return false;
  }

  try{
    const response=await fetch(saveUrl,{
      method:"POST",
      body:JSON.stringify({
        entriesLoading:entriesLoading,
        budgetLoading:budgetLoading,
        attachmentLoading:attachmentLoading,
        entries_budget
      }),
      headers:{
        "X-Requested-With":"XMLHttpRequest",
        "X-CSRFToken":getCookie("csrftoken")
      }
    });

    const result=await response.json();

    showAlert(result.message,result.status,result.error);

    if(result.html_budget){
      document.getElementById("budgetBody").innerHTML=result.html_budget;
      budgetPageLoaded=false;
      initBudgetModal();
    }
  }catch(err){
    console.error(err);
  }finally{
    if (saveBudgetBtn) saveBudgetBtn.disabled=false;
  }
}

function load_page_attachment(){
  if(attachmentPageLoaded)return;
  attachmentPageLoaded=true;

  const addAttachmentBtn=document.getElementById("addAttachmentBtn");
  const body=document.getElementById("attachment_table_body");

  addAttachmentBtn?.addEventListener("click",()=>{
    const r=addAttachment("","");

    if(r){
      body.appendChild(r);
      addOrder(`${data_type}_attachment_entries`,r.id);
      r.querySelector('[name="attachment"]')?.focus();
    }
  });

  document.getElementById("removeAttachmentBtn")?.addEventListener("click",clearAttachmentRows);
}

function addAttachment(type="",id=""){
  const newRow=document.createElement("tr");

  newRow.className="attachment-row";
  newRow.id=generateRowId();
  newRow.dataset.type=type;
  newRow.dataset.id=id;

  newRow.innerHTML=`
    <td><select name="attachment" ${data_mode_attachment==="view"?"disabled":""} required>${document.getElementById("attachment_template").innerHTML}</select></td>
    <td><input name="reference" type="text" class="form-control form-control-sm" ${data_mode_attachment==="view"?"disabled":""} placeholder="Reference"></td>
    <td class="text-center"><button type="button" class="btn btn-outline-primary btn-sm w-100 attachment-file-btn" ${data_mode_attachment==="view"?"disabled":""}>Choose File</button><input type="file" class="d-none attachment-file"></td>
    <td class="text-center">
      <button type="button" class="btn btn-outline-secondary btn-sm attachment-view-btn" disabled>View</button>
      ${data_mode_attachment!=="view"?'<button type="button" class="btn btn-outline-danger btn-sm add-entry-btn less">Remove</button>':""}
    </td>`;

  initTS(newRow.querySelector('[name="attachment"]'));

  return newRow;
}

async function handleAttachmentFile(row){
  const fileInput=row.querySelector(".attachment-file");
  const fileBtn=row.querySelector(".attachment-file-btn");
  const viewBtn=row.querySelector(".attachment-view-btn");
  const file=fileInput?.files[0];

  if(!file)return;

  try{
    await storeAttachmentFile(row.id,file);

    fileBtn.textContent=file.name;
    fileBtn.title=file.name;
    viewBtn.disabled=false;

    storeAttachmentRow(row);
  }catch(error){
    fileInput.value="";
    alert(error.message);
  }
}

async function openAttachment(row){
  if(String(row.id).startsWith("row_")){
    const file=await getAttachmentFile(row.id);

    if(!file){
      alert("File not found.");
      return;
    }

    const url=URL.createObjectURL(file);
    window.open(url,"_blank");

    setTimeout(()=>URL.revokeObjectURL(url),60000);
  }else if(data_view_attachment&&row.id){
    window.open(
      `${data_view_attachment}?document=${encodeURIComponent(row.id)}`,
      "_blank"
    );
  }
}

function openAttachmentDB(){
  return new Promise((resolve,reject)=>{
    const request=indexedDB.open(attachmentDB,1);

    request.onupgradeneeded=()=>{
      if(!request.result.objectStoreNames.contains(attachmentStore)){
        request.result.createObjectStore(attachmentStore);
      }
    };

    request.onsuccess=()=>resolve(request.result);
    request.onerror=()=>reject(request.error);
  });
}

async function storeAttachmentFile(id,file){
  if(file.size>5*1024*1024)throw Error("File size cannot exceed 5 MB.");

  const db=await openAttachmentDB();

  return new Promise((resolve,reject)=>{
    const tx=db.transaction(attachmentStore,"readwrite");

    tx.objectStore(attachmentStore).put(file,id);

    tx.oncomplete=resolve;
    tx.onerror=()=>reject(tx.error);
  });
}

async function getAttachmentFile(id){
  const db=await openAttachmentDB();

  return new Promise((resolve,reject)=>{
    const tx=db.transaction(attachmentStore,"readonly");
    const request=tx.objectStore(attachmentStore).get(id);

    request.onsuccess=()=>resolve(request.result);
    request.onerror=()=>reject(request.error);
  });
}

async function deleteAttachmentFile(id){
  const db=await openAttachmentDB();

  return new Promise((resolve,reject)=>{
    const tx=db.transaction(attachmentStore,"readwrite");

    tx.objectStore(attachmentStore).delete(id);

    tx.oncomplete=resolve;
    tx.onerror=()=>reject(tx.error);
  });
}

function deleteAttachmentRow(row){
  sessionStorage.removeItem(`${data_type}_attachment_entry_${row.id}`);
  removeOrder(`${data_type}_attachment_entries`,row.id);
}

function clearAttachmentRows(){
  if(!confirm("Are you sure you want to clear all attachment entries?"))return;

  clearStoredRows(
    `${data_type}_attachment_entry_`,
    `${data_type}_attachment_entries`
  );

  sessionStorage.removeItem("attachment");
  sessionStorage.removeItem("rowCounter_attachment");

  const body=document.getElementById("attachment_table_body");

  body?.querySelectorAll("select").forEach(el=>el.tomselect?.destroy());
  body.innerHTML="";

  isRestoring_attachment=false;
}

function storeAttachmentRow(row){
  if(isRestoring_attachment||!row?.id)return;

  const attachment=row.querySelector('[name="attachment"]');
  const reference=row.querySelector('[name="reference"]');
  const file=row.querySelector(".attachment-file")?.files[0];

  const rowData={
    id:row.id,
    attachment:selectValue(attachment),
    reference:reference?.value||"",
    filename:file?.name||""
  };

  sessionStorage.setItem(
    `${data_type}_attachment_entry_${row.id}`,
    JSON.stringify(rowData)
  );

  if(!getOrder(`${data_type}_attachment_entries`).includes(row.id)){
    addOrder(`${data_type}_attachment_entries`,row.id);
  }
}

function restoreAttachmentRows(){
  init_=true;

  const rows=readRows(
    `${data_type}_attachment`,
    `${data_type}_attachment_entry_`
  );

  if(!rows.length){
    init_=false;
    return;
  }

  isRestoring_attachment=true;

  const body=document.getElementById("attachment_table_body");

  try{
    const frag=document.createDocumentFragment();

    rows.forEach(data=>{
      const r=addAttachment("","");
      r.id=data.id;

      frag.appendChild(r);

      restoreAttachmentRowData(r,data);

      if(String(data.id).startsWith("row_"))restoreAttachmentFile(r);
      else restoreAttachmentServerFile(r,data);
    });

    body.replaceChildren(frag);

    isRestoring_attachment=false;
    init_=false;
  }catch(err){
    console.error("Error restoring attachment rows:",err);
    isRestoring_attachment=false;
    init_=false;
    body.innerHTML="";
  }
}

function restoreAttachmentServerFile(row,data){
  const fileBtn=row.querySelector(".attachment-file-btn");
  const viewBtn=row.querySelector(".attachment-view-btn");
  const filename=data.filename||"";
  const token=data.id||row.id;

  if(fileBtn){
    fileBtn.textContent=filename||"File";
    fileBtn.title=filename;
  }

  if(viewBtn)viewBtn.disabled=!filename||!token;
}

async function restoreAttachmentFile(row){
  const file=await getAttachmentFile(row.id);
  if(!file)return;

  const fileBtn=row.querySelector(".attachment-file-btn");
  const viewBtn=row.querySelector(".attachment-view-btn");

  fileBtn.textContent=file.name;
  fileBtn.title=file.name;
  viewBtn.disabled=false;
}

function restoreAttachmentRowData(row,data){
  const attachment=row.querySelector('[name="attachment"]');
  const reference=row.querySelector('[name="reference"]');

  if(data.attachment)attachment?.tomselect?.setValue(data.attachment,true);

  if(reference)reference.value=data.reference||"";
}

async function initAttachmentModal(){
  const dataScript=document.getElementById("transaction-data-attachment");
  if(!dataScript)return;

  data_mode_attachment=dataScript.dataset.mode;
  data_view_attachment=dataScript.dataset.view;

  load_page_attachment();

  if(!data_type.startsWith("new")){
    let parsed;

    try{
      parsed=JSON.parse(dataScript.textContent);
    }catch(e){
      console.error("Invalid attachment data",e);
      return;
    }

    const dbEntries=parsed.entries||[];

    rowCounter_attachment=0;
    isRestoring_attachment=false;

    clearStoredRows(
      `${data_type}_attachment_entry_`,
      `${data_type}_attachment_entries`
    );

    const ids=[];

    dbEntries.forEach(row=>{
      if(!row?.id)return;

      ids.push(row.id);

      sessionStorage.setItem(
        `${data_type}_attachment_entry_${row.id}`,
        JSON.stringify(row)
      );
    });

    setOrder(`${data_type}_attachment_entries`,ids);
  }

  restoreAttachmentRows();
}

function modifyAttachment(e){
  if(!e)return;

  const url=new URL(e.dataset.url,window.location.origin);

  fetch(url,{headers:{"x-requested-with":"XMLHttpRequest"}})
    .then(r=>{
      if(!r.ok)throw Error("Permission denied");
      return r.json();
    })
    .then(data=>{
      document.getElementById("attachmentBody").innerHTML=data.html_attachment;
      attachmentPageLoaded=false;
      initAttachmentModal();
    })
    .catch(console.error);
}

async function saveAttachment(e){
  if(!e)return;

  if(init_){
    showAlert("Please wait.","info");
    return;
  }

  if(!confirm("Are you sure you want to save attachments?"))return;

  let entriesLoading = document.getElementById("entries_table_body")?.dataset.loading || false;
  let budgetLoading = document.getElementById("budaget_table_body")?.dataset.loading || false;
  let attachmentLoading = document.getElementById("attachment_table_body")?.dataset.loading || false;
  const saveAttachmentBtn = document.getElementById("saveAttachmentBtn");
  if (saveAttachmentBtn) saveAttachmentBtn.disabled=true;

  const saveUrl=e.dataset.url;

  let valid=true;

  const formInvalid=[],rowInvalid=[],budgetInvalid=[],attachmentInvalid=[];
  const entries_attachment=[];
  const payload=new FormData();

  document.querySelectorAll("#attachment_table_body tr.attachment-row").forEach(row=>{
    clearRowInvalid(row);

    const attachment=row.querySelector('[name="attachment"]');
    const reference=row.querySelector('[name="reference"]');

    const entry={
      id:row.id,
      attachment:selectValue(attachment),
      reference:reference?.value||""
    };

    let invalid=false;

    [attachment,reference].forEach(el=>{
      if(!el?.required)return;

      if(!selectValue(el)){
        invalid=true;
        valid=false;
      }
    });

    if(invalid){
      markRowInvalid(row);
      attachmentInvalid.push(row);
    }

    entries_attachment.push(entry);
  });

  if(!valid){
    const msg=showInvalidPopup(
      formInvalid,
      rowInvalid,
      budgetInvalid,
      attachmentInvalid
    );

    showAlert(msg||"Please fill in all required fields.","error");
    if (saveAttachmentBtn) saveAttachmentBtn.disabled=false;
    return false;
  }

  for(const entry of entries_attachment){
    const file=await getAttachmentFile(entry.id);

    if(file){
      entry.filename=file.name;
      payload.append(`file_${entry.id}`,file,file.name);
    }
  }

  payload.append(
    "payload",
    JSON.stringify({entries_attachment})
  );

  try{
    const response=await fetch(saveUrl,{
      entriesLoading:entriesLoading,
      budgetLoading:budgetLoading,
      attachmentLoading:attachmentLoading,
      method:"POST",
      body:payload,
      headers:{
        "X-Requested-With":"XMLHttpRequest",
        "X-CSRFToken":getCookie("csrftoken")
      }
    });

    const result=await response.json();

    showAlert(result.message,result.status,result.error);

    if(result.html_attachment){
      document.getElementById("attachmentBody").innerHTML=result.html_attachment;
      attachmentPageLoaded=false;
      initAttachmentModal();
    }
  }catch(err){
    console.error(err);
  }finally{
    if (saveAttachmentBtn) saveAttachmentBtn.disabled=false;
  }
}

function getLiveAmount(input){
  if(!input)return "";

  if(input.dataset.amount)return input.dataset.amount;

  const value=input.value.trim();

  if(!value)return "";

  if(value.startsWith("=")){
    try{
      const result=Function(`"use strict";return (${value.slice(1)})`)();
      return isNaN(result)?"":parseFloat(result).toFixed(2);
    }catch{
      return "";
    }
  }

  const num=parseFloat(value);

  return isNaN(num)?"":num.toFixed(2);
}

function generateRowId(){
  let id;

  do{
    rowCounter++;
    id="row_"+("10000"+rowCounter.toString().padStart(5,"0"));
  }while(document.getElementById(id));

  return id;
}

function generateRemID(type){
  let id;

  do{
    rowCounter++;
    id=`${type}_`+("10000"+rowCounter.toString().padStart(5,"0"));
  }while(document.getElementById(id));

  return id;
}

function showInvalidPopup(formInvalid,rowInvalid,budgetInvalid,attachmentInvalid){
  const items=[];

  formInvalid.forEach(el=>{
    items.push(`${formFieldNames[el.id]||el.id||el.name} is required.`);
  });

  if(rowInvalid.length)items.push("Check entry rows for empty fields.");
  if(budgetInvalid.length)items.push("Check budget rows for empty fields.");
  if(attachmentInvalid.length)items.push("Check attachment rows for empty fields.");

  return items;
}

function onChangeToolTip(e) {
  const option = e.options[e.selectedIndex];
  const jev = document.getElementById("jev");
  if (!jev) return;

  const lastOrder = option?.dataset.jev || "";

  if (lastOrder) {
    jev.title = `Journal Entry Voucher -  Last JEV: ${lastOrder}`;
  } else {
    jev.title = "Journal Entry Voucher";
  }
}

function markRowInvalid(row){
  row?.classList.add("row-invalid");
}

function clearRowInvalid(row){
  row?.classList.remove("row-invalid");
}

function markInvalid(el){
  el?.classList.add("is-invalid");
}

function clearInvalid(el){
  if(!el)return;

  el.classList.remove("is-invalid");
  el.style.removeProperty("border-color");
}

function clearRows(){
  if(!confirm("Are you sure you want to clear all entries?"))return;

  clearStoredRows(
    `${data_type}_entry_`,
    `${data_type}_entries`
  );

  sessionStorage.removeItem("entries");
  sessionStorage.removeItem("rowCounter");

  const body=document.getElementById("entries_table_body");

  body?.querySelectorAll("select").forEach(el=>el.tomselect?.destroy());
  body.innerHTML="";

  document.getElementById("accounts_table_body").innerHTML="";
  isRestoring=false;
}

function clearTransaction(){
  if(!confirm("Are you sure you want to clear this form?"))return;

  document.querySelectorAll("form input,form select,form textarea").forEach(el=>{
    if(data_new&&el.closest("#budget"))return;

    sessionStorage.removeItem(`${data_type}_form_${el.id}`);

    if(el.tomselect)el.tomselect.clear();
    else el.value="";
  });

  clearStoredRows(
    `${data_type}_entry_`,
    `${data_type}_entries`
  );

  sessionStorage.removeItem("entries");
  sessionStorage.removeItem("rowCounter");

  const body=document.getElementById("entries_table_body");

  body?.querySelectorAll("select").forEach(el=>el.tomselect?.destroy());
  body.innerHTML="";

  document.getElementById("accounts_table_body").innerHTML="";
  isRestoring=false;

  if(data_new){
    clearStoredRows(
      `${data_type}_budget_entry_`,
      `${data_type}_budget_entries`
    );

    sessionStorage.removeItem("budget");
    sessionStorage.removeItem("rowCounter_budget");

    const budgetBody=document.getElementById("budget_table_body");

    budgetBody?.querySelectorAll("select").forEach(el=>el.tomselect?.destroy());
    budgetBody.innerHTML="";

    isRestoring_budget=false;
  }
}

async function initJournalModal(){
  selectedPage="entries";

  init_=true;

  pageLoaded=false;
  budgetPageLoaded=false;
  attachmentPageLoaded=false;

  await initTransactionModal();
  await initBudgetModal();
  await initAttachmentModal();

  init_=false;
}

document.addEventListener("DOMContentLoaded",()=>{
  initJournalModal();
});