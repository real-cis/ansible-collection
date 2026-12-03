#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: update_ted_description
short_description: Update the description of a TED
description:
  - Changes the description of an existing Trusted Execution Domain (TED). The description is the
    only TED setting that can be changed after creation.
  - Returns C(changed=false) when the TED already has the requested description.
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
  description:
    description: New free-text description for the TED.
    type: str
    required: true
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Change the description of a TED
  realcis.betteredge.update_ted_description:
    platform_url: "{{ lookup('env', 'BETTEREDGE_PLATFORM_URL') }}"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    vm_id: "dac800af-f242-46ff-adc4-f6cd13d80b23"
    description: "Managed by Ansible"
'''

RETURN = r'''
description:
  description: The TED's description after the update.
  returned: success
  type: str
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api


def run_module():
    module_args = dict(
        platform_url=dict(type='str', required=True),
        api_token=dict(type='str', no_log=True, required=True),
        vm_id=dict(type='str', required=True),
        description=dict(type='str', required=True),
    )
    module = AnsibleModule(argument_spec=module_args)

    vm_id = module.params['vm_id']
    description = module.params['description']

    vm = call_betteredge_api(module, f"/api/lookup/vms/{vm_id}", 'GET') or {}
    if vm.get('description') == description:
        module.exit_json(changed=False, description=description, msg="TED description already up to date.")

    updated = call_betteredge_api(module, f"/api/vms/{vm_id}", 'PATCH', data={"description": description}) or {}

    module.exit_json(changed=True, description=updated.get('description', description), msg="TED description successfully updated.")


if __name__ == '__main__':
    run_module()
