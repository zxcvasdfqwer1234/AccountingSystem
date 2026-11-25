window.fund_pk = {};
window.type_pk = {};
window.office_pk = {};
window.transaction_pk = {};
window.special_pk = {};
window.cashflow_pk = {};
window.account_pk = {};
window.bank_pk = {};
window.tax_pk = {};
window.subsidiary_pk = {};
window.inventory_pk = {};
window.property_inv_pk = {};
window.property_pk = {};
window.intangible_pk = {};
window.bio_pk = {};
window.progress_pk = {};
window.others_pk = {};
window.prior_jev_pk = {};


//NEW START
const IMPORT_DB_NAME = "AccountingImportDB";
const IMPORT_DB_VERSION = 1;
const IMPORT_STORE_NAME = "ImportState";

function openImportDB() {
    return new Promise((resolve, reject) => {
        const request = indexedDB.open(IMPORT_DB_NAME,IMPORT_DB_VERSION);
        request.onupgradeneeded = function (event) {
            const db = event.target.result;
            if (!db.objectStoreNames.contains(IMPORT_STORE_NAME)) {db.createObjectStore(IMPORT_STORE_NAME);}
        };
        request.onsuccess = function () {resolve(request.result);};
        request.onerror = function () {reject(request.error);};
    });
}

async function saveImportDB(data) {
    const db = await openImportDB();
    return new Promise((resolve, reject) => {
        const transaction = db.transaction(IMPORT_STORE_NAME,"readwrite");
        const store = transaction.objectStore(IMPORT_STORE_NAME);
        store.put(data, "data");
        transaction.oncomplete = function () {db.close(); resolve(true);};
        transaction.onerror = function () {db.close();reject(transaction.error);};
    });
}

async function loadImportDB() {
    const db = await openImportDB();
    return new Promise((resolve, reject) => {
        const transaction = db.transaction(IMPORT_STORE_NAME,"readonly");
        const store = transaction.objectStore(IMPORT_STORE_NAME);
        const request = store.get("data");
        request.onsuccess = function () {db.close();resolve(request.result || null);};
        request.onerror = function () {db.close();reject(request.error);};
    });
}

async function restoreImportFromDB() {
    try {
        const saved = await loadImportDB();
        if (!saved) {
            ImportState = structuredClone(defaultImportState);
            return;
        }
        ImportState = structuredClone(defaultImportState);
        if (saved.mappings) {
            mergeImportState(
                ImportState,
                saved.mappings,
                [
                    "journal",
                    "entry",
                    "file",
                    "name",
                    "version"
                ]
            );
        }
        ImportState.file = saved.file || "";
        ImportState.name = saved.name || "";
        ImportState.version = saved.version || "0";
        if (saved.csv) {
            await importCSV(saved.csv,false);
            return;
        }
    } catch (error) {
        console.error(
            "Failed to restore import from IndexedDB:",
            error
        );

        ImportState = structuredClone(defaultImportState);
    }
}

async function removeImportCSV() {
    if (!confirm("Are you sure you want to remove all imported CSV data?")) return;

    try {
        ImportState = structuredClone(defaultImportState);
        sessionStorage.removeItem("ImportState");
        const db = await openImportDB();

        await new Promise((resolve, reject) => {
            const transaction = db.transaction(IMPORT_STORE_NAME, "readwrite");
            const store = transaction.objectStore(IMPORT_STORE_NAME);

            const request = store.clear();

            request.onsuccess = resolve;
            request.onerror = () => reject(request.error);

            transaction.oncomplete = () => {
                db.close();
            };

            transaction.onerror = () => reject(transaction.error);
        });

        restoreUI();
        renderAllMappings();
        renderJournalTable();

        console.log("All import data removed.");
    } catch (error) {
        console.error("Failed to remove import data:", error);
    }
}

