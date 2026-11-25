let journal_params = null;
let recon_type = null

document.addEventListener("DOMContentLoaded", () => {
    selectedPage = "recon";
    const cutoff = document.getElementById("cutoffs");
    const bank = document.getElementById("banks");
    const unapproved = document.getElementById("unapproved");
    if (cutoff) {
        const saveCutoff = sessionStorage.getItem("filter_cutoff");
        if (saveCutoff) {cutoff.value = saveCutoff;}
    }
    if (bank) {
        const saveBank = sessionStorage.getItem("filter_bank");
        if (saveBank) {bank.value = saveBank;}
    }
    if (unapproved) {
        const savedUnapproved = sessionStorage.getItem("filter_unapproved")
        if (savedUnapproved) {unapproved.checked = (savedUnapproved === "true");;}
    }
    reloadResult();
    if (cutoff) {
        cutoff.addEventListener("change", () => {
            sessionStorage.setItem("filter_cutoff", cutoff.value);
            reloadResult();
        });
    }
    if (bank) {
        bank.addEventListener("change", () => {
            sessionStorage.setItem("filter_bank", bank.value);
            reloadResult();
        });
    }
    if (unapproved) {
        unapproved.addEventListener("change", () => {
            sessionStorage.setItem("filter_unapproved", unapproved.checked);
            reloadResult();
        });
    }
    
    document.addEventListener("click", e => {
        const row = e.target.closest("td.row-selectable");
        if (!row || e.target.closest("input.row-check")) return;

        const checkbox = row.querySelector(".row-check");
        checkbox.checked = !checkbox.checked;
        checkbox.dispatchEvent(new Event("change", { bubbles: true }));
    });

});

function getReconParams() {
    params = {
        cutoffs: document.getElementById("cutoffs")?.value || "",
        banks: document.getElementById("banks")?.value || "",
        unapproved: document.getElementById("unapproved")?.checked || "",
    };
    return params
}

function loadRecon() {
    const bankBody = document.getElementById("tableBankBody");
    const bookBody = document.getElementById("tableBookBody");

    params = getReconParams();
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
        if (bankBody) {
            bankBody.innerHTML = data.bank_body;
        }
        if (bookBody) {
            bookBody.innerHTML = data.book_body;
        }
    });
    triggerLoadReport();
}

async function updateRecon(e) {
    if (!e) return;
    const url = new URL(
        e.dataset.url,
        window.location.href
    )
    
    let loadBody = null;
    if (e.dataset.type == "book") {
        loadBody = document.getElementById("tableBankBody");
    } else {
        loadBody = document.getElementById("tableBookBody");
    }
    if (!loadBody) return;
    url.search = "";
    const params = getReconParams();
    params.type = e.dataset.type;
    params.selected = [];
    loadBody.querySelectorAll(".row-check:checked").forEach(cb => {
      params.selected.push({
        recon: cb.dataset.recon || "",
      });
    });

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
        showAlert(result.message, result.status, result.error);
    } catch (err) {
        showAlert("Error loading report.", "error");
    }
}