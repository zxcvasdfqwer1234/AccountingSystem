let journal_params = null;
document.addEventListener("DOMContentLoaded", () => {
    selectedPage = "ledger";
    const sort = document.getElementById("sorts");
    const period = document.getElementById("periods");
    const fund = document.getElementById("funds");
    const account = document.getElementById("accounts");
    const tax = document.getElementById("taxes");
    const special = document.getElementById("specials");
    const zero = document.getElementById("zeroes");
    const expand = document.getElementById("expands");
    const unapproved = document.getElementById("unapproved");
    const previous = document.getElementById("previous_period");
    if (sort) {
        const saveSort = sessionStorage.getItem("filter_sort");
        if (saveSort) {sort.value = saveSort;}
    }
    if (period) {
        const savedPeriod = sessionStorage.getItem("filter_period");
        if (savedPeriod) {period.value = savedPeriod;}
    }
    if (fund) {
        const savedFund = sessionStorage.getItem("filter_fund");
        if (savedFund) {fund.value = savedFund;}
    }
    if (account) {
        const savedAccount = sessionStorage.getItem("filter_account")
        if (savedAccount) {account.value = savedAccount;}
    }
    if (tax) {
        const savedTax = sessionStorage.getItem("filter_tax")
        if (savedTax) {tax.value = savedTax;}
    }
    if (special) {
        const savedSpecial = sessionStorage.getItem("filter_special")
        if (savedSpecial) {special.value = savedSpecial;}
    }
    if (zero) {
        const savedZero = sessionStorage.getItem("filter_zero")
        if (savedZero) {zero.checked = (savedZero === "true");;}
    }
    if (expand) {
        const saveExpand = sessionStorage.getItem("filter_expand")
        if (saveExpand) {expand.checked = (saveExpand === "true");;}
    }
    if (unapproved) {
        const savedUnapproved = sessionStorage.getItem("filter_unapproved")
        if (savedUnapproved) {unapproved.checked = (savedUnapproved === "true");;}
    }
    if (previous) {
        const savedPrevious = sessionStorage.getItem("filter_previous")
        if (savedPrevious) {previous.checked = (savedPrevious === "true");;}
    }
    reloadResult(true), selectLedgers();
    if (sort) {
        sort.addEventListener("change", () => {
            sessionStorage.setItem("filter_sort", sort.value);
            reloadResult();
        });
    }
    if (period) {
        period.addEventListener("change", () => {
            sessionStorage.setItem("filter_period", period.value);
            reloadResult();
        });
    }
    if (fund) {
        fund.addEventListener("change", () => {
            sessionStorage.setItem("filter_fund", fund.value);
            reloadResult();
        });
        }
    if (account) {
        account.addEventListener("change", () => {
            sessionStorage.setItem("filter_account", account.value);
            reloadResult();
        });
        }
    if (tax) {
        tax.addEventListener("change", () => {
            sessionStorage.setItem("filter_tax", tax.value);
            reloadResult();
        });
        }
    if (special) {
        special.addEventListener("change", () => {
            sessionStorage.setItem("filter_special", special.value);
            reloadResult();
        });
    }
    if (zero) {
        zero.addEventListener("change", () => {
            sessionStorage.setItem("filter_zero", zero.checked);
            reloadResult();
        });
    }
    if (expand) {
        expand.addEventListener("change", () => {
            sessionStorage.setItem("filter_expand", expand.checked);
            reloadResult();
        });
    }
    if (unapproved) {
        unapproved.addEventListener("change", () => {
            sessionStorage.setItem("filter_unapproved", unapproved.checked);
            reloadResult();
        });
    }
    if (previous) {
        previous.addEventListener("change", () => {
            sessionStorage.setItem("filter_previous", previous.checked);
            reloadResult();
        });
    }
    document.addEventListener("click", e => {
        const row = e.target.closest("tr.row-selectable");
        if (!row || e.target.closest("input.row-check")) return;

        const checkbox = row.querySelector(".row-check");
        checkbox.checked = !checkbox.checked;
        checkbox.dispatchEvent(new Event("change", { bubbles: true }));
    });
});