async function removeImportMappings() {
    if (!confirm("Are you sure you want to remove all current mappings?")) return;

    try {
        const protectedKeys = [
            "journal",
            "entry",
            "file",
            "name",
            "version"
        ];

        for (const key of Object.keys(ImportState)) {
            if (protectedKeys.includes(key)) continue;

            ImportState[key] = structuredClone(defaultImportState[key]);
        }

        await saveImportState();

        sessionStorage.setItem("ImportState",JSON.stringify(ImportState));

        initMappings();
        restoreUI();
        renderAllMappings();
        renderJournalTable();

        console.log("Import mappings removed.");
    } catch (error) {
        console.error("Failed to remove import mappings:", error);
    }
}

//OLD START
document.addEventListener('DOMContentLoaded', function () {
    const tbody = document.getElementById("journal_table_body");
    const checkAll = document.getElementById("check_all");
    checkAll.addEventListener("change", function () {
        const rowChecks = tbody.querySelectorAll(".row-check");
        rowChecks.forEach(cb => cb.checked = checkAll.checked);
    });
});

const mappingConfig = {
    fund: { label: "Fund", template: "fund_template_bulk" },
    office: { label: "Office", template: "office_template_bulk" },
    transaction: { label: "Transaction", template: "transaction_template_bulk" },

    special: { label: "Special", template: "special_template_bulk" },
    cashflow: { label: "Cashflow", template: "cashflow_template_bulk" },
    account: { label: "Account", template: "account_template_bulk" },

    type: { label: "Journal Type", template: "book_template_bulk" },
    bank: { label: "Bank", template: "bank_template_bulk" },
    tax: { label: "Tax", template: "tax_template_bulk" },
    subsidiary: { label: "Subsidiary", template: "subsidiary_template_bulk" },
    inventory: { label: "Inventory", template: "inventory_template_bulk" },
    property_inv: { label: "Investment Property", template: "property_inv_template_bulk" },
    property: { label: "Property, Plant, and Equipment", template: "property_template_bulk" },
    intangible: { label: "Intangible Property", template: "intangible_template_bulk" },
    bio: { label: "Bio Assets", template: "bio_template_bulk" },
    progress: { label: "Construction in Progress", template: "progress_template_bulk" },
    others: { label: "Other Assets", template: "others_template_bulk" },
    prior: { label: "Prior Account Adjusted", template: "account_template_bulk" },
    prior_jev: { label: "Prior JEV Reference", template: "jev_template_bulk" },
};

const defaultImportState = {
    file: "",
    name: "",
    version: "0",

    fund: { 1: {}, 2: {} },
    type: { 1: {}, 2: {} },
    office: { 1: {}, 2: {} },
    transaction: { 1: {}, 2: {} },
    special: { 1: {}, 2: {} },
    cashflow: { 1: {}, 2: {} },
    account: { 1: {}, 2: {} },

    bank: { 1: {}, 2: {}, 3: {} },
    tax: { 1: {}, 2: {}, 3: {} },

    subsidiary: { 1: {}, 2: {}, 3: {} },
    inventory: { 1: {}, 2: {}, 3: {} },
    property_inv: { 1: {}, 2: {}, 3: {} },
    property: { 1: {}, 2: {}, 3: {} },
    intangible: { 1: {}, 2: {}, 3: {} },
    bio: { 1: {}, 2: {}, 3: {} },
    progress: { 1: {}, 2: {}, 3: {} },
    others: { 1: {}, 2: {}, 3: {} },
    prior_jev: { 1: {}, 2: {}, 3: {} },

    journal: Array.from({ length: 35 }, () => ({})),
    entry: Array.from({ length: 37 }, () => ({}))
};

let ImportState = loadImportState();

document.addEventListener("DOMContentLoaded", async () => {
    await restoreImportFromDB();
    initMappings();
    restoreUI();
    restoreData();
});

