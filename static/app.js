// Deploy form logic. Host-aware: images are loaded from the selected host.
let IMAGES = { isos: [], templates: [] };

async function loadHosts() {
    const sel = document.getElementById("host_select");
    try {
        const hosts = await (await fetch("/api/hosts")).json();
        sel.innerHTML = hosts.map(h => {
            const lbl = h.kind === "ssh" ? `${h.name} (${h.target})` : `${h.name} (this machine)`;
            return `<option value="${h.name}">${lbl}</option>`;
        }).join("");
    } catch (e) {
        sel.innerHTML = `<option value="local">local (this machine)</option>`;
    }
}

async function loadSettings() {
    try {
        const s = await (await fetch("/api/settings")).json();
        document.getElementById("images_dir").value = s.images_dir || "";
        document.getElementById("vm_dir").value = s.vm_dir || "";
    } catch (e) { /* defaults stay */ }
}

async function saveSettings() {
    const images_dir = document.getElementById("images_dir").value.trim();
    const vm_dir = document.getElementById("vm_dir").value.trim();
    try {
        await fetch("/api/settings", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ images_dir, vm_dir }),
        });
    } catch (e) { /* non-fatal */ }
}

async function loadImages() {
    const host = document.getElementById("host_select").value || "local";
    const dir = document.getElementById("images_dir").value.trim();
    try {
        IMAGES = await (await fetch(
            `/api/images?host=${encodeURIComponent(host)}&dir=${encodeURIComponent(dir)}`)).json();
    } catch (e) {
        IMAGES = { isos: [], templates: [] };
    }
    refreshSourceOptions();
}

function refreshSourceOptions() {
    const mode = document.getElementById("mode").value;
    const select = document.getElementById("source_image");
    const options = mode === "iso" ? IMAGES.isos : IMAGES.templates;
    select.innerHTML = (options || []).length
        ? options.map(o => `<option value="${o}">${o}</option>`).join("")
        : `<option value="">— no ${mode === "iso" ? "ISOs" : "templates"} found on this host —</option>`;
    document.getElementById("cloneFields").style.display =
        mode === "clone" ? "block" : "none";
}

async function loadHostCapacity() {
    try {
        const h = await (await fetch("/api/host")).json();
        document.getElementById("host").textContent =
            `Local host: ${h.free_ram_mb ?? "?"} MB RAM free · ${h.free_disk_gb ?? "?"} GB disk free`;
    } catch (e) {
        document.getElementById("host").textContent = "Host capacity unavailable.";
    }
}

function formData() {
    const form = document.getElementById("deployForm");
    const data = Object.fromEntries(new FormData(form).entries());
    data.post_deploy = form.post_deploy.checked;
    data.tpm = form.tpm.checked;
    data.secure_boot = form.secure_boot.checked;
    return data;
}

async function addHost() {
    const name = prompt("Host name (label), e.g. lab5:");
    if (!name) return;
    const target = prompt("SSH target, e.g. root@10.0.0.5:");
    if (!target) return;
    const key = prompt("Path to SSH private key (leave blank if using default):", "");
    const ssh_opts = key ? ["-i", key] : [];
    const r = await fetch("/api/hosts", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, target, ssh_opts }),
    });
    const res = await r.json();
    if (res.error) { alert("Error: " + res.error); return; }
    await loadHosts();
    document.getElementById("host_select").value = name;
    loadImages();
}

async function testHost() {
    const host = document.getElementById("host_select").value;
    const out = document.getElementById("hostTest");
    out.textContent = "Testing…";
    const res = await (await fetch(`/api/hosts/${encodeURIComponent(host)}/test`)).json();
    out.textContent = res.ok
        ? `✓ reachable — ${res.virsh}, images: ${res.images_dir}`
        : `✗ ${res.error || "unreachable"}`;
    out.style.color = res.ok ? "#6c6" : "#e66";
}

function keyFolder() {
    // Key goes next to the VMs if a VM folder is chosen; else app data dir.
    return document.getElementById("vm_dir").value.trim() || "";
}

async function loadKey() {
    try {
        const info = await (await fetch(
            `/api/sshkey?dir=${encodeURIComponent(keyFolder())}`)).json();
        const field = document.getElementById("ssh_key");
        if (info.exists && !field.value) {
            field.value = info.public_key;
            document.getElementById("keyHint").textContent =
                `Key: ${info.private_key_path} — connect: ${info.ssh_hint}`;
        }
    } catch (e) { /* non-fatal */ }
}

async function generateKey() {
    const hint = document.getElementById("keyHint");
    hint.textContent = "Generating…";
    const r = await fetch("/api/sshkey/generate", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dir: keyFolder() }),
    });
    const info = await r.json();
    if (info.error) { hint.textContent = "Error: " + info.error; return; }
    document.getElementById("ssh_key").value = info.public_key;
    hint.textContent =
        `Key saved: ${info.private_key_path} — connect: ${info.ssh_hint}`;
}

async function previewPlan() {
    const planDiv = document.getElementById("plan");
    planDiv.style.display = "block";
    planDiv.textContent = "Planning…";
    const r = await fetch("/api/plan", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(formData()),
    });
    const p = await r.json();
    if (p.error) { planDiv.textContent = "Error: " + p.error; return; }
    planDiv.textContent =
        `Will create: ${p.names.join(", ") || "(none)"}\n` +
        (p.skipped.length ? `Skipping existing: ${p.skipped.join(", ")}\n` : "") +
        p.fits_msg;
}

function initDeployForm() {
    document.getElementById("mode").addEventListener("change", refreshSourceOptions);
    document.getElementById("host_select").addEventListener("change", loadImages);
    document.getElementById("addHostBtn").addEventListener("click", addHost);
    document.getElementById("testHostBtn").addEventListener("click", testHost);
    document.getElementById("planBtn").addEventListener("click", previewPlan);
    document.getElementById("rescanBtn").addEventListener("click",
        async () => { await saveSettings(); loadImages(); });
    document.getElementById("images_dir").addEventListener("change",
        async () => { await saveSettings(); loadImages(); });
    document.getElementById("vm_dir").addEventListener("change", saveSettings);
    document.getElementById("genKeyBtn").addEventListener("click", generateKey);

    (async () => {
        await loadHosts();
        await loadSettings();
        await loadImages();
        loadHostCapacity();
        loadKey();
    })();

    document.getElementById("deployForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const logDiv = document.getElementById("log");
        logDiv.textContent = "Submitting…\n";

        const res = await fetch("/api/deploy", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify(formData()),
        });
        const { job_id, error } = await res.json();
        if (error) { logDiv.textContent = "Error: " + error; return; }

        const poll = setInterval(async () => {
            const s = await (await fetch(`/api/status/${job_id}`)).json();
            logDiv.textContent = (s.log || []).join("\n");
            if (s.error) logDiv.textContent += `\nERROR: ${s.error}`;
            if (s.done) { clearInterval(poll); loadHostCapacity(); }
            logDiv.scrollTop = logDiv.scrollHeight;
        }, 1000);
    });
}
