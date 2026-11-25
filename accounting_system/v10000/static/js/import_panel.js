let import_rows = ""
let import_target = ""

async function addImport(e) {
    if (!e) return;
    type = e.dataset.type;
    rem = e.dataset.rem;
    import_target = e.dataset.import;

    params = {
        type: type,
        rem: rem
    };

    const url = new URL(
        e.dataset.url,
        window.location.origin
    );
    
    Object.keys(params).forEach(key => {
        if (params[key] !== undefined && params[key] !== null && params[key]) {
          url.searchParams.set(key, params[key]);
        }
    });
    try {
        const response = await (fetch(url))
        const html = await response.text();
        if (html) {
            const modalId = document.getElementById('modalImport')
            modalId.innerHTML = html;
            const modal = new bootstrap.Modal(modalId);
            modal.show();
        }
    } catch (err) {
        showAlert("Error loading.", "error");
        console.error(err);
    }
}

function verifyImport(e) {
    if (!e) return;
    type = e.dataset.type;
    import_rows = [];

    const tbody = document.getElementById("importBody");
    tbody.innerHTML = "";

    const pasteArea = document.getElementById("import");
    const text = pasteArea.value;
    if (!text) return;

    let rows = text.trim().split("\n").map(row => row.split("\t"));
    const hasHeaders = document.getElementById("hasHeaders")?.checked;
    if (hasHeaders) {
        rows = rows.slice(1);
    }

    if (type === 'account'){
        checkAccounts(rows);
    } else if (type === 'sub_account'){
        checkSubAccounts(rows);
    } else if (type === 'group'){
        checkGroups(rows);
    } else if (type === 'cashflow') {
        checkCashflows(rows);
    } else if (type === 'bank') {
        checkBanks(rows);
    } else if (type === 'fund') {
        checkFunds(rows);
    } else if (type === 'special') {
        checkSpecials(rows);
    } else if (type === 'office') {
        checkOffices(rows);
    } else if (type === 'tax') {
        checkTaxes(rows);
    } else if (type === 'supplier') {
        checkSuppliers(rows);
    } else if (type === 'employee') {
        checkEmployees(rows);
    } else if (type === 'other') {
        checkOthers(rows);
    } else if (type === 'transaction') {
        checkTransactions(rows);    
    } else if (type === 'document') {
        checkDocuments(rows);
    } else if (type === 'field') {
        checkFields(rows);
    } else if (type === 'entry') {
        checkEntry(rows);
    } else if (type === 'bank_recon') {
        checkReconStatement(rows);
    }
}

function checkAccounts(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim(); //MAIN GROUP 1
        const col2 = (cols[1] || "").trim(); //ACCOUNT GROUP 2
        const col3 = (cols[2] || "").trim(); //ACCOUNT CODE 3
        const col4 = (cols[3] || "").trim(); //ALTERNATE CODE 4
        const col5 = (cols[4] || "").trim(); //ACCOUNT NAME 5
        const col6 = (cols[5] || "").trim(); //DESCRIPTION 6
        const col7 = (cols[6] || "").trim(); //ACCOUNT TYPE 7
        const col8 = (cols[7] || "").trim(); //PARENT 8
        const col9 = (cols[8] || "").trim(); //CASHFLOW 8
        
        if (!col2 || !col3 || !col5) {
            return;
        }
        switch (col1) {
            case "asset":
                if (["normal","cash","bank","subsidiary","inventory","property_inv","property","bio","intangible","progress","tax"].includes(col7)) {
                    import_rows.push(cols);
                    addRowImport(index, cols);
                } else if (["adjunct","contra","contra_imp","contra_dep","contra_ada"].includes(col7)) {
                    if (col8) {
                        import_rows.push(cols);
                        addRowImport(index, cols);
                    } else {
                        addRowImport(index, cols, true, "For adjunct and contra account: input account code of parent account (must be added first before this account)", 7);
                    }
                } else {
                    addRowImport(index, cols, true, "Asset: normal,cash,bank,subsidiary,inventory,property_inv,property,bio,intangible,progress,tax,adjunct,contra,contra_imp,contra_dep,contra_ada", 6);
                }
                break;
        
            case "liability":
                if (["normal","subsidiary","tax"].includes(col7)) {
                    import_rows.push(cols);
                    addRowImport(index, cols);
                } else if (["adjunct","contra","contra_imp","contra_dep","contra_ada"].includes(col7)) {
                    if (col8) {
                        import_rows.push(cols);
                        addRowImport(index, cols);
                    } else {
                        addRowImport(index, cols, true, "For adjunct and contra account: input account code of parent account (must be added first before this account)", 7);
                    }
                } else {
                    addRowImport(index, cols, true, "Liability: normal,subsidiary,tax,adjunct,contra,contra_imp,contra_dep,contra_ada", 6);
                }
                break;
        
            case "equity":
                if (["normal","oci","cumulative","summary","prior","policy"].includes(col7)) {
                    import_rows.push(cols);
                    addRowImport(index, cols);
                } else {
                    addRowImport(index, cols, true, "Equity: normal,oci,cumulative,summary,prior,policy", 6);
                }
                break;
        
            case "pl":
                if (["normal","subsidiary"].includes(col7)) {
                    import_rows.push(cols);
                    addRowImport(index, cols);
                } else if (["adjunct","contra"].includes(col7)) {
                    if (col8) {
                        import_rows.push(cols);
                        addRowImport(index, cols);
                    } else {
                        addRowImport(index, cols, true, "For adjunct and contra account: input account code of parent account (must be added first before this account)", 7);
                    }
                } else {
                    addRowImport(index, cols, true, "PL: normal,subsidiary,adjunct,contra", 6);
                }
                break;
        
            case "oci":
                if (col8) {
                    import_rows.push(cols);
                    addRowImport(index, cols);
                } else {
                    addRowImport(index, cols, true, "OCI: Input the account code of the oci equity account (must be added first before this account)", 7);
                }
                break;
        
            default:
                addRowImport(index, cols, true, "Main Group: asset,liability,equity,pl,oci", 0);
        }
    });
}

