let manualToggle = false;
let hoverTimeout = null;
let selectedPage = "";
let currentTabID = sessionStorage.getItem('currentTabID');

function getOrCreateTabID() {

  if (!currentTabID) {
    if (crypto && typeof crypto.randomUUID === 'function') {
      currentTabID = crypto.randomUUID();
    } else {
      currentTabID = 'tab-' + Math.random().toString(36).substring(2, 12) + Date.now();
    }
    sessionStorage.setItem('currentTabID', currentTabID);
  }

  return currentTabID;
}

getOrCreateTabID();

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
      document.cookie.split(';').forEach(cookie => {
        const [key, val] = cookie.trim().split('=');
        if (key === name) cookieValue = decodeURIComponent(val);
      });
    }
    return cookieValue;
}

async function loadVerse() {
try {
    const response = await fetch("/verse/");
    const data = await response.json();

    if (data.verse) {
      document.getElementById("verse").innerText = data.verse;
    }
  } catch (e) {
    console.warn("Could not fetch verse, keeping default.");
  }
}

document.querySelectorAll('.menu-label').forEach(label => {
    label.addEventListener('click', () => {
        const item = label.closest('.menu-item');
        toggleGroup(item);
    });
});

function toggleGroup(item) {
    item.classList.toggle('expanded');
}

sidebar.addEventListener('mouseleave', () => {
    if (!manualToggle) {
        document.querySelectorAll('.menu-item.expanded').forEach(item => {
            item.classList.remove('expanded');
        });
        sidebar.classList.remove('expanded');
        sidebar.classList.add('collapsed');
    }
});

window.showAlert = function (message, type = 'error', error) {
    if (type === 'info') {
        const modalEl = document.getElementById('bs-info-modal');
        if (!modalEl) return;

        const title = document.getElementById('bs-info-modal-title');
        const body = document.getElementById('bs-info-modal-body');

        title.textContent = 'Info';
        body.innerHTML = '';

        const messageDiv = document.createElement('div');
        messageDiv.textContent = message;
        body.appendChild(messageDiv);

        if (Array.isArray(error) && error.length > 0) {
            const errorDiv = document.createElement('div');
            errorDiv.className = 'mt-3 text-danger';

            error.forEach(item => {
                const div = document.createElement('div');
                div.textContent = `${Number.isFinite(item.row) ? item.row + 1 : item.row || ""}: ${item.journal_id || ""} ${item.message || ""}`;
                errorDiv.appendChild(div);
            });

            body.appendChild(errorDiv);
        }

        if (error) {
            console.log(message, error);
        }

        bootstrap.Modal.getOrCreateInstance(modalEl).show();
        return;
    }


    const toastEl = document.getElementById('bs-alert-toast');
    if (!toastEl) return;

    const title = document.getElementById('bs-alert-title');
    const body = document.getElementById('bs-alert-body');

    title.textContent =
        type === 'success' ? 'Success' :
        type === 'notice' ? 'Notice' :
        'Error';

    if (Array.isArray(message)) {
        body.innerHTML = "";

        message.forEach(item => {
            const div = document.createElement("div");
            div.textContent = item;
            body.appendChild(div);
        });
    } else {
        body.textContent = message;
    }

    if (error && !Array.isArray(error)) {
        const separator = document.createElement('hr');
        separator.className = 'my-2';

        const errorDiv = document.createElement('div');
        errorDiv.className = 'text-white';

        errorDiv.textContent = error;

        body.appendChild(separator);
        body.appendChild(errorDiv);
    }

    toastEl.classList.remove(
        'text-bg-success',
        'text-bg-danger',
        'text-bg-secondary',
        'text-bg-warning'
    );

    toastEl.classList.add(
        type === 'success'
            ? 'text-bg-success'
            : type === 'notice'
                ? 'text-bg-warning'
                : 'text-bg-danger'
    );

    if (error) {
        console.log(message, error);
    }

    bootstrap.Toast.getOrCreateInstance(toastEl, {
        delay: type === 'success' ? 4000 : 8000
    }).show();
};

async function redirectLogout() {
  fetch("/heartbeat/")
    .then(res => res.json())
    .then(data => {
      if (data.logout) {
        fetch("/logout/", {
          method: "POST",
          headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "X-Requested-With": "XMLHttpRequest"
          }
        })
        .then(() => {
          window.location.href = "/";
        })
        .catch(err => console.error("Logout error:", err));
      } else {
        document.body.style.pointerEvents = "";
        const modalEl = document.getElementById("logoutModal");
        if (modalEl) {
          modalEl.style.pointerEvents = "";
          modalEl.hide();
        }
      }
    })
    .catch(err => console.error("Logout error:", err));
}

async function heartbeat() {
  fetch("/heartbeat/")
    .then(res => res.json())
    .then(data => {
      if (data.logout) {
        const existingBackdrop = document.querySelector(".modal-backdrop"); if (existingBackdrop) { existingBackdrop.remove(); }
        const modalEl = document.getElementById("logoutModal");
        const modal = new bootstrap.Modal(modalEl, {
              backdrop: "static",
              keyboard: false
            });
        
        document.body.style.pointerEvents = "none";
        modalEl.style.pointerEvents = "auto";

        modal.show();

        modalEl.addEventListener('hide.bs.modal', () => { redirectLogout(); });
        setTimeout(() => { redirectLogout(); }, 30000);
        
      }
    })
    .catch(err => console.error("heartbeat error:", err));
}

