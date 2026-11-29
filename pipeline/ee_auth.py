"""Initialise Earth Engine from the service-account key in the environment.

GitHub Actions passes the key as the secret EE_SERVICE_ACCOUNT_KEY and the
Cloud project ID as the variable EE_PROJECT. The key is never written to disk
or printed.
"""
import json
import os

import ee


def init_ee():
    key = os.environ["EE_SERVICE_ACCOUNT_KEY"]
    project = os.environ["EE_PROJECT"]
    email = json.loads(key)["client_email"]
    credentials = ee.ServiceAccountCredentials(email, key_data=key)
    ee.Initialize(credentials, project=project)
