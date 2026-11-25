let loading = `
<html>
  <head>
    <title>Loading...</title>
    <style>
      body {
        font-family: Arial, sans-serif;
        display: flex;
        justify-content: center;
        align-items: center;
        height: 100vh;
        margin: 0;
        background: #f5f5f5;
        color: #333;
      }
      .loader {
        text-align: center;
      }
      .spinner {
        width: 40px;
        height: 40px;
        border: 4px solid #ddd;
        border-top: 4px solid #333;
        border-radius: 50%;
        animation: spin 1s linear infinite;
        margin: 0 auto 10px;
      }
      @keyframes spin {
        0% { transform: rotate(0deg); }
        100% { transform: rotate(360deg); }
      }
    </style>
  </head>
  <body>
    <div class="loader">
      <div class="spinner"></div>
      <div>Loading report...</div>
    </div>
  </body>
</html>
`
async function triggerLoadReport(reload=false) {
    const loadReport = document.getElementById("loadReport");
    if (!loadReport) return;
    loadReport.disabled = true;
    const url = new URL(
        loadReport.dataset.url,
        window.location.origin
    );

    url.search = "";

    const params = getReportParams();
    if (reload) {
      if (params.selected.length > 5) {
        loadReport.disabled = false;
        return
      }
    }

    try {
        const response = await fetch(url, {
            method: "POST",
            headers: {
                "x-requested-with": "XMLHttpRequest",
                "X-CSRFToken": getCookie("csrftoken"),
                "Content-Type": "application/json",
                "X-Report-Tab": currentTabID,
            },
            body: JSON.stringify(params)
        })
        
        const result = await response.json();
        if (result.html_select) {
            const selectBody = document.getElementById("selectBody");
            if (selectBody) {
              selectBody.innerHTML = result.html_select;
              selectBody.dataset.token = result.random_token;
              if (result.report === "cashflow") {
                const noncashflow = document.getElementById("total_noncash");
                if (noncashflow) {
                  noncashflow.style.display = "";
                }
                const undetermined = document.getElementById("total_undetermined");
                if (undetermined) {
                  undetermined.style.display = "";
                }
              }
            }
            const saved = sessionStorage.getItem('reportDetailsVisible');
            toggleReportDetails(saved !== 'false');
        }

        if (result.html_body) {
          const tableBody = document.getElementById("tableBody");
          if (tableBody) {
            tableBody.innerHTML = result.html_body;
          }
        }
        loadReport.disabled = false;
    } catch (err) {
        showAlert("Error loading report.", "error");
        console.error("Error loading report:", err);
        loadReport.disabled = false;
        return false;
    }
}
  
function getReportParams() {
    params = {
        forms: document.getElementById("forms")?.value || "",
        types: document.getElementById("types")?.value || "",
        banks: document.getElementById("banks")?.value || "",
        periods: document.getElementById("periods")?.value || "",
        cutoffs: document.getElementById("cutoffs")?.value || "",
        funds: document.getElementById("funds")?.value || "",
        specials: document.getElementById("specials")?.value || "",
        unapproved: document.getElementById("unapproved")?.checked || "",
        previous: document.getElementById("previous_period")?.checked || "",
        zeroes: document.getElementById("zeroes")?.checked || "",
        expands: document.getElementById("expands")?.checked || "",
        closings: document.getElementById("closings")?.checked || "",
        accounts: document.getElementById("accounts")?.value || "",

        tb: document.getElementById("tb")?.value || "",
        tb_prefix: document.getElementById("tb_prefix")?.value || "",
        
        cashflow: document.getElementById("cashflow")?.value || "",
        cashflow_prefix: document.getElementById("cashflow_prefix")?.value || "",
    };

    params.selected = [];
  
    document.querySelectorAll(".row-check:checked").forEach(cb => {
      params.selected.push({
        account: cb.dataset.account || "",
        control: cb.dataset.control || ""
      });
    });
  
    return params;
}

function triggerPrintReport(e) {
    if (!e) return;
    title = e.dataset.title;
    message = e.dataset.message;
    note = e.dataset.note;
    type = e.dataset.type;
    token = e.dataset.token;
    url = e.dataset.url;
  
    const confirmBtn = document.getElementById("confirmPrintModalBtn");
    const form = document.getElementById("confirmPrintForm");
    form.dataset.type = type;
    form.dataset.token = token;
    form.dataset.url = url;
    const body = form.querySelector(".modal-body");
  
    document.getElementById("confirmPrintModalTitle").innerText = title;
    document.getElementById("confirmPrintModalMessage").innerText = message;
    document.getElementById("confirmPrintModalNote").innerText = note;
  
    const modalId = document.getElementById("confirmPrintModal");
    const modal = bootstrap.Modal.getOrCreateInstance(modalId);
    modal.show();
}