function getLedgerParams() {
    params = {
        sorts: document.getElementById("sorts")?.value || "",
        periods: document.getElementById("periods")?.value || "",
        funds: document.getElementById("funds")?.value || "",
        accounts: document.getElementById("accounts")?.value || "",
        taxes: document.getElementById("taxes")?.value || "",
        specials: document.getElementById("specials")?.value || "",
        zeroes: document.getElementById("zeroes")?.checked || "",
        expands: document.getElementById("expands")?.checked || "",
        unapproved: document.getElementById("unapproved")?.checked || "",
        previous: document.getElementById("previous_periods")?.checked || "",
    };
    return params
}

async function updateLedgers(e) {
    if (!e) return;
    const url = new URL(
        e.dataset.url,
        window.location.href
    )

    url.search = "";
    const params = getLedgerParams();
    params.type = e.dataset.type;
    params.selected = [];
    document.querySelectorAll(".row-check:checked").forEach(cb => {
      params.selected.push({
        account: cb.dataset.account || "",
        control: cb.dataset.control || ""
      });
    });
    params.depreciation = document.getElementById("depreciationDate")?.value || "";

    try {
        const response = await fetch(url, {
            method: "POST",
            headers: {
                "x-requested-with": "XMLHttpRequest",
                "X-CSRFToken": getCookie("csrftoken"),
                "Content-Type": "application/json",
            },
            body: JSON.stringify(params)
        })
        const result = await response.json();
        if (result.html_depreciation) {
            const depreciationBody = document.getElementById("depreciationBody")
            if (depreciationBody) {
                depreciationBody.innerHTML = result.html_depreciation;
            }
        }
        showAlert(result.message, result.status, result.error);
    } catch (err) {
        showAlert("Error loading report.", "error");
    }
}

function loadLedgers(x=false) {
    const tableBody = document.getElementById("tableBody");
    if (tableBody) {
        tableBody.innerHTML = "";
    }

    params = getLedgerParams();
    const url = new URL(window.location.href);

    Object.keys(params).forEach(key => {
        if (params[key] !== undefined && params[key] !== null && params[key]) {
          url.searchParams.set(key, params[key]);
        }
    });
    fetch(url,{ 
        headers: { 
            "x-requested-with": "XMLHttpRequest",
        },
    })
    .then(res => res.json())
    .then(data => {
        if (tableBody) {
            tableBody.innerHTML = data.html_body;
            selectLedger(x);
        }
    });
}

function selectLedgers() {
    const check = document.getElementById('checkAll');
    if (check) {
       check.checked = sessionStorage.getItem(`ledger_checkAll`) === "true";
  
       check.addEventListener('change', function() {
        const checked = this.checked;
        sessionStorage.setItem(`ledger_checkAll`, checked);
  
        document.querySelectorAll('.row-check').forEach(cb => {
          cb.checked = checked;
          sessionStorage.setItem(`ledger_${cb.id}`, cb.checked);
        });
      });
    }
}

function selectLedger(x) {
    document.querySelectorAll('.row-check').forEach((cb,index,arr)=> {
        const key = `ledger_${cb.id}`;
        cb.checked = sessionStorage.getItem(key) === "true";
    
        cb.addEventListener("change", () => {
          sessionStorage.setItem(key, cb.checked);
        });

        if (index === arr.length - 1) {
            triggerLoadReport(x);
        }
    });
}

