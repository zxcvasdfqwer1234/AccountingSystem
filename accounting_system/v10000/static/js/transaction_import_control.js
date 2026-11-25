function importFund() {
    const keys = Object.keys(ImportState.journal?.[0] || {});

    for (const i of keys) {
        const exists = ImportState.journal[34]?.[i];
        if (exists === "exists") continue;

        const j = asString(ImportState.journal[1][i]);

        if (j !== "" && !ImportState.fund[1][j]) {
            ImportState.fund[1][j] = j;

            ImportState.fund[2][j] =
                window.fund_pk?.[j] ? j : "";
        }
    }
}

function importType() {
    const keys = Object.keys(ImportState.journal?.[0] || {});

    for (const i of keys) {
        const exists = ImportState.journal[34]?.[i];
        if (exists === "exists") continue;

        const j = asString(ImportState.journal[5][i]);  

        if (j === "") continue;

        if (!ImportState.type[1][j]) {
            ImportState.type[1][j] = j;

            let mapped = "";

            switch (j) {
                case "gj": mapped = "general"; break;
                case "lj": mapped = "liquidation"; break;
                case "beg": mapped = "beginning"; break;
                case "cdj": mapped = "cash"; break;

                case "collection":
                case "collections":
                case "deposits":
                    mapped = "collection";
                    break;

                default:
                    mapped = "";
            }

            ImportState.type[2][j] =
                window.type_pk?.[j] ? j : mapped;
        }
    }
}

function importOffice() {
    const keys = Object.keys(ImportState.journal?.[0] || {});

    for (const i of keys) {
        const exists = ImportState.journal[34]?.[i];
        if (exists === "exists") continue;

        const j = asString(ImportState.journal[13][i]);

        if (j !== "" && j !== "string_none" && !ImportState.office[1][j]) {
            ImportState.office[1][j] = j;

            ImportState.office[2][j] =
                window.office_pk?.[j] ? j : "";
        }
    }
}

function importTransaction() {
    const keys = Object.keys(ImportState.journal?.[0] || {});

    for (const i of keys) {
        const exists = ImportState.journal[34]?.[i];
        if (exists === "exists") continue;

        const j = asString(ImportState.journal[24][i]);

        if (j !== "" && j !== "string_none" && !ImportState.transaction[1][j]) {
            ImportState.transaction[1][j] = j;

            ImportState.transaction[2][j] =
                window.transaction_pk?.[j] ? j : "";
        }
    }
}

function importSpecial() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[2][i]);

        if (j !== "" && !ImportState.special[1][j]) {
            ImportState.special[1][j] = j;

            ImportState.special[2][j] =
                window.special_pk?.[j] ? j : "";
        }
    }
}

function importCashflow() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    const nonCashflows = [
        "internal_transfer",
        "string_internal",
        "string_collection",
        "string_none",
        "internal_cashflow",
        "collection_cashflow",
        "non_cashflow"
    ];

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[3][i]);

        if (j !== "" && !ImportState.cashflow[1][j]) {

            if (nonCashflows.includes(j)) {
                continue;
            }
            ImportState.cashflow[1][j] = j;

            ImportState.cashflow[2][j] =
                window.cashflow_pk?.[j] || "";
        }
    }
}

function importAccount() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[4][i]);
        const k = asString(ImportState.entry[7][i]);

        if (j !== "" && !ImportState.account[1][j]) {
            ImportState.account[1][j] = j;
            ImportState.account[2][j] =
                window.account_pk?.[j] ? j : "";
        }

        if (k !== "" && !ImportState.account[1][k]) {
            ImportState.account[1][k] = k;
            ImportState.account[2][k] =
                window.account_pk?.[k] ? k : "";
        }
    }
}

function importBank() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[5][i]);

        if (j !== "" && !ImportState.bank[1][j]) {
            ImportState.bank[1][j] = j;

            ImportState.bank[2][j] =
                window.bank_pk?.[j] ? j : "";
        }
    }
}

function importTax() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[6][i]);

        if (j !== "" && !ImportState.tax[1][j]) {
            ImportState.tax[1][j] = j;

            ImportState.tax[2][j] =
                window.tax_pk?.[j] ? j : "";
        }
    }
}