document.addEventListener('DOMContentLoaded', function () {

  const logoutConfirm = document.getElementById("logoutConfirm");
  if (logoutConfirm) {
    logoutConfirm.onclick = () => redirectLogout();
  }

  setInterval(() => { heartbeat(); }, 60000);

  const sidebar = document.getElementById("sidebar");
  const toggleBtn = document.getElementById("sidebarToggle");
  const savedPinned = localStorage.getItem("sidebarPinned");

  if (savedPinned === "1") {
      sidebar.classList.add("pinned");
  } else {
      sidebar.classList.remove("pinned");
  }

  toggleBtn.addEventListener("click", function (e) {
      e.stopPropagation();
      sidebar.classList.toggle("pinned");

      const isPinned = sidebar.classList.contains("pinned");
      localStorage.setItem("sidebarPinned", isPinned ? "1" : "0");
  });

  const themeSelect = document.getElementById("themeSelect");
  const htmlTag = document.documentElement;
  
  const validThemes = [
      "theme-light",
      "theme-dark",
      "theme-neon",
      "theme-ocean",
      "theme-forest",
      "theme-pastel",
      "theme-sunset",
      "theme-rose",
      "theme-indigo",
      "theme-gold",
      "theme-mint",
      "theme-ruby",
      "theme-sky",
      "theme-chocolate",
      "theme-lavender",
      "theme-crimson",
      "theme-teal",
      "theme-copper",
      "theme-sapphire",
      "theme-lemon",
  ];
  
  let savedTheme = localStorage.getItem("siteTheme");
  
  if (!validThemes.includes(savedTheme)) {
      savedTheme = "theme-light";
  }
  
  htmlTag.className = savedTheme;
  themeSelect.value = savedTheme;
  
  themeSelect.addEventListener("change", function () {
      const selectedTheme = themeSelect.value;
      htmlTag.className = selectedTheme;
      localStorage.setItem("siteTheme", selectedTheme);
  });
    
loadVerse();

});

function loadingHtml(load){
    let html = ""
    if (load){
        html = `
        <div class="modal-dialog modal-dialog-centered">
            <div class="modal-content p-4">
                <div class="d-flex align-items-center justify-content-center gap-2">
                <span>Loading...</span>
                <div class="spinner-border text-primary" role="status" style="width: 1rem; height: 1rem;"></div>
                </div>
            </div>
        </div>
        `;
    } else {
        html = `
            <div class="modal-dialog modal-dialog-centered">
                <div class="modal-content p-4 text-danger text-center">
                    Failed to load.
                </div>
            </div>
        `;
    }
    return html
}

//ITEMS
async function loadItems(data=null){
  params = {
      sorts: document.getElementById("sorts")?.value || "",
      forms: document.getElementById("forms")?.value || "",
      periods: document.getElementById("periods")?.value || "",
      cutoffs: document.getElementById("cutoffs")?.value || "",
      funds: document.getElementById("funds")?.value || "",
      accounts: document.getElementById("accounts")?.value || "",
      taxes: document.getElementById("taxes")?.value || "",
      specials: document.getElementById("specials")?.value || "",
      zeroes: document.getElementById("zeroes")?.checked || "",
      unapproved: document.getElementById("unapproved")?.checked || "",
  };

  const url = new URL(window.location.href);
  Object.keys(params).forEach(key => {
    if (params[key] !== undefined && params[key] !== null && params[key]) {
      url.searchParams.set(key, params[key]);
    }
  });
  try {
    const response = await fetch(url,{
      headers: {
        "X-Requested-With": "XMLHttpRequest",
        "X-CSRFToken": getCookie("csrftoken")
      }
    })
    const result = await response.json();
    if (result.html_body) {
      const tableBody = document.getElementById("tableBody");
      if (tableBody) tableBody.innerHTML = result.html_body;
    }
    if (result.html_select) {
      const selectBody = document.getElementById("selectBody");
      if (selectBody) selectBody.innerHTML = result.html_select;
    }
    if (result.html_ip) {
      const tableBodyIP = document.getElementById("tableBodyIP");
      if (tableBodyIP) tableBodyIP.innerHTML = result.html_ip;
    }
    if (result.html_address) {
      const tableBodyAddress = document.getElementById("tableBodyAddress");
      if (tableBodyAddress) tableBodyAddress.innerHTML = result.html_address;
    }
    if (result.html_template) {
      const journalTemplates = document.getElementById("journalTemplates");
      if (journalTemplates) journalTemplates.innerHTML = result.html_template;
    }
    if (result.html_body_info) {
      const journalBodyInfo = document.getElementById("journalBodyInfo");
      if (journalBodyInfo) journalBodyInfo.innerHTML = result.html_body_info;
    }
    if (result.html_form_name) {
      const formName = document.getElementById("formName");
      if (formName) formName.innerHTML = result.html_form_name;
    }
    if (typeof reloadForms === "function") {
      reloadForms();
    }

    if (typeof selectLedger === "function") {
      selectLedger();
    }

    if (typeof importEntryRow === "function") {
      importEntryRow(data);
    }

  } catch (err) {
    console.error("Error:", err);
  } 
}

async function mergeItem(e) {
  if (!e) return;  

  params = {
    type: e.dataset.type,
    sorts: document.getElementById("sorts")?.value || "",
    periods: document.getElementById("periods")?.value || "",
    funds: document.getElementById("funds")?.value || "",
    accounts: document.getElementById("accounts")?.value || "",
    taxes: document.getElementById("taxes")?.value || "",
    specials: document.getElementById("specials")?.value || "",
    zeroes: document.getElementById("zeroes")?.checked || "",
    expands: document.getElementById("expands")?.checked || "",
    unapproved: document.getElementById("unapproved")?.checked || "",
  }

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
    const result = await response.json();
      if (result.html_merge) {
        const modalId = document.getElementById('modal');
        modalId.innerHTML = result.html_merge;
        const modal = bootstrap.Modal.getOrCreateInstance(modalId);
        modal.show();
        reinitTomSelect("source");
        reinitTomSelect("target");
      }
    } catch (err) {
      showAlert("Error loading.", "error");
      console.error(err);
    }
}

async function addItem(e) {
  if (!e) return;  
  params = {
    accounts: document.getElementById("accounts")?.value || "",
    cutoff: document.getElementById("cutoffs")?.value || "",
    banks: document.getElementById("banks")?.value || "",
    type: e.dataset.type || "",
    limit: e.dataset.limit || "",
  }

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
    const result = await response.json();
      if (result.html_modal) {
        const modalId = document.getElementById('modal');
        modalId.innerHTML = result.html_modal;
        const modal = bootstrap.Modal.getOrCreateInstance(modalId);
        modal.show();
        tomInitOthers();
      }
    } catch (err) {
      showAlert("Error loading.", "error");
      console.error(err);
    }
}

