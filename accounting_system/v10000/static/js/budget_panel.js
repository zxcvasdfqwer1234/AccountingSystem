let journal_params = null;
document.addEventListener("DOMContentLoaded", () => {
  selectedPage = "";
    const cutoff = document.getElementById("cutoffs");
    if (cutoff) {
        const savedCutoff = sessionStorage.getItem("filter_cutoff");
        if (savedCutoff) {cutoff.value = savedCutoff;}
    }
    loadBudget();
    if (cutoff) {
        cutoff.addEventListener("change", () => {
            sessionStorage.setItem("filter_cutoff", cutoff.value);
            loadBudget();
        });
    }        
});

function loadBudget() {
    params = {
        cutoffs: document.getElementById("cutoffs")?.value || "",
    };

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
    document.getElementById("tableBody").innerHTML = data.html_body;
    });
}

async function addBudget(e) {
  if (!e) return;  
  params = {
    token: e.dataset.token,
    type: e.dataset.type,
    budget: e.dataset.budget,
    cutoffs: document.getElementById("cutoffs")?.value || "",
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
    const result = await response.json();
    if (result.html_modal) {
      const modalId = document.getElementById('modal');
      modalId.innerHTML = result.html_modal;
      const modal = bootstrap.Modal.getOrCreateInstance(modalId);
      modal.show();
    }
  } catch (err) {
    showAlert("Error loading.", "error");
    console.error(err);
  }
}

async function listJournalBudget(e) {
  if (!e) return;  
  params = {
    cutoffs: document.getElementById("cutoffs")?.value || "",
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
    const result = await response.json();
    if (result.html_modal) {
      const modalId = document.getElementById('modal');
      modalId.innerHTML = result.html_modal;
      const modal = bootstrap.Modal.getOrCreateInstance(modalId);
      modal.show();
    }
  } catch (err) {
    showAlert("Error loading.", "error");
    console.error(err);
  }
}

document.addEventListener("focusout", e => {
    if (e.target.name === "amount" ) {
      let value = e.target.value.trim();
  
      if (!value) {
        e.target.dataset.formula = "";
        e.target.dataset.amount = "";
        e.target.value = ""; 
        clearInvalid(e.target);
        return;
      }
  
      if (value.startsWith("=")) {
        try {
          const expr = value.slice(1);
          function safeEval(expr) {
            return new Function("return " + expr)();
          }
          result = safeEval(expr);
          if (isNaN(result)) throw new Error("Invalid result");
  
          e.target.dataset.formula = value;
          e.target.dataset.amount = parseFloat(result).toFixed(2);
          e.target.value = e.target.dataset.amount; 
          clearInvalid(e.target);
        } catch (err) {
          e.target.dataset.formula = value;
          e.target.dataset.amount = "";
          markInvalid(e.target);
          e.target.value = value;
        }
      } else {
        const valid = /^\d+(\.\d{1,2})?$/.test(value);
        if (!valid || parseFloat(value) < 0) {
          e.target.dataset.formula = value;
          e.target.dataset.amount = "";
          markInvalid(e.target);
          e.target.value = value;
        } else {
          e.target.dataset.formula = "";
          e.target.dataset.amount = parseFloat(value).toFixed(2);
          e.target.value = e.target.dataset.amount; 
          clearInvalid(e.target);
        }
      }
    }
  });