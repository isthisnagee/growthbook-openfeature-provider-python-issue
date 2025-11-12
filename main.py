import sys
from openfeature import api as openfeature_api
import time
import json
import requests
import os

from growthbook import GrowthBook
from growthbook_openfeature_provider import (
    GrowthBookProvider,
    GrowthBookProviderOptions,
)
import dataclasses

API_BASE = "http://localhost:3100"


@dataclasses.dataclass
class Config:
    GB_CLIENT_KEY: str
    GB_API_HOST: str
    GB_TOKEN: str


def gb_headers(token: str):
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


def get_flags(config: Config, flag_id: str | None = None):
    """
    Retrieve GrowthBook feature flags.
    NOTE: if a flag_id is provided, and doesn't exist, an error will be raised.
    Args:
        config: Configuration object containing API host and token.
        flag_id: Optional specific flag ID to retrieve.
    """
    api_base = config.GB_API_HOST
    url = f"{api_base}/api/v1/features"
    if flag_id:
        url += f"/{flag_id}"
    resp = requests.get(url, headers=gb_headers(config.GB_TOKEN), timeout=15)
    resp.raise_for_status()
    return resp.json()


def create_boolean_flag(flag_key: str, default_value: bool, config: Config):
    api_base = config.GB_API_HOST
    url = f"{api_base}/api/v1/features"
    headers = gb_headers(config.GB_TOKEN)
    payload = {
        "id": flag_key,
        "owner": "sampleemail@email.com",
        "defaultValue": json.dumps(default_value),
        "valueType": "boolean",
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    resp.raise_for_status()


def update_feature_flag(config: Config, flag_key: str, new_value):
    """
    Update a GrowthBook feature flag's default value.

    Args:
        token: GrowthBook Secret Key (Bearer token).
        flag_key: The feature key (e.g., "checkout_banner").
        new_value: The new value for the flag (bool/str/number/dict/list).
        api_base: Override only if you're self-hosting.

    Returns:
        The parsed JSON response from GrowthBook.

    Raises:
        requests.HTTPError if the API call fails.
    """
    api_base = config.GB_API_HOST
    token = config.GB_TOKEN
    url = f"{api_base}/api/v1/features/{flag_key}"
    headers = gb_headers(token)
    # GrowthBook expects defaultValue as a JSON-encoded string, so we dump it first.
    payload = {"defaultValue": json.dumps(new_value)}

    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    resp.raise_for_status()
    if not resp.ok:
        # Surface helpful context if something goes wrong
        try:
            detail = resp.json().get("message")
        except Exception:
            detail = resp.text
        raise requests.HTTPError(
            f"GrowthBook update failed [{resp.status_code}]: {detail}", response=resp
        )
    return resp.json()


def print_gb_flag(data: dict):
    feature = data["feature"]
    for env_name, env in feature["environments"].items():
        print(f"\nEnvironment: {env_name}")
        enabled = env["enabled"]
        default_value = env["defaultValue"]
        print(f"  {enabled=} {default_value=}")


def main(config: Config, flag_key: str = "my_flag"):
    qa_mode = True
    cache_ttl_seconds = 1

    gb = GrowthBook(
        api_host=config.GB_API_HOST,
        client_key=config.GB_CLIENT_KEY,
        cache_ttl=cache_ttl_seconds,
        qa_mode=qa_mode,
        enabled=True,
    )

    gb_openfeature_provider = GrowthBookProvider(
        GrowthBookProviderOptions(
            api_host=config.GB_API_HOST,
            client_key=config.GB_CLIENT_KEY,
            cache_ttl=cache_ttl_seconds,
            qa_mode=qa_mode,
            enabled=True,
        )
    )
    gb_openfeature_provider.initialize_sync()
    openfeature_api.set_provider(gb_openfeature_provider)
    gb_of_client = openfeature_api.get_client()

    # Before
    gb_value = gb.get_feature_value(flag_key, False)
    of_value = gb_of_client.get_boolean_value(flag_key, False)
    print(f"Before toggle:\n\tGB value: {gb_value}, OpenFeature value: {of_value}")
    assert gb_value == of_value, "Values should match before toggle"

    # toggle flag
    new_value = not gb_value
    print(f"Toggling flag '{flag_key}' from {gb_value} to {new_value}")
    update_feature_flag(config, flag_key, new_value)

    sleep_seconds = cache_ttl_seconds + 3
    print(f"Sleeping {sleep_seconds} seconds to allow cache to expire...")
    time.sleep(sleep_seconds)
    print("Cache should have expired.")

    print(f"Fetching flag value after toogle. Expecting {new_value=}...")
    gb_value = gb.get_feature_value(flag_key, False)
    of_value = gb_of_client.get_boolean_value(flag_key, False)
    print(f"After toggle:\n\tGB value: {gb_value}, OpenFeature value: {of_value}")
    did_of_fail = of_value != new_value
    did_gb_fail = gb_value != new_value
    if did_of_fail:
        print(
            f"ERROR: OpenFeature value {of_value} does not match expected {new_value}"
            , file=sys.stderr
        )
    if did_gb_fail:
        print(f"ERROR: GB value {gb_value} does not match expected {new_value}", file=sys.stderr)

    success = not (did_of_fail or did_gb_fail)
    if success:
        print(f"SUCCESS: GB value matches expected {new_value}")

    return success


if __name__ == "__main__":
    client_key = os.getenv("GROWTHBOOK_CLIENT_KEY")
    api_host = os.getenv("GROWTHBOOK_API_HOST")
    growthbook_token = os.getenv("GROWTHBOOK_TOKEN")

    if not client_key or not api_host or not growthbook_token:
        raise ValueError(
            "GROWTHBOOK_CLIENT_KEY, GROWTHBOOK_API_HOST, and GROWTHBOOK_TOKEN must be set in ENV"
        )

    config = Config(
        GB_CLIENT_KEY=client_key,
        GB_API_HOST=api_host,
        GB_TOKEN=growthbook_token,
    )

    # Some setup for the test
    flag_key = "my_flag"
    print(f"Checking if flag exists: {flag_key}")
    try:
        get_flags(config, flag_key)
        print(f"Flag exists: {flag_key}")
    except:
        print(f"Flag does not exist, please create it: {flag_key}", file=sys.stderr)
        exit(1)

    result = main(config)
    exit(0 if result else 1)
