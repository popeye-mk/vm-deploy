"""VM Deploy — Flask app. Local + remote KVM fleet manager."""
import os
import sys
import threading

from flask import Flask, render_template, request, jsonify

from config import BIND_HOST, BIND_PORT, AUTH_TOKEN
from auth import require_auth
from discovery import list_images, list_images_on, guess_os_variant
from deploy_engine import deploy_batch, plan_batch, DeployError
from post_deploy import run_post_deploy
from teardown import destroy_fleet, fleet_exists
from resources import host_free_ram_mb, images_free_disk_gb, running_allocation
from state import init_db, list_vms, list_audit, log_action
from hosts import list_hosts, add_host, remove_host, get_host, images_dir_for
from runner import make_runner
import settings as user_settings
import sshkeys

def _resource_base():
    """Where templates/ and static/ live — the temp unpack dir when frozen."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


_base = _resource_base()
app = Flask(__name__,
            template_folder=os.path.join(_base, "templates"),
            static_folder=os.path.join(_base, "static"))
init_db()

# Simple in-memory job store — fine for a single-user homelab app.
JOBS = {}
_job_counter = 0
_lock = threading.Lock()


def _client_ip():
    return request.headers.get("X-Forwarded-For", request.remote_addr or "?")


@app.route("/")
@require_auth
def index():
    isos, templates = list_images()
    return render_template("index.html", isos=isos, templates=templates,
                           auth_required=bool(AUTH_TOKEN))


@app.route("/fleets")
@require_auth
def fleets_page():
    return render_template("fleets.html", auth_required=bool(AUTH_TOKEN))


# --- API -------------------------------------------------------------------
@app.route("/api/os-variant-guess")
@require_auth
def os_variant_guess():
    filename = request.args.get("filename", "")
    return jsonify({"os_variant": guess_os_variant(filename)})


@app.route("/api/hosts")
@require_auth
def api_hosts():
    return jsonify(list_hosts())


@app.route("/api/hosts", methods=["POST"])
@require_auth
def api_add_host():
    d = request.json or {}
    try:
        add_host(d["name"], d["target"],
                 ssh_opts=d.get("ssh_opts"), images_dir=d.get("images_dir"))
    except (KeyError, ValueError) as e:
        return jsonify({"error": str(e)}), 400
    log_action("add-host", d.get("name", "?"), _client_ip())
    return jsonify({"hosts": list_hosts()})


@app.route("/api/hosts/<name>", methods=["DELETE"])
@require_auth
def api_remove_host(name):
    try:
        remove_host(name)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"hosts": list_hosts()})


@app.route("/api/hosts/<name>/test")
@require_auth
def api_test_host(name):
    """Quick reachability + tooling check for a host."""
    host = get_host(name)
    if not host:
        return jsonify({"error": "no such host"}), 404
    runner = make_runner(host)
    try:
        virsh = runner.run(["virsh", "--version"]).strip()
        return jsonify({"ok": True, "virsh": virsh,
                        "images_dir": images_dir_for(host)})
    except Exception as e:  # noqa: BLE001
        return jsonify({"ok": False, "error": str(e)}), 200


@app.route("/api/images")
@require_auth
def api_images():
    """Images available on a given host (default local).

    ?dir=/some/path overrides the folder — user picks it freely, like
    choosing a folder in VirtualBox. Falls back to saved settings.
    """
    name = request.args.get("host", "local")
    host = get_host(name) or get_host("local")
    runner = make_runner(host)
    folder = (request.args.get("dir", "").strip()
              or user_settings.load()["images_dir"]
              or images_dir_for(host))
    isos, templates = list_images_on(runner, folder)
    return jsonify({"isos": isos, "templates": templates, "dir": folder})


@app.route("/api/settings")
@require_auth
def api_get_settings():
    return jsonify(user_settings.load())


@app.route("/api/settings", methods=["POST"])
@require_auth
def api_save_settings():
    return jsonify(user_settings.save(request.json or {}))


@app.route("/api/sshkey")
@require_auth
def api_sshkey():
    return jsonify(sshkeys.key_info(request.args.get("dir", "")))


@app.route("/api/sshkey/generate", methods=["POST"])
@require_auth
def api_sshkey_generate():
    folder = (request.json or {}).get("dir", "")
    try:
        info = sshkeys.generate(folder)
    except Exception as e:  # noqa: BLE001 — surface ssh-keygen errors to the UI
        return jsonify({"error": str(e)}), 500
    log_action("generate-sshkey", info["private_key_path"], _client_ip())
    return jsonify(info)


@app.route("/api/host")
@require_auth
def api_host():
    return jsonify({
        "free_ram_mb": host_free_ram_mb(),
        "free_disk_gb": images_free_disk_gb(),
        "allocated": running_allocation(),
    })


@app.route("/api/plan", methods=["POST"])
@require_auth
def api_plan():
    """Dry-run: show what would be created + resource verdict, no changes."""
    try:
        return jsonify(plan_batch(request.json))
    except (ValueError, KeyError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/deploy", methods=["POST"])
@require_auth
def api_deploy():
    global _job_counter
    params = request.json
    run_hooks = bool(params.get("post_deploy", True))

    with _lock:
        _job_counter += 1
        job_id = _job_counter
        JOBS[job_id] = {"log": [], "done": False, "error": None, "result": None}

    log_action("deploy", params.get("prefix", "?"), _client_ip(),
               f"count={params.get('count')} mode={params.get('mode')}")

    def status_cb(msg):
        JOBS[job_id]["log"].append(msg)

    def worker():
        try:
            hook = (lambda names, fleet: run_post_deploy(names, fleet)) \
                if run_hooks else None
            result = deploy_batch(params, status_cb=status_cb,
                                  post_deploy_fn=hook)
            JOBS[job_id]["result"] = result
        except DeployError as e:
            JOBS[job_id]["error"] = str(e)
        except Exception as e:  # noqa: BLE001
            JOBS[job_id]["error"] = f"Unexpected: {e}"
        finally:
            JOBS[job_id]["done"] = True

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"job_id": job_id})


@app.route("/api/status/<int:job_id>")
@require_auth
def api_status(job_id):
    job = JOBS.get(job_id)
    if not job:
        return jsonify({"error": "unknown job"}), 404
    return jsonify(job)


@app.route("/api/vms")
@require_auth
def api_vms():
    fleet = request.args.get("fleet")
    return jsonify(list_vms(fleet))


@app.route("/api/fleets")
@require_auth
def api_fleets():
    """Group VMs by fleet for the dashboard."""
    groups = {}
    for vm in list_vms():
        groups.setdefault(vm["fleet"] or "(none)", []).append(vm)
    return jsonify([
        {"fleet": name, "count": len(vms), "vms": vms}
        for name, vms in sorted(groups.items())
    ])


@app.route("/api/fleets/<fleet>/teardown", methods=["POST"])
@require_auth
def api_teardown(fleet):
    """Destroy an entire fleet. Requires a typed confirmation matching the name."""
    confirm = (request.json or {}).get("confirm", "")
    if confirm != fleet:
        return jsonify({"error": "confirmation mismatch — type the fleet name"}), 400
    if not fleet_exists(fleet):
        return jsonify({"error": "no such fleet"}), 404
    log_action("teardown", fleet, _client_ip())
    results = destroy_fleet(fleet)
    return jsonify({"torn_down": results})


@app.route("/api/audit")
@require_auth
def api_audit():
    return jsonify(list_audit())


if __name__ == "__main__":
    # Bind to localhost only by default — see security notes in the spec.
    app.run(host=BIND_HOST, port=BIND_PORT, debug=True)