function saveMappings() {
    try {
        const mappings = {};
        for (const key in ImportState) {
            if (
                key !== "journal" &&
                key !== "entry" &&
                key !== "file" &&
                key !== "name" &&
                key !== "version" &&
                key !== "type" &&
                key !== "bank" &&
                key !== "tax"
            ) {
                mappings[key] = structuredClone(ImportState[key]);
            }
        }
        const text = JSON.stringify(mappings, null, 2);
        const blob = new Blob([text], {
            type: "application/json"
        });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "import_mappings.json";
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
    } catch (err) {
        console.error("Failed to save mappings:", err);
    }
}

function mergeImportState(target, source, protectedKeys = []) {
    for (const key of Object.keys(source)) {
        if (protectedKeys.includes(key)) {
            continue;
        }
        const sourceValue = source[key];
        const targetValue = target[key];

        if (
            sourceValue &&
            typeof sourceValue === "object" &&
            !Array.isArray(sourceValue) &&
            targetValue &&
            typeof targetValue === "object" &&
            !Array.isArray(targetValue)
        ) {
            mergeImportState(targetValue, sourceValue, protectedKeys);
        }
        else {
            target[key] = structuredClone(sourceValue);
        }
    }
    return target;
}

async function restoreMappings(file) {
    const reader = new FileReader();
    reader.onload = async function (e) {
        try {
            const importedMappings = JSON.parse(e.target.result);
            if (
                !importedMappings ||
                typeof importedMappings !== "object" ||
                Array.isArray(importedMappings)
            ) {
                throw new Error("Invalid mappings file.");
            }
            const protectedKeys = [
                "journal",
                "entry",
                "file",
                "name",
                "version"
            ];
            mergeImportState(ImportState,importedMappings,protectedKeys
            );
            await saveImportState();
            initMappings();
            restoreUI();
            renderAllMappings(); 
            renderJournalTable();
            console.log("Mappings restored successfully.");
        } catch (error) {
            console.error("Failed to restore mappings:", error);
            alert("Invalid mappings file.");
        }
    };
    reader.onerror = function () {
        console.error("Failed to read mappings file.");
        alert("Failed to read mappings file.");
    };
    reader.readAsText(file);
}

function importMappings() {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = ".json,application/json";
    input.onchange = function () {
        const file = input.files[0];
        if (!file) return;
        restoreMappings(file);
    };
    input.click();
}

function loadImportState() {
    const saved = sessionStorage.getItem("ImportState");

    if (!saved) return structuredClone(defaultImportState);

    try {
        const parsed = JSON.parse(saved);
        const restored = structuredClone(defaultImportState);
        for (const key in restored) {
            if (parsed.hasOwnProperty(key) && parsed[key] !== undefined) {
                restored[key] = parsed[key];
            }
        }
        
        return restored;

    } catch (e) {
        return structuredClone(defaultImportState);
    }
}

async function saveImportEntries(e) {
    if (!confirm("Are you sure you want to importing selected data?")) return;
    if (!e) return;
    e.disabled = true;

    const imports = JSON.stringify(ImportState);

    const selected = Array.from(
        document.querySelectorAll(".import-check:checked")
    ).map(cb => cb.dataset.id);

    if (selected.length === 0) {
        showAlert("Please select at least one item to import.", "error");
        e.disabled = false;
        return;
    }
    try {
        const response = await fetch(e.dataset.url, {
            method: "POST",
            body: JSON.stringify({
                imports: imports,
                selected: selected
            }),
            headers: {
                "X-Requested-With": "XMLHttpRequest",
                "X-CSRFToken": getCookie("csrftoken")
            }
        });

        const result = await response.json();

        showAlert(
            result.message,
            result.status,
            result.error
        );

        if (result.status === "success") {
            sessionStorage.setItem(
                "ImportSucceeded",
                JSON.stringify(result.succeeded || [])
            );

            await importCheck();
            initMappings();
            restoreUI();
            restoreData();
        }

    } catch (err) {
        showAlert("Error.", "error");
        console.error(err);
    }

    e.disabled = false;
}

