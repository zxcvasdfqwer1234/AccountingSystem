document.addEventListener('DOMContentLoaded', function () {
    selectedPage = "";
    const inputs = document.querySelectorAll('input');

    inputs.forEach(input => {
        input.addEventListener('focus', () => {
            input.style.boxShadow = '0 0 5px rgba(52, 152, 219, 0.5)';
        });
        input.addEventListener('blur', () => {
            input.style.boxShadow = 'none';
        });
    });
   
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
    
    let savedTheme = sessionStorage.getItem("siteTheme");
    
    if (!validThemes.includes(savedTheme)) {
        savedTheme = "theme-light";
    }
    
    htmlTag.className = savedTheme;

    async function loadVerse() {
        try {
            const response = await fetch("/verse/");
            const data = await response.json();
        
            if (data.default) {
              document.getElementById("verse").innerText = data.default;
            }
          } catch (e) {
            console.warn("Could not fetch verse, keeping default.");
          }
        }
    
    loadVerse();
    
});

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

async function login(e,event){
    e.disabled = true;
    const form = event.target.form;
    if (!form.checkValidity()) {
      form.reportValidity();
      e.disabled = false;
      return;
    }
    event.preventDefault();
    try {
        const response = await fetch(form.action || window.location.href, {
            method: "POST",
            body: new FormData(form),
            headers: {
                "X-CSRFToken": getCookie("csrftoken"),
                "X-Requested-With": "XMLHttpRequest"
            }
        });

        if (response.status === 429) {
            const data = await response.json();
            showAlert(data.message, "error");
            e.disabled = false;
            return;
        }

        if (response.redirected) {
            window.location.href = response.url;
            e.disabled = false;
            return;
        }

        e.disabled = false;
        const html = await response.text();
        document.open();
        document.write(html);
        document.close();

    } catch (error) {
        e.disabled = false;
        showAlert("Unable to process login.", "error");
    }
}

showAlert = function (message, type = 'error') {
    const toastEl = document.getElementById('bs-alert-toast');
    if (!toastEl) return;

    const title = document.getElementById('bs-alert-title');
    const body = document.getElementById('bs-alert-body');

    title.textContent = type === 'success' ? 'Success' : 'Error';
    body.textContent = message;

    toastEl.classList.remove( 'text-bg-success','text-bg-danger',);
    toastEl.classList.add( type === 'success' ? 'text-bg-success' : 'text-bg-danger');
    if (error) { console.log(message, error);}
    bootstrap.Toast.getOrCreateInstance(toastEl, {
        delay: type === 'success' ? 4000 : 8000
    }).show();
};
