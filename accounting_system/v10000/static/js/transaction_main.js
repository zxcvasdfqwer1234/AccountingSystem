let initJournal = false;

function loadPrintReport(type) {
  if (type) {
    sessionStorage.setItem("journalReport", type);
  }
  const url = new URL(window.location.href);
  
  url.searchParams.set("report", type)

  fetch(url, { headers: { "x-requested-with": "XMLHttpRequest" } })
    .then(res => res.json())
    .then(data => {
        table_header = document.querySelector("#transaction_header"); 
        if (table_header) {table_header.innerHTML = data.table_header}

        table_body = document.querySelector("#tableBody"); 
        if (table_body) {table_body.innerHTML = data.table_body}

        if (type == "report") {
          continueReport();
        } else {
          continueNonReport();
        }
    });

}

async function loadJournals(params) {
  if (initJournal) return;
  const url = new URL(window.location.href);

  const journalTable = document.querySelector("#journal_table_body").innerHTML
  if (journalTable) {
    journalTable.innerHTML = `
      <tr>
        <td colspan="8" style="text-align: center;">
          ${loadingHtml(true)}
        </td>
      </tr>
    `;
  }

  const itemContainer = document.getElementById("itemContainer")

  Object.keys(params).forEach(key => {
    if (params[key] !== undefined && params[key] !== null && params[key]) {
      url.searchParams.set(key, params[key]);
    }
  });

  function loadData(data) {
    document.querySelector("#pagination_block").innerHTML = data.pagination_html;
    document.querySelector("#journal_table_body").innerHTML = data.table_html;
    attachPaginationEvents(); 
    loadBtns();
  }

  try {
    const response = await fetch(url, {
      headers: {
        "x-requested-with": "XMLHttpRequest"
      }
    })

    const result = await response.json();
    if (itemContainer) {
      if (itemContainer === "ledgers") {
        loadLedgers();
      } else {
        loadData(result);
      }
      loadData(result);
    }
  } catch (err) {
    journalTable.innerHTML = `
      <tr>
        <td colspan="8" style="text-align: center;">
          ${loadingHtml(true)}
        </td>
      </tr>
    `;
  console.log(err);
  }
}

function initDropdownFilters() {
  const filterIDs = [
    "filter_fund",
    "filter_type",
    "filter_jev",
    "filter_check",
    "filter_name",
    "filter_particulars"
  ];

  filterIDs.forEach(id => {
    const el = document.getElementById(id);
    let max = null
    if (id === "filter_fund" || id === "filter_type") {
      max = 1;
    }
    if (el) {
      new TomSelect(el, {
        plugins: ['remove_button'],
        persist: false,
        create: true,
        maxItems: max,
        onChange: triggerFilter 
      });
    }
  });

  ["#filter_date_from", "#filter_date_to"].forEach(sel => {
    const el = document.querySelector(sel);
    if (el) el.addEventListener("change", triggerFilter);
  });

  document.querySelector("#clear_filters")?.addEventListener("click", () => {
    filterIDs.forEach(id => {
      const el = document.getElementById(id);
      if (el && el.tomselect) {
        el.tomselect.clear();
      }
    });
    document.querySelector("#filter_date_from").value = "";
    document.querySelector("#filter_date_to").value = "";
    triggerFilter();
  });
  document.querySelector("#refresh_filters")?.addEventListener("click", () => {
    triggerFilter();
  });
}

function parseFiltersFromDropdown() {
  const filters = [];

  const collect = (id, label) => {
    const el = document.getElementById(id);
    if (!el) return;
    const inst = el.tomselect;
    if (inst) {
      const values = inst.getValue().filter(v => v);
      if (values.length > 0) {
        filters.push(`${label}:${values.join(",")}`);
      }
    }
  };

  collect("filter_check", "Check");
  collect("filter_jev", "JEV");
  collect("filter_name", "Name");
  collect("filter_particulars", "Particulars");

  const dateFrom = document.querySelector("#filter_date_from").value;
  const dateTo   = document.querySelector("#filter_date_to").value;
  if (dateFrom || dateTo) {
    filters.push(`Date:${dateFrom} to ${dateTo || dateFrom}`);
  }

  return filters;
}

function parseFilters(values) {
  const filters = {
    jev: [],
    check: [],
    name: [],
    particulars: [],
    date_from: "",
    date_to: ""
  };

  values.forEach(v => {
    const parts = v.split(":");
    if (parts.length >= 2) {
      const key = parts[0].trim().toLowerCase();
      const val = parts.slice(1).join(":").trim();

      if (key === "date") {
        const rangeParts = val.split("to").map(s => s.trim());
        filters.date_from = convertToDbDate(rangeParts[0]);
        filters.date_to = convertToDbDate(rangeParts[1] || rangeParts[0]);
      } else if (filters.hasOwnProperty(key)) {
        filters[key] = val.split(",").map(s => s.trim());
      }
    }
  });

  return filters;
}

function convertToDbDate(dateStr) {
  if (!dateStr) return "";
  return dateStr;
}

async function triggerFilter() {
  const values = parseFiltersFromDropdown();
  const filters = parseFilters(values);

  const size = document.querySelector("[data-size].active")?.dataset.size || 
               sessionStorage.getItem("journal_page_size") || 20;
  const page = sessionStorage.getItem("journal_page") || 1;

  fund = document.getElementById("filter_fund")?.value;
  type = document.getElementById("filter_type")?.value;
  loadJournals({
    fund: fund,
    type: type,
    jev: filters.jev,
    check: filters.check,
    name: filters.name,
    particulars: filters.particulars,
    date_from: filters.date_from,
    date_to: filters.date_to,
    period: document.querySelector("#filter_period")?.value || "",
    page_size: size,
    page: page
  });
}