function importSubsidiary() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[9][i]);
        const k = asString(ImportState.entry[4][i]);
        const l = `${j}${k}`;
        if (j !== "" && k !== "" && !ImportState.subsidiary[1][l]) {
            ImportState.subsidiary[1][l] = j;
            ImportState.subsidiary[3][l] = k;

            ImportState.subsidiary[2][l] =
                window.subsidiary_pk?.[l] ? l : "";
        }
    }
}

function importInventory() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[10][i]);
        const k = asString(ImportState.entry[4][i]);
        const l = `${j}${k}`;
        if (j !== "" && k !== "" && !ImportState.inventory[1][l]) {
            ImportState.inventory[1][l] = j;
            ImportState.inventory[3][l] = k;

            ImportState.inventory[2][l] =
                window.inventory_pk?.[l] ? l : "";
        }
    }
}

function importInvestmentProperty() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[11][i]);
        const k = asString(ImportState.entry[4][i]);
        const l = `${j}${k}`;
        if (j !== "" && k !== "" && !ImportState.property_inv[1][l]) {
            ImportState.property_inv[1][l] = j;
            ImportState.property_inv[3][l] = k;

            ImportState.property_inv[2][l] =
                window.property_inv_pk ?.[l] ? l : "";
        }
    }
}

function importProperty() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[12][i]);
        const k = asString(ImportState.entry[4][i]);
        const l = `${j}${k}`;
        if (j !== "" && k !== "" && !ImportState.property[1][l]) {
            ImportState.property[1][l] = j;
            ImportState.property[3][l] = k;

            ImportState.property[2][l] =
                window.property_pk?.[l] ? l : "";
        }
    }
}

function importIntangible() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[13][i]);
        const k = asString(ImportState.entry[4][i]);
        const l = `${j}${k}`;
        if (j !== "" && k !== "" && !ImportState.intangible[1][l]) {
            ImportState.intangible[1][l] = j;
            ImportState.intangible[3][l] = k;

            ImportState.intangible[2][l] =
                window.intangible_pk?.[l] ? l : "";
        }
    }
}

function importBio() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[14][i]);
        const k = asString(ImportState.entry[4][i]);
        const l = `${j}${k}`;
        if (j !== "" && k !== "" && !ImportState.bio[1][l]) {
            ImportState.bio[1][l] = j;
            ImportState.bio[3][l] = k;

            ImportState.bio[2][l] =
                window.bio_pk?.[l] ? l : "";
        }
    }
}

function importProgress() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[15][i]);
        const k = asString(ImportState.entry[4][i]);
        const l = `${j}${k}`;
        if (j !== "" && k !== "" && !ImportState.progress[1][l]) {
            ImportState.progress[1][l] = j;
            ImportState.progress[3][l] = k;

            ImportState.progress[2][l] =
                window.progress_pk?.[l] ? l : "";
        }
    }
}

function importOtherAssets() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[16][i]);
        const k = asString(ImportState.entry[4][i]);
        const l = `${j}${k}`;
        if (j !== "" && k !== "" && !ImportState.others[1][l]) {
            ImportState.others[1][l] = j;
            ImportState.others[3][l] = k;

            ImportState.others[2][l] =
                window.others_pk?.[l] ? l : "";
        }
    }
}

function importPriorJEV() {
    const keys = Object.keys(ImportState.entry?.[0] || {});

    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;

        const j = asString(ImportState.entry[17][i]);
        const k = asString(ImportState.entry[4][i]);
        if (j !== "" && k !== "" && !ImportState.prior_jev[1][l]) {
            ImportState.prior_jev[1][l] = l;
            ImportState.prior_jev[3][l] = k;
            
            ImportState.prior_jev[2][l] = 
                window.prior_jev_pk?.[l] ? l : "";
        }
    }
}