function restoreUI(){
    const label = document.getElementById("importLabel");
    if (!label) return;

    if (ImportState.file && ImportState.name) {
        label.textContent = `File version: ${ImportState.file} (${ImportState.version}) | ${ImportState.name}`;
    }
}

async function restoreData(){
    updateAccountType();
    renderAllMappings();
    renderJournalTable();
}

function parseCSVLine(line) {
    const cols = [];
    let current = "";
    let inQuotes = false;

    for (let i = 0; i < line.length; i++) {
        const char = line[i];

        if (char === '"') {
            inQuotes = !inQuotes;
        } else if (char === "," && !inQuotes) {
            cols.push(current.trim());
            current = "";
        } else {
            current += char;
        }
    }

    cols.push(current.trim());
    return cols;
}

async function selectCSV(input) {
    const file = input.files?.[0];
    if (!file) return;

    const result = await importCSV(file);
}

async function importCSV(file, save = true) {
    if (save) {
        await saveImportState(file);
    }

    const text = await file.text();
    const lines = text.split(/\r?\n/);

    let keyLine = 0;

    ImportState.journal = Array.from({ length: 35 }, () => ({}));
    ImportState.entry = Array.from({ length: 37 }, () => ({}));

    ImportState.file = "";
    ImportState.name = "";
    ImportState.version = "0";

    let version_export_shown=false;
    function version_show() {
        if (version_export_shown) return;
        
        const label = document.getElementById("importLabel");
        if (label) {
            label.textContent = `File version: ${ImportState.file} (${ImportState.version}) | ${file.name}`;
        }
        version_export_shown=true;
    }

    for (let line of lines) {
        if (!line.trim()) continue;

        const cols = parseCSVLine(line);

        const keyType = (cols[0] || "").trim();
        const key = (cols[1] || "").trim();

        keyLine++;

        if (keyType === "version") {
            const v = parseInt(key);

            ImportState.file = v;
            ImportState.name = file.name;

            if (v > 10000 && v < 10100) {
                ImportState.version = "1";
            } else if (v >= 10100 && v < 10120) {
                ImportState.version = "2";
            } else if (v >= 10121 && v < 10130) {
                ImportState.version = "3";
            } else if (v >= 10131) {
                ImportState.version = "";
            } else {
                ImportState.version = "0";
            }
        }
        
        if (keyType === "version_export") {
            ImportState.version = key || "0";
        }
        if (ImportState.version === "1") {
            addImportV1(cols, key);
        } else if (ImportState.version === "2") {
            addImportV2(cols, key);
        } else if (ImportState.version === "3") {
            addImportV3(cols, key);
        } else if (ImportState.version === "4") {
            addImportV4(cols, key);
        } else if (ImportState.version === "5") {
            addImportV5(cols, key);
        } else if (ImportState.version === "6") {
            addImportV6(cols, key);
        } else if (ImportState.version === "7") {
            addImportV7(cols, key);
        }
        version_show();
    }

    await importCheck();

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

    restoreData();

    await saveImportState(file);

    return ImportState;
}

async function saveImportState(csvFile = null) {
    try {
        const mappings = {};
        for (const key in ImportState) {
            if (
                key !== "journal" &&
                key !== "entry" &&
                key !== "file" &&
                key !== "name" &&
                key !== "version"
            ) {
                mappings[key] = structuredClone(ImportState[key]);
            }
        }
        const data = await loadImportDB() || {};
        data.mappings = mappings;
        if (csvFile) {
            data.csv = csvFile;
        }
        data.file = ImportState.file;
        data.name = ImportState.name;
        data.version = ImportState.version;
        await saveImportDB(data);
    } catch (error) {
        console.error("Failed to save ImportState:", error);
    }
}