function checkGroups(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim(); //MAIN GROUP
        const col2 = (cols[1] || "").trim(); //SUB GROUP
        const col3 = (cols[2] || "").trim(); //GROUP CODE
        const col4 = (cols[3] || "").trim(); //GROUP NAME
        
        if (!col3 || !col4) {
            return;
        }

        if (["asset","liability"].includes(col1)) {
            if (["current","noncurrent","auto"].includes(col2)) {
                import_rows.push(cols);
                addRowImport(index, cols);
            } else {
                addRowImport(index, cols, true, "Asset/Liability: current,noncurrent,auto", 1);
            }
        } else if (["pl"].includes(col1)) {
            if (["income","expense"].includes(col2)) {
                import_rows.push(cols);
                addRowImport(index, cols);
            } else {
                addRowImport(index, cols, true, "PL: income,expense", 1);
            }
        } else if (["equity","oci"].includes(col1)) {
            import_rows.push(cols);
            addRowImport(index, cols);
        } else {
            addRowImport(index, cols, true, "Main Group: asset,liability,equity,pl,oci", 0);
        }
    });
}

function checkSubAccounts(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim(); //ACCOUNT
        const col2 = (cols[1] || "").trim(); //CODE
        const col3 = (cols[2] || "").trim(); //NAME
        const col4 = (cols[3] || "").trim(); //DESCRIPTION
        
        if (!col1 || !col2 || !col3) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkCashflows(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        const col3 = (cols[2] || "").trim();
        
        if (!col1 || !col2 || !col3) {
            return;
        }

        if (["operating_inflow","operating_outflow","investing_inflow","investing_outflow","financing_inflow","financing_outflow"].includes(col1)) {
            import_rows.push(cols);
            addRowImport(index, cols);
        } else {
            addRowImport(index, cols, true, "Operating Inflow: operating_inflow, Operating Outflow: operating_outflow, Investing Inflow: investing_inflow, Investing Outflow: investing_outflow, Financing Inflow: financing_inflow, Financing Outflow: financing_outflow", 0);
        }
    });
}

