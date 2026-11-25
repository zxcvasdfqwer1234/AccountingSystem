let journal_params = null;
document.addEventListener("DOMContentLoaded", function() {
selectedPage = "report";
 const dataScript = document.getElementById("transaction-data");
  if (!dataScript) return;
  const reportName = dataScript.dataset.report;

  const controls = document.querySelectorAll(".report-item");

  controls.forEach(ctrl => {
    const key = `report_${reportName}_${ctrl.id}`;

    if (ctrl.type === "checkbox") {
      ctrl.checked = sessionStorage.getItem(key) === "true";
    } else {
      const saved = sessionStorage.getItem(key);
      if (saved !== null) ctrl.value = saved;
    }

    ctrl.addEventListener("change", () => {
      if (ctrl.type === "checkbox") {
        sessionStorage.setItem(key, ctrl.checked);
      } else {
        sessionStorage.setItem(key, ctrl.value);
      }
      if (ctrl.tagName === "SELECT" || ctrl.type === "checkbox") {
        triggerLoadReport();
      }
    });
  });
  triggerLoadReport();
  toggleEntries();
});

async function viewSettings(e) {
  if (!e) return;
  type = e.dataset.type

  params = {
      type: type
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

  const modalId = document.getElementById('modal')
  modalId.innerHTML = loadingHtml(true)
  const modal = bootstrap.Modal.getOrCreateInstance(modalId);
  modal.show();
  try {
    const response = await fetch(url);
    const html = await response.text();

    const existingBackdrop = document.querySelector(".modal-backdrop");
    if (existingBackdrop) {
      existingBackdrop.remove();
    }

    modalId.innerHTML = html;
    initTomSelectAll();
  } catch (err) {
    modalId.innerHTML = loadingHtml(false);
    console.error(err);
  }
}

async function accountSettings(e) {
  if (!e) return;
  const selectedOption = e.options[e.selectedIndex];
  const controlID = `control_${e.dataset.token}`;
  const token = selectedOption.value;

  params = {
    token: token,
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

  const control = document.getElementById(controlID);
  if (control && control.tomselect) {
      try {
        const response = await fetch(url);
        const result = await response.json();

        const ts = control.tomselect;
        ts.clear();
        ts.clearOptions();

        if (result.controls && result.controls.length) {
          ts.addOptions(result.controls);
        }
        ts.refreshOptions(false);

        if (result.control === "bank" || result.control === "tax") {
            ts.enable();
        } else {
            ts.disable();
        }
      } catch (err) {
        control.tomselect.clear();
        control.tomselect.clearOptions();
        control.tomselect.disable();
        console.error(err);
      }
  }
}

async function editSettings(e) {
  if (!e) return;
  token = e.dataset.token;

  params = {
    token: token,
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
    const response = await fetch(url, {
      headers:{"x-requested-with": "XMLHttpRequest",}
    });

    const result = await response.json();

    const tableBody = document.getElementById("tableBodyReport");
    if (tableBody) {
      tableBody.innerHTML = result.html_body;
      initTomSelectAll();
    }

  } catch (err) {
    console.error(err);
  }
}

async function saveSettings(e) {
  if (!e) return;
  token = e.dataset.token;

  params = {
    token: token,
  }

  const ts_control = `control_${token}`;
  const ts_account = `account_${token}`;
  const ts_special = `special_${token}`;

  const accountElement = document.getElementById(ts_account);
  const specialElement = document.getElementById(ts_special);
  const controlElement = document.getElementById(ts_control);

  const account = accountElement?.tomselect?.getValue() || "";
  const special = specialElement?.tomselect?.getValue() || "";
  const control = controlElement?.tomselect?.getValue() || "";

  const url = new URL(
    e.dataset.url,
    window.location.origin
  );

  const data = {
    token: token,
    account: account,
    special: special,
    control: control,
  };
  
  try {
    document.getElementById(`save_${token}`).disabled = true;
    const response = await fetch(url, {
      method: "POST",
      body: data,
      headers: {
        "X-Requested-With": "XMLHttpRequest",
        "X-CSRFToken": getCookie("csrftoken")
      },
      body: JSON.stringify(data),
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(`HTTP error: ${response.status}`);
    }
    
    if (result.status === "success") {
      const tableBody = document.getElementById("tableBodyReport");
      if (tableBody) {
        tableBody.innerHTML = result.html_body;
        initTomSelectAll();
        showAlert(result.message, result.status, result.error);
      }
    } else {
      showAlert(result.message, result.status, result.error);
    }
    document.getElementById(`save_${token}`).disabled = false;

  } catch (err) {
    console.error(err);
    document.getElementById(`save_${token}`).disabled = false;
  }
}