function importVersion6() {
    const keys = Object.keys(ImportState.entry?.[0] || {});
    let name = "";
    for (const i of keys) {
        const jev = ImportState.entry[1]?.[i];
        const exists = ImportState.journal[34]?.[jev];
        if (exists === "exists") continue;
        
        const account = asString(ImportState.entry[4][i]);
        //bank
        const bank = asString(ImportState.entry[5][i]);
        name = `${bank}${account}`;
        if (bank !== "" && account !== "" && !ImportState.bank[1][name]) {
            ImportState.bank[1][name] = name;
            ImportState.bank[2][name] = window.bank_pk?.[name] ? name : "";
            ImportState.bank[3][name] = account;
        }
        //tax
        const tax = asString(ImportState.entry[6][i]);
        name = `${tax}${account}`;
        if (tax !== "" && account !== "" && !ImportState.tax[1][tax]) {
            ImportState.tax[1][name] = name;
            ImportState.tax[2][name] = window.tax_pk?.[name] ? name : "";
            ImportState.tax[3][name] = account;
        }
        //subsidiary
        const subsidiary = asString(ImportState.entry[9][i]);
        name = `${subsidiary}${account}`;
        if (subsidiary !== "" && account !== "" && !ImportState.subsidiary[1][name]) {
            ImportState.subsidiary[1][name] = subsidiary;
            ImportState.subsidiary[2][name] = window.subsidiary_pk?.[name] ? name : "";
            ImportState.subsidiary[3][name] = account;
        }
        //inventory
        const inventory = asString(ImportState.entry[10][i]);
        name = `${inventory}${account}`;
        if (inventory !== "" && account !== "" && !ImportState.inventory[1][name]) {
            ImportState.inventory[1][name] = inventory;
            ImportState.inventory[2][name] = window.inventory_pk?.[name] ? name : "";
            ImportState.inventory[3][name] = account;
        }
        //property_inv
        const property_inv = asString(ImportState.entry[12][i]);
        name = `${property_inv}${account}`;
        if (property_inv !== "" && account !== "" && !ImportState.property_inv[1][name]) {
            ImportState.property_inv[1][name] = property_inv;
            ImportState.property_inv[2][name] = window.property_inv_pk ?.[name] ? name : "";
            ImportState.property_inv[3][name] = account;
        }
        //property
        const property = asString(ImportState.entry[12][i]);
        name = `${property}${account}`;
        if (property !== "" && account !== "" && !ImportState.property[1][name]) {
            ImportState.property[1][name] = property;
            ImportState.property[2][name] = window.property_pk ?.[name] ? name : "";
            ImportState.property[3][name] = account;
        }
        //intangible
        const intangible = asString(ImportState.entry[12][i]);
        name = `${intangible}${account}`;
        if (intangible !== "" && account !== "" && !ImportState.intangible[1][name]) {
            ImportState.intangible[1][name] = intangible;
            ImportState.intangible[2][name] = window.intangible_pk?.[name] ? name : "";
            ImportState.intangible[3][name] = account;
        }
        //bio
        const bio = asString(ImportState.entry[12][i]);
        name = `${bio}${account}`;
        if (bio !== "" && account !== "" && !ImportState.bio[1][name]) {
            ImportState.bio[1][name] = bio;
            ImportState.bio[2][name] = window.bio_pk?.[name] ? name : "";
            ImportState.bio[3][name] = account;
        }
        //progress
        const progress = asString(ImportState.entry[12][i]);
        name = `${progress}${account}`;
        if (progress !== "" && account !== "" && !ImportState.progress[1][name]) {
            ImportState.progress[1][name] = progress;
            ImportState.progress[2][name] = window.progress_pk?.[name] ? name : "";
            ImportState.progress[3][name] = account;
        }
        //others
        const others = asString(ImportState.entry[12][i]);
        name = `${others}${account}`;
        if (others !== "" && account !== "" && !ImportState.others[1][name]) {
            ImportState.others[1][name] = others;
            ImportState.others[2][name] = window.others_pk?.[name] ? name : "";
            ImportState.others[3][name] = account;
        }
        //prior_jev
        const prior_jev = asString(ImportState.entry[17][i]);
        name = `${prior_jev}${account}`;
        if (prior_jev !== "" && account !== "" && !ImportState.prior_jev[1][name]) {
            ImportState.prior_jev[1][name] = prior_jev;
            ImportState.prior_jev[2][name] = window.prior_jev_pk?.[name] ? name : "";
            ImportState.prior_jev[3][name] = account;
        }
    }
}