async function importCheck() {
    const tbody = document.getElementById("journal_table_body");
    const url = tbody.dataset.url;
    try {
        const response = await fetch(url);
        const result = await response.json();
        const existing = new Set((result.existing || []).map(x => `${x.journal_import}|${x.journal_year}`));

        const keys = Object.keys(ImportState.journal?.[0] || {});
        for (const i of keys) {
            const journalYear = new Date(ImportState.journal[2][i]).getFullYear();
            if (existing.has(`${i}|${journalYear}`)) {
                ImportState.journal[34][i] = "exists";
            }
        }
        return result;
    } catch (err) {
        console.error("Checking failed:", err);
        return false;
    }
}

function fixImport(value = "") {
    if (value.startsWith('"') && value.endsWith('"')) {
        return value.slice(1, -1);
    }
    return value;
}

function fixImportV5(value = "") {
    let temp = value;

    if (temp.startsWith('"') && temp.endsWith('"')) {
        temp = temp.slice(1, -1);
    }

    temp = temp.replace(/""/g, '"');

    temp = temp.replace(/\[NEWLINE\]/g, "\n");

    return temp;
}

function randomString(length = 6) {
    const chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
    let result = "";
    for (let i = 0; i < length; i++) {
        result += chars.charAt(Math.floor(Math.random() * chars.length));
    }
    return result;
}

function formatDate(dateStr) {
    if (!dateStr) return "-";

    const d = new Date(dateStr);
    if (isNaN(d)) return dateStr;

    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const dd = String(d.getDate()).padStart(2, "0");
    const yyyy = d.getFullYear();

    return `${mm}/${dd}/${yyyy}`;
}

function resolveValue(type, raw) {
    const mapped = ImportState[type]?.[2]?.[raw];
    const csv = ImportState[type]?.[1]?.[raw];
    switch (type) {
        case "subsidiary":
            raw = csv;
            break;
        case "inventory":
            raw = csv;
            break;
        case "property_inv":
            raw = csv;
            break;
        case "property":
            raw = csv;
            break;
        case "intangible":
            raw = csv;
            break;
        case "bio":
            raw = csv;
            break;
        case "progress":
            raw = csv;
            break;
        case "others":
            raw = csv;
            break;
        case "prior_jev":
            raw = csv;
            break;                                               
        default:
            raw = raw;
    }

    if (!mapped) return raw;

    const config = mappingConfig[type];
    if (!config.template) return mapped;

    const template = document.getElementById(config.template);
    const opt = template?.querySelector(`option[value="${mapped}"]`);

    return opt ? opt.textContent.trim() : mapped;
}

function resolveLabel(type, raw) {
    const csv = ImportState[type]?.[1]?.[raw];
    const mapped = ImportState[type]?.[2]?.[raw];
    const account = ImportState[type]?.[3]?.[raw];

    if (!mapped) return csv;

    const config = mappingConfig[type];
    if (!config.template) return mapped;

    const template = document.getElementById(config.template);
    const opt = template?.querySelector(`option[value="${mapped}"]`);

    return opt ? opt.textContent.trim() : mapped;
}

function resolveType(type,raw) {
    const mapped = ImportState[type]?.[2]?.[raw];
    if (type !== "account") return;
    if (!mapped) return "";
    
    const option = document.querySelector(`#account_template_bulk option[value="${mapped}"]`);
    const accountType = option?.dataset.valueType || "";

    return accountType;
}

function resolveParent(type,raw) {
    const mapped = ImportState[type]?.[2]?.[raw];
    if (type !== "account") return;
    if (!mapped) return "";
    
    const option = document.querySelector(`#account_template_bulk option[value="${mapped}"]`);
    const accountType = option?.dataset.valueParent || "";

    return accountType;
}

function renderSelect(type, oldValue, name, extraClass = "") {
    const config = mappingConfig[type];

    const template = document.getElementById(config?.template);

    const oldText = oldValue || "-";

    let options = `<option value="" selected>${oldText}</option>`;

    if (template) {
        template.querySelectorAll("option").forEach(opt => {
            if (!opt.value) return;

            const value = opt.value;
            const text = opt.textContent.trim();

            if (text === oldText) return;

            options += `<option value="${value}">${text}</option>`;
        });
    }
    if (type == "account") {
        return `<select class="form-select ${extraClass}" name="${name}" data-old-value="${oldValue || ""}" disabled>${options}</select>`;
    } else {
        return `<select class="form-select ${extraClass}" name="${name}" data-old-value="${oldValue || ""}">${options}</select>`;
    }
}

