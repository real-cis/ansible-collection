#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: update_ted_ssh_proxy
short_description: Enable or disable SSH proxy access of a TED
description:
  - Enables or disables SSH Proxy Access on a Trusted Execution Domain (TED).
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
    description: UUID of the VM (TED) to update.
    type: str
    required: true
  state:
    description: Whether the SSH proxy should be present or absent.
    type: str
    choices: [present, absent]
    default: present
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Enable SSH proxy access on a TED
  realcis.betteredge.update_ted_ssh_proxy:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    vm_id: "9bf980e3-f691-4edf-b43a-eefc25f8c9f5"
    state: present

- name: Disable SSH proxy access on a TED
  realcis.betteredge.update_ted_ssh_proxy:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    vm_id: "9bf980e3-f691-4edf-b43a-eefc25f8c9f5"
    state: absent
'''

RETURN = r'''
ssh_proxy:
  description: The TED's SSH proxy details after the change. Empty when I(state=absent).
  returned: success
  type: dict
  contains:
    frontend_port:
      description: Port on the load balancer's public endpoints that forwards to the TED's port 22.
      type: int
    load_balancer_ipv4:
      description: Public IPv4 address of the load balancer.
      type: str
    load_balancer_ipv6:
      description: Public IPv6 address of the load balancer.
      type: str
    status:
      description: Provisioning status of the SSH proxy rule.
      type: str
    ssh_command:
      description: Ready-to-use SSH command to connect through the proxy.
      type: str
'''

import json

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.urls import fetch_url
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api


def _format_ssh_proxy(proxy):
    return {
        "frontend_port": proxy.get("frontendPort"),
        "load_balancer_ipv4": proxy.get("loadBalancerIpv4"),
        "load_balancer_ipv6": proxy.get("loadBalancerIpv6"),
        "status": proxy.get("status"),
        "ssh_command": "ssh -p {0} linux@{1}".format(proxy.get("frontendPort"), proxy.get("loadBalancerIpv4")),
    }


def _lookup_vm(module, vm_id):
    endpoint = f"/api/lookup/vms/{vm_id}"
    headers = {"X-Token": module.params['api_token']}
    full_url = module.params['platform_url'] + endpoint
    response, info = fetch_url(module, full_url, headers=headers, method='GET')
    if info['status'] == -1 or info['status'] >= 400:
        body = info.get('body')
        module.fail_json(
            msg=body.decode('utf-8', errors='replace') if body else info.get('msg', 'Error'),
            status=info['status'],
            endpoint=f"GET {endpoint}"
        )
    body = response.read()
    return json.loads(body) if body else {}


def run_module():
    module_args = dict(
        platform_url=dict(type='str', required=True),
        api_token=dict(type='str', no_log=True, required=True),
        vm_id=dict(type='str', required=True),
        state=dict(type='str', choices=['present', 'absent'], default='present'),
    )
    module = AnsibleModule(argument_spec=module_args)

    vm_id = module.params['vm_id']
    endpoint = f"/api/vms/{vm_id}/ssh-proxy"

    vm = _lookup_vm(module, vm_id)
    existing_proxy = vm.get('sshProxy')

    if module.params['state'] == 'present':
        if existing_proxy:
            module.exit_json(changed=False, ssh_proxy=_format_ssh_proxy(existing_proxy), msg="SSH proxy access already enabled.")

        proxy = call_betteredge_api(module, endpoint, 'POST')
        module.exit_json(changed=True, ssh_proxy=_format_ssh_proxy(proxy), msg="SSH proxy access enabled.")

    if not existing_proxy:
        module.exit_json(changed=False, ssh_proxy={}, msg="SSH proxy access already disabled.")

    headers = {"X-Token": module.params['api_token']}
    full_url = module.params['platform_url'] + endpoint
    response, info = fetch_url(module, full_url, headers=headers, method='DELETE')
    if info['status'] not in (200, 204, 404):
        body = info.get('body')
        module.fail_json(
            msg=body.decode('utf-8', errors='replace') if body else info.get('msg', 'Error'),
            status=info['status'],
            endpoint=f"DELETE {endpoint}"
        )

    module.exit_json(changed=True, ssh_proxy={}, msg="SSH proxy access disabled.")


if __name__ == '__main__':
    run_module()