function createAmortization(e,event) {
    if (!e) return;
    event.preventDefault();
    url = e.dataset.url;

    const depreciationBody = document.getElementById("depreciationBody")
    const depreciationTotal = document.getElementById("depreciationTotal");
    if (!depreciationBody) return;

    const date = document.getElementById("depreciationDate")?.value || "";

    const funds = document.getElementById("funds")?.value || "";
    const specials = document.getElementById("specials")?.value || "";

    const account = document.getElementById("account");
    const accountTS = account?.tomselect;
  
    const expense = document.getElementById("expense");
    const expenseTS = expense?.tomselect;

    const entries = [];
    const rows = depreciationBody.querySelectorAll("tr");

    rows.forEach((row, index) => {
        const life = row.querySelector(".elapsedMonths")
        const prior = row.querySelector(".priorPeriod");
        const current = row.querySelector(".currentPeriod");
        
        const priorAmount = Math.round(parseFloat((prior?.dataset.amount || "0").replace(/,/g, "")) * 100) / 100;
        const currentAmount = Math.round(parseFloat((current?.dataset.amount || "0").replace(/,/g, "")) * 100) / 100;

        if (priorAmount !== 0) {
            const rowData = {
                id: `row_${index}`,
                special: specials,
                account: accountTS?.getValue() || "",
                account_type: accountTS?.input?.dataset.account_type || "",
                control_name: row.dataset.item || "",
                control_life: life?.dataset.months || 0,
                control_particulars: "Depreciation",

                debitAmount: "",
                debitFormula: "",
                creditAmount: priorAmount.toString(),
                creditFormula: "",

                isRem: false,
                rem_id: "",
                rem_rem: "",
                rem_type: "",
                rem_name: "",
                rem_number: "",
            };

            entries.push(rowData);
        }

        if (currentAmount !== 0) {
            const rowData = {
                id: `row_${index}`,
                special: specials,
                account: accountTS?.getValue() || "",
                account_type: accountTS?.input?.dataset.account_type || "",
                control_name: row.dataset.item || "",
                control_life: life?.dataset.months || 0,
                control_particulars: "Depreciation",

                debitAmount: "",
                debitFormula: "",
                creditAmount: currentAmount.toString(),
                creditFormula: "",

                isRem: false,
                rem_id: "",
                rem_rem: "",
                rem_type: "",
                rem_name: "",
                rem_number: "",
            };

            entries.push(rowData);
        }
    });
    
    const totalCurrent = Math.round(parseFloat((depreciationTotal?.dataset.amount_current || "0").replace(/,/g, "")) * 100) / 100;
    if (totalCurrent !== 0) {
        const rowData = {
            id: `row_c${entries.length}`,
            special: specials,
            account: expenseTS?.getValue() || "",
            account_type: expenseTS?.input?.dataset.account_type || "",
            control_name: "",
            control_particulars: "Depreciation",
    
            debitAmount: totalCurrent.toString(),
            debitFormula: "",
            creditAmount: "",
            creditFormula: "",
    
            isRem: false,
            rem_id: "",
            rem_rem: "",
            rem_type: "",
            rem_name: "",
            rem_number: "",
        };
    
        entries.push(rowData);
    }
    
    const totalPrior = Math.round(parseFloat((depreciationTotal?.dataset.amount_prior || "0").replace(/,/g, "")) * 100) / 100;
    if (totalPrior !== 0) {
        const rowData = {
            id: `row_p${entries.length}`,
            special: specials,
            account: depreciationTotal?.dataset.prior || "",
            account_type: "",
            prior_name: expenseTS?.getValue() || "",
            jev_name: "",
    
            debitAmount: totalPrior.toString(),
            debitFormula: "",
            creditAmount: "",
            creditFormula: "",
    
            isRem: false,
            rem_id: "",
            rem_rem: "",
            rem_type: "",
            rem_name: "",
            rem_number: "",
        };
    
        entries.push(rowData);
    }
    
    sessionStorage.removeItem("new_regular_entries");
    sessionStorage.removeItem("entries");
    sessionStorage.removeItem("rowCounter");
    Object.keys(sessionStorage)
        .filter(k => k.startsWith("new_regular_form_"))
        .forEach(k => sessionStorage.removeItem(k));

    sessionStorage.setItem("new_regular_form_fund",funds);
    sessionStorage.setItem("new_regular_form_book","general");
    sessionStorage.setItem("new_regular_form_date",depreciationDate?.value);
    sessionStorage.setItem("new_regular_entries",JSON.stringify(entries));

    if (url) {window.open(url, "_blank");}
}

function formatNumber(num) {
    if (num === null || num === undefined || num === "" || num === "-") {
        return "";
    }

    if (num === 0) {
        return "-";
    }

    num = Number(num);

    if (isNaN(num)) return "-";

    return new Intl.NumberFormat(undefined, {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(num);
}