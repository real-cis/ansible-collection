# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import re

HEADER = "# Managed by realcis.betteredge.wireguard_config. Peers tagged with betteredge-vm-id are rewritten on each run."
VM_ID_TAG = "betteredge-vm-id"
MANAGED_INTERFACE_KEYS = ("privatekey", "address", "listenport")

_SECTION_RE = re.compile(r"^\s*\[(\w+)\]\s*$")
_TAG_RE = re.compile(r"^\s*#\s*" + VM_ID_TAG + r"\s*:\s*(\S+)\s*$")
_KV_RE = re.compile(r"^\s*([A-Za-z]+)\s*=\s*(.*?)\s*$")


def parse_config(text):
    interface = []
    peers = []
    section = None
    for line in (text or "").splitlines():
        m = _SECTION_RE.match(line)
        if m:
            section = m.group(1).lower()
            if section == "peer":
                peers.append({"vm_id": None, "public_key": None, "allowed_ips": [], "lines": []})
            continue
        if section == "peer":
            peer = peers[-1]
            tag = _TAG_RE.match(line)
            if tag:
                peer["vm_id"] = tag.group(1)
                continue
            if line.strip():
                peer["lines"].append(line.strip())
            kv = _KV_RE.match(line)
            if kv and kv.group(1).lower() == "publickey":
                peer["public_key"] = kv.group(2)
            elif kv and kv.group(1).lower() == "allowedips":
                peer["allowed_ips"] = [a.strip() for a in kv.group(2).split(",") if a.strip()]
        elif section == "interface":
            kv = _KV_RE.match(line)
            if kv:
                interface.append((kv.group(1), kv.group(2)))
    return {"interface": interface, "peers": peers}


def interface_value(parsed, key):
    for k, v in parsed["interface"]:
        if k.lower() == key.lower():
            return v
    return None


def merge_peers(existing_peers, desired_peers, teardown):
    desired_by_id = dict((p["vm_id"], p) for p in desired_peers)
    existing_by_id = dict((p["vm_id"], p) for p in existing_peers if p["vm_id"])

    unmanaged = [p for p in existing_peers if not p["vm_id"]]
    managed = {}
    removed = []
    for vm_id, peer in existing_by_id.items():
        if vm_id in desired_by_id:
            continue
        if teardown:
            removed.append(vm_id)
        else:
            managed[vm_id] = peer
    for vm_id, peer in desired_by_id.items():
        managed[vm_id] = {"vm_id": vm_id, "lines": render_peer_lines(peer)}

    added = sorted(set(desired_by_id) - set(existing_by_id))
    updated = sorted(
        vm_id for vm_id in set(desired_by_id) & set(existing_by_id)
        if existing_by_id[vm_id]["lines"] != managed[vm_id]["lines"]
    )
    peers = unmanaged + [managed[k] for k in sorted(managed)]
    return peers, added, sorted(removed), updated


def render_peer_lines(peer):
    lines = ["PublicKey = %s" % peer["public_key"], "AllowedIPs = %s" % ", ".join(peer["allowed_ips"])]
    if peer.get("endpoint"):
        lines.append("Endpoint = %s" % peer["endpoint"])
    if peer.get("persistent_keepalive"):
        lines.append("PersistentKeepalive = %d" % int(peer["persistent_keepalive"]))
    return lines


def render_config(interface_items, peers):
    out = [HEADER, "[Interface]"]
    out.extend("%s = %s" % (k, v) for k, v in interface_items)
    for peer in peers:
        out.append("")
        out.append("[Peer]")
        if peer.get("vm_id"):
            out.append("# %s: %s" % (VM_ID_TAG, peer["vm_id"]))
        out.extend(peer["lines"])
    return "\n".join(out) + "\n"


def mask_private_key(text):
    return re.sub(r"(?im)^(\s*PrivateKey\s*=\s*).*$", r"\1<hidden>", text or "")