function acceptPrint(e,event,id){
    const form = event.target.form;
    if (!form.checkValidity()) {
      form.reportValidity();
      return;
    }
    event.preventDefault();
    const modalId = document.getElementById(id);
    const modal = bootstrap.Modal.getOrCreateInstance(modalId);
    
    modal.hide();
      if (form.dataset.type == "forms") {
        printContent(form.dataset.token,form.dataset.url);
      } else {
        printAdd(form);
      }
}

async function printAdd(e) {
    if (!e) return;
  
    const url = new URL(
      e.dataset.url,
      window.location.origin
    );
  
    url.search = "";
  
    const params = getReportParams();
    params.token = e.dataset.token;
    params.report = e.dataset.type;

    try {
        document.getElementById("printReport").disabled = true;
        const response = await fetch(url, {
            method: "POST",
            headers: {
                "x-requested-with": "XMLHttpRequest",
                "X-CSRFToken": getCookie("csrftoken"),
                "Content-Type": "application/json",
                "X-Report-Tab": currentTabID,
            },
            body: JSON.stringify(params)
        })

        const result = await response.json();
        if (response.ok) {
            printContent(result.token, result.report_url)
            document.getElementById("printReport").disabled = false;
        }

    } catch (err){
        showAlert("Error printing report.", "error");
        console.error("Error printing report:", err);
        document.getElementById("printReport").disabled = false;
        return false;
    }
}

async function printContent(token,report_url) {
  if (!token || !report_url) return;

  const printWindow = window.open(
    "",
    "_blank",
    `width=${screen.availWidth * 0.8},height=${screen.availHeight * 0.8}`
  );

  if (!printWindow) {
    alert("Popup blocked. Please allow popups.");
    return;
  }

  printWindow.document.open();
  printWindow.document.write(loading);
  printWindow.document.close();
 
  params = {
    token: token,
  };

  const url = new URL(
    report_url,
    window.location.origin
  );

  Object.keys(params).forEach(key => {
    if (params[key] !== undefined && params[key] !== null && params[key]) {
      url.searchParams.set(key, params[key]);
    }
  });

  try {
    const response = await fetch(url, {
      headers: { 
          "x-requested-with": "XMLHttpRequest",
          "X-Report-Tab": currentTabID,
      },
    })
    const html = await response.text();
    if (html) {
      printWindow.document.open();
      printWindow.document.write(html);
      printWindow.document.close();

      const doc = printWindow.document;
  
      setTimeout(() => {
        doc.querySelectorAll("*").forEach(el => {
          const style = printWindow.getComputedStyle(el);
    
          if (
            style.overflow === "auto" ||
            style.overflow === "scroll" ||
            style.overflowY === "auto" ||
            style.overflowY === "scroll"
          ) {
            el.style.overflow = "visible";
            el.style.overflowY = "visible";
            el.style.height = "auto";
            el.style.maxHeight = "none";
          }
        });
        printWindow.focus();
        printWindow.print();
        printWindow.close();
      }, 300);
    }
  } catch (err) {
    console.error("Error loading report:", err);
  }
}

function printReport(printWindow,html) {
  if (!printWindow) return;

  printWindow.document.open();
  printWindow.document.write(html);
  printWindow.document.close();

  setTimeout(() => {
    const doc = printWindow.document;

    doc.querySelectorAll("*").forEach(el => {
      const style = printWindow.getComputedStyle(el);

      if (
        style.overflow === "auto" ||
        style.overflow === "scroll" ||
        style.overflowY === "auto" ||
        style.overflowY === "scroll"
      ) {
        el.style.overflow = "visible";
        el.style.overflowY = "visible";
        el.style.height = "auto";
        el.style.maxHeight = "none";
      }
    });

    printWindow.focus();
    printWindow.print();
    printWindow.close();
  }, 300);
}

async function viewLog(e) {
  const token = e.dataset.token
  const type = e.dataset.type
  if (!token) return;

  const printWindow = window.open(
    "",
    "_blank",
    `width=${screen.availWidth * 0.8},height=${screen.availHeight * 0.8}`
  );

  if (!printWindow) {
    alert("Popup blocked. Please allow popups.");
    return;
  }

  printWindow.document.open();
  printWindow.document.write(loading);
  printWindow.document.close();
 
  params = {
    token: token,
    type: type,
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
    const response = await fetch(url, {
      headers: { 
          "x-requested-with": "XMLHttpRequest",
      },
    })
    const html = await response.text();
    if (html) {
      printWindow.document.open();
      printWindow.document.write(html);
      printWindow.document.close();

      const doc = printWindow.document;
  
      doc.querySelectorAll("*").forEach(el => {
        const style = printWindow.getComputedStyle(el);
  
        if (
          style.overflow === "auto" ||
          style.overflow === "scroll" ||
          style.overflowY === "auto" ||
          style.overflowY === "scroll"
        ) {
          el.style.overflow = "visible";
          el.style.overflowY = "visible";
          el.style.height = "auto";
          el.style.maxHeight = "none";
        }
      });

    }
  } catch (err) {
    console.error("Error loading report:", err);
  }
}