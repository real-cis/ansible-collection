# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import json
import time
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
    body = response.read()
    return json.loads(body) if body else None

def vm_still_exists(module, vm_id):
    endpoint = f'/api/lookup/vms/{vm_id}'
    headers = {"X-Token": module.params['api_token']}
    full_url = module.params['platform_url'] + endpoint
    response, info = fetch_url(module, full_url, headers=headers, method='GET')
    if info['status'] == 404:
        return False
    if info['status'] == -1 or info['status'] >= 400:
        body = info.get('body')
        module.fail_json(
            msg=body.decode('utf-8', errors='replace') if body else info.get('msg', 'Error'),
            status=info['status'],
            endpoint=f"GET {endpoint}"
        )
    return True

def project_still_exists(module, project_id):
    endpoint = f'/api/lookup/projects/{project_id}'
    headers = {"X-Token": module.params['api_token']}
    full_url = module.params['platform_url'] + endpoint
    response, info = fetch_url(module, full_url, headers=headers, method='GET')
    if info['status'] == 404:
        return False
    if info['status'] == -1 or info['status'] >= 400:
        body = info.get('body')
        module.fail_json(
            msg=body.decode('utf-8', errors='replace') if body else info.get('msg', 'Error'),
            status=info['status'],
            endpoint=f"GET {endpoint}"
        )
    return True

def poll_job(module, job_id, failed_msg, on_completed, success_check=None, max_attempts=60, interval=10):
    status = None
    for attempt in range(max_attempts):
        time.sleep(interval)

        journal = call_betteredge_api(module, f'/api/journal/job/{job_id}', 'GET')
        status = journal.get('jobStatus')

        if status == 'COMPLETED':
            on_completed(journal)

        if status == 'FAILED':
            module.fail_json(msg=failed_msg, job_status=journal)

        if success_check:
            success_check()

    module.fail_json(msg="Timeout.", job_id=job_id, last_status=status)