function renderJournalTable() {
    const tbody = document.getElementById("journal_table_body");
    const renderImported = document.getElementById("renderImported");
    tbody.innerHTML = "";

    const journalKeys = Object.keys(ImportState.journal?.[0] || {});

    if (!journalKeys.length) {
        tbody.innerHTML = `<tr><td colspan="18" class="text-center text-muted py-4">No transactions found</td></tr>`;
        return;
    }

    const succeeded = JSON.parse(sessionStorage.getItem("ImportSucceeded") || "[]");
    const succeededSet = new Set(succeeded.map(String));
    const frag = document.createDocumentFragment();

    for (const i of journalKeys) {

        const exists = ImportState.journal[34]?.[i];
        const imported = succeededSet.has(String(i)) || exists;

        if (!renderImported.checked && imported) {
            continue;
        }

        const fund = resolveValue("fund", ImportState.journal[1]?.[i]);
        const date = ImportState.journal[2]?.[i];
        const jev = ImportState.journal[3]?.[i];

        const typeRaw = ImportState.journal[5]?.[i];
        const type = typeRaw === "ckdj"
            ? resolveValue("bank", ImportState.journal[6]?.[i])
            : resolveValue("type", typeRaw);

        const office = resolveValue("office", ImportState.journal[13]?.[i]);
        const transaction = resolveValue("transaction", ImportState.journal[24]?.[i]);
        const name = ImportState.journal[12]?.[i];
        const particulars = ImportState.journal[14]?.[i];
        const obr = ImportState.journal[15]?.[i];

        const row = document.createElement("tr");
        row.className = "journal-row";
        row.dataset.journalToken = i;
        row.style.fontSize = ".7rem";

        row.innerHTML = `
            <td>
                ${imported
                    ? `<span>${i}</span>`
                    : `<button type="button" class="btn btn-link p-0 journal-expand-btn" style="font-size: .7rem;" data-id="${i}">${i}</button>`
                }
            </td>
            <td>${formatDate(date)}</td>
            <td>${fund || "-"}</td>
            <td>${type || "-"}</td>
            <td>${jev || "-"}</td>
            <td>${office || "-"}</td>
            <td>${transaction || "-"}</td>
            <td>${obr || "-"}</td>
            <td>${name || "-"}</td>
            <td>${particulars || "-"}</td>
            ${imported ? "" : `<td><input type="checkbox" class="row-check import-check" data-id="${i}"></td>`}
        `;

        frag.appendChild(row);

        if (imported) {
            const msg = document.createElement("tr");
            msg.className = "entry-container-row";
            msg.dataset.journalToken = i;
            msg.innerHTML = `<td colspan="8" class="text-muted small">Transaction has already been imported. If this is not true, manually add the entries.</td>`;
            frag.appendChild(msg);
        }
    }

    tbody.appendChild(frag);
}

