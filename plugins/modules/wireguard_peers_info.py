#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: wireguard_peers_info
short_description: Get the WireGuard peer table of a set of TEDs
description:
  - Returns how each TED reaches the others, over the project VXLAN (C(vxlan)) or over public IPv6 (C(public)).
options:
  platform_url:
    description: Base URL of the BetterEdge platform API.
    type: str
    required: true
  api_token:
    description: BetterEdge API token.
    type: str
    required: true
  vm_ids:
    description: TED UUIDs.
    type: list
    elements: str
    required: true
  timeout:
    description: HTTP timeout in seconds.
    type: int
    default: 30
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Get the peer table
  realcis.betteredge.wireguard_peers_info:
    platform_url: "{{ lookup('env', 'BETTEREDGE_PLATFORM_URL') }}"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    vm_ids:
      - 9bf980e3-f691-4edf-b43a-eefc25f8c9f5
      - 1c7a3f0e-2b4d-4e8a-9f61-0d3c5b7e2a14
  register: wg_peers
'''

RETURN = r'''
peers:
  description: Peers of each TED, keyed by TED UUID.
  returned: success
  type: dict
  sample:
    9bf980e3-f691-4edf-b43a-eefc25f8c9f5:
      cluster_id: muc-lab-dev
      project_id: 0f2e...
      peers:
        - vm_id: 1c7a3f0e-2b4d-4e8a-9f61-0d3c5b7e2a14
          interface: vxlan
          address: 10.10.0.12
          cluster_id: muc-lab-dev
          project_id: 0f2e...
projects:
  description: TED UUIDs by project UUID.
  returned: success
  type: dict
multi_project:
  description: Whether the TEDs belong to more than one project.
  returned: success
  type: bool
unresolved:
  description: Peer pairs without an address yet.
  returned: success
  type: list
  elements: dict
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api

PEERS_ENDPOINT = '/api/vms/peers'


def _peer(view, interface):
    return {
        "vm_id": view.get("vmId"),
        "interface": interface,
        "address": view.get("address"),
        "cluster_id": view.get("clusterId"),
        "project_id": view.get("projectId"),
    }


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            platform_url=dict(type='str', required=True),
            api_token=dict(type='str', no_log=True, required=True),
            vm_ids=dict(type='list', elements='str', required=True),
            timeout=dict(type='int', default=30),
        ),
        supports_check_mode=True,
    )

    vm_ids = list(dict.fromkeys(module.params['vm_ids']))
    if not vm_ids:
        module.fail_json(msg="vm_ids is empty.")
    if len(vm_ids) == 1:
        module.exit_json(changed=False, peers={vm_ids[0]: {"cluster_id": None, "project_id": None, "peers": []}},
                         projects={}, multi_project=False, unresolved=[])

    response = call_betteredge_api(module, PEERS_ENDPOINT, 'POST', data={"vmIds": vm_ids}) or {}

    peers = {}
    unresolved = []
    for vm in response.get("vms") or []:
        entries = [_peer(p, "vxlan") for p in vm.get("vxlanPeers") or []]
        entries += [_peer(p, "public") for p in vm.get("publicPeers") or []]
        peers[vm.get("vmId")] = {
            "cluster_id": vm.get("clusterId"),
            "project_id": vm.get("projectId"),
            "peers": entries,
        }
        unresolved += [
            {"vm_id": vm.get("vmId"), "peer_vm_id": e["vm_id"], "interface": e["interface"]}
            for e in entries if not e["address"]
        ]

    missing = [v for v in vm_ids if v not in peers]
    if missing:
        module.fail_json(msg="The control plane returned no peer table for: %s" % ", ".join(missing), missing=missing)

    projects = response.get("projects") or {}
    multi_project = len(projects) > 1
    if multi_project:
        module.warn(
            "TEDs belong to %d projects (%s) and are connected over public IPs."
            % (len(projects), ", ".join(sorted(projects)))
        )
    if unresolved:
        module.warn(
            "%d peer address(es) not assigned yet; re-run once all TEDs are provisioned." % len(unresolved)
        )

    module.exit_json(changed=False, peers=peers, projects=projects,
                     multi_project=multi_project, unresolved=unresolved)


if __name__ == '__main__':
    run_module()