async function viewItem(e) {
  if (!e) return;
  const form = document.getElementById("forms");
  let token = "";
  if (form && e.dataset.type === "main") {
    token = form?.value
  } else {
    token = e.dataset.token;
  }
  const user = e.dataset.user;
  const reload = e.dataset.reload;
  if (!token) return;

  params = {
    accounts: document.getElementById("accounts")?.value || "",
    cutoff: document.getElementById("cutoffs")?.value || "",
    type: e.dataset.type || "",
    token: token,
    user: user,
    reload: reload,
    mode: "view",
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
    const response = await fetch(url,{
      headers: {
        "X-Requested-With": "XMLHttpRequest",
        "X-CSRFToken": getCookie("csrftoken")
      }
    })
    const result = await response.json();
    if (result.html_modal) {
      const modalId = document.getElementById('modal');
      modalId.innerHTML = result.html_modal;
      const modal = bootstrap.Modal.getOrCreateInstance(modalId);
      modal.show();
      tomInitOthers();
    }
    if (result.html_journal) {
      const modalId = document.getElementById('modal');
      modalId.innerHTML = result.html_journal;
      const modal = bootstrap.Modal.getOrCreateInstance(modalId);
      modal.show();
      modalId.style.zIndex = "1060";
      reinitTomSelect("journal_fund");
      reinitTomSelect("journal_book");
      reinitTomSelect("journal_name");
      reinitTomSelect("journal_transaction");
      reinitTomSelect("journal_office");
      reinitTomSelect("journal_cash");
    }
    if (result.html_entry) {
      const modalId = document.getElementById('modalEntry');
      modalId.innerHTML = result.html_entry;
      const modal = bootstrap.Modal.getOrCreateInstance(modalId);
      modal.show();
      modalId.style.zIndex = "1080";
      reinitTomSelect("entry_account");
      loadEntry(document.getElementById("entry_account"));
    }
    if (result.html_cashflow) {
      const modalId = document.getElementById('modalCashflow');
      modalId.innerHTML = result.html_cashflow;
      const modal = bootstrap.Modal.getOrCreateInstance(modalId);
      modal.show();
      modalId.style.zIndex = "1070";
      reinitTomSelect("journal_cash");
    }
    if (result.html_permission) {
      document.getElementById('permission').innerHTML = result.html_permission;
    }
    if (result.html_permission_btn) {
      document.getElementById('permission_btns').innerHTML = result.html_permission_btn;
    }

  } catch (err) {
    console.error("Error:", err);
  }
}

async function oBtn(e) {
  if (!e) return;
  const token = e.dataset.token;
  const user = e.dataset.user;

  params = {
    accounts: document.getElementById("accounts")?.value || "",
    type: e.dataset.type || "",
    token: token,
    user: user,
    mode: e.dataset.mode,
    reload: e.dataset.reload,
    bank: e.dataset.bank,
    cutoff: e.dataset.cutoff,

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
    const response = await fetch(url)
    const result = await response.json();
    
    if (result.html_modal) {
      document.getElementById('modal').innerHTML = result.html_modal;
      tomInitOthers();
    }
    if (result.html_journal) {
      document.getElementById('modal').innerHTML = result.html_journal;
      reinitTomSelect("journal_fund");
      reinitTomSelect("journal_book");
      reinitTomSelect("journal_name");
      reinitTomSelect("journal_transaction");
      reinitTomSelect("journal_office");
      reinitTomSelect("journal_cash");
    }
    if (result.html_entry) {
      document.getElementById('modalEntry').innerHTML = result.html_entry;
      reinitTomSelect("entry_account");
      loadEntry(document.getElementById("entry_account"));
    }
    if (result.html_cashflow) {
      document.getElementById('modalCashflow').innerHTML = result.html_cashflow;
      reinitTomSelect("journal_cash");
    }
    if (result.html_permission) {
      document.getElementById('permission').innerHTML = result.html_permission;
    }
    if (result.html_permission_btn) {
      document.getElementById('permission_btns').innerHTML = result.html_permission_btn;
    }
  } catch (err) {
    console.error("Error:", err);
  }
}

async function save(e,event) {
  e.disabled = true;
  const form = event.target.form;
  const new_item = e.dataset.new;
  if (!form.checkValidity()) {
    form.reportValidity();
    e.disabled = false;
    return;
  }
  event.preventDefault();

  let confirmed=""
  if (e.dataset.action==="merge") {
    confirmed = window.confirm("Are you sure you want to continue transfer data to new subsidiary? \n\n This will remove the source if it is no longer used."); 
  } else {
    confirmed = window.confirm("Are you sure you want to continue saving?"); 
  }
  if (!confirmed) { e.disabled = false; return; }

  const formData = new FormData(form);
  formData.append("form", e.dataset.form);
  formData.append("type", e.dataset.type);
  formData.append("budget", e.dataset.budget);
  formData.append("period", e.dataset.period);
  formData.append("token", e.dataset.token);
  formData.append("user", e.dataset.user);
  formData.append("reload", e.dataset.reload);
  formData.append("loading", e.dataset.loading);
  if (e.dataset.account) {
  formData.append("account", e.dataset.account);
  }
  if (e.dataset.bank) {
  formData.append("bank", e.dataset.bank);
  }
  if (e.dataset.cutoff) {
  formData.append("cutoff", e.dataset.cutoff);
  }
  let vj = false
  let te = false
  try {
    const response = await fetch(e.dataset.url, {
      method: "POST",
      body: formData,
      headers: {
        "X-Requested-With": "XMLHttpRequest",
        "X-CSRFToken": getCookie("csrftoken")
      }
    })
    const result = await response.json();
    if (result.status === "success" || result.status === "info") {
      if (new_item === "new") {
        form.reset();
        form.querySelectorAll("select").forEach(select => {
          if (select.tomselect) {
            select.tomselect.clear(); 
            select.tomselect.clearOptions();
            select.tomselect.sync(); 
          }
        });
        e.disabled = false;
      } else {
        if (result.html_modal) {
          document.getElementById('modal').innerHTML = result.html_modal;
          tomInitOthers();
        }
        if (result.html_journal) {
          document.getElementById('modal').innerHTML = result.html_journal;
          reinitTomSelect("journal_fund");
          reinitTomSelect("journal_book");
          reinitTomSelect("journal_name");
          reinitTomSelect("journal_transaction");
          reinitTomSelect("journal_office");
          reinitTomSelect("journal_cash");
        }
        if (result.html_permission) {
          document.getElementById('permission').innerHTML = result.html_permission;
        }
        if (result.html_permission_btn) {
          document.getElementById('permission_btns').innerHTML = result.html_permission_btn;
        }
        if (result.html_entry) {
          document.getElementById('modalEntry').innerHTML = result.html_entry;
          reinitTomSelect("entry_account");
          loadEntry(document.getElementById("entry_account"));
        }
        if (result.html_cashflow) {
          document.getElementById('modalCashflow').innerHTML = result.html_cashflow;
          reinitTomSelect("journal_cash");
        }
        if (result.html_merge) {
          document.getElementById('modal').innerHTML = result.html_merge;
          reinitTomSelect("source");
          reinitTomSelect("target");
        }
      }

      switch (result.reload) {
          case "unapproved":
            vj = true;
            te = true;
            await triggerFilter();
            break;
          case "journal":
            te = true;
            await triggerFilter();
            break;
          case "journal_report":
            vj = true;
            triggerLoadReport();
            break;
          case "cashflow":
            vj = true;
            te = true;
            triggerLoadReport();
            break;
          case "recon":
            vj = true;
            loadRecon();
            break;
          case "transaction":
            vj = true;
            break;
          case "other":
            vj = true;
            if (typeof clearAccountExtrasCache === "function") {
                clearAccountExtrasCache();
            }
            break
          default:
            vj = true;
            loadItems();
      }
      if (vj) {
        if (typeof journal_params !== "undefined" && journal_params) {
          await viewJournal(null,journal_params);
        }
      }
      if (te) {
        await toggleEntries(null,false,true);
      }
    } else {
      e.disabled = false;
    }
    showAlert(result.message, result.status, result.error);
  } catch (err) {
    showAlert("Error saving.", "error");
    e.disabled = false;
    console.error(err);
  }
}

