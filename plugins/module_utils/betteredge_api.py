# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import json
from ansible.module_utils.urls import fetch_url

def call_betteredge_api(module, endpoint, method, data=None):
    if data: data = json.dumps(data)
    headers = {
    "Content-Type": "application/json",
    "X-Token": module.params['api_token']
    }
    full_url = module.params['platform_url'] + endpoint
    response, info = fetch_url(module, full_url, data=data, headers=headers, method=method)
    if info['status'] == -1 or info['status'] >= 400:
        body = info.get('body')
        module.fail_json(
            msg=body.decode('utf-8', errors='replace') if body else info.get('msg', 'Error'),
            status=info['status'],
            endpoint=f"{method} {endpoint}"
        )
    return json.loads(response.read())
