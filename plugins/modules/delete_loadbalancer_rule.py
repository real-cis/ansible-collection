#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: delete_loadbalancer_rule
short_description: Delete a load balancing rule
description:
  - Deletes a load balancing rule on the BetterEdge platform. Returns C(changed=false) if it no
    longer exists.
options:
  platform_url:
    description: Base URL of the BetterEdge platform API.
    type: str
    required: true
  api_token:
    description: API token used to authenticate with the BetterEdge platform.
    type: str
    required: true
  rule_id:
    description: UUID of the load balancing rule to delete.
    type: str
    required: true
  timeout:
    description: Timeout in seconds for each HTTP request to the BetterEdge platform API.
    type: int
    default: 30
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Delete a load balancing rule
  realcis.betteredge.delete_loadbalancer_rule:
    platform_url: "https://platform.betteredge.eu:4000"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    rule_id: "3fa85f64-5717-4562-b3fc-2c963f66afa6"
'''

RETURN = r'''
rule_id:
  description: UUID of the deleted rule.
  returned: success
  type: str
'''

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.urls import fetch_url


def run_module():
    module_args = dict(
        platform_url=dict(type='str', required=True),
        api_token=dict(type='str', no_log=True, required=True),
        timeout=dict(type='int', default=30),
        rule_id=dict(type='str', required=True),
    )
    module = AnsibleModule(argument_spec=module_args)

    rule_id = module.params['rule_id']
    endpoint = f"/api/loadbalancer/rules/{rule_id}"
    headers = {"X-Token": module.params['api_token']}
    full_url = module.params['platform_url'] + endpoint
    response, info = fetch_url(module, full_url, headers=headers, method='DELETE', timeout=module.params['timeout'])

    if info['status'] == 404:
        if b'PROJECT_NOT_FOUND' in (info.get('body') or b''):
            module.fail_json(
                msg="PROJECT_NOT_FOUND - the rule was not deleted.",
                status=info['status'],
                endpoint=f"DELETE {endpoint}"
            )

        module.exit_json(changed=False, rule_id=rule_id, msg="Load balancing rule was already deleted.")

    if info['status'] == -1 or info['status'] >= 400:
        body = info.get('body')
        module.fail_json(
            msg=body.decode('utf-8', errors='replace') if body else info.get('msg', 'Error'),
            status=info['status'],
            endpoint=f"DELETE {endpoint}"
        )

    module.exit_json(changed=True, rule_id=rule_id, msg="Load balancing rule successfully deleted.")


if __name__ == '__main__':
    run_module()