function attachPaginationEvents() {
  document.querySelectorAll(".ajax-page").forEach(btn => {
    btn.addEventListener("click", () => {
      const page = btn.dataset.currentPage;
      sessionStorage.setItem("journal_page", page);
      triggerFilter();
    });
  })
}

function attachPageSizeEvents() {
  document.querySelectorAll("[data-size]").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-size]").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");

      const size = btn.dataset.size;
      sessionStorage.setItem("journal_page_size", size);
      sessionStorage.setItem("journal_page", 1); 

      triggerFilter();
    });
  });
}

function attachPeriodEvent() {
  const el = document.querySelector("#filter_period");
  if (!el) return;

  const savedPeriod = sessionStorage.getItem("filter_period");
  if (savedPeriod) {
    el.value = savedPeriod;
  }

  el.addEventListener("change", () => {
    sessionStorage.setItem("filter_period", el.value);
    triggerFilter();
  });
}

function clearFilters() {
  if (multiFilterInstance) multiFilterInstance.clear();
  triggerFilter();
}

function continueReport() {
  table_body = document.querySelector("#tableBody"); 
  if (table_body) {table_body.innerHTML = ""}
    
  const type = document.getElementById("types");
  const cutoff = document.getElementById("cutoffs");
  const fund = document.getElementById("funds");
  const unapproved = document.getElementById("unapproved");
  if (type) {
      const saveType = sessionStorage.getItem("journal_type");
      if (saveType) {type.value = saveType;}
      type.addEventListener("change", () => {
          sessionStorage.setItem("journal_type", type.value);
      });
  }
  if (cutoff) {
      const saveCutoff = sessionStorage.getItem("journal_cutoff");
      if (saveCutoff) {cutoff.value = saveCutoff;}
      cutoff.addEventListener("change", () => {
          sessionStorage.setItem("journal_cutoff", cutoff.value);
      });
  }
  if (fund) {
      const savedFund = sessionStorage.getItem("journal_fund")
      if (savedFund) {fund.value = savedFund;}
      fund.addEventListener("change", () => {
          sessionStorage.setItem("journal_fund", fund.value);
      });
  }
  if (unapproved) {
      const savedUnapproved = sessionStorage.getItem("journal_unapproved")
      if (savedUnapproved) {unapproved.checked = (savedUnapproved === "true");}
      unapproved.addEventListener("change", () => {
          sessionStorage.setItem("journal_unapproved", unapproved.checked);
      });
  }
  triggerLoadReport();
}

function continueNonReport() {
  initJournal = true;
  initDropdownFilters();
  attachPaginationEvents();
  attachPageSizeEvents();
  attachPeriodEvent();
  
  const savedSize = sessionStorage.getItem("journal_page_size") || 20;
  const savedPage = sessionStorage.getItem("journal_page") || 1;
  document.querySelectorAll("[data-size]").forEach(b => b.classList.remove("active"));
  const btn = document.querySelector(`[data-size="${savedSize}"]`);
  if (btn) btn.classList.add("active");
  initJournal = false

  table_html = document.querySelector("#journal_table_body");
  if (table_html) {table_html.innerHTML = ""}
  pagination_html = document.querySelector("#pagination_block");
  if (pagination_html) {pagination_html.innerHTML = "";}

  triggerFilterWithRestore(savedSize, savedPage);
  loadBtns();
}

document.addEventListener("DOMContentLoaded", () => {
  selectedPage = "journal";
  const itemContainer = document.getElementById("itemContainer")
  const journalReport = sessionStorage.getItem("journalReport")

  if (journalReport === "report" && itemContainer != "ledgers") {
    loadPrintReport(journalReport);
    continueReport();
  } else {
    continueNonReport();
  }
  toggleEntries();
});

function triggerFilterWithRestore(size, page) {
  const values = parseFiltersFromDropdown();
  const filters = parseFilters(values);

  fund = document.getElementById("filter_fund")?.value;
  type = document.getElementById("filter_type")?.value;
  loadJournals({
    fund: fund,
    type: type,
    jev: filters.jev,
    check: filters.check,
    name: filters.name,
    particulars: filters.particulars,
    date_from: filters.date_from,
    date_to: filters.date_to,
    period: document.querySelector("#filter_period")?.value || "",
    page_size: size,
    page: page
  });
}

function loadBtns() {
  document.querySelectorAll('[data-bs-toggle="dropdown"]').forEach(btn => {
    if (btn.id === "filter") return;
    const icon = btn.querySelector('i');
    btn.removeEventListener('show.bs.dropdown', () => {icon.classList.remove('fa-bars');icon.classList.add('fa-angle-up');});
    btn.removeEventListener('hide.bs.dropdown', () => {icon.classList.remove('fa-angle-up');icon.classList.add('fa-bars');});
    btn.addEventListener('show.bs.dropdown', () => {icon.classList.remove('fa-bars');icon.classList.add('fa-angle-up');});
    btn.addEventListener('hide.bs.dropdown', () => {icon.classList.remove('fa-angle-up');icon.classList.add('fa-bars');});
  });
}