function checkAccountType() {
    const keys = Object.keys(ImportState.account?.[1] || {});
    const entries = Object.keys(ImportState.entry?.[0] || {});
    const version = ImportState.version;
    if (version > 6) return;
    for (const key of keys) {
        const rawAccount = ImportState.account[1][key];
        if (!rawAccount) continue;
        const accountType = resolveType("account",rawAccount);
        switch (accountType) {
            case "bank":
                if (rawAccount !== "" && !ImportState.bank[1][rawAccount]) {
                    ImportState.bank[1][rawAccount] = rawAccount;
                    ImportState.bank[2][rawAccount] = window.bank_pk?.[rawAccount] ? rawAccount : "";
                    ImportState.bank[3][rawAccount] = "";
                }
                for (const entry of entries) {
                    const jev = ImportState.entry[1]?.[entry];
                    const exists = ImportState.journal[34]?.[jev];
                    if (exists === "exists") continue;
                    
                    const rawAccountEntry = ImportState.entry[4]?.[entry];
                    if (rawAccountEntry !== "" && rawAccountEntry === rawAccount) {
                        ImportState.entry[5][entry] = rawAccount;
                    }
                }
                break;
            case "tax":
                if (rawAccount !== "" && !ImportState.tax[1][rawAccount]) {
                    ImportState.tax[1][rawAccount] = rawAccount;
                    ImportState.tax[2][rawAccount] = window.tax_pk?.[rawAccount] ? rawAccount : "";
                    ImportState.tax[3][rawAccount] = "";
                }
                for (const entry of entries) {
                    const jev = ImportState.entry[1]?.[entry];
                    const exists = ImportState.journal[34]?.[jev];
                    if (exists === "exists") continue;

                    const rawAccountEntry = ImportState.entry[4]?.[entry];
                    if (rawAccountEntry !== "" && rawAccountEntry === rawAccount) {
                        ImportState.entry[6][entry] = rawAccount;
                    }
                }
                break;

        }
    }
}

async function updateAccountType() {
    const keys = Object.keys(ImportState.entry?.[0] || {});
    const version = ImportState.version;
    let name = "";
    let jev = "";

    if (version > 6) return;
    for (const key of keys) {
        const rawAccount = ImportState.entry[4][key];
        if (!rawAccount) continue;
        
        const accountType = resolveType("account",rawAccount);
        
        switch (accountType) {
            case "bank":
                const rawBank = ImportState.entry[5][key];
                if (!rawBank) {
                    name = `${rawAccount}${jev}`;
                    ImportState.entry[5][key] = name
                    if (name !== "" && !ImportState.bank[1][name]) {
                        ImportState.bank[1][name] = name;
                        ImportState.bank[2][name] = window.bank_pk?.[name] ? name : "";
                        ImportState.bank[3][name] = jev;
                    }
                }
                break;
            case "tax":
                const rawTax = ImportState.entry[6][key];
                if (!rawTax) {
                    name = `${rawTax}${jev}`;
                    ImportState.entry[6][key] = name
                    if (name !== "" && !ImportState.tax[1][name]) {
                        ImportState.tax[1][name] = name;
                        ImportState.tax[2][name] = window.tax_pk?.[name] ? name : "";
                        ImportState.tax[3][name] = jev;
                    }
                }
                break;
        }
    }
    await saveImportState();
}

function renderAllMappings() {
    checkAccountType();
    const container = document.getElementById("mapping_container");
    container.innerHTML = "";

    for (const type in mappingConfig) {
        const section = renderMappingSection(type);
        container.insertAdjacentHTML("beforeend", section);
    }

    initAllTomSelects();
}

async function removeImportState() {
    const confirmed = confirm( "Are you sure you want to remove the mapping data?\n\n" + "Deleting will remove  all of its current mapping." ); if (!confirmed) return;
    const keep = ["file", "name", "version", "journal", "entry"];
    
    Object.keys(ImportState).forEach(key => {
        if (!keep.includes(key)) {
            ImportState[key] = structuredClone(defaultImportState[key]);
        }
    });


    importFund();
    importType();
    importOffice();
    importTransaction();
    importSpecial();
    importCashflow();
    importAccount();
    if (ImportState.version > 6) {
        importBank();
        importTax();
        importSubsidiary();
        importInventory();
        importInvestmentProperty();
        importProperty();
        importIntangible();
        importBio();
        importProgress();
        importOtherAssets();
        importPriorJEV();
    } else {
        importVersion6();
    }
    await ImportState();
    renderAllMappings();
}

