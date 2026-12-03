#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: create_loadbalancer_rule
short_description: Create a load balancing rule
description:
  - Creates a load balancing rule on the BetterEdge platform, distributing traffic across one
    or more TED backends.
  - If an equivalent rule already exists, it is returned with C(changed=false). A TED can only be
    used once per backend port; a conflicting request fails and returns C(conflicting_rule_id).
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
    description: >-
      UUID of the project the rule is created in.
    type: str
    required: true
  type:
    description: >-
      C(TCP) does plain TCP forwarding and has its frontend port assigned automatically by the
      platform. C(SNI) does TLS routing by SNI domain on a shared frontend port and requires
      I(frontend_port) and I(sni_key).
    type: str
    choices: [TCP, SNI]
    default: TCP
  frontend_port:
    description: >-
      Public-facing port clients connect to. Required when I(type=SNI), where it must be one of
      the values returned by C(GET /api/loadbalancer/config) (C(sniPorts)). Ignored for
      I(type=TCP), where the platform assigns it automatically.
    type: int
  backend_port:
    description: Port on each backend TED that traffic is forwarded to.
    type: int
    required: true
  backend_vm_ids:
    description: UUIDs of the TEDs to use as backends for this rule. Must contain at least one TED.
    type: list
    elements: str
    required: true
  sni_key:
    description: >-
      SNI domain used for TLS routing (e.g. C(app.example.com)). Required when I(type=SNI).
      The domain must already have a CNAME record to C(<project_id>.lb.betteredge.cloud).
    type: str
  proxy_protocol:
    description: Whether to send a PROXY v2 header to the backends so they see the real client address.
    type: bool
    default: false
  timeout:
    description: Timeout in seconds for each HTTP request to the BetterEdge platform API.
    type: int
    default: 30
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Create a TCP load balancing rule across two TEDs
  realcis.betteredge.create_loadbalancer_rule:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    project_id: "cc8882e2-baf0-4493-aec6-15f79fc5eb6b"
    type: TCP
    backend_port: 8443
    backend_vm_ids:
      - "9bf980e3-f691-4edf-b43a-eefc25f8c9f5"
      - "e3c1a317-d3eb-4607-880f-1266d0f47186"
  register: lb_result

- name: Create an SNI load balancing rule for a domain
  realcis.betteredge.create_loadbalancer_rule:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    project_id: "cc8882e2-baf0-4493-aec6-15f79fc5eb6b"
    type: SNI
    frontend_port: 443
    backend_port: 8443
    sni_key: "app.example.com"
    backend_vm_ids:
      - "9bf980e3-f691-4edf-b43a-eefc25f8c9f5"
  register: lb_result
'''

RETURN = r'''
rule:
  description: The created rule, or the existing equivalent rule when C(changed=false).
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


def _backend_vm_ids(rule):
    return set(b.get("vmId") for b in rule.get("backends") or [])


def _find_existing_rule(module):
    params = module.params
    rules = call_betteredge_api(module, f"/api/loadbalancer/rules?projectId={params['project_id']}", 'GET') or []
    desired_vm_ids = set(params['backend_vm_ids'])

    for rule in rules:
        if rule.get("type") != params['type']:
            continue

        same_config = (
            rule.get("backendPort") == params['backend_port']
            and (rule.get("proxyProtocol") == "PROXY_V2") == params['proxy_protocol']
            and _backend_vm_ids(rule) == desired_vm_ids
        )

        if params['type'] == 'TCP':
            if same_config:
                return rule
            continue

        if rule.get("sniKey") == params['sni_key'] and rule.get("frontendPort") == params['frontend_port']:
            if same_config:
                return rule
            module.fail_json(
                msg=f"An SNI rule for {params['sni_key']} on port {params['frontend_port']} already exists with a different configuration.",
                rule=format_lb_rule(rule)
            )

    fail_on_lb_vm_port_conflict(module, rules, params['backend_port'], desired_vm_ids)
    return None


def run_module():
    module_args = dict(
        platform_url=dict(type='str', required=True),
        api_token=dict(type='str', no_log=True, required=True),
        timeout=dict(type='int', default=30),
        project_id=dict(type='str', required=True),
        type=dict(type='str', choices=['TCP', 'SNI'], default='TCP'),
        frontend_port=dict(type='int'),
        backend_port=dict(type='int', required=True),
        backend_vm_ids=dict(type='list', elements='str', required=True),
        sni_key=dict(type='str', no_log=False),
        proxy_protocol=dict(type='bool', default=False),
    )
    module = AnsibleModule(
        argument_spec=module_args,
        required_if=[('type', 'SNI', ['frontend_port', 'sni_key'])]
    )

    if not any(module.params['backend_vm_ids']):
        module.fail_json(msg="backend_vm_ids must contain at least one TED UUID.")

    vm_ids = list(dict.fromkeys(module.params['backend_vm_ids']))

    existing_rule = _find_existing_rule(module)
    if existing_rule:
        module.exit_json(changed=False, rule=format_lb_rule(existing_rule), msg="Load balancing rule already exists.")

    if module.params['type'] == 'SNI':
        config = call_betteredge_api(module, f"/api/loadbalancer/config?projectId={module.params['project_id']}", 'GET')
        if module.params['frontend_port'] not in config.get('sniPorts', []):
            module.fail_json(msg=f"frontend_port must be one of {config.get('sniPorts')}.")

    data = {
        "projectId": module.params['project_id'],
        "type": module.params['type'],
        "backendPort": module.params['backend_port'],
        "backends": [{"vmId": vm_id} for vm_id in vm_ids],
    }

    if module.params['proxy_protocol']:
        data["proxyProtocol"] = "PROXY_V2"

    if module.params['type'] == 'SNI':
        data["frontendPort"] = module.params['frontend_port']
        data["sniKey"] = module.params['sni_key']

    rule = call_betteredge_api(module, "/api/loadbalancer/rules", 'POST', data=data)

    module.exit_json(changed=True, rule=format_lb_rule(rule or {}), msg="Load balancing rule created.")


if __name__ == '__main__':
    run_module()
