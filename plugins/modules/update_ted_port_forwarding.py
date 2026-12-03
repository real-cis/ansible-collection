#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: update_ted_port_forwarding
short_description: Manage the port forwarding rules of a TED
description:
  - Adds, removes, or updates a port forwarding rule on an existing Trusted Execution Domain (TED).
options:
  platform_url:
    description: Base URL of the BetterEdge platform API.
    type: str
    required: true
  api_token:
    description: API token used to authenticate with the BetterEdge platform (sent as the X-Token header).
    type: str
    required: true
  vm_id:
    description: UUID of the VM to update.
    type: str
    required: true
  action:
    description: Whether to add, remove, or update a rule.
    type: str
    required: true
    choices: [add, remove, update]
  port:
    description: Port to add or remove. When I(action=update), this is the new port.
    type: str
    required: true
  protocol:
    description: Protocol for the port.
    type: str
    choices: [tcp, udp]
    default: tcp
  old_port:
    description: The existing port being replaced. Required when I(action=update).
    type: str
  job_wait:
    description: Whether to wait for the update job to complete before returning.
    type: bool
    default: true
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Add a port forwarding rule
  realcis.betteredge.update_ted_port_forwarding:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    vm_id: "9bf980e3-f691-4edf-b43a-eefc25f8c9f5"
    action: add
    port: "8443"
    protocol: tcp

- name: Remove a port forwarding rule
  realcis.betteredge.update_ted_port_forwarding:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    vm_id: "9bf980e3-f691-4edf-b43a-eefc25f8c9f5"
    action: remove
    port: "8443"

- name: Move a rule from port 22 to port 8443
  realcis.betteredge.update_ted_port_forwarding:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    vm_id: "9bf980e3-f691-4edf-b43a-eefc25f8c9f5"
    action: update
    old_port: "22"
    port: "8443"
    protocol: tcp
'''

RETURN = r'''
port_forwarding_rules:
  description: The TED's full list of port forwarding rules after the update.
  returned: success
  type: list
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api, poll_job


def run_module():
    module_args = dict(
        platform_url=dict(type='str', required=True),
        api_token=dict(type='str', no_log=True, required=True),
        vm_id=dict(type='str', required=True),
        action=dict(type='str', required=True, choices=['add', 'remove', 'update']),
        port=dict(type='str', required=True),
        protocol=dict(type='str', choices=['tcp', 'udp'], default='tcp'),
        old_port=dict(type='str'),
        job_wait=dict(type='bool', default=True)
    )
    module = AnsibleModule(
        argument_spec=module_args,
        required_if=[('action', 'update', ['old_port'])]
    )

    vm = call_betteredge_api(module, f"/api/lookup/vms/{module.params['vm_id']}", 'GET')
    current_rules = vm.get('data', {}).get('portForwardingRules', [])

    port_to_remove = module.params['old_port'] if module.params['action'] == 'update' else module.params['port']
    rules = [r for r in current_rules if r.get('port') != port_to_remove]

    if module.params['action'] in ('add', 'update'):
        rules.append({"port": module.params['port'], "protocol": module.params['protocol']})

    current_set = {(r.get('port'), r.get('protocol')) for r in current_rules}
    desired_set = {(r['port'], r['protocol']) for r in rules}

    if desired_set == current_set:
        module.exit_json(changed=False, port_forwarding_rules=current_rules, msg="Port forwarding rules already up to date.")

    data = {
        "rules": [{"port": r['port'], "protocol": r['protocol']} for r in rules]
    }

    port_forwarding_response = call_betteredge_api(module, f"/api/vms/{module.params['vm_id']}/port-forwarding", 'POST', data=data)

    job_id = port_forwarding_response.get('jobId')

    if not module.params['job_wait']:
        module.exit_json(changed=True, job_details=port_forwarding_response, msg="Port forwarding update started.")

    def on_completed(journal):
        vm_status = call_betteredge_api(module, f"/api/lookup/vms/{module.params['vm_id']}", 'GET')
        module.exit_json(
            changed=True,
            port_forwarding_rules=vm_status.get('data', {}).get('portForwardingRules', []),
            msg="Port forwarding rules successfully updated."
        )

    poll_job(module, job_id, "Port forwarding update failed.", on_completed)


if __name__ == '__main__':
    run_module()
