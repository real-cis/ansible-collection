#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: delete_project
short_description: Delete a BetterEdge project
description:
  - Delete a project on the BetterEdge platform.
  - Idempotent - if the project no longer exists, returns C(changed=false) instead of failing.
options:
  platform_url:
    description: Base URL of the BetterEdge platform API.
    type: str
    required: true
  api_token:
    description: API token used to authenticate with the BetterEdge platform (sent as the X-Token header).
    type: str
    required: true
  project_id:
    description: UUID of the project to delete.
    type: str
    required: true
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Delete a project
  realcis.betteredge.delete_project:
    platform_url: "{{ lookup('env', 'BETTEREDGE_PLATFORM_URL') }}"
    api_token: "{{ lookup('env', 'BETTEREDGE_API_TOKEN') }}"
    project_id: "cc8882e2-baf0-4493-aec6-15f79fc5eb6b"
  register: project_result
'''

RETURN = r'''
project_id:
  description: UUID of the deleted project.
  returned: success
  type: str
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.betteredge_api import call_betteredge_api, project_still_exists


def run_module():
    module_args = dict(
        platform_url=dict(type='str', required=True),
        api_token=dict(type='str', no_log=True, required=True),
        project_id=dict(type='str', required=True)
    )
    module = AnsibleModule(argument_spec=module_args)

    if not project_still_exists(module, module.params['project_id']):
        module.exit_json(changed=False, project_id=module.params['project_id'], msg="Project was already deleted.")

    data = {
        "projectId": module.params['project_id']
    }

    call_betteredge_api(module, '/api/project', 'DELETE', data=data)

    module.exit_json(changed=True, project_id=module.params['project_id'], msg="Project successfully deleted.")


if __name__ == '__main__':
    run_module()