async function removeShortCut(type,raw) {
    if (!type && !raw) return;
    const confirmed = confirm( "Are you sure you want to delete this item?\n\n" + "Deleting it will remove its current mapping. " + "You will need to reimport and remap the CSV file to restore this item." ); if (!confirmed) return;
    delete ImportState[type][1][raw];
    delete ImportState[type][2][raw];
    const keys = Object.keys(ImportState[type]?.[0] || {});
    const version = ImportState.version;
    if (version >= 1 && version <= 6) {
        for (const key of keys) {
            switch (type) {
                case "bank":
                    ImportState.entry[key][5] = "";
                    break;
                case "tax":
                    ImportState.entry[key][6] = "";
                    break;
                case "subsidiary":
                    ImportState.entry[key][9] = "";
                    break;
                case "inventory":
                    ImportState.entry[key][10] = "";
                    break;
                case "property_inv":
                    ImportState.entry[key][11] = "";
                    break;
                case "property":
                    ImportState.entry[key][12] = "";
                    break;
                case "intangible":
                    ImportState.entry[key][13] = "";
                    break;
                case "bio":
                    ImportState.entry[key][14] = "";
                    break;
                case "progress":
                    ImportState.entry[key][15] = "";
                    break;
                case "others":
                    ImportState.entry[key][16] = "";
                    break;
                case "prior_jev":
                    ImportState.entry[key][17] = "";
                    break;
            }
        }
    }
    
    await saveImportState();
    renderAllMappings();
}

