async function loadEntry(e) {
    if (!e) return;
    const saveBtn = document.getElementById("saveEntryBtn");
    if(saveBtn) saveBtn.dataset.loading = true

    const value = e.tomselect
        ? e.tomselect.getValue()
        : e.value;

    const row = e.parentElement;

    row.querySelectorAll(".extra-input").forEach(el => {
        el.tomselect?.destroy();
        el.remove();
    });

    row.querySelectorAll(".entry-control-template").forEach(el => {
        el.remove();
    });

    const url = new URL(
        e.dataset.url,
        window.location.origin
    );

    url.searchParams.set("token", value);
    url.searchParams.set("mode", e.dataset.mode);
    url.searchParams.set("entry", e.dataset.entry);

    let parsed = ""
    try {
        const response = await fetch(url,{
            credentials:"same-origin"
        });

        if (!response.ok) {throw new Error(`HTTP ${response.status}`);}
        parsed=await response.json()
    } catch (err) {
        console.error("Error loading account controls:", err);
        if(saveBtn) saveBtn.dataset.loading = true
        return
    }
    
    const dbEntries=parsed.entry_rows||{};
    const dbTypes=parsed.entry_types||[];

    const frag = document.createDocumentFragment();

    row.querySelectorAll(".extra-input").forEach(el=>{
        el.tomselect?.destroy();
        el.remove();
    });

    const doc=new DOMParser().parseFromString(dbTypes[dbEntries.account],"text/html");

    const templates=[
        "bank_template","tax_template","tax_name_template","prior_template",
        "jev_template","control_template","control_name_template",
        "control_type_template","control_quantity_template","control_life_template",
        "control_particulars_template","cashflow_template"
    ];
    
    templates.forEach(id=>{
        const el=doc.getElementById(id);
        if(el)frag.appendChild(el.cloneNode(true));
    });
    row.appendChild(frag);
    row.querySelectorAll(".entry-control-template").forEach(el => {
        el.classList.add("d-flex", "align-items-center", "flex-nowrap");
        el.style.whiteSpace = "nowrap";
        el.style.flexShrink = "0";
    });

    row.querySelectorAll("select.extra-input:not(.extra-2)").forEach(sel => {
        initTS(sel, {
            create: sel.name === "tax_subsidiary_name",
            plugins: ["remove_button"]
        });

        if (dbEntries[sel.name] != null) {
            sel.tomselect
                ? sel.tomselect.setValue(dbEntries[sel.name], true)
                : sel.value = dbEntries[sel.name];
        }
    });
    row.querySelectorAll("input.extra-input:not(.extra-2)").forEach(sel => {
        if (dbEntries[sel.name] != null) {
            sel.value = dbEntries[sel.name];
        }
    });
    if(saveBtn) saveBtn.dataset.loading = false
}