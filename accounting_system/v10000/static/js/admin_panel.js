let permission_listed_allowed = []

document.addEventListener("DOMContentLoaded", function() {
    selectedPage = "";
})

async function storageBrowse(path,e) {
    params = {path:path}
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
            document.querySelector(".storageModal").innerHTML = result.html_modal;
        }
    } catch (err) {
        console.error("Error:", err);
    }
}

function storageSelect(path,e) {
    if (!confirm("Save this folder?\n\n" + path)) return;
    const url = e.dataset.url;

    fetch(url, {
        method: "POST",
        headers: {
            "X-CSRFToken": getCookie("csrftoken"),
            "Content-Type": "application/x-www-form-urlencoded"
        },
        body: new URLSearchParams({address: path})
    })
    .then(r => r.json())
    .then(data => {
        if (data.status === "success") location.reload();
        else alert(data.message);
    });
}