function renderMappingSection(type) {
    const config = mappingConfig[type];
    const data = ImportState[type]?.[1] || {};
    function getAccountLabel(type,raw) {
        let label = ""
        if (type === "subsidiary" || type === "inventory" || type === "property_inv" || type === "property" || type === "intangible" || type === "bio" || type === "progress" || type === "others" || type === "prior_jev") {
            const account = ImportState[type]?.[3][raw];
            const csv = ImportState[type]?.[1][raw];
            const newlabel = resolveValue("account", account);
            if (newlabel) label = `${newlabel} - ${csv}`;
        } else {
            label = raw
        }
        return label
    }

    const loadTypes = [
        "type",
        "bank",
        "tax",
        "subsidiary",
        "inventory",
        "property_inv",
        "property",
        "intangible",
        "bio",
        "progress",
        "others",
        "prior",
        "prior_jev"
    ]
    let iLabel = ""
    if (loadTypes.includes(type)) {
        iLabel = "Account changes must be loaded first to properly update this map."
    }

    const controlAccountTypes = [
        "subsidiary",
        "inventory",
        "property_inv",
        "property",
        "intangible",
        "bio",
        "progress",
        "others",
        "prior",
        "prior_jev",
    ];

    const rows = Object.keys(data)
    .filter(raw => {
        if (controlAccountTypes.includes(type)) {
            const accountRaw = ImportState[type]?.[3]?.[raw] || "";

            const accountType = resolveType("account", accountRaw);
            
            if (!accountType) {
                return true;
            }

            let aType = accountType
            if (accountType === "tax") {
                aType = "tax_subsidiary"
            }

            if (accountRaw && aType !== type) {
                return false;
            }
        }
        return true;
    })
    .map(raw => {
        return `
            <tr style="font-size: .5rem;">
                <td class="align-middle">${getAccountLabel(type,raw)}</td>
                <td>
                    <select class="map-select"
                            data-type="${type}"
                            data-raw="${raw}">
                    </select>
                </td>
                <td class=""><button class="btn btn-outline-danger btn-sm" onclick="removeShortCut('${type}','${raw}')"><i class="fas fa-trash"></i></button></td>
            </tr>
        `;
    }).join("");

    return `
        <div style="margin-bottom: 2.5rem;">
            <h6 class="mb-1">${config.label} <em class="text-danger" style="font-size:.6rem;">${iLabel}</em></h6>
            <div class="table-responsive flex-grow-1" style="overflow:auto;">
                <table class="table table-sm table-bordered">
                    <colgroup>
                        <col style="width:30%">
                        <col style="width:65%">
                        <col style="width:5%">
                    </colgroup>
                    <thead>
                        <tr>
                            <th>CSV Value</th>
                            <th>Mapped Value</th>
                            <th></th>
                        </tr>
                    </thead>
                    <tbody style="white-space: normal;">
                        ${rows || `<tr><td colspan="3" class="text-muted text-center">No data</td></tr>`}
                    </tbody>
                </table>
            </div>
        </div>
    `;
}
function initAllTomSelects() {
    let importStateChanged = false;
    document.querySelectorAll(".map-select").forEach(select => {
        const type = select.dataset.type;
        const raw = select.dataset.raw;

        const config = mappingConfig[type];

        let options = [];

        if (config.template) {
            options = getOptionsFromTemplate(config.template);
        } else {
            options = Object.keys(ImportState[type][1]).map(v => ({
                value: v,
                text: v,
            }));
        }

        let isDisabled = false;
        let disabledReason = "";

        if (type === "type") {
            if (
                raw === "gj" || raw === "general" ||
                raw === "lj" || raw === "liquidation" ||
                raw === "beg" || raw === "beginning" ||
                raw === "cdj" || raw === "cash" ||
                raw === "collections" || raw === "deposits" || raw === "collection"
            ) {
                isDisabled = true;
            }
        }
        
        if (type === "cashflow") {
            if (
                raw === "internal_transfer" ||
                raw === "string_internal" ||
                raw === "string_collection" ||
                raw === "none"
            ) {
                isDisabled = true;
            }
        }

        const accountRequiredTypes = [
            "subsidiary",
            "inventory",
            "property_inv",
            "property",
            "intangible",
            "bio",
            "progress",
            "others",
            "prior_jev"
        ];

        const mappedValue = ImportState[type]?.[2]?.[raw] || "";
        const defaultValue = ImportState[type]?.[1]?.[raw] || "";
        let selectedValue = mappedValue;

        if (accountRequiredTypes.includes(type)) {
            const accountRaw = ImportState[type]?.[3]?.[raw] || "";
            const accountType = resolveType("account",accountRaw);
            const accountParent = resolveParent("account",accountRaw);

            if (!accountType) {
                isDisabled = true;
                disabledReason = "Account not yet mapped";
            } else {
                if (type !== "prior_jev") {
                    options = options.filter(opt => opt.type === accountType && opt.account === accountParent)
                }
            }

            if (type !== "prior_jev") {
                if (!selectedValue && defaultValue) {
                    const defaultOption = options.find(opt =>
                        String(opt.text || "")
                            .toLowerCase()
                            .includes(String(defaultValue).toLowerCase())
                    );
                
                    if (defaultOption) {
                        selectedValue = defaultOption.value;
                        ImportState[type][2][raw] = selectedValue;
                        importStateChanged = true;
                    }
                }   
            }
        }

        const ts = new TomSelect(select, {
            options,
            items: selectedValue ? [selectedValue] : [],
            maxItems: 1,
            maxOptions: null,
            dropdownParent: '#filter.dropdown-menu',
            position: 'auto',
            onChange: function(value) {
                if (isDisabled) return;
                ImportState[type][2][raw] = value || "";
                saveImportState();
            }
        });

        if (isDisabled) {
            ts.disable();

            if (disabledReason) {
                const wrapper = ts.wrapper;

                const label = document.createElement("small");
                label.className = "text-muted d-block mt-1";
                label.textContent = disabledReason;

                wrapper.parentNode.appendChild(label);
            }
        }
    });
    if (importStateChanged) {
        saveImportState();
    }
}

function getOptionsFromTemplate(templateId) {
    const template = document.getElementById(templateId);
    if (!template) return [];

    return Array.from(template.querySelectorAll("option"))
        .filter(opt => opt.value !== "")
        .map(opt => ({
            value: opt.value,
            text: opt.textContent.trim(),
            type: opt.dataset.type,
            account: opt.dataset.account,
            name: opt.dataset.name,
        }));
}

function asString(v) {
    return (v === undefined || v === null) ? "" : String(v);
}