function reloadResult(x=false) {
  if (typeof selectedPage !== "undefined") {
    if (selectedPage === "ledger") {
      loadLedgers(x);
    } else if (selectedPage === "entries") {
      window.location.reload();
    } else if (selectedPage === "budget") {
      loadBudget();
    } else if (selectedPage === "forms") {
      reloadForms();
    } else if (selectedPage === "report") {
      triggerLoadReport();
    } else if (selectedPage === "cashflow") {
      triggerLoadReport();
    } else if (selectedPage === "recon") {
      loadRecon();
    } else {
      loadItems();
    }
  } else {
    loadItems();
  }
}

function initTomSelectAll() {
  document.querySelectorAll('select[name="report_special"]').forEach(
    item => {
      new TomSelect(item, {
        maxOptions: null,
        create: false,
        sortField: { field: "text", direction: "asc" },
        plugins: ['clear_button'],
      });
      const selected = item.dataset.selected;
      if (selected) {
        select.tomselect.setValue(selected, true);
      }
    }
  );
  
  document.querySelectorAll('select[name="report_account"]').forEach(
    item => {
      new TomSelect(item, {
        maxOptions: null,
        create: false,
        sortField: { field: "text", direction: "asc" },
        plugins: ['clear_button'],
      });
      const selected = item.dataset.selected;
      if (selected) {
        item.tomselect.setValue(selected, true);
      }
    }
  );
  
  document.querySelectorAll('select[name="report_control"]').forEach(
    item => {
      new TomSelect(item, {
        maxOptions: null,
        create: false,
        sortField: { field: "text", direction: "asc" },
        plugins: ['clear_button'],
        valueField: 'token',
        labelField: 'label',
        searchField: ['label']
      });
      const selected = item.dataset.selected;
      if (selected) {
        item.tomselect.setValue(selected, true);
      }
    }
  );
}

function modalLock(modal,unlock){
  if (!modal) return;
  if (unlock === true) {
    modal._config.backdrop = true;
    modal._config.keyboard = true;
  } else {
    modal._config.backdrop = "static";
    modal._config.keyboard = false;
  }
}

async function save_multi(target,rows,rem) {
  if (!target) return;
  const modalId = document.getElementById('modal');
  const modal = bootstrap.Modal.getOrCreateInstance(modalId);
  modalLock(modal,false)
  
  modalId.innerHTML = loadingHtml(true);

  const bank = document.getElementById("banks");
  const cutoff = document.getElementById("cutoffs");
  
  try {
    const response = await fetch(target,{
      method: "POST",
      body: JSON.stringify({ 
        rows:rows, 
        rem:rem,
        bank:bank?.value,
        cutoff:cutoff?.value,
      }),

      headers: {
        "X-Requested-With": "XMLHttpRequest",
        "X-CSRFToken": getCookie("csrftoken")
      }
    })
    const result = await response.json();

    if (result.status === "success" || result.status === "info" || result.status === "notice") {
      modalId.innerHTML = "";
      showAlert(result.message, result.status, result.error);
      if (result.entry_rows) {
        loadItems(result.entry_rows);
      } else {
        loadItems();
      }
    } else {
      showAlert(result.message, result.status, result.error);
      modalId.innerHTML = loadingHtml(false);
    }
  modalLock(modal,true)
  } catch (err) {
    modalLock(modal,true)
    modalId.innerHTML = loadingHtml(false);
    console.error(err);
  }
}

async function acceptConfirm(e,event,id){
  const form = event.target.form;
  if (!form.checkValidity()) {
    form.reportValidity();
    return;
  }
  event.preventDefault();
  const formData = new FormData(form);
  formData.append("token", e.dataset.token);
  formData.append("reload", e.dataset.reload);
  formData.append("type",e.dataset.type);
  formData.append("bank",e.dataset.bank);
  formData.append("cutoff",e.dataset.cutoff);

  const modalEl = document.getElementById(id);
  const modal = bootstrap.Modal.getInstance(modalEl);
  let df = false
  try {
    const response = await fetch(e.dataset.url, {
      method: "POST",
      body: formData,
      headers: {
        "X-Requested-With": "XMLHttpRequest",
        "X-CSRFToken": getCookie("csrftoken")
      }
    })
  
    if (response.headers.get("content-type")?.includes("application/json")) {
      const result = await response.json();
      if (result.status === "success" || result.status === "info") {
        switch (result.reload) {
          case "reload":
            window.location.reload();
            break;
          case "unapproved":
            triggerFilter();
            break;
          case "journal":
            triggerFilter();
            break;
          case "ledger":
            loadLedgers(true);
            break;
          case "budget":
            loadBudget();
            break;
          case "setup":
            break;
          case "cashflow":
            triggerLoadReport();
            break;
          case "recon":
            loadRecon();
            break;
          case "transaction":
            window.location.reload();
            break;
          case "setup":
            loadItems();
            break;
          case "chart":
            loadItems();
            break;
          default:
            loadItems();
            df = true
        } 
        
        if (modal) {modal.hide();}
        if (!df) {
          if (typeof journal_params !== "undefined" && journal_params) {
            viewJournal(null,journal_params);
          }
        }
        showAlert(result.message, result.status, result.error);
      } else {
        showAlert(result.message, result.status, result.error);
      }
    } else {
      window.location.reload();
    }
  } catch (err) {
    showAlert("Error.", "error");
    console.error(err);
  }
}