function getEntryRows(journalToken) {
    let html = "";

    const entryKeys = Object.keys(ImportState.entry?.[0] || {});

    for (const entryToken of entryKeys) {
        if (String(ImportState.entry[1]?.[entryToken]) !== String(journalToken)) continue;

        const specialRaw = ImportState.entry[2]?.[entryToken] || "";
        const cashflowRaw = ImportState.entry[3]?.[entryToken] || "";
        const accountRaw = ImportState.entry[4]?.[entryToken] || "";

        const special = resolveValue("special", specialRaw);
        const cashflow = resolveValue("cashflow", cashflowRaw);
        const account = resolveValue("account", accountRaw);
        const accountType = resolveType("account", accountRaw);

        let control = "";
        let controlParticulars = "";

        const controlMap = {
            bank: [5, "bank"],
            tax: [6, "tax"],
            subsidiary: [9, "subsidiary"],
            inventory: [10, "inventory"],
            property_inv: [11, "property_inv"],
            property: [12, "property"],
            intangible: [13, "intangible"],
            bio: [14, "bio"],
            progress: [15, "progress"],
            others: [16, "others"]
        };

        if (controlMap[accountType]) {
            const [index, type] = controlMap[accountType];
            const raw = ImportState.entry[index]?.[entryToken] || "";
            control = resolveValue(
                type,
                ["subsidiary","inventory","property_inv","property",
                 "intangible","bio","progress","others"].includes(type)
                    ? `${raw}${accountRaw}`
                    : raw
            );
            controlParticulars = ImportState.entry[18]?.[entryToken] || "";
        }

        if (accountType === "prior" || accountType === "policy") {
            control = resolveValue("account", ImportState.entry[7]?.[entryToken] || "");
            controlParticulars = resolveValue(
                "prior_jev",
                `${ImportState.entry[17]?.[entryToken] || ""}${accountRaw}`
            );
        }

        const debit = ImportState.entry[19]?.[entryToken] || "";
        const credit = ImportState.entry[20]?.[entryToken] || "";

        html += `
            <tr class="entry-row" data-entry-token="${entryToken}" style="font-size:.7rem">
                <td>${entryToken}</td>
                <td>${special || "-"}</td>
                <td>${account || "-"}</td>
                <td>${cashflow || "-"}</td>
                <td>${control || "-"}</td>
                <td>${controlParticulars || "-"}</td>
                <td class="text-end">${formatCurrency(debit)}</td>
                <td class="text-end">${formatCurrency(credit)}</td>
            </tr>
        `;
    }

    return html || `
        <tr>
            <td colspan="8" class="text-center text-muted">
                No entries found.
            </td>
        </tr>
    `;
}

document.addEventListener("click", function (e) {
    const btn = e.target.closest(".journal-expand-btn");
    if (!btn) return;

    const id = btn.dataset.id;
    let row = document.querySelector(`.entry-container-row[data-journal-token="${id}"]`);

    if (row) {
        row.hidden = !row.hidden;
        btn.textContent = row.hidden ? id : `${id} ▲`;
        return;
    }

    row = document.createElement("tr");
    row.className = "entry-container-row";
    row.dataset.journalToken = id;

    row.innerHTML = `
        <td colspan="18" class="p-0">
            <div class="table-responsive p-3">
                <table class="table table-sm mb-0">
                    <thead>
                        <tr>
                            <th>Entry ID</th>
                            <th>Special Account</th>
                            <th>Account</th>
                            <th>Cashflow</th>
                            <th>Control</th>
                            <th>Particulars</th>
                            <th class="text-end">Debit</th>
                            <th class="text-end">Credit</th>
                        </tr>
                    </thead>
                    <tbody>${getEntryRows(id)}</tbody>
                </table>
            </div>
        </td>
    `;

    document.querySelector(`.journal-row[data-journal-token="${id}"]`).after(row);
    btn.textContent = `${id} ▲`;
});

function buildLookup(type) {
    const config = mappingConfig[type];
    if (!config?.template) return;

    const template = document.getElementById(config.template);
    if (!template) return;

    const map = {};

    template.querySelectorAll("option").forEach(opt => {
        if (!opt.value) return;
        map[opt.value] = opt.textContent.trim();
    });

    window[`${type}_map`] = map;
}

function initMappings() {
    Object.keys(mappingConfig).forEach(buildLookup);
}

function formatCurrency(value) {
    if (value === null || value === undefined || value === "") {
        return "-";
    }

    const number = Number(String(value).replace(/,/g, ""));

    if (isNaN(number) || number === 0) {
        return "-";
    }

    return number.toLocaleString("en-US", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
}