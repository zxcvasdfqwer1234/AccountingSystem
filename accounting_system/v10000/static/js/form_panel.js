let draggedFormRow=null;
document.addEventListener("DOMContentLoaded", () => {
  selectedPage = "forms";
  reloadForms();
});

function reloadForms() {
  const form = document.getElementById("forms");
  if (form) {
      const savedForm = sessionStorage.getItem("filter_form");
      if (savedForm) {form.value = savedForm;}
  }
  loadForms();
  if (form) {
      form.addEventListener("change", () => {
          sessionStorage.setItem("filter_form", form.value);
          loadForms();
      });
  }   
}

async function addForm(e) {
  if (!e) return;  

  let form = "";

  form = e.dataset.form || document.getElementById("forms")?.value || "";
  if (e.dataset.type !== "main") {
    if (!form) {return;}
  }

  params = {
    token: e.dataset.token,
    type: e.dataset.type,
    form: form,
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

function loadForms() {
    params = {
        forms: document.getElementById("forms")?.value || "",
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


document.addEventListener("click",async e=>{
  const btn=e.target.closest(".form-move");
  if(!btn)return;

  const fd=new FormData();
  fd.append("token",btn.dataset.order);
  fd.append("direction",btn.dataset.direction);

  btn.disabled=true;

  const tableBody = document.getElementById("tableBody")
  if (!tableBody) {
    btn.disabled=false;
    return;
  }
  const url = tableBody.dataset.reorder;

  try{
      const response=await fetch(url,{
          method:"POST",
          headers:{"X-CSRFToken":getCookie("csrftoken")},
          body:fd
      });

      const data=await response.json();

      if(data.status==="success"){
          reloadForms();
      }else{
          alert(data.message||"Failed to move item");
          btn.disabled=false;
      }
  }catch(err){
      console.error(err);
      alert("Failed to move item");
      btn.disabled=false;
  }
});