function confirmInput(e){
    if (!e) return;
    const f = document.getElementById("forms");
    let token = "";
    if (f && e.dataset.type === "main") {
      token = f?.value
    } else {
      token = e.dataset.token;
    }
    url = e.dataset.url;
    title = e.dataset.title;
    message = e.dataset.message;
    note = e.dataset.note;
    password = e.dataset.password;
    reload = e.dataset.reload;
    type = e.dataset.type;
    bank = document.getElementById("banks")?.value;
    cutoff = document.getElementById("cutoffs")?.value;
  

    const confirmBtn = document.getElementById("confirmTypeModalBtn");
    const form = document.getElementById("confirmTypeForm");
    const body = form.querySelector(".modal-body");

    const oldConfirm = document.getElementById("confirmInput");
    const oldPassword = document.getElementById("confirmPassword");
    if (oldConfirm) oldConfirm.remove();
    if (oldPassword) oldPassword.remove();

    confirmBtn.dataset.token = token;
    confirmBtn.dataset.url = url;
    confirmBtn.dataset.reload = reload;
    confirmBtn.dataset.type = type;
    confirmBtn.dataset.bank = bank;
    confirmBtn.dataset.cutoff = cutoff;
    document.getElementById("confirmTypeModalTitle").innerText = title;
    document.getElementById("confirmTypeModalMessage").innerText = message;
    document.getElementById("confirmTypeModalNote").innerText = note;

    if (password) {
      if (password.includes("confirm")) {
          const confirmInput = document.createElement("input");
          confirmInput.type = "text";
          confirmInput.id = "confirmInput";
          confirmInput.name = "confirm";
          confirmInput.className = "form-control mt-3";
          confirmInput.placeholder = "Input to confirm this action.";
          confirmInput.required = true;
          body.appendChild(confirmInput);
      }

      if (password.includes("password")) {
          const passwordInput = document.createElement("input");
          passwordInput.type = "password";
          passwordInput.id = "confirmPassword";
          passwordInput.name = "password";
          passwordInput.className = "form-control mt-3";
          passwordInput.placeholder = "Input Password";
          passwordInput.autocomplete = false;
          passwordInput.required = true;
          body.appendChild(passwordInput);
      }
    }

    const modalEl = document.getElementById("confirmTypeModal");
    const modal = new bootstrap.Modal(modalEl);

    const modalJournal = document.getElementById("modalJournalContent");
    if (modalJournal) {
      const journalScroll = document.querySelector(
          "#modalJournal .table-responsive"
      );
      const scrollTop = journalScroll?.scrollTop || 0;
  
      modalEl.addEventListener("shown.bs.modal", function restoreScroll() {
          if (journalScroll) {
              journalScroll.scrollTop = scrollTop;
          }
          modalEl.removeEventListener(
              "shown.bs.modal",
              restoreScroll
          );
      }, { once: true });
    }
    modal.show();
}

