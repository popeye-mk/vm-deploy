#!/usr/bin/env python3
"""vmdeploy CLI — deploy a fleet from a YAML file without the web UI (section 9).

Usage:
    python cli.py fleets/lab-web-tier.yaml
    python cli.py --plan fleets/lab-web-tier.yaml   # dry-run
"""
import argparse
import sys

import yaml

from deploy_engine import deploy_batch, plan_batch, DeployError
from post_deploy import run_post_deploy
from state import init_db


def load_fleet(path):
    with open(path) as f:
        doc = yaml.safe_load(f)

    ci = doc.get("cloud_init", {})
    ssh_key = ci.get("ssh_key", "")
    if not ssh_key and ci.get("ssh_key_file"):
        import os
        key_path = os.path.expanduser(ci["ssh_key_file"])
        try:
            with open(key_path) as kf:
                ssh_key = kf.read().strip()
        except OSError:
            # Missing key is only fatal at deploy time, not for --plan.
            ssh_key = ""

    return {
        "host": doc.get("host", "local"),
        "mode": doc.get("mode", "clone"),
        "source_image": doc["template"] if doc.get("mode", "clone") == "clone"
                        else doc["iso"],
        "prefix": doc.get("naming", doc["fleet"] + "-{n:02d}").split("{")[0],
        "fleet": doc["fleet"],
        "count": doc.get("count", 1),
        "vcpus": doc.get("vcpus", 2),
        "ram_mb": doc.get("ram_mb", 2048),
        "disk_gb": doc.get("disk_gb", 20),
        "network": doc.get("network", "default"),
        "os_variant": doc.get("os_variant", "generic"),
        "username": ci.get("username", "user"),
        "ssh_key": ssh_key,
        "packages": ci.get("packages"),
        "runcmd": ci.get("run_cmd"),
        "tags": ",".join(doc.get("tags", [])),
        "_post": doc.get("post_deploy", {}),
    }


def main():
    ap = argparse.ArgumentParser(description="Deploy a VM fleet from YAML.")
    ap.add_argument("fleet_yaml")
    ap.add_argument("--plan", action="store_true", help="Dry-run, show plan only.")
    ap.add_argument("--host", help="Override target host (name from the host "
                                   "registry, e.g. 'local' or 'lab5').")
    args = ap.parse_args()

    init_db()
    params = load_fleet(args.fleet_yaml)
    if args.host:
        params["host"] = args.host

    if args.plan:
        plan = plan_batch(params)
        print(f"Fleet: {plan['fleet']}  mode: {plan['mode']}  "
              f"host: {params.get('host', 'local')}")
        print(f"Will create: {', '.join(plan['names']) or '(none)'}")
        if plan["skipped"]:
            print(f"Skipping existing: {', '.join(plan['skipped'])}")
        print(plan["fits_msg"])
        return

    hook = None
    if params["_post"].get("wait_for_ssh"):
        hook = lambda names, fleet: run_post_deploy(
            names, fleet,
            do_inventory=params["_post"].get("ansible_inventory", True),
            do_hosts=params["_post"].get("update_hosts", True),
            do_snapshot=params["_post"].get("snapshot", True))

    try:
        result = deploy_batch(params, status_cb=print, post_deploy_fn=hook)
    except DeployError as e:
        print(f"FAILED: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"\nCreated {len(result['created'])}, failed {len(result['failed'])}.")


if __name__ == "__main__":
    main()
