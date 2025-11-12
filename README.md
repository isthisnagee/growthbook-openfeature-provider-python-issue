# Summary 

The growthbook openfeature provider seems like it does not properly refresh its
cache after a flag is updated. This repo contains a minimal repro.

# Setup

1. `mise trust` && `mise install`: install dependencies
1. `docker compuse up -d`: start growthbook
1. Go to http://localhost:3000 to create your account. (can fill in any email/password)
1. You'll be taken to localhost:3000/setup and click "python" as your SDK language, then click next.
1. Copy the API_HOST and CLIENT_KEY to your clipboard.
1. Create a file named .env.local in the root directory with the following content:
    ```
    GROWTHBOOK_API_HOST=<your_api_host>
    GROWTHBOOK_CLIENT_KEY=<your_client_key>
    ```
1. Go to http://localhost:3000/settings/keys
1. Create an 'Admin' token and copy it to your clipboard
1. Update .env.local to include the token:
    ```
    GROWTHBOOK_TOKEN=<your_token>
    ```
1. Run `uv run main.py`


# Output

With the bug present, you'll see the following output:

```
Checking if flag exists: my_flag
Flag exists: my_flag
Before toggle:
        GB value: True, OpenFeature value: True
Toggling flag 'my_flag' from True to False
Sleeping 4 seconds to allow cache to expire...
Cache should have expired.
Fetching flag value after toogle. Expecting new_value=False...
After toggle:
        GB value: False, OpenFeature value: True
ERROR: OpenFeature value True does not match expected False
```