function editInline(e) {
  if (!e) return;
  const token = e.dataset.token;

  document.getElementById(`edit_${token}`).style.display   = 'none';
  document.getElementById(`cancel_${token}`).style.display = 'inline-block';
  document.getElementById(`save_${token}`).style.display   = 'inline-block';

  const span = document.getElementById(`value_${token}`);
  const currentValue = span.textContent.trim();
  span.style.display = 'none';

  params = {
    token: token,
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

  fetch(url, {
    headers: {
        "x-requested-with": "XMLHttpRequest",
  },
  })
  .then(res => res.json())
  .then(meta => {
    const type  = meta.selection;
    const value = meta.value;
    let input
    switch (type) {
      case 'boolean':
        input = document.createElement('select');
        input.id = `input_${token}`;
        input.dataset.token = token;
        input.style.width = '100%';
        input.style.margin = '4px 0';
        input.style.padding = '5px';
        input.style.fontSize = '16px';
        input.style.border = '2px solid #ccc';
        input.style.borderRadius = '6px';
        input.style.boxSizing = 'border-box';

        const enabledOption = document.createElement('option');
        enabledOption.value = 'true';
        enabledOption.text = 'Enabled';

        const disabledOption = document.createElement('option');
        disabledOption.value = 'false';
        disabledOption.text = 'Disabled';

        input.appendChild(enabledOption);
        input.appendChild(disabledOption);

        if ((value || '').toLowerCase() === 'true') {
          enabledOption.selected = true;
        } else {
          disabledOption.selected = true;
        }
        break;

      case "date":
        input = document.createElement('input');
        input.type  = 'date';
        input.value = currentValue;
        input.id = `input_${token}`;
        input.dataset.token = token;
        input.style.width = '100%';
        input.style.margin = '4px 0';
        input.style.padding = '5px';
        input.style.fontSize = '16px';
        input.style.border = '2px solid #ccc';
        input.style.borderRadius = '6px';
        input.style.boxSizing = 'border-box';
        break;

      case "date2":
        input = document.createElement('input');
        input.type  = 'text';
        input.value = currentValue;
        input.id = `input_${token}`;
        input.dataset.token = token;
        input.style.width = '100%';
        input.style.margin = '4px 0';
        input.style.padding = '5px';
        input.style.fontSize = '16px';
        input.style.border = '2px solid #ccc';
        input.style.borderRadius = '6px';
        input.style.boxSizing = 'border-box';
        input.placeholder="MM-DD";
        input.pattern="\d{2}-\d{2}"
        break;

      case "selection":
        break;

      case "password":
        inputPasswordrepeat = document.createElement('input');
        inputPasswordrepeat.type  = 'password';
        inputPasswordrepeat.value = '';
        inputPasswordrepeat.placeholder = 'Repeat new password'
        inputPasswordrepeat.id = `repeat_${token}`;
        inputPasswordrepeat.dataset.token = token;
        inputPasswordrepeat.style.width = '100%';
        inputPasswordrepeat.style.margin = '4px 0';
        inputPasswordrepeat.style.padding = '5px';
        inputPasswordrepeat.style.fontSize = '16px';
        inputPasswordrepeat.style.border = '2px solid #ccc';
        inputPasswordrepeat.style.borderRadius = '6px';
        inputPasswordrepeat.style.boxSizing = 'border-box';
        span.parentNode.insertBefore(inputPasswordrepeat, span.nextSibling);
        
        inputPasswordnew = document.createElement('input');
        inputPasswordnew.type  = 'password';
        inputPasswordnew.value = '';
        inputPasswordnew.placeholder = 'Enter new password'
        inputPasswordnew.id = `input_${token}`;
        inputPasswordnew.dataset.token = token;
        inputPasswordnew.style.width = '100%';
        inputPasswordnew.style.margin = '4px 0';
        inputPasswordnew.style.padding = '5px';
        inputPasswordnew.style.fontSize = '16px';
        inputPasswordnew.style.border = '2px solid #ccc';
        inputPasswordnew.style.borderRadius = '6px';
        inputPasswordnew.style.boxSizing = 'border-box';
        span.parentNode.insertBefore(inputPasswordnew, span.nextSibling);

        input = document.createElement('input');
        input.type  = 'password';
        input.value = '';
        input.placeholder = 'Enter old password'
        input.id = `old_${token}`;
        input.dataset.token = token;
        input.style.width = '100%';
        input.style.margin = '4px 0';
        input.style.padding = '5px';
        input.style.fontSize = '16px';
        input.style.border = '2px solid #ccc';
        input.style.borderRadius = '6px';
        input.style.boxSizing = 'border-box';
        break;
      case "username":
        inputPassword = document.createElement('input');
        inputPassword.type  = 'password';
        inputPassword.value = '';
        inputPassword.placeholder = 'Enter password'
        inputPassword.id = `password_${token}`;
        inputPassword.dataset.token = token;
        inputPassword.style.width = '100%';
        inputPassword.style.margin = '4px 0';
        inputPassword.style.padding = '5px';
        inputPassword.style.fontSize = '16px';
        inputPassword.style.border = '2px solid #ccc';
        inputPassword.style.borderRadius = '6px';
        inputPassword.style.boxSizing = 'border-box';
        span.parentNode.insertBefore(inputPassword, span.nextSibling);

        input = document.createElement('input');
        input.type  = 'text';
        input.value = currentValue;
        input.id = `input_${token}`;
        input.dataset.token = token;
        input.style.width = '100%';
        input.style.margin = '4px 0';
        input.style.padding = '5px';
        input.style.fontSize = '16px';
        input.style.border = '2px solid #ccc';
        input.style.borderRadius = '6px';
        input.style.boxSizing = 'border-box';
        break;
      case 'text':
        default:
          input = document.createElement('input');
          input.type  = 'text';
          input.value = currentValue;
          input.id = `input_${token}`;
          input.dataset.token = token;
          input.style.width = '100%';
          input.style.margin = '4px 0';
          input.style.padding = '5px';
          input.style.fontSize = '16px';
          input.style.border = '2px solid #ccc';
          input.style.borderRadius = '6px';
          input.style.boxSizing = 'border-box';
          break;

    }

    span.parentNode.insertBefore(input, span.nextSibling);
    input.focus();
  });
}

function cancelInline(e) {
  if (!e) return;
  const token = e.dataset.token;
  document.getElementById(`edit_${token}`).style.display   = 'inline-block';
  document.getElementById(`cancel_${token}`).style.display = 'none';
  document.getElementById(`save_${token}`).style.display   = 'none';

  const input = document.getElementById(`input_${token}`);
  if (input) input.remove();

  if (token == "password") {
      const repeatPassword = document.getElementById(`repeat_${token}`);
      if (repeatPassword) repeatPassword.remove();
      const oldPassword = document.getElementById(`old_${token}`);
      if (oldPassword) oldPassword.remove();
  } else if (token == "username") {
      const inputPassword = document.getElementById(`password_${token}`);
      if (inputPassword) inputPassword.remove();
  }

  const span = document.getElementById(`value_${token}`);
  span.style.display = 'inline';
}

async function saveInline(e) {
  if (!e) return;
  const token = e.dataset.token;
  const input = document.getElementById(`input_${token}`);
  const newValue = input ? input.value.trim() : '';
  const span = document.getElementById(`value_${token}`);

  const url = new URL(
    e.dataset.url,
    window.location.origin
  );
  let passwordValue = ""
  let passwordRepeat = ""
  if (token === "username") {
    const password = document.getElementById(`password_${token}`);
    passwordValue = password ? password.value.trim() : '';
  } else if (token === "password") {
    const repeat = document.getElementById(`repeat_${token}`);
    passwordRepeat = repeat ? repeat.value.trim() : '';

    const password = document.getElementById(`old_${token}`);
    passwordValue = password ? password.value.trim() : '';
  };

  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        "x-requested-with": "XMLHttpRequest",
        'X-CSRFToken': getCookie('csrftoken'),
        'Content-Type': 'application/json',

      },
      body: JSON.stringify({ "value": newValue, "token": token, "password": passwordValue, "password_repeat": passwordRepeat})
    })
    const result = await response.json();
    if (result.status === "success" || result.status === "info") {
      showAlert(result.message, result.status, result.error);
      window.location.reload();
    } else {
      showAlert(result.message, result.status, result.error);
    }
  } catch (err) {
    showAlert("Error saving.", "error", err);
    console.error(err);
  }
}

