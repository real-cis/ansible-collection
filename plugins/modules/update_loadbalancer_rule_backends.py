#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: update_loadbalancer_rule_backends
short_description: Replace the backends of a load balancing rule
description:
  - Replaces the backend TEDs of an existing load balancing rule. Other settings are fixed at
    creation; to change them, delete and recreate the rule.
  - A TED can only be used once per backend port; a conflicting request fails and returns
    C(conflicting_rule_id).
options:
  platform_url:
    description: Base URL of the BetterEdge platform API.
    type: str
    required: true
  api_token:
    description: API token used to authenticate with the BetterEdge platform.
    type: str
    required: true
  project_id:
    description: UUID of the project that owns the rule.
    type: str
    required: true
  rule_id:
    description: UUID of the load balancing rule to update.
    type: str
    required: true
  vm_ids:
    description: UUIDs of the TEDs that should back this rule, replacing the current list. Must contain at least one TED.
    type: list
    elements: str
    required: true
  timeout:
    description: Timeout in seconds for each HTTP request to the BetterEdge platform API.
    type: int
    default: 30
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Set the backends for a load balancing rule
  realcis.betteredge.update_loadbalancer_rule_backends:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    project_id: "cc8882e2-baf0-4493-aec6-15f79fc5eb6b"
    rule_id: "3fa85f64-5717-4562-b3fc-2c963f66afa6"
    vm_ids:
      - "9bf980e3-f691-4edf-b43a-eefc25f8c9f5"
      - "e3c1a317-d3eb-4607-880f-1266d0f47186"
'''

RETURN = r'''
rule:
  description: The rule after the update.
  returned: success
  type: dict
  contains:
    id:
      description: UUID of the rule.
      type: str
    type:
      description: C(TCP) or C(SNI).
      type: str
    frontend_port:
      description: Public-facing port.
      type: int
    backend_port:
      description: Port on each backend TED.
      type: int
    sni_key:
      description: SNI domain, or C(null) for TCP rules.
      type: str
    proxy_protocol:
      description: C(PROXY_V2) when enabled, otherwise C(null).
      type: str
    status:
      description: Provisioning status of the rule.
      type: str
    backends:
      description: List of backend TEDs, each with C(vm_id) and C(ipv6_address).
      type: list
    load_balancer_ipv4:
      description: Public IPv4 frontend address.
      type: str
    load_balancer_ipv6:
      description: Public IPv6 frontend address.
      type: str
    created_at:
      description: Creation time, in milliseconds since the epoch.
      type: int
    created_by:
      description: User who created the rule.
      type: str
    updated_at:
      description: Last update time, in milliseconds since the epoch.
      type: int
conflicting_rule_id:
  description: UUID of the rule that already uses one of the TEDs on the same backend port.
  returned: when the module fails because of a TED/backend port conflict
  type: str
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api, fail_on_lb_vm_port_conflict, format_lb_rule


def run_module():
    module_args = dict(
        platform_url=dict(type='str', required=True),
        api_token=dict(type='str', no_log=True, required=True),
        timeout=dict(type='int', default=30),
        project_id=dict(type='str', required=True),
        rule_id=dict(type='str', required=True),
        vm_ids=dict(type='list', elements='str', required=True),
    )
    module = AnsibleModule(argument_spec=module_args)

    if not any(module.params['vm_ids']):
        module.fail_json(msg="vm_ids must contain at least one TED UUID.")

    rule_id = module.params['rule_id']
    project_id = module.params['project_id']
    vm_ids = list(dict.fromkeys(module.params['vm_ids']))

    rules = call_betteredge_api(module, f"/api/loadbalancer/rules?projectId={project_id}", 'GET') or []
    rule = next((r for r in rules if r.get('id') == rule_id), None)
    if rule is None:
        module.fail_json(msg=f"Load balancing rule {rule_id} not found in project {project_id}.")

    if set(b.get('vmId') for b in rule.get('backends') or []) == set(vm_ids):
        module.exit_json(changed=False, rule=format_lb_rule(rule), msg="Load balancing rule backends already up to date.")

    fail_on_lb_vm_port_conflict(module, rules, rule.get('backendPort'), vm_ids, exclude_rule_id=rule_id)

    data = {"projectId": project_id, "vmIds": vm_ids}
    updated_rule = call_betteredge_api(module, f"/api/loadbalancer/rules/{rule_id}/backends", 'PUT', data=data)

    module.exit_json(changed=True, rule=format_lb_rule(updated_rule or {}), msg="Load balancing rule backends updated.")


if __name__ == '__main__':
    run_module()