function checkBanks(rows) {
    let errors = [];
    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        const col3 = (cols[2] || "").trim();
        const col4 = (cols[3] || "").trim();
        const col5 = (cols[4] || "").trim();
        const col6 = (cols[5] || "").trim();

        if (!col1 || !col2) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkFunds(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        const col3 = (cols[2] || "").trim();
        
        if (!col1 || !col2) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkSpecials(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        const col3 = (cols[2] || "").trim();
        
        if (!col1 || !col2) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkOffices(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        const col3 = (cols[2] || "").trim();
        const col4 = (cols[3] || "").trim();
        
        if (!col1 || !col2) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkTaxes(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        const col3 = (cols[2] || "").trim();
        const col4 = (cols[3] || "").trim();
        
        if (!col1 || !col2) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkSuppliers(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        const col3 = (cols[2] || "").trim();
        const col4 = (cols[3] || "").trim();
        const col5 = (cols[4] || "").trim();
        
        if (!col1) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkEmployees(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        const col3 = (cols[2] || "").trim();
        const col4 = (cols[3] || "").trim();
        
        if (!col1) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkOthers(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        
        if (!col1) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkTransactions(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        const col3 = (cols[2] || "").trim();
        
        if (!col1 || !col2) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkDocuments(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        const col3 = (cols[2] || "").trim();
        
        if (!col1 || !col2) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkEntry(rows) {
    let errors = [];

    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim();
        const col2 = (cols[1] || "").trim();
        const col3 = (cols[2] || "").trim();
        const col4 = (cols[3] || "").trim();
        const col5 = (cols[4] || "").trim();
        const col6 = (cols[5] || "").trim();
        const col7 = (cols[6] || "").trim();
        const col8 = (cols[7] || "").trim();
        const col9 = (cols[8] || "").trim();
        const col10 = (cols[9] || "").trim();
        const col11 = (cols[10] || "").trim();
        const col12 = (cols[11] || "").trim();
        const col13 = (cols[12] || "").trim();
        const col14 = (cols[13] || "").trim();
        const col15 = (cols[14] || "").trim();
        
        if (!col1 || !col2) {
            return;
        }
        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkFields(rows) {
    let errors = [];
    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim(); //CODE
        const col2 = (cols[1] || "").trim(); //SUB
        const col3 = (cols[2] || "").trim(); //OFFICE
        const col4 = (cols[3] || "").trim(); //DATE
        const col5 = (cols[4] || "").trim(); //ID
        const col6 = (cols[5] || "").trim(); //NAME
        const col7 = (cols[6] || "").trim(); //ACCOUNTABLE
        const col8 = (cols[7] || "").trim(); //DESCRIPTION
        const col9 = (cols[8] || "").trim(); //ADDRESS
        const col10 = (cols[9] || "").trim(); //CONTACT
        const col11 = (cols[10] || "").trim(); //OFFICE
        const col12 = (cols[11] || "").trim(); //BUSINESS
        const col13 = (cols[12] || "").trim(); //TIN
        const col14 = (cols[13] || "").trim(); //REFERENCE
        const col15 = (cols[14] || "").trim(); //REMARKS
        const col16 = (cols[15] || "").trim(); //QUANTITY
        const col17 = (cols[16] || "").trim(); //LOCATION
        const col18 = (cols[17] || "").trim(); //LAND1
        const col19 = (cols[18] || "").trim(); //LAND2
        const col20 = (cols[19] || "").trim(); //LAND3
        const col21 = (cols[20] || "").trim(); //LAND4
        const col22 = (cols[21] || "").trim(); //LAND5
        const col23 = (cols[22] || "").trim(); //BUILDING1
        const col24 = (cols[23] || "").trim(); //BUILDING2
        const col25 = (cols[24] || "").trim(); //BUILDING3
        const col26 = (cols[25] || "").trim(); //ROAD1
        const col27 = (cols[26] || "").trim(); //ROAD2
        const col28 = (cols[27] || "").trim(); //ROAD3
        const col29 = (cols[28] || "").trim(); //ROAD4
        const col30 = (cols[29] || "").trim(); //METHOD
        const col31 = (cols[30] || "").trim(); //FREQUENCY
        const col32 = (cols[31] || "").trim(); //START
        const col33 = (cols[32] || "").trim(); //END
        const col34 = (cols[33] || "").trim(); //MONTHLY
        const col35 = (cols[34] || "").trim(); //RATE
        const col36 = (cols[35] || "").trim(); //LIFE
        const col37 = (cols[36] || "").trim(); //SALVAGE
        
        if (!col1 || !col5 || !col6) {
            return;
        }

        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function checkReconStatement(rows) {
    let errors = [];
    rows.forEach((cols,index) => {
        const col1 = (cols[0] || "").trim(); //DATE
        const col2 = (cols[1] || "").trim(); //PARTICULARS
        const col3 = (cols[2] || "").trim(); //OTHERS
        const col4 = (cols[3] || "").trim(); //CHECK
        const col5 = (cols[4] || "").trim(); //DEBIT
        const col6 = (cols[5] || "").trim(); //CREDIT
        
        if (!col1 || (!col5 && !col6)) {
            return;
        }

        import_rows.push(cols);
        addRowImport(index, cols);
    });
}

function saveImport(e){
    if (!e) return;
    type = e.dataset.type;
    rem = e.dataset.rem;
    verifyImport(e);
    save_multi(import_target,import_rows,rem);
}

function addRowImport(index, cols, isError=false, errorMessage="", errorColIndex=null) {
    const tbody = document.getElementById("importBody");
    const tr = document.createElement("tr");

    if (isError) {
        tr.style.backgroundColor = "#ffe5e5 !important";
        tr.style.color = "red !important";
    }

    cols.forEach((val, i) => {
        const td = document.createElement("td");

        const span = document.createElement("span");
        span.textContent = val || "";
        span.style.fontSize = "0.6rem";

        const wrapper = document.createElement("div");
        wrapper.style.display = "flex";
        wrapper.style.flexDirection = "column";

        wrapper.appendChild(span);

        if (isError && errorColIndex === i && errorMessage) {
            if (errorMessage) {
                const err = document.createElement("small");
                err.textContent = errorMessage;
                err.style.color = "red";
                err.style.marginTop = "2px";
                wrapper.appendChild(err);
            }
        }

        td.appendChild(wrapper);
        tr.appendChild(td);
    });

    tbody.appendChild(tr);
}

function processPaste(text) {
    const rows = text.trim().split("\n").map(row => row.split("\t"));
    return rows
}