function changeGroup(e) {
  if (!e) return;
  const selectedOption = e.options[e.selectedIndex];
  const token = selectedOption.value;

  params = {
    token: token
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

  fetch(url)
    .then(r => r.text())
    .then(html => {
      const parser = new DOMParser();
      const doc = parser.parseFromString(html, "text/html");
      const typeBlock = doc.getElementById("account_type_block");
      if (typeBlock) {
        document.getElementById("holder_type").innerHTML = typeBlock.outerHTML;
      } else {
        document.getElementById("holder_type").innerHTML = '';
      }
      const groupBlock = doc.getElementById("group_class_block");
      if (groupBlock) {
        document.getElementById("holder_class").innerHTML = groupBlock.outerHTML;
      } else {
        document.getElementById("holder_class").innerHTML = '';
      }
      const parentBlock = doc.getElementById("account_parent_block");
      if (parentBlock) {
        document.getElementById("holder_parent").innerHTML = parentBlock.outerHTML;
      } else {
        document.getElementById("holder_parent").innerHTML = '';
      }
    })
    .catch(err => {
      console.error("Error:", err);
    });
}

function changeType(e) {
  if (!e) return;
  const selectedOption = e.options[e.selectedIndex];
  const token = selectedOption.value;
  const token_group = selectedOption.dataset.group;

  params = {
    token: token,
    token_group: token_group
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

  fetch(url)
    .then(r => r.text())
    .then(html => {
      const parser = new DOMParser();
      const doc = parser.parseFromString(html, "text/html");
      const parentBlock = doc.getElementById("account_parent_block");
      if (parentBlock) {
        document.getElementById("holder_parent").innerHTML = parentBlock.outerHTML;
      } else {
        document.getElementById("holder_parent").innerHTML = '';
      }
    })
    .catch(err => {
      console.error("Error:", err);
    });
}

function checkCode(e) {
  if (!e) return;
  const code = e.value.trim();
  const saveBtn = document.getElementById("saveBtn");
  
  params = {
    code: code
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

  fetch(url, {
    headers: {
        'X-Requested-With': 'XMLHttpRequest'
    }
  })
  .then(response => response.json())
  .then(data => {
      if (data.status === 'error') {
          e.style.border = "2px solid red";
          if (!saveBtn) return;
          saveBtn.disabled = true;
      } else {
          e.style.border = "";
          saveBtn.disabled = false;
      }
  })
  .catch(err => {
    console.error("Error:", err);
  });
}

async function viewJournal(e,f) {
  if (!e) {
    if (!f) return;
    params = f;
  } else {
    cashflow = e.dataset.cashflow;
    account = e.dataset.account;
    budget = e.dataset.budget;
    control = e.dataset.control;
    special = e.dataset.special;
    type = e.dataset.type;
    range = e.dataset.range;
    setup = e.dataset.setup;
    period = e.dataset.period;
    page = e.dataset.page_number;
    params = {
        periods: document.getElementById("periods")?.value || "",
        cutoffs: document.getElementById("cutoffs")?.value || "",
        funds: document.getElementById("funds")?.value || "",
        specials: document.getElementById("specials")?.value || "",
        unapproved: document.getElementById("unapproved")?.checked || "",
        account: account,
        control: control,
        type: type,
        special: special,
        cashflow: cashflow,
        period: period,
        budget: budget,
        range: range,
        setup: setup,
        page: page,
    };
    journal_params = params;
  }
  
  const url = new URL(
      document.getElementById("tableBody").dataset.journal,
      window.location.origin
  );
  
  Object.keys(params).forEach(key => {
    if (params[key] !== undefined && params[key] !== null && params[key]) {
      url.searchParams.set(key, params[key]);
    }
  });

  const modalId = document.getElementById('modalJournal')

  const isShowing = modalId.classList.contains("show");

  if (!isShowing) {
    modalId.innerHTML = loadingHtml(true);
    const modal = new bootstrap.Modal(modalId);
    modal.show();
  }

  try {
    const response = await fetch(url, {
          headers: { 
              "x-requested-with": "XMLHttpRequest",
              "X-CSRFToken": getCookie("csrftoken"),
          },
    })
    const result = await response.json();
    if (result.html_journal) {
      const currentContent = document.getElementById("modalJournalContent");
      if (currentContent) {
        currentContent.innerHTML = result.html_journal;
      } else {
        modalId.innerHTML = `
        <div class="modal-dialog modal-dialog-centered transaction" style="max-height: 80dvh; max-width: 90dvw;">
          <div class="modal-content" style="height: 80dvh; width: 90dvw;">
            <div class="modal-body">
              <div class="card h-100">
                <div class="card-body d-flex flex-column sheetContainer">
                  <h4>${result.info}</h4>
                  <div class="table-responsive flex-grow-1" style="overflow-y:auto; max-height: 65dvh;"  id="modalJournalContent">
                  ${result.html_journal}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>`
      }
    }
  } catch (err) {
    modalId.innerHTML = loadingHtml(false)
    console.error(err)
  }
}

async function toggleEntries(e, forceOpen = false, reloaded=false) {
  if (typeof e === "string") {
    const row = document.getElementById(e);
    const button = row?.querySelector('.expand-journal');

    if (!button) {
      document.querySelectorAll(
        `.entry-sheet[data-parent="${e}"]`
      ).forEach(sheet => sheet.remove());

      sessionStorage.removeItem('activeEntryId');
      return;
    }

    e = button;
  }

  if (!e) {
    const activeId = sessionStorage.getItem('activeEntryId');

    if (!activeId) return;

    e = document.querySelector(`[data-id="${activeId}"]`);

    if (!e) {
      sessionStorage.removeItem('activeEntryId');
      return;
    }
  }

  const id = e.dataset.id;
  const token = e.dataset.token;
  const type = e.dataset.type;
  const entry = e.dataset.entry;
  const reload = e.dataset.reload;
  const account = e.dataset.account;
  const cashflow = e.dataset.cashflow;
  const parentRow = e.closest('tr'); 
  if (!parentRow) return;

  const container = parentRow.closest('.sheetContainer');
  if (!container) return;

  const existingSheet = container.querySelector(
    `.entry-sheet[data-parent="${id}"]`
  );

  if (!reloaded) {
    if (existingSheet && !forceOpen) {
      existingSheet.remove();

        if (type !== "subsidiary") {
          e.textContent = '+';
        }

        sessionStorage.removeItem('activeEntryId');
        return;
      }
  }

  const activeEntryId = sessionStorage.getItem('activeEntryId');

  if (activeEntryId && activeEntryId !== id) {
    container.querySelectorAll(
      `.entry-sheet[data-parent="${activeEntryId}"]`
    ).forEach(sheet => sheet.remove());

    const previousButton = document.querySelector(
      `[data-id="${activeEntryId}"]`
    );

    if (
      previousButton &&
      previousButton.dataset.type !== "subsidiary"
    ) {
      previousButton.textContent = '+';
    }
  }

  const params = {
    token,
    entry,
    reload,
    account,
    cashflow,
    mode: "view",
  };

  const url = new URL(e.dataset.url, window.location.origin);

  Object.keys(params).forEach(key => {
    if (params[key]) {
      url.searchParams.set(key, params[key]);
    }
  });

  const response = await fetch(url);
  const html = await response.text();

  container.style.position = 'relative';

  const sheet = document.createElement('div');

  sheet.className = 'entry-sheet';
  sheet.dataset.parent = id;

  sheet.innerHTML = `
    <div class="entry-sheet-content">
      <div class="entry-sheet-header">
        <button type="button" class="entry-sheet-close" onclick="toggleEntries('${id}')">×</button>
      </div>
      <div class="entry-sheet-content">
        ${html}
      </div>
    </div>
  `;
  
  if (!reloaded) {
    container.appendChild(sheet);
  } else {
    if (existingSheet)  {
      existingSheet.innerHTML = sheet.innerHTML;    
    } else {
      return;
    }
  }

  if (type !== "subsidiary") {
    e.textContent = '−';
  }

  sessionStorage.setItem('activeEntryId', id);
}

function toggleReportDetails(show = null) {
    const reports = document.querySelectorAll('.reportFormat');
    const button = document.getElementById('toggleReport');

    if (!reports.length) return;

    if (show === null) {
        show = sessionStorage.getItem('reportDetailsVisible') !== 'false';
        show = !show;
    }

    reports.forEach(report => {
        report.querySelectorAll('.head-table tr:not(.info)').forEach(row => {
            row.style.display = show ? '' : 'none';
        });

        report.querySelectorAll('.head-table tr.info').forEach(row => {
            row.style.display = '';
        });
        
        report.querySelectorAll(':scope > *:not(.main-table):not(.head-table)').forEach(el => {
            el.style.display = show ? '' : 'none';
        });
    });

    sessionStorage.setItem('reportDetailsVisible', show);

    const icon = button?.querySelector('i');

    if (icon) {
        icon.className = show
            ? 'fas fa-eye'
            : 'fas fa-eye-slash';
    }
}

function markInvalid(el) {
  if (!el) return;
  if (el.tomselect) {
      el.tomselect.wrapper.classList.add("is-invalid");
      el.tomselect.wrapper.style.setProperty("border-color", "red", "important");
  } else {
      el.classList.add("is-invalid");
      el.style.setProperty("border-color", "red", "important");
  }
}

function clearInvalid(el) {
  if (el.tomselect) {
      el.tomselect.wrapper.classList.remove("is-invalid");
      el.tomselect.wrapper.style.removeProperty("border-color");
  } else {
      el.classList.remove("is-invalid");
      el.style.removeProperty("border-color");
  }
}

function tomInitOthers() {
  reinitTomSelect("account");
  reinitTomSelect("sub_account");
  reinitTomSelect("expense");
  reinitTomSelect("office");
  reinitTomSelect("_account");
  reinitTomSelect("_office");
}

function reinitTomSelect(id) {
  const el = document.getElementById(id);
  if (el && el.tagName === "SELECT") {
    const allowCreate =
      el.dataset.mergeType === "tax" || id === "name";

    const options = {
      maxOptions: null,
      create: allowCreate,
      plugins: ["remove_button"],
      sortField: { field: "text", direction: "asc"},
      onOptionAdd: function(value, data) {
        if (id === "name") {
          storeTomOption(
            `${data_type}_form`,
              el,
              value,
              data.text
          );
        }
      }
    };

    if (el) {
      if (el.tomselect) {
        el.tomselect.destroy();
      }
      const ts = new TomSelect(el, options);
      if (id === "name") {
        const saved = JSON.parse(
          sessionStorage.getItem(`${data_type}_form_tom`) || "[]"
        );
        saved.forEach(item => {
            if (!ts.options[item.value]) {
              ts.addOption({
                value: item.value,
                text: item.text
              });
            }
        });
      }
    }
  }
}

function initTS(el,opts={},rem=false){
  if(!el)return null;
  if(el.tomselect)return el.tomselect;

  const templateId=
    el.name==="special"?"special_template":
    el.name==="account"?
      (rem==="dep"?"dep_template":
       rem==="col"?"cash_template":
       "account_template"):
    el.name==="budget"?"budget_template":
    el.name==="attachment"?"attachment_template":
    null;

  const options=templateId?getTSOptions(templateId).map(o=>({...o})): null;

  return new TomSelect(el,{
    maxOptions:null,
    create:false,
    sortField:{field:"text",direction:"asc"},
    plugins:["clear_button"],
    ...(options?{options}:{}),
    onDropdownOpen(){
      const dropdown=this.dropdown;
      const controlRect=this.control.getBoundingClientRect();
      const spaceBelow=window.innerHeight-controlRect.bottom;
      const spaceAbove=controlRect.top;

      requestAnimationFrame(()=>{
        const dropdownHeight=dropdown.offsetHeight;
        const openUp=spaceBelow<dropdownHeight && spaceAbove>spaceBelow;

        dropdown.classList.toggle("dropup",openUp);
      });

      if(!this.getValue()){
        const first=this.dropdown.querySelector(".option[data-selectable]");
        if(first)this.setActiveOption(first);
      }
    },
    onDropdownClose(){
      const dropdown=this.dropdown;
      dropdown.classList.remove("dropup");
    },
    ...opts
  });
}

document.addEventListener("keydown", function (e) {
  if (!e.altKey) return;

  const key = e.key.toLowerCase();

  const buttonIds = key === "s"
      ? [
          "confirmSaveTransactionBtn",
          "saveTransactionBtn",
          "saveBtn",
      ]
      : key === "c"
      ? [
          "cancelTransactionBtn",
          "cancelBtn",
      ]
      : key === "e"
      ? [
          "modifyTransactionBtn",
          "addEntryBtn",
      ]
      : null;

  if (!buttonIds) return;

  const buttons = buttonIds
      .map(id => document.getElementById(id))
      .filter(btn => {
          if (!btn || btn.disabled) return false;

          const r = btn.getBoundingClientRect();
          const s = getComputedStyle(btn);

          return r.width > 0 &&
                 r.height > 0 &&
                 s.display !== "none" &&
                 s.visibility !== "hidden";
      });

  if (!buttons.length) return;

  const button = buttons.find(btn => {
      const r = btn.getBoundingClientRect();
      const x = r.left + r.width / 2;
      const y = r.top + r.height / 2;
      const top = document.elementFromPoint(x, y);

      return top === btn || btn.contains(top);
  });

  if (!button) return;

  e.preventDefault();
  button.click();
});