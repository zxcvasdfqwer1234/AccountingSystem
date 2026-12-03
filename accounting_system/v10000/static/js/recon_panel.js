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
    const type = e.dataset.type;
    const isClear = ["multi_clearEntryBook", "multi_clearEntryBank"].includes(type);
    const confirmation = await reconConfirmation(type);
    if (!confirmation) return;
    let loadBody = null;
    if (e.dataset.recon == "book") {
        loadBody = document.getElementById("tableBookBody");
    } else {
        loadBody = document.getElementById("tableBankBody");
    }
    if (!loadBody) return;
    url.search = "";
    const params = getReconParams();
    params.type = e.dataset.type;
    params.selected = [];
    if (isClear) {
        params.date_cleared = confirmation;
    }
    loadBody.querySelectorAll("td.row-selectable .row-check:checked").forEach(cb => {
      params.selected.push({
        recon: cb.dataset.recon || "",
        type: cb.dataset.type || "",
        reference: cb.dataset.reference || "",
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
        if (result.status === "success" || result.status === "info") {
            loadRecon();
        }
        showAlert(result.message, result.status, result.error);
    } catch (err) {
        showAlert("Error loading report.", "error");
    }
}

function reconConfirmation(type) {
    const modalEl = document.getElementById("reconConfirmModal");
    const form = document.getElementById("reconConfirmForm");
    const dateContainer = document.getElementById("reconDateContainer");
    const dateInput = document.getElementById("reconConfirmDate");
    const title = document.getElementById("reconConfirmTitle");
    const message = document.getElementById("reconConfirmMessage");

    const isClear = ["multi_clearEntryBook", "multi_clearEntryBank"].includes(type);

    title.textContent = isClear ? "Clear Entries" : "Confirmation";
    message.textContent = isClear
        ? "Select the date for clearing entries."
        : "Are you sure you want to continue?";

    dateContainer.classList.toggle("d-none", !isClear);
    dateInput.required = isClear;
    dateInput.value = "";

    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);

    return new Promise(resolve => {
        let completed = false;

        function finish(value) {
            if (completed) return;
            completed = true;
            modalEl.removeEventListener("hidden.bs.modal", onHidden);
            form.removeEventListener("submit", onSubmit);
            resolve(value);
        }

        function onHidden() {
            finish(null);
        }

        function onSubmit(event) {
            event.preventDefault();

            if (!form.reportValidity()) return;

            const date = isClear ? dateInput.value : true;
            finish(date);
            modal.hide();
        }

        modalEl.addEventListener("hidden.bs.modal", onHidden);
        form.addEventListener("submit", onSubmit);

        modal.show();
